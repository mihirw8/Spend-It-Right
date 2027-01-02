"""Turns the manager's words into actions. Rules here always work; core/llm.py does the same job better when a key is set.
Both return the same list of actions, so the planner never depends on which one answered."""
import re
from core.fmt import money, percent
# words managers use for products and audiences -> topic ids in the engine's data
LEX = [(r"sun ?screen|spf|skin ?care|serum|moisturi[sz]er|face ?wash|acne|(?<!ice )(?<!ice-)creams?|lotion|soap|body ?wash|razors?|shav\w+|beard|grooming", {"skincare": 1, "makeup": .7}),
 (r"make ?up|lipstick|lip ?balm|lip ?gloss|nail ?polish|beauty|cosmetics?|mascara|kajal|perfumes?|fragrances?|deo(?:dorant)?s?", {"makeup": 1, "skincare": .5}), (r"shampoo|hair", {"hair": 1, "makeup": .4}),
 (r"college|students?|campus|university|hostel|gen ?z|teens?|teenage(?:rs?)?|school|upsc|exams?|aspirants?|coaching|ed-?tech|online course|youngsters?", {"student": .7, "lifestyle": .5}),
 (r"fashion|clothes|clothing|outfit|sneakers?|shoes|jewell?ery|kurta|kurtis?|jeans|t-?shirts?|sarees?|saris?|lehengas?|ethnic|dress(?:es)?|handbags?|wrist ?watch(?:es)?|watches|sunglasses", {"fashion": 1, "shopping": .5}),
 (r"protein|fitness|gym|workout|activewear|yoga", {"fitness": 1, "health": .6}), (r"healthy|nutrition|vitamins?|wellness|tooth ?paste|tooth ?brush|supplements?|ayurved\w*", {"health": 1, "fitness": .5}),
 (r"snacks?|food|cook\w*|recipe|restaurant|chocolate|biscuits?|noodles|spices?|masala|ice[ -]?creams?|cakes?|sweets|mithai|desserts?|oats|ghee|atta|pickles?|namkeen|cereals?", {"food": 1}), (r"coffee|tea|chai|drinks?|juice|soda|beer|wine|whisk(?:e)?y|lassi|milkshakes?", {"coffee": 1, "food": .5}),
 (r"gam(?:e|es|ing|ers?)|esports|console", {"gaming": 1}), (r"headset|headphones?|earbuds|phone|laptop|gadget|tech\w*|app\b|smart ?watch", {"tech": 1, "gaming": .3}),
 (r"travel\w*|luggage|backpack|hotel|outdoors?|hik(?:ing|ers?)|camping|campers?|trek\w*|beach", {"travel": 1}), (r"mums?|moms?|mothers?|parents?|bab(?:y|ies)|kids?|toddler|famil(?:y|ies)|diapers?", {"parenting": 1}),
 (r"pets?|dogs?|cats?", {"pets": 1}), (r"furniture|home|cleaning|kitchen|decor|detergent|mattress(?:es)?|washing machines?|fridges?|refrigerators?|mixers?|appliances?|air ?conditioners?|bed ?sheets?|cookware", {"home": 1}), (r"books?|reading|novel", {"books": 1}),
 (r"sports?|cricket|football|basketball|running", {"sports": 1, "fitness": .4}), (r"cars?|bikes?|scooters?|motor\w*", {"cars": 1}),
 (r"finance|invest\w*|bank\w*|savings?|credit card|insurance|career|jobs?", {"money": 1}), (r"music|songs?|album|concert", {"music": 1, "dance": .4}), (r"dance", {"dance": 1}),
 (r"comedy|funny|humou?r", {"comedy": 1}), (r"movies?|films?|anime|series|streaming", {"screen": 1}), (r"art|crafts?|paint\w*|stationery", {"art": 1}),
 (r"meditation|mindful\w*|self ?care|mental", {"mindset": 1}), (r"dating|couples?|wedding", {"relationships": 1}), (r"lifestyle|vlog\w*|everyday|daily life", {"lifestyle": 1})]
RISK = [(r"medical|cures?|health claims?|doctor", "medical"), (r"alcohol|drink(?:ing)?\b|beer|wine", "alcohol"), (r"gambl\w*|bett?ing|casino", "gambling"), (r"violen\w*|weapons?|guns?|blood", "violence"),
 (r"adult|nsfw|explicit|sexual", "adult"), (r"diet\w*|weight loss", "extreme_diet"), (r"politic\w*|election", "politics")]
# what a careful colleague would steer clear of, by topic, before being asked
CAUTION = {"skincare": ["medical"], "makeup": ["medical"], "hair": ["medical"], "fitness": ["extreme_diet", "medical"], "health": ["extreme_diet", "medical"], "student": ["alcohol", "adult", "gambling"], "parenting": ["adult", "alcohol", "violence"], "gaming": ["violence", "adult", "gambling"], "money": ["gambling"], "food": ["extreme_diet"]}
NO = r"(?:avoid|no|not|without|never|nothing (?:about|with)|stay away from|skip|less|remove|drop|exclude|(?:don.?t|do not) (?:want|need|like|use)|hate)"

def topics_in(t):
    out = {}; t = re.sub(r"\b((?:dog|cat|pet|puppy|kitten)s?) (?:food|treats?|snacks?|shampoo)\b", r"\1", t, flags=re.I)   # dog food is for people who watch pets, not cooking
    for rx, m in LEX:
        if re.search(rf"\b(?:{rx})\b", t, re.I):
            for k, v in m.items(): out[k] = max(out.get(k, 0), v)
    return out
def risks_in(t): return [r for rx, r in RISK if re.search(rf"\b(?:{rx})\b", t, re.I)]
def ids_in(t):
    """Creator numbers: 'C1365', 'creator 85', 'creators 85 and 1365'. Never the digits inside an amount of money."""
    found = re.findall(r"\bC-?(\d{1,4})\b", t, re.I)
    for m in re.finditer(r"\bcreators?\s+((?:(?:and|,|&|number|with|vs\.?|versus|or)?\s*\d{1,4}\b(?!,?\d|\s*(?:k\b|lakh|%))\s*)+)", t, re.I): found += re.findall(r"\d+", m[1])
    from core.brain import BY  # a bare "903" counts only when a creator has that number and nothing makes it an amount, a year or a count
    found += [x for x in re.findall(r"(?<![\d,.₹$#/])(?<!rs )(?<!rs\. )(?<!inr )\b(\d{3,4})\b(?![,.]?\d|\s*(?:k\b|l\b|lakh|%|rs\b|rupees|/-|thousand|crore|views|followers|posts|left|unspent|profit|per\b|orders?|sales|each))", t, re.I) if f"C{int(x):04d}" in BY and not 2015 <= int(x) <= 2030 and not re.search(r"budget|spend|profit|margin|left|make|earn|cost (?:me|us)|charges?\b|under|below|above|max\w*|cap\b", t, re.I)]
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
    m = re.search(rf"^\D{{0,20}}{_N}\D{{0,20}}$", t) if asked and not re.search(r"budget|spend|cut|lakh|crore|creator|drop|₹|rs\b|%", t) else None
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
_X = r"(?<![\d,.])(\d[\d,]*(?:\.\d+)?)\s*(k|thousand|lakhs?|lacs?|l|million|mn|m|crores?|cr)?\+?\s*"; _XW = r"\b(?:a|one) (million|lakh|thousand)\s+"
_FOLK = r"(?:tiktok |insta\w* )?(?:followers?|subscribers?|subs)\b"; _SEEN = r"(?:total |more |extra )?(?:views?|impressions?|reach|people)\b"
def _num(a, u): return float(a.rstrip(",").replace(",", "")) * (1e6 if (u or "").lower() == "mn" else 1e7 if (u or "").lower().startswith("c") else {"k": 1e3, "t": 1e3, "l": 1e5, "m": 1e6}.get((u or " ")[0].lower(), 1))
def spoken(t):
    """The message with every count of followers, views or people taken out, so none of them is ever read as money."""
    return re.sub(rf"{_X}{_FOLK}|{_X}{_SEEN}", " ", re.sub(_XW, r"1 \1 ", t, flags=re.I), flags=re.I)
def followers_in(t):
    """"No creators with over 1 million followers", "at least 50k followers", "10k to 50k followers" -> limits, or None."""
    t = re.sub(_XW, r"1 \1 ", t.lower()); m = re.search(rf"{_X}(?:to|-|and)\s*{_X}{_FOLK}", t)
    if m: u = m[4]; return dict(min=_num(m[1], m[2] or u), max=_num(m[3], u))
    m = re.search(rf"{_X}{_FOLK}", t)
    if not m or re.search(r"\bwhy\b|^(?:how|who|is|are|does|do)\b", t): return None
    v, lead = _num(m[1], m[2]), t[:m.start()]; up = re.search(r"(?:no|not) (?:more|over|above) (?:than)?\W*$|(?:under|below|less than|fewer than|smaller than|max\w*|at most|up to|within)\W*(?:of )?$", lead); down = re.search(r"(?:over|above|more than|at least|min\w*|bigger than|greater than|beyond|crossing)\W*(?:of )?$", lead)
    if not (up or down) and not re.search(r"\+|or more|and above|plus", t[m.start():]): return None
    lead = lead[:(up or down).start()] if up or down else lead; low_side = not up
    if re.search(r"\b(?:no|without|avoid|remove|drop|exclude|skip|don.?t want|not|never)\b", lead): low_side = not low_side
    return dict(min=v) if low_side else dict(max=v)
def views_wanted(t):
    """"Get me 5 million views": a target, never a budget."""
    m = re.search(rf"{_X}{_SEEN}", t, re.I)
    return _num(m[1], m[2]) if m and _num(m[1], m[2]) >= 1000 and re.search(r"\b(?:get|need|want|reach|give|target|goal|aim|hit|achieve|chahiye|for)\b", t, re.I) and not re.search(r"\b(?:orders?|sales|clicks?|per|got|only|why|last|every)\b|\bif\b", t, re.I) else None
_LIMIT = r"\b(?:max\w*|cap|limit|at most|under|below|up to|within|no more than|not more than|more than|less than|over|above|exceed)\b"
_EACH = r"\b(?:(?:per|each|any|one|every|a|single) (?:single |one )?(?:creator|person|influencer|account)|(?:nobody|no ?one|no creator)\b)"
def each_limit(t):
    """A most-per-post or most-per-creator limit. Checked first, because its amount looks just like a budget."""
    if re.search(r"\bwhy\b|^(?:how|what|who|is|are|does|do|should)\b", t) or not re.search(_LIMIT, t): return None
    m, p = money(t, bare=500), percent(t)
    if m and re.search(r"\b(?:per|a|each|every|one|any|single) (?:post|video)\b", t): return [{"type": "max_price", "money": m}]
    return [{"type": "cap", "value": p or m}] if (p or m) and re.search(_EACH, t) else None
def foreign(text):
    """The message without an amount in another currency, or None when there isn't one. Nothing is converted, because the rate isn't ours to guess."""
    rx = r"(?:us\s?)?[$€£]\s*\d[\d,.]*\s*(?:k|m|million)?\b|\b\d[\d,.]*\s*(?:k|thousand|million|m)?\s*(?:dollars?|usd|euros?|eur|pounds?|gbp)\b"
    return re.sub(rx, "", text, flags=re.I).strip(" ,.") or "." if re.search(rx, text, re.I) and not money(re.sub(rx, "", text, flags=re.I)) else None
def names_something(text):
    """Whether a first message names a product at all, once the money and the filler are gone."""
    t = re.sub(r"(?:₹|rs\.?|inr)?\s*\d[\d,.]*\s*(?:crores?|cr|lakhs?|lacs?|l|k|thousand|million|m)?\b", " ", text.lower())
    return bool([w for w in re.findall(r"[^\W\d_]{3,}", t) if w not in set("the and for with our new want wants have has budget spend launch launching promote promoting campaign marketing money total rupees lakh crore thousand ten five brand product thing something need help plan make get please hello".split())])
def recast(text):
    """"Change the audience to mothers", "it's actually for gym goers": what the campaign is now for, or about."""
    t = text.strip(" .!"); m = re.search(r"\b(?:change|switch|make|set|update) (?:the |my |our )?(product|audience|target(?: audience)?|customers?)\s*(?:from .{2,40} )?(?:to|as|=|:|is)\s*(?:be )?(.{3,60})$", t, re.I) or re.search(r"^(?:the |my |our )?(product|audience|target audience) (?:is|should be) (?:now |actually |really )?(.{3,60})$", t, re.I)
    if m: k, v = "product" if m[1].lower() == "product" else "audience", m[2]
    else:
        m = re.search(r"^(?:no,? |sorry,? |actually,? |wait,? )*(?:it.?s|this is|we.?re|they.?re|make (?:it|this)|plan (?:it|this)) (?:actually |now |really |meant )*(?:for|targeting|aimed at) (.{3,60})$", t, re.I) or re.search(r"^(?:target|aim at|go after) (.{3,60}?)(?: instead)?$", t, re.I)
        if not m: return None
        k, v = "audience", m[1]
    v = re.sub(r"^(?:a|an|the|our|my|new) |\s+(?:instead|now|please)$", "", v.strip(), flags=re.I)
    return {"type": "recast", "what": k, "name": v.lower()} if not re.search(r"\d|\?", v) and topics_in(v) else None
def caution(topics): return list(dict.fromkeys(r for k in topics for r in CAUTION.get(k, [])))

VERB = r"(?:notice|know|see|try|buy|learn|hear|use|love|remember|trust|understand|discover|order|download|visit|talk|get|have|be|make|launch|promote|sell|spend|reach|recogni[sz]e)"
PLACE = re.compile(r"\b(pune|mumbai|bombay|delhi|ncr|noida|gurgaon|gurugram|bangalore|bengaluru|hyderabad|chennai|kolkata|ahmedabad|jaipur|lucknow|indore|nagpur|surat|kochi|chandigarh|bhopal|patna|goa|kerala|punjab|gujarat|maharashtra|karnataka|tamil nadu|rajasthan|bihar|uttar pradesh|west bengal|(?:north|south) india|india|tier[- ]?(?:1|2|3|one|two|three)(?: cities)?)\b", re.I)
def place_in(t): m = PLACE.search(t or ""); return None if not m else m[1].upper() if m[1].lower() == "ncr" else m[1].lower() if m[1].lower().startswith("tier") else m[1].title()
def goal(text):
    """First message: what is being launched, for whom, for how much."""
    whole = text; _, text = profit_in(text); neg = re.search(rf"\b{NO}\b(.*)$", text, re.I); nw = re.search(rf"\b{NO}\b(.*)$", whole, re.I)
    tp = topics_in(whole[:nw.start()] if nw else whole); m = re.search(r"launch\w*\s+(?:of\s+)?(?:a|an|our|my|the|new|some)*\s*([\w\- ]{3,40}?)\s+(?:for|to|aimed|and|with|in|at|,|\.)", text, re.I)
    who = re.search(r"\b(?:for|to|reach\w*|aimed at|target\w*)\s+((?!₹|rs|\d|a |our )[a-z][\w\- ]{2,40}?)(?=\s+(?:and|with|who|on|in|we|for|using|budget)\b|[,.;]|$)", text, re.I)
    product, audience = m[1].strip() if m else None, who[1].strip() if who else None
    if audience and re.match(rf"{VERB}\b", audience, re.I): audience = None
    w = re.search(rf"\b(?:want|need|get|make|help|like) (?:more |our |the )*([a-z][\w\- ]{{2,40}}?) to {VERB} (?:about |of )?(?:our|my|the|a|an)? ?(?:new |latest )?([a-z][\w\- ]{{2,40}}?)(?=\s+(?:and|with|for|in|on|we|using)\b|[,.;]|$)", text, re.I)
    if w: audience, product = audience or w[1].strip(), product or w[2].strip()
    if audience: audience = re.sub(rf"\s+(?:in|from|across|of)\s+{PLACE.pattern}.*$", "", audience, flags=re.I)
    amt = r"\s*(?:₹|rs\.?|inr)?\s*\b\d[\d,.]*\s*(?:crores?|cr|lakhs?|lacs?|l|k|thousand|million|rupees)?\b.*$"
    product, audience = (re.sub(amt, "", x or "", flags=re.I) if x and money(x) else x for x in (product, audience))
    if audience and (x := re.split(r"\b(?:but|only|targeted|targeting|aimed)\b(?: (?:at|to|for|only|reach\w*|towards?))*", audience, maxsplit=1)) and len(x) > 1: product, audience = product or x[0].strip(), x[1].strip()
    product, audience = (re.sub(r"\s*\d+$", "", x) if x and re.search(re.escape(x) + r",\d", text) else x for x in (product, audience))   # "for diwali 10,00,000" was cut at the comma
    product, audience = (x.strip(" ,.-") or None if x else None for x in (product, audience))
    return {"type": "goal", "product": product, "audience": audience, "topics": tp, "avoid": risks_in(neg[1]) if neg else [], "money": money(spoken(text))}

_CR = r"(?:creators?|influencers?|people|persons?|ones?|guys?|accounts?|names?)"
_SAME = rf"(?:same|one|each|every|single|this|a|per) (?:\w+ )?{_CR}|(?:them|him|her|each|everyone)\b|creators?\b"
# Loosely worded questions about the plan -> an id in core/answers.py. First match wins, so narrow ones come first.
ASK = [("totals", r"how (?:many|much) (?:total )?(?:posts?|videos?|views?|creators?|influencers?|people|reach|money)\b.{0,24}(?:total|overall|in all|will i|will we|do i|do we|are there|altogether|get|is (?:being )?spent|in (?:this|the) plan)?\??$"), ("expected", r"(?:what|explain).{0,30}\b(?:means?|meaning)\b|what (?:is|are) (?:an? |the )?(?:expected views?|range|trial|hold)\b"),
 ("good_plan", r"(?:is|are) (?:this|it|that|the plan)\b.{0,12}\b(?:good|best|right|correct|fine|ok|okay|optimal)\b|good plan|best plan|why should i (?:believe|trust|accept|approve|use)|what.?s (?:good|special|so good)|why (?:is )?this plan\b"),
 ("most_money", rf"(?:who|which|whom).{{0,24}}\b(?:most|highest|biggest|more|max\w*) (?:money|budget|amount|paid|share|spend|payment)|biggest (?:bet|share|spend)"),
 ("vs_famous", r"(?:compare|better than|versus|vs|against|instead of).{0,30}(?:most.followed|famous|popular|celebrit|big (?:names?|creators?|influencers?))|\bfollow(?:ers?|ing)\b.{0,20}\b(?:matter|important|worth|mean|decide|count\b)|\b(?:big|large|high|more|many|huge)\b.{0,12}\bfollow(?:ers?|ing)\b.{0,24}\b(?:worth|matter|better|important|means?|paying)"),
 ("avoided", r"what .{0,12}\b(?:avoid\w*|reject\w*|filter\w*|skip\w*|leave out|left out)\b|who .{0,12}\b(?:avoid\w*|reject\w*|filter\w*|skip\w*|leave out|left out)\b"),
 ("price_how", r"simulated|how .{0,10}(?:price|cost|rate)s?\b.{0,16}(?:decid|calculat|set|made|work|come)|(?:price|rate|cost)s? .{0,8}(?:real|actual|fake)|where .*(?:price|rate)s?\b"),
 ("hello", r"^(?:hi+|hello|hey|hii+|namaste|good (?:morning|evening|afternoon))\b.{0,12}$"), ("thanks", r"^(?:thanks?|thank you|thx|ok(?:ay)?|cool|great|nice|got it|fine|good)\b[\w ,!.]{0,16}$"), ("help", r"what can (?:you|i) (?:do|ask)|who are you\W*$|how does this work|^help\b"),
 ("what_to_post", r"hash ?tags?|what .{0,24}\b(?:post|make|create|say|content|video|script|do in)\b(?! if)|(?:content|video|post) ideas?|script|hash ?tags?|which (?:content|video|topic)s? .*(?:post|make)"),
 ("platform", r"instagram|\binsta\b|reels|youtube|shorts\b|facebook|linkedin|snapchat|other platform"),
 ("names", r"(?:real|actual|their|tell|give|show|know|see|what are).{0,14}\bnames?\b|who are (?:these|they|the)|contact (?:them|these|the|detail)|their (?:profile|handle|number|email)|identity"),
 ("audience", r"who (?:will|would|can) (?:see|watch|view)|(?:not|aren.?t|all|any) (?:from |in )?india\w*|indian (?:creators?|influencers?|audience|people)|(?:audience|viewers?|followers?).{0,20}(?:age|gender|from|city|country|location|india\w*|who)|are (?:they|these|the creators) (?:from )?india\w*|which (?:city|country)|\b(?:in|from|for|only) (?:pune|mumbai|delhi|bangalore|bengaluru|hyderabad|chennai|kolkata|ahmedabad|jaipur|lucknow|india|tier)\b|\b(?:boys|girls|male|female|women|men)\b"),
 ("sales", r"\bsales?\b|sell more|\brevenue|\bconver(?:t|sion)|will (?:people|they|anyone) buy"),
 ("held", r"(?:who|which|whom).{0,24}\b(?:unsure|not sure|less sure|doubt\w*|worr\w+)\b|on hold|held|holding|on trial|trial|test post|pilot|why .*\bwait"),
 ("posts_each", rf"(?:too many|so many|many|more than one|multiple|several|two|three|\b[23]|repeat\w*|again).{{0,12}}\b(?:posts?|videos?|times?|content)\b(?!.*\bmore (?:posts?|videos?) (?:from|for|to)\b)|(?:posts?|videos?).{{0,20}}\b(?:from|by|for|with|to|of) (?:{_SAME})|same {_CR}.{{0,30}}(?:again|repeat|many|post|twice|thrice|multiple)|repeat(?:ing|ed)? (?:the )?same|same {_CR}$"),
 ("many_creators", rf"(?:so|too|that) many {_CR}|why (?!only|just)(?:\w+ )?\d+ {_CR}"), ("few_creators", rf"(?:so|too|very|such|just|only) (?:few|less|little|\d+|a few|four|five|six|seven|eight|nine|ten|eleven|twelve) {_CR}|(?:few|less|only \d+) {_CR}|why not more {_CR}|not enough {_CR}|(?:why|more) .*(?:more|other) {_CR}\?"),
 ("expensive", r"(?:so|too|very|this|that|much|more|is|are) (?:expensive|costly|pricey|high price|overpriced)|costs? (?:so|too|very|that|this)? ?(?:much|high|more)|costing|charg\w+ (?:so|too)|why .*\b(?:price|cost|rate|expensive|costly)\b"),
 ("money_on_one", rf"(?:(?:so|too|this|that) much|most(?: of)?|more|all|big|large|huge|half).{{0,16}}\b(?:money|budget|amount|spend\w*|paid|pay\w*|share|part)\b.{{0,24}}(?:{_SAME}|creator)|(?:paying|giving|spending) .{{0,10}}(?:so|too) much|depend\w* on (?:one|few|single)|all (?:the |my |our )?eggs|\b(?:everything|all|entire|whole)\b.{{0,24}}\b(?:one|single|same|best|top) (?:creator|person|influencer|account)\b(?!s)"),
 ("unspent", r"(?:money|budget|rupees|amount|₹ ?[\d,]+|\b\d[\d,]* ?\w*) .{0,10}(?:left|remain\w*|unspent|unused|not (?:spent|used))|left ?over|unspent|unused|(?:you|u) left|(?:spend|use|using|spent) .{0,12}(?:everything|all|full|whole|entire|total|complete)|(?:full|whole|entire|complete) (?:budget|money|amount)|(?:remaining|balance) (?:money|budget|amount)"),
 ("big_names", r"why .*\b(?:no|not|don.?t|didn.?t|isn.?t|aren.?t|without)\b.*\b(?:big|famous|popular|celebrit\w*|large|mega|known)\b(?!.*most)|(?:small|unknown|tiny|micro|random|less followers|low followers|unpopular)\b.{0,20}\b(?:creators?|accounts?|influencers?|people|followers|ones|guys)|\b(?:creators?|accounts?|influencers?)\b.{0,8}\b(?:so|too|very) (?:small|tiny|unknown)|(?:no|any) (?:big|famous|popular|known) (?:name|creator|influencer|celebrit)\w*\?|nobody knows"),
 ("flop", r"what if (?:nobody|no one) (?:watch|see|view)\w*|\b(?:flops?|fails?|failed|failure)\b|(?:does|do|did|is|are|will|don.?t|doesn.?t|didn.?t|not|won.?t).{0,14}\b(?:not|n.t)? ?(?:work(?:s|ing)?|perform\w*|deliver)\b(?! best)|lose (?:my|our|the|all|money)|get (?:no|less|low|few) views|goes? wrong with|waste[sd]?\b|back ?up plan|plan b\b"),
 ("guarantee", r"guarant\w*|promise|100 ?%|for sure|are you (?:certain|sure)|definitely"),
 ("range", r"range|best case|(?:so|too|such a?) (?:big|wide|large|huge) (?:gap|difference|spread)|between .* and .*why|why .*\b(?:low end|high end)"),
 ("low_views", r"(?:views?|reach|result|number).{0,12}\b(?:so|too|very|is|are|this|that)\b.{0,6}\b(?:low|less|small|few|bad|poor)|(?:so|too|very|only|such) (?:low|less|few|small) .{0,8}(?:views?|reach|result)|why only .{0,10}views"),
 ("more_views", r"(?:more|increase|improve|better|higher|boost|maximi[sz]e|double).{0,14}\b(?:views?|reach|results?|plan|performance|this)\b|how (?:can|do|to) .*\bimprove"),
 ("real", r"\b(?:real|actual|genuine|true|made ?up|dummy|sample|live|latest|recent|old|outdated|2025)\b.{0,16}(?:data|numbers?|creators?|views?|posts?|people|info\w*|date)?\??$|where .*(?:data|numbers?|come from|get)|(?:data|numbers?) .{0,8}\b(?:real|from|old|true|fake)|which data|what data|data ?set"),
 ("weakest", rf"weak\w*|worst {_CR}|(?:which|who|whom|what) .{{0,24}}(?:remove|drop|cut|skip|avoid|leave out)|least (?:useful|value|good|effective)|lowest"), ("best", rf"(?:best|strongest|safest|top|favou?rite|most important) {_CR}|(?:who|which).{{0,20}}\b(?:best|strongest|safest|top|most views|recommend\w*)\b"),
 ("when", r"^when\b|how (?:long|soon|many days)|what time|best (?:time|day)|which (?:day|date)|how much time|timeline|schedule|day 7|seven days|7 days"),
 ("enough", r"(?:budget|money|₹ ?[\d.,]+|\d+ ?(?:lakhs?|k|l|crores?)).{0,14}\b(?:enough|ok(?:ay)?|sufficient|too (?:much|low|less|high|little))\b|(?:should|shall|do) (?:i|we) .{0,16}(?:increase|raise|reduce|decrease|cut|change|spend|add) .{0,14}(?:budget|money|more|less)|enough (?:budget|money)|how much (?:should|do) (?:i|we) (?:spend|need)"),
 ("next_step", r"next step|what (?:now|next)|what (?:should|do|to) (?:i|we)?\s*do (?:now|next|after)|how (?:do|can|to) .{0,10}\b(?:book|hire|start|proceed)\b|after (?:this|approv\w*)"),
 ("how_chosen", rf"how (?:did|do|are|were|you|have) .{{0,20}}\b(?:cho(?:o|)se|chosen|pick\w*|select\w*|decid\w*|made|make)\b|why (?:did you |you |have you )?(?:cho(?:o|)se|pick\w*|select\w*|(?:only )?(?:these|those|them|this))\b(?! (?:one|creator|person|guy|influencer|much)\b)|on what basis|criteria|what basis|why (?:should i|would i) (?:pay|choose|pick|trust) (?:them|these)|what (?:is|are) (?:the )?(?:reason|logic)")]
def ask(text, state):
    """The plan question this message is really asking, or None."""
    t = re.sub(r"[’`]", "'", text.lower()).strip(" .!"); ids = ids_in(t)
    if re.search(r"\b(?:this|that) (?:one|creator|person|guy|influencer)\b|\b(?:him|her|he|she)\b", t) and not ids and state.get("last"): ids = [state["last"]]
    if re.search(r"what did .*(?:agent|audit|trend|intel)|evidence|compare|\bvs\b|most.followed|break.?even|pay for itself|per (?:1,?000|thousand)|suspicious|fake|\bbots?\b", t) and not re.search(r"most.followed|(?:price|rate|cost)s?\b.*fake|(?:better than|vs|versus) .*(?:famous|popular|celebrit|big)", t): return None
    if ids and re.search(r"^(?:should|shall|do) (?:i|we) .*\b(?:remove|drop|cut|skip|avoid|keep|use)\b|what (?:if|happens if|will happen if|would happen if) .*\b(?:remove|drop|cut|skip|without|leave out)|what (?:about|happens) without", t): return {"type": "ask", "about": "without", "ids": ids}
    if ids and re.search(r"^(?:is|are|was|will|does) .*\b(?:good|ok|okay|worth|safe|right|best|reliable|work|risky)\b", t): return {"type": "why", "who": ids[0]}
    if re.search(r"\b(?:top|best|biggest|strongest|main|star|number one)\b.{0,12}\b(?:creator|influencer|person|one)\b.*\b(?:drops?|leaves?|quits?|cancels?|backs?|fails?|flops?|refuses?|says? no|sick|disappears?|pulls?)\b", t) and not ids: return {"type": "ask", "about": "flop", "ids": ["top"]}
    if re.search(r"(?:trial|test post|pilot).{0,20}\b(?:fails?|flops?|misses|bad|doesn.?t|does not|goes wrong)\b", t): return {"type": "ask", "about": "trial_fails", "ids": ids}
    if re.search(r"\b(?:pay|paid|payment|release)\b.*\b(?:half|later|advance|upfront|up front|instal\w*|in parts|stages|phases|after (?:the )?(?:post|result)s?)\b", t) and not re.search(r"budget", t): return {"type": "ask", "about": "staged", "ids": ids}
    if re.search(r"chat ?gpt|gemini|\bclaude\b|\bai (?:tool|model)|language model|\bllm\b", t) and re.search(r"better|than|vs|versus|instead|why not|differ|compare|just use|same as", t): return {"type": "ask", "about": "vs_ai", "ids": []}
    if re.search(r"how (?:did|do|does|are|were|was) .{0,24}\b(?:predict\w*|forecast\w*|estimat\w*|calculat\w*|model work)\b|where do (?:the|these|your) (?:views|forecasts?|predictions?) come", t): return {"type": "evidence", "agent": "intel"}
    if re.search(r"who .*\b(?:pay|book|start|contact|hire)\b.*\bfirst\b", t): return {"type": "ask", "about": "next_step", "ids": []}
    if re.search(r"\b(?:kyu|kyun|kyon)\b.*\b(?:chun\w*|liya|select|choose)|\b(?:chun\w*|select).*\b(?:kyu|kyun|kyon)\b|kaise chun\w*", t) and not ids: return {"type": "ask", "about": "how_chosen", "ids": []}
    if re.search(r"(?:accha|achha|acha|best|badhiya)\b.*\bkaun|kaun.*\b(?:accha|achha|acha|best|badhiya)\b", t): return {"type": "ask", "about": "best", "ids": []}
    if re.search(r"kitn[aei] (?:total )?(?:kharch\w*|paisa|paise|views?|log|creators?|posts?)|kitna (?:lagega|hoga|milega)", t): return {"type": "ask", "about": "totals", "ids": []}
    if re.search(r"(?:paisa|paise|nuksan|loss).*\b(?:doob|dub|waste|hua|ho gaya)|fail (?:ho|hua)", t): return {"type": "ask", "about": "flop", "ids": []}
    if re.search(r"\b(?:worried|afraid|scared|nervous|anxious|fear)\b.*\b(?:wast\w*|los\w*|fail\w*|flop\w*|work)\b", t) and not ids: return {"type": "ask", "about": "flop", "ids": []}
    if re.search(r"(?:what (?:does|do|is)|how (?:is|does|do)|why (?:do )?(?:i |we )?need|role|useful)", t) and (m := re.search(r"(audit\w*)|(trend scout|scout)|(influencer intel|\bintel\b)", t)): return {"type": "evidence", "agent": "auditor" if m[1] else "trend" if m[2] else "intel"}
    if ids and re.search(r"how many followers|followers? (?:count|does|do)|track record|what (?:did|has|does) .*\b(?:do|done|post|make|before)\b|past (?:posts?|results?|views?)", t) and not re.search(r"\bif\b|should", t): return {"type": "ask", "about": "record", "ids": ids}
    if re.search(r"^(?:yes|yeah|yep|haan?|no|nope|nah|nahi|sure|do it|ok(?:ay)?,? do it|go with (?:it|your suggestion)|sure,? go with (?:it|your suggestion))$", t): return {"type": "ask", "about": "yes_no", "ids": []}
    if re.search(r"^(?:what.?s |what is )?(?:the )?total (?:cost|price|spend|money)\b", t): return {"type": "ask", "about": "totals", "ids": []}
    if re.search(r"plan (?:accha|achha|acha|sahi|theek) hai|(?:accha|achha|sahi|theek) plan", t): return {"type": "ask", "about": "good_plan", "ids": []}
    if re.search(r"(?:aur|zyada|jyada) (?:creators?|log|influencers?)\b", t) and not ids: return {"type": "ask", "about": "few_creators", "ids": []}
    if ids and re.search(r"what .*\bif\b.*(?:doesn.?t|does not|don.?t|do not|won.?t|will not|refuses?|says? no|cancels?|quits?|stops?|leaves?|disappears?|late)\b", t): return {"type": "ask", "about": "flop", "ids": ids}
    if ids and re.search(r"only (?:one|1|a single) (?:post|video)|(?:one|1|single) (?:post|video) only", t): return {"type": "ask", "about": "posts_each", "ids": ids}
    if re.search(r"(?:don.?t|do not|not|never) (?:put|give|spend|keep) (?:all|most|too much|so much).{0,30}\b(?:in|on|to|for)\b", t): return {"type": "spread", "on": True}
    if re.search(rf"^(?:please )?add (?:one|a|1|some|few|a few|two|2)? ?(?:more|another|other|new|extra)? ?{_CR}$", t): return {"type": "ask", "about": "few_creators", "ids": []}
    if re.search(rf"(?:want|need|add|give me|get) (?:some |more |a )?(?:famous|popular|known|big|celebrity)", t): return {"type": "ask", "about": "big_names", "ids": []}
    if re.search(r"(?:what|if) .*\b(?:views?|result|reach)\b.*\b(?:less|lower|below|under|low|bad|half|nothing|zero)\b", t) and not ids and "if" in t.split(): return {"type": "ask", "about": "flop", "ids": []}
    if ids and re.search(r"^why .*\b(?:check\w*|suspicious|flag\w*|doubt\w*)\b", t): return {"type": "ask", "about": "held", "ids": ids}
    if ids and re.search(r"how much .*\b(?:cost|charge|price|take|paid|pay|get)", t): return {"type": "ask", "about": "expensive", "ids": ids}
    if re.search(r"(?:reduce|cut|lower|decrease|fewer|less) (?:the )?(?:number of |no\.? of |count of )?posts?\b", t) and not ids: return {"type": "ask", "about": "posts_each", "ids": []}
    if re.search(rf"(?:want|need|keep|use|have|take|pick|make it|only|just|at least|minimum|exactly|at most) (?:only |just |at least |exactly )?(?:\d+|one|two|three|four|five|six|seven|eight) {_CR}$", t) and not ids and not re.search(r"\bwhy\b|how come", t): return {"type": "ask", "about": "set_count", "ids": [], "n": int(next(iter(re.findall(r"\d+", t)), 0)) or next((i for i, w in enumerate("zero one two three four five six seven eight".split()) if re.search(rf"\b{w}\b", t)), 0)}
    if re.search(r"(?:will|would|do|can|could) (?:i|we) .{0,10}\b(?:profit|earn|make money|lose money|benefit)\b", t): return {"type": "worth"}
    if ids and re.search(r"^(?:give|put|add|pay|want|i want|can (?:we|i|you) (?:give|get|have|add)|get|need|increase).{0,20}\bmore\b|^more (?:posts?|money|videos?)|\bmore (?:posts?|videos?|money) (?:from|for|to|with)", t): return {"type": "ask", "about": "more_for", "ids": ids}
    tp = state.get("topics") or {}; named = topics_in(t)
    if re.search(r"^why\b|^how come|\bwhy\b", t) and named and not ids and re.search(r"creators?|influencers?|people|only|not|for|topics?", t) and not re.search(r"posts?\b|money|budget", t) and any(k in tp for k in named): return {"type": "ask", "about": "topics_why", "ids": []}
    q = re.search(r"\?|^(?:why|what|how|who|whom|which|when|where|is|are|was|will|would|can|could|do|does|did|should|shall|am|if)\b|\bwhy\b|\b(?:too|so) (?:much|many|few|low|less|high|expensive|costly|big|wide)\b", t)
    for k, rx in ASK:
        if (q or k in ("hello", "thanks", "help", "unspent", "money_on_one", "posts_each", "next_step", "real", "more_views", "vs_famous", "what_to_post", "audience", "platform", "names", "price_how", "avoided")) and re.search(rx, t): return {"type": "ask", "about": k, "ids": ids}
    return None
_NUMW = {"one": 1, "single": 1, "1": 1, "once": 1, "two": 2, "2": 2, "twice": 2, "three": 3, "3": 3}
def post_limit(t):
    """"One post each", "max 2 posts per creator", "only one video from every creator"."""
    m = re.search(r"\b(one|single|1|two|2|three|3)\s+(?:posts?|videos?)\b.{0,12}\b(?:each|per|every|from (?:each|every|one|a)|by each|for each|only|max\w*)\b", t) or re.search(r"\b(?:max\w*|only|just|at most|limit\w*|not more than|no more than|up to)\b.{0,14}\b(one|single|1|two|2|three|3)\s+(?:posts?|videos?)", t)
    return None if not m or re.search(r"\bwhy\b|what if|\bhow\b|^(?:is|are|was|does|do you|did)\b", t) else _NUMW[m[1]]

def compound(text): return bool(re.search(r"(?:,|\band\b|\bbut\b|\bthen\b|\.) .*\b(?:cut|reduce|add|remove|drop|make|change|increase|use|set|give|spend|avoid|keep|skip|exclude|include|spread)\b", text, re.I))
CHANGES = {"budget", "spread", "no_mega", "avoid", "exclude", "include", "max_price", "max_posts", "cheaper", "followers", "cap", "lift"}
def together(text, state):
    """Two or more plain orders in one message. None unless every part is one, so nothing is quietly dropped."""
    parts = [x.strip() for x in re.split(r",(?!\d)|;|\.(?=\s)|\band\b|\bbut\b|\bthen\b", text, flags=re.I) if x.strip()]
    if not 2 <= len(parts) <= 4: return None
    got = [_reply(x, state) for x in parts]; return [a for g in got for a in g] if all(g and all(a["type"] in CHANGES for a in g) for g in got) else None
def hold(text, actions):
    """"Should I" and "what if" ask for a look ahead, not a change. Turn the change into the answer about it."""
    if not re.search(r"^\W*(?:so |and |but |ok |okay )?(?:what if|what happens|what will happen|what would|should|shall|why|would it|is it (?:better|good|ok)|suppose)\b", text, re.I): return actions
    out = []
    for a in actions:
        if a["type"] == "budget": a = {"type": "budgets", "amounts": [a["money"]]}
        elif a["type"] == "exclude": a = {"type": "ask", "about": "without", "ids": a["ids"]}
        elif a["type"] == "include" and a.get("ids"): a = {"type": "why_not", "who": a["ids"][0]}
        elif a["type"] == "spread": a = {"type": "ask", "about": "flop" if re.search("risk|safe", text, re.I) else "few_creators", "ids": []} if a.get("on") else {"type": "ask", "about": "many_creators", "ids": []}
        elif a["type"] == "max_posts": a = {"type": "ask", "about": "posts_each", "ids": []}
        elif a["type"] == "no_mega": a = {"type": "ask", "about": "big_names", "ids": []}
        elif a["type"] in ("max_price", "cheaper"): a = {"type": "ask", "about": "expensive", "ids": []}
        elif a["type"] == "followers": a = {"type": "ask", "about": "vs_famous", "ids": []}
        elif a["type"] == "cap": a = {"type": "ask", "about": "money_on_one", "ids": []}
        out.append(a)
    return out
def reply(text, state): return hold(text, together(text, state) or _reply(text, state))
def _reply(text, state):
    """Any later message. Order matters: specific asks first, open questions last."""
    t = text.lower().strip(); ids = ids_in(t); A = []
    if re.search(r"^(undo|go back|revert)|\bprevious plan\b", t): return [{"type": "undo"}]
    if re.search(r"^(approve|approved|looks good|go ahead|ship it|lock it|yes,? approve|i approve)\b", t) and len(t) < 60: return [{"type": "approve"}]
    if re.search(r"\b(anyway|put (them|her|him) in|include (them|her|him)|add (them|her|him))\b", t) and not ids and state.get("last"): return [{"type": "include", "ids": [state["last"]]}]
    if re.search(r"^(?:please )?(?:can you )?(?:remove|drop|cut|take out|get rid of|kick out) (?:the |my |our )?(weakest|worst|lowest|least useful|top|best|biggest|strongest) (?:value )?(?:creator|influencer|person|one)\W*$", t): return [{"type": "exclude", "ids": ["weakest" if re.search(r"weak|worst|low|least", t) else "top"]}]
    if ids and re.search(r"\bun-?(?:drop|do|remove)|\b(?:bring|put|take|let) .*\bback\b", t): return [{"type": "include", "ids": ids}]
    if re.search(r"^(?:please )?(?:lift|remove|drop|clear|cancel|delete|take off|take away|undo) (?:the |my |our |all |any |every )*(?:\w+ )?(?:limits?|caps?|rules?|restrictions?)\b", t) and not ids and not re.search(r"avoid|budget|\d", t):
        which = [k for k, rx in (("max_price", r"price|post cost"), ("followers", r"follower|size"), ("cap", r"creator|share|money"), ("max_posts", r"posts?\b(?! (?:price|cost))")) if re.search(rx, t)]
        return [{"type": "lift", "which": which[:1] or ["max_price", "followers", "cap", "max_posts"]}]
    if re.search(r"\b(nano|micro|chhote|chote)\b[- ]?(?:creators?|influencers?)?", t) and not re.search(r"\bwhy\b|\?|^(?:what|how|are|is|do)\b", t): return [{"type": "followers", "max": 1e4 if "nano" in t else 1e5}]
    if each_limit(t): return each_limit(t)
    fl = followers_in(t)
    if fl: return [{"type": "followers", **fl}]
    want = views_wanted(t)
    if want: return [{"type": "ask", "about": "views_target", "ids": [], "n": want}]
    new = recast(text)
    if new: return [new]
    n = post_limit(t)
    if n: return [{"type": "max_posts", "n": n}]
    if re.search(r"(?:remove|drop|cut|no|avoid|without|skip|take out) (?:the |all |any |all the )?(?:most )?(?:expensive|costly|pricey|dear)", t): return [{"type": "cheaper"}]
    if re.search(r"explain|summar|(?:for|to|tell|show|convince) (?:my |the |our )?boss\b|simpl(?:e|y) (?:words|terms|language)|short version|samajh nahi|samjha(?:o|iye)|i (?:don.?t|do not|didn.?t) (?:understand|get it)", t) and not ids and not re.search(r"\bwhy\b", t): return [{"type": "summary"}]
    if re.search(r"\b(?:i|we)(?:.ve)? (?:now |only |just )*(?:have|got|can (?:only )?(?:afford|spend)) (?:only |just |about )*(?:₹|rs\.?|inr)?\s*\d", t) and money(spoken(t)) and not re.search(r"\?|\bif\b|^(?:why|what|how)\b", t): return [{"type": "budget", "money": money(spoken(t))}]
    hit = ask(text, state)
    if hit: return [hit]
    if len(ids) > 1 and re.search(r"\b(compare|vs|versus|or|better|between|difference)\b", t) or len(ids) == 1 and state.get("last") and state["last"] != ids[0] and re.search(r"\bcompare\b", t):
        return [{"type": "duo", "ids": (ids + [state.get("last")])[:2]}]
    if re.search(r"\bhistory\b|what (?:have|did) (?:we|i) change|how did we get here|earlier versions|all (?:the )?(?:versions|changes)", t): return [{"type": "history"}]
    m = re.search(r"evidence|what did .*\b(?:check|find|found|look at)|show (?:me )?(?:the )?(?:auditor|scout|intel)", t) and re.search(r"(audit)|(trend|scout)|(intel|forecast)", t)
    if m: return [{"type": "evidence", "agent": "auditor" if m[1] else "trend" if m[2] else "intel"}]
    if re.search(r"why not|why didn'?t|why (?:isn'?t|aren'?t)|what about|why (?:did you )?(?:skip|leave|left|drop)", t):
        if not ids and not re.search(r"big\w*|most.followed|famous|popular|celebrit|larger|largest|followers|creators?|them|him|her|someone|anyone|others?|next|^why not\W*$", t): return [{"type": "other"}]
        who = ids[0] if ids else "biggest" if re.search(r"big\w*|most.followed|famous|popular|celebrit|larger|largest|followers", t) else "next"
        return [{"type": "why_not", "who": who}]
    if ids and re.search(r"\b(why|explain|tell me|about|how come)\b", t): return [{"type": "why", "who": ids[0]}]
    if ids and re.search(r"\b(drop|remove|without|exclude|take out|replace|change|swap|don'?t (?:want|like|use)|cut|not|avoid|skip|ban|block|get rid of|kick|delete)\b", t): return [{"type": "exclude", "ids": ids}]
    if ids and re.search(r"\b(add|include|put|use|back|want|keep)\b", t): return [{"type": "include", "ids": ids}]
    p = percent(t); m = money(spoken(t)); B = state["budget"]; more = m and re.search(r"\bby\b|\bless\b(?! than)|\bmore\b(?! than)|\bextra\b|\banother\b|\badditional\b|\bon top\b|\boff\b|^add\b|\badd\b.*\b(?:budget|it)\b|\bif (?:i|we) add\b", t) and not re.search(r"\bto\b(?! (?:the |my |our )?(?:budget|it)\b)", t)
    if m is None and re.search(r"\bbudget\b", t) and not re.search(r"\?|^(?:why|what|how|is|are|will)\b", t) and not p and (z := re.search(r"(?<![\d,.])\d[\d,]*(?![\d,]*\s*(?:creators?|posts?|days?|weeks?|months?))\b", t)): m = float(z[0].replace(",", ""))   # "budget 100" gets told the smallest budget
    if re.search(r"^(?:why|is|are|should|will|does|did)\b", t) and not re.search(r"spread|safer|trend|growing|price|cost|rate|charge|suspicious|fake|bots?|audit|sure|accura|risk|wrong|worry|worth|pay|break|best|trust|prove|reliab|tested", t): return [{"type": "other"}]
    if re.search(FAIR, t): return [{"type": "fair_fee", "ids": ids}]
    if re.search(PAYS, t): return [{"type": "worth"}]
    if re.search(r"compar\w*.*(?:budget|lakh|amount|spend)|(?:other|different) budgets?|what (?:would|could|can|will|does|do) .*(?:get|buy|give|bring)", t) and (m or "budget" in t): return [{"type": "budgets", "amounts": amounts(t)}]
    if re.search(r"per (?:1,?000|thousand|view)|\bcpm\b|cost (?:of|per) (?:a |each )?view|cheapest|best value|value for money", t): return [{"type": "cost"}]
    if re.search(r"\bhalve|\bhalf\b", t) and not m and not re.search(r"\b(?:later|views?|posts?|creators?|advance|upfront|first|remaining)\b", t): A.append({"type": "budget", "money": B / 2})
    elif re.search(r"\bdouble\b", t): A.append({"type": "budget", "money": B * 2})
    elif p and re.search(r"budget|spend|cut|reduce|increase|raise|less|more|kam|badha", t) and not re.search(r"each|one creator|per creator|any creator", t):
        A.append({"type": "budget", "money": B * (1 + p if re.search(r"increase|raise|more|add|up\b|badha", t) else 1 - p)})
    elif m and re.search(r"(?:per|a|each) post|each creator charges", t): A.append({"type": "max_price", "money": m})
    elif m and re.search(r"\b(?:se|ka|aur|or)\b.*\b(?:badha|kam)", t) and not re.search(r"\btak\b", t): A.append({"type": "budget", "money": B - m if re.search(r"\bkam\b", t) else B + m})
    elif more: A.append({"type": "budget", "money": B + m if re.search(r"increase|raise|add|extra|another|more", t) else B - m})
    elif m is not None: A.append({"type": "budget", "money": m})
    if re.search(r"safer|less risk|play it safe|spread|more creators|too risky|diversif|eggs", t): A.append({"type": "spread", "on": True})
    elif re.search(r"(?:bold|risk)ier|bolder|aggressive|fewer creators|more risk|concentrat|bigger bets?", t): A.append({"type": "spread", "on": False})
    if re.search(r"(no|avoid|without|skip|drop) (?:the )?(?:big|mega|huge|celebrit|famous|large)", t) or re.search(r"only (?:small|micro|smaller|rising)", t): A.append({"type": "no_mega"})
    neg = re.search(rf"\b{NO}\b(.*)$", t)
    if neg:
        r = risks_in(neg[1]); tp = topics_in(neg[1]) if not A else {}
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
    if tp and not re.search(r"^(what|how|why|who|when|which|where|should|will|is|are|can|could|does|do)\b|\bkaun\w*|\bkya\b", t):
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
    both = together(text, state)
    if both: return both if hold(text, both) == both and not text.strip().endswith("?") else None
    new = recast(text)
    if new and not text.strip().endswith("?"): return [new]
    hit = ask(text, state)
    if compound(text) and not (hit and hit["type"] == "ask" and hit["about"] == "staged"): hit = None  # two asks in one: let the model take both
    if hit and len(text.split()) <= 12 and reply(text, state) == [hit]: return [hit]
    if len(text.split()) > 9 or re.search(r"\b(explain|summar\w*|boss|write|email|pitch|should|better|instead of|because|if)\b", text, re.I): return None
    A = reply(text, state)
    if compound(text) and any(a["type"] in CHANGES for a in A): return None  # only part of it was understood
    question = re.search(r"\?|^(?:why|what|how|who|which|when|where|is|are|will|would|can|could|do|does|did|should)\b|\bwhy\b", text, re.I)
    if question and any(a["type"] in ("budget", "spread", "no_mega", "exclude", "include", "avoid", "topics", "max_price", "prices", "followers", "cap", "recast") for a in A): return None  # a question shouldn't change the plan on a guess
    if any(a["type"] == "other" for a in A) or (any(a["type"] == "topics" for a in A) and not re.search(r"\b(only|focus|creators?)\b", text, re.I)): return None
    return A
