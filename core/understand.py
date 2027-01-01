"""Turns the manager's words into actions. Rules here always work; core/llm.py does the same job better when a key is set.
Both return the same list of actions, so the planner never depends on which one answered."""
import re
from core.fmt import money, percent
# words managers use for products and audiences -> topic ids in the engine's data
LEX = [(r"sun ?screen|spf|skin ?care|serum|moisturi[sz]er|face ?wash|acne", {"skincare": 1, "makeup": .7}),
 (r"make ?up|lipstick|beauty|cosmetic|mascara|kajal", {"makeup": 1, "skincare": .5}), (r"shampoo|hair", {"hair": 1, "makeup": .4}),
 (r"college|students?|campus|university|hostel|gen ?z|teens?|school", {"student": .7, "lifestyle": .5}),
 (r"fashion|clothes|clothing|outfit|sneakers?|shoes|jewell?ery|kurta|jeans|t-?shirts?", {"fashion": 1, "shopping": .5}),
 (r"protein|fitness|gym|workout|activewear|yoga", {"fitness": 1, "health": .6}), (r"healthy|nutrition|vitamins?|wellness", {"health": 1, "fitness": .5}),
 (r"snacks?|food|cook\w*|recipe|restaurant|chocolate|biscuits?|noodles|spices?|masala", {"food": 1}), (r"coffee|tea|chai|drinks?|juice|soda", {"coffee": 1, "food": .5}),
 (r"gam(?:e|es|ing|ers?)|esports|console", {"gaming": 1}), (r"headset|headphones?|earbuds|phone|laptop|gadget|tech\w*|app\b|smart ?watch", {"tech": 1, "gaming": .3}),
 (r"travel\w*|luggage|backpack|hotel|outdoors?|hiking|trek\w*|beach", {"travel": 1}), (r"mums?|moms?|mothers?|parents?|bab(?:y|ies)|kids?|toddler|famil(?:y|ies)|diapers?", {"parenting": 1}),
 (r"pets?|dogs?|cats?", {"pets": 1}), (r"furniture|home|cleaning|kitchen|decor|detergent", {"home": 1}), (r"books?|reading|novel", {"books": 1}),
 (r"sports?|cricket|football|basketball|running", {"sports": 1, "fitness": .4}), (r"cars?|bikes?|scooters?|motor\w*", {"cars": 1}),
 (r"finance|invest\w*|bank\w*|savings?|credit card|insurance|career|jobs?", {"money": 1}), (r"music|songs?|album|concert", {"music": 1, "dance": .4}), (r"dance", {"dance": 1}),
 (r"comedy|funny|humou?r", {"comedy": 1}), (r"movies?|films?|anime|series|streaming", {"screen": 1}), (r"art|crafts?|paint\w*|stationery", {"art": 1}),
 (r"meditation|mindful\w*|self ?care|mental", {"mindset": 1}), (r"dating|couples?|wedding", {"relationships": 1}), (r"lifestyle|vlog\w*|everyday|daily life", {"lifestyle": 1})]
RISK = [(r"medical|cures?|health claims?|doctor", "medical"), (r"alcohol|drink(?:ing)?\b|beer|wine", "alcohol"), (r"gambl\w*|bett?ing|casino", "gambling"), (r"violen\w*|weapons?|guns?|blood", "violence"),
 (r"adult|nsfw|explicit|sexual", "adult"), (r"diet\w*|weight loss", "extreme_diet"), (r"politic\w*|election", "politics")]
# what a careful colleague would steer clear of, by topic, before being asked
CAUTION = {"skincare": ["medical"], "makeup": ["medical"], "hair": ["medical"], "fitness": ["extreme_diet", "medical"], "health": ["extreme_diet", "medical"], "student": ["alcohol", "adult", "gambling"], "parenting": ["adult", "alcohol", "violence"], "gaming": ["violence", "adult", "gambling"], "money": ["gambling"], "food": ["extreme_diet"]}
NO = r"(?:avoid|no|not|without|never|nothing (?:about|with)|stay away from|skip|less)"

def topics_in(t):
    out = {}
    for rx, m in LEX:
        if re.search(rf"\b(?:{rx})\b", t, re.I):
            for k, v in m.items(): out[k] = max(out.get(k, 0), v)
    return out
def risks_in(t): return [r for rx, r in RISK if re.search(rf"\b(?:{rx})\b", t, re.I)]
def ids_in(t):
    """Creator numbers: 'C1365', 'creator 85', 'creators 85 and 1365'. Never the digits inside an amount of money."""
    found = re.findall(r"\bC-?(\d{1,4})\b", t, re.I)
    for m in re.finditer(r"\bcreators?\s+((?:(?:and|,|&|number|with|vs\.?|versus|or)?\s*\d{1,4}\b(?!,?\d|\s*(?:k\b|lakh|%))\s*)+)", t, re.I): found += re.findall(r"\d+", m[1])
    return list(dict.fromkeys(f"C{int(x):04d}" for x in found))
_ORDER = r"orders?|sales?|units?|bottles?|packs?|pieces?|items?|customers?|tubes?|boxes|box|one sold"
def profit_in(text):
    """Profit per order in the manager's own rupees, and the message with that clause removed. Never guessed."""
    parts = re.split(r"((?<!\d)[.;,?!]|[.;,?!](?!\d)|\band\b)", text or "")
    for i, c in enumerate(parts):
        if not re.search(r"\b(?:profits?|margins?|make|earn|clear)\b", c, re.I) or re.search(r"\bviews?\b|\bbudget\b", c, re.I): continue
        if not re.search(rf"\b(?:{_ORDER})\b", c, re.I) and not re.search(r"\b(?:profit|margin)\b", c, re.I): continue
        p = percent(c); v = money(re.sub(r"\d+(?:\.\d+)?\s*(?:%|per ?cent)", " ", c, flags=re.I), bare=1)
        if v: return v * p if p else v, "".join(parts[:i] + parts[i + 1:])
    return None, text
_N = r"(\d[\d,]*(?:\.\d+)?)\s*(k|thousand|lakhs?|million|m)?"
def _n(a, u): return float(a.replace(",", "")) * {"k": 1e3, "t": 1e3, "l": 1e5, "m": 1e6}.get((u or " ")[0].lower(), 1)
def order_rate(text, asked=False):
    """Orders per thousand views, from "2 orders per 1,000 views", "1 in 500 views" or "0.2% of views"."""
    t = re.sub(r"\b(?:an|one) (?=order|sale|in\b)", "1 ", (text or "").lower()); t = re.sub(r"\b(?:a|one) (?=thousand|lakh|million)", "1 ", t); t = re.sub(r"(?<!\d )\bthousand", "1 thousand", t)
    m = re.search(rf"{_N}\s*(?:orders?|sales?|buyers?)?\s*(?:per|from|for|in|on|out of|every|each)\s*(?:every|each)?\s*{_N}\s*(?:views?|viewers?|people)", t)
    if m: d = _n(m[3], m[4]); return _n(m[1], m[2]) / d * 1000 if d else None
    p = percent(t)
    if p and (asked or re.search(r"views?|viewers?|conver", t)): return p * 1000
    m = re.search(rf"^\D{{0,20}}{_N}\D{{0,20}}$", t) if asked else None
    return _n(m[1], m[2]) if m else None
def amounts(text):
    """Every budget named in a comparison. "6, 8 and 12 lakh" shares its unit."""
    out, unit = [], 1
    for m in reversed(list(re.finditer(r"(₹|rs\.?)?\s*(\d[\d,]*(?:\.\d+)?)\s*(crores?|lakhs?|lacs?|k\b|thousand)?", text or "", re.I))):
        if m[3]: unit = {"c": 1e7, "l": 1e5, "k": 1e3, "t": 1e3}[m[3][0].lower()]
        v = float(m[2].rstrip(",").replace(",", "")); out.append(v if v >= 10_000 else v * unit)
    return sorted({x for x in out if x >= 10_000})
PAYS = r"break.?even|pay(?:s|ing)? (?:for itself|off|back)|worth (?:it|the money|spending)|\broi\b|return on|profitab|how many (?:orders|sales)"
FAIR = r"(?:most|max\w*|highest|how much) .*\bpay\b|fair (?:fee|price|rate)|overpay|too much for (?:them|him|her)|worth paying"
def own_numbers(text, state):
    """Profit and order rates are read by rules before any language model, so they can't be mistaken for a budget."""
    asked = state.get("asking"); A = []; v, rest = profit_in(text)
    if v: A.append({"type": "worth", "profit": v})
    r = order_rate(rest, asked == "rate")
    if r: A.append({"type": "rate", "rate": r}); rest = ""
    short = len(text) < 40 and not re.search(r"budget|spend|cut|lakh|crore|creator", text, re.I)
    if not A and asked == "profit" and short and money(text, bare=1): return [{"type": "worth", "profit": money(text, bare=1)}]
    if A and len(rest.strip()) > 6: A += [a for a in reply(rest, {**state, "asking": None}) if a["type"] not in ("other", "worth")]
    return sorted(A, key=lambda a: a["type"] in ("worth", "rate")) or None  # weigh up the plan after any change to it
def caution(topics): return list(dict.fromkeys(r for k in topics for r in CAUTION.get(k, [])))

def goal(text):
    """First message: what is being launched, for whom, for how much."""
    _, text = profit_in(text); neg = re.search(rf"\b{NO}\b(.*)$", text, re.I); pos = text[:neg.start()] if neg else text
    tp = topics_in(pos); m = re.search(r"launch\w*\s+(?:of\s+)?(?:a|an|our|my|the|new|some)*\s*([\w\- ]{3,40}?)\s+(?:for|to|aimed|and|with|in|at|,|\.)", text, re.I)
    who = re.search(r"\b(?:for|to|reach\w*|aimed at|target\w*)\s+((?!₹|rs|\d|a |our )[a-z][\w\- ]{2,40}?)(?=\s+(?:and|with|who|on|in|we|for|using|budget)\b|[,.;]|$)", text, re.I)
    return {"type": "goal", "product": m[1].strip() if m else None, "audience": who[1].strip() if who else None, "topics": tp, "avoid": risks_in(neg[1]) if neg else [], "money": money(text)}

def reply(text, state):
    """Any later message. Order matters: specific asks first, open questions last."""
    t = text.lower().strip(); ids = ids_in(t); A = []
    if re.search(r"^(undo|go back|revert)|\bprevious plan\b", t): return [{"type": "undo"}]
    if re.search(r"^(approve|approved|looks good|go ahead|ship it|lock it|yes,? approve|i approve)\b", t) and len(t) < 60: return [{"type": "approve"}]
    if re.search(r"\b(anyway|put (them|her|him) in|include (them|her|him)|add (them|her|him))\b", t) and not ids and state.get("last"): return [{"type": "include", "ids": [state["last"]]}]
    if len(ids) > 1 and re.search(r"\b(compare|vs|versus|or|better|between|difference)\b", t) or len(ids) == 1 and state.get("last") and state["last"] != ids[0] and re.search(r"\bcompare\b", t):
        return [{"type": "duo", "ids": (ids + [state.get("last")])[:2]}]
    if re.search(r"\bhistory\b|what (?:have|did) (?:we|i) change|how did we get here|earlier versions|all (?:the )?(?:versions|changes)", t): return [{"type": "history"}]
    m = re.search(r"evidence|what did .*\b(?:check|find|found|look at)|show (?:me )?(?:the )?(?:auditor|scout|intel)", t) and re.search(r"(audit)|(trend|scout)|(intel|forecast)", t)
    if m: return [{"type": "evidence", "agent": "auditor" if m[1] else "trend" if m[2] else "intel"}]
    if re.search(r"why not|why didn'?t|why (?:isn'?t|aren'?t)|what about|why (?:did you )?(?:skip|leave|left|drop)", t):
        who = ids[0] if ids else "biggest" if re.search(r"big\w*|most.followed|famous|popular|celebrit|larger|largest|followers", t) else "next"
        return [{"type": "why_not", "who": who}]
    if ids and re.search(r"\b(why|explain|tell me|about|how come)\b", t): return [{"type": "why", "who": ids[0]}]
    if ids and re.search(r"\b(drop|remove|without|exclude|take out|don'?t (?:want|like|use)|cut|not)\b", t): return [{"type": "exclude", "ids": ids}]
    if ids and re.search(r"\b(add|include|put|use|back|want|keep)\b", t): return [{"type": "include", "ids": ids}]
    p = percent(t); m = money(t); B = state["budget"]
    if re.search(FAIR, t): return [{"type": "fair_fee", "ids": ids}]
    if re.search(PAYS, t): return [{"type": "worth"}]
    if re.search(r"compar\w*.*(?:budget|lakh|amount|spend)|(?:other|different) budgets?|what (?:would|could|can|will|does|do) .*(?:get|buy|give|bring)", t) and (m or "budget" in t): return [{"type": "budgets", "amounts": amounts(t)}]
    if re.search(r"per (?:1,?000|thousand|view)|\bcpm\b|cost (?:of|per) (?:a |each )?view|cheapest|best value|value for money", t): return [{"type": "cost"}]
    if re.search(r"\bhalve|\bhalf\b", t) and not m: A.append({"type": "budget", "money": B / 2})
    elif re.search(r"\bdouble\b", t): A.append({"type": "budget", "money": B * 2})
    elif p and re.search(r"budget|spend|cut|reduce|increase|raise|less|more", t) and not re.search(r"each|one creator|per creator|any creator", t):
        A.append({"type": "budget", "money": B * (1 + p if re.search(r"increase|raise|more|add|up\b", t) else 1 - p)})
    elif m and re.search(r"(?:per|a|each) post|each creator charges", t): A.append({"type": "max_price", "money": m})
    elif m and re.search(r"\bby\b|\bless\b|\bextra\b|\banother\b", t) and not re.search(r"\bto\b", t): A.append({"type": "budget", "money": B + m if re.search(r"increase|raise|add|extra|another|more", t) else B - m})
    elif m: A.append({"type": "budget", "money": m})
    if re.search(r"safer|less risk|play it safe|spread|more creators|too risky|diversif|eggs", t): A.append({"type": "spread", "on": True})
    elif re.search(r"bolder|fewer creators|more risk|concentrat|bigger bets?", t): A.append({"type": "spread", "on": False})
    if re.search(r"(no|avoid|without|skip|drop) (?:the )?(?:big|mega|huge|celebrit|famous|large)", t) or re.search(r"only (?:small|micro|smaller|rising)", t): A.append({"type": "no_mega"})
    neg = re.search(rf"\b{NO}\b(.*)$", t)
    if neg and not A:
        r = risks_in(neg[1]); tp = topics_in(neg[1])
        if r: A.append({"type": "avoid", "risks": r})
        elif tp: A.append({"type": "topics", "remove": [k for k, v in tp.items() if v == max(tp.values())]})
    if A: return A
    if re.search(r"what did .*(audit|trend|intel|agent)|which agent|agents?\b.*(change|do|did)|disagree", t): return [{"type": "agents"}]
    if re.search(r"how sure|confiden|accura|trust (?:you|this|the)|prove|reliab|how do you know|track record|tested", t): return [{"type": "trust"}]
    if re.search(r"risk|wrong|fail|worst|flop|worry", t): return [{"type": "risks"}]
    if re.search(r"price|cost|rate|charge|expensive", t): return [{"type": "prices"}]
    if re.search(r"trend|topic|growing|popular", t) and "?" in t: return [{"type": "trends", "topics": topics_in(t)}]
    if re.search(r"suspicious|fake|bots?|audit|inflated|fraud", t): return [{"type": "audit"}]
    if re.search(r"explain|summar|\bboss\b|in (?:one|two|a few) (?:lines?|sentences?)|short version", t): return [{"type": "summary"}]
    tp = topics_in(t)
    if tp and not re.search(r"^(what|how|why|who|when|is|are|can|could|does|do)\b", t):
        only = re.search(r"\b(only|just|focus|strictly|actually|instead)\b", t); return [{"type": "topics", "set" if only else "add": tp}]
    return [{"type": "other"}]

# ---------- answering without waiting for a language model ----------
EXAMPLES = {"We're launching a sunscreen for college students and we have ₹10 lakh.", "A budget gaming headset for students. We can spend ₹8 lakh, and nothing violent please.", "High-protein snack bars for working adults, ₹5 lakh."}
def sure_goal(text):
    """The rules' reading of a first message, but only when they recognise both the product and the audience."""
    g = goal(text)
    if not (g["topics"] and g["money"]): return None
    if text.strip() in EXAMPLES: return g
    return g if g["product"] and topics_in(g["product"]) and g["audience"] and topics_in(g["audience"]) else None
def sure_reply(text, state):
    """Short, plain requests the rules always read correctly. Anything longer or more open goes to the language model."""
    if len(text.split()) > 9 or re.search(r"\b(explain|summar\w*|boss|write|email|pitch|should|better|instead of|because|if)\b", text, re.I): return None
    A = reply(text, state)
    if any(a["type"] == "other" for a in A) or (any(a["type"] == "topics" for a in A) and not re.search(r"\b(only|focus|creators?)\b", text, re.I)): return None
    return A
