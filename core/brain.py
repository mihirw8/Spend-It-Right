"""The colleague: keeps the brief, calls the engine, and explains what changed. No language model in this file and no figure typed by hand."""
import hashlib, json, math, pathlib, re, sys
ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
from spendright.plan import load, make_plan, compare, why_not as engine_why_not, most_followed_plan, fit as engine_fit, STRATEGIES
from core.fmt import inr, num, pct
from core.say import F, render, tag
from core import understand as U

DATA = load(str(ROOT / "engine" / "data.json")); META = DATA["meta"]
BY = {c["id"]: c for c in DATA["creators"]}
TOPIC = {t["id"]: t["label"] for t in META["topics"]}; RISK = {r["id"]: r["label"] for r in META["risks"]}
TREND = {t["id"]: t for t in DATA["trends"]}
def unfinished(k): return k in META.get("placeholders", [])
def _opt(name):
    p = ROOT / "engine" / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
EVIDENCE = _opt("evidence.json"); STRATEGY = _opt("strategies.json") or {}; _OUT = None
META["strategy_ranges"] = {k: v["range"] for k, v in STRATEGY.items() if "range" in v}
for _c in (EVIDENCE or {}).get("checks", []): _c["text"] = re.sub(r"₹([\d,]+\d)", lambda m: inr(int(m[1].replace(",", ""))), _c["text"])  # lakh grouping, like the rest of the page
CHEAPEST = min(c["price"] for c in DATA["creators"])
def outcomes():
    """Real later results. Read only after approval, never while planning."""
    global _OUT
    if _OUT is None: _OUT = (_opt("outcomes.json") or {}).get("outcomes", {})
    return _OUT

MIN_BUDGET, MAX_BUDGET = 20_000, 50_000_000
def low(s): return s[0].lower() + s[1:] if s and not s.isupper() else s
def join(xs):
    xs = list(xs); return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1] if xs else ""
def main_topic(c, topics=None):
    cand = {t: v for t, v in c["topics"].items() if not topics or t in topics} or c["topics"]
    return max(cand, key=cand.get) if cand else None
SHORT = {"makeup": "Beauty", "student": "Student life", "lifestyle": "Daily life", "fashion": "Fashion", "fitness": "Fitness", "health": "Health", "food": "Food", "coffee": "Coffee", "travel": "Travel", "tech": "Tech", "parenting": "Family", "home": "Home", "shopping": "Shopping", "money": "Money", "mindset": "Wellbeing", "art": "Art", "screen": "Film and TV"}
def name(cid, topics=None):
    c = BY[cid]; t = main_topic(c, topics); return f"{SHORT.get(t, TOPIC.get(t, 'General'))} creator {int(cid[1:])}"
def offer_(label, action): return dict(label=label, action=action)
def count(n, one, many=None): return f"{n} {one if n == 1 else many or one + 's'}"

def brief_of(s):
    b = {"budget": s["budget"], "topics": s["topics"], "avoid": s["avoid"], "include": s["include"], "exclude": s["exclude"]}
    if s.get("spread"): b["max_share"] = min(.35, max(.13, 120_000 / s["budget"]))  # wide, but still room for one post by a large creator
    if s.get("max_price"): b["max_price"] = s["max_price"]
    if s.get("no_mega"): b["max_mega"] = 0
    if s.get("cap"): b["max_share"] = min(b.get("max_share", .35), s["cap"] if s["cap"] <= 1 else s["cap"] / s["budget"])   # a share of the budget, or rupees
    for k in ("min_followers", "max_followers"):
        if s.get(k): b[k] = s[k]
    if s.get("max_posts"): b["max_posts"] = s["max_posts"]
    from core import cmo
    return cmo.extend(b, s)
def plan_of(s): return make_plan(DATA, brief_of(s))

# ---------- what the manager sees ----------
def _trend_src(): return "placeholder" if unfinished("trends") else "model"
def faster(g): return F(pct(abs(g - 1)), _trend_src())
def asked_tags(r):
    """What Trend Scout tells this creator to make: the brief's hashtags, plus a rising one they already use."""
    a = r.get("ask_for") or {}; L = [*(a.get("campaign") or []), *([a["own"]] if a.get("own") else [])]
    return list({x["tag"]: x for x in L}.values())
def scout(r, ask):
    """Trend Scout's note. A rising hashtag is never said to bring more views, because our test found it doesn't."""
    L = asked_tags(r); a = r.get("ask_for") or {}
    if not L: return f"Ask for {ask}. No rising hashtag fits them yet.", {}
    top = max(L, key=lambda x: x["growth"]); old = next((u for u in a.get("usual") or [] if u["tag"] not in {x["tag"] for x in L} and u["growth"] < top["growth"]), None)
    f = dict(tg=faster(top["growth"])); t = f"Ask for {ask}, with {join('#' + x['tag'] for x in L)}. I expect #{top['tag']} to grow {{{{tg}}}} faster than a typical hashtag over the next four weeks."
    if old: t += f" Left alone they'd likely use #{old['tag']}."
    return t + " This keeps the post current. In our tests it didn't add views.", f
def _fill(x, f, flags):
    """render(), with the Auditor's own sentences put in whole."""
    if "{{flag}}" not in x: return render(x, f)
    return [g for z in flags for g in tag(z["text"] + " ", "data")] + render(x.replace("{{flag}} ", ""), f)
def plainnum(n): return inr(n)[1:]
def about(n):
    """Three figures are as exact as a forecast deserves."""
    d = 10 ** max(0, len(str(int(abs(n)))) - 3); return round(n / d) * d
def cpm(cost, views): return inr(cost / views * 1000) if views else "n/a"
def fair(r, s):
    """The most a post is worth paying for: planned views x the manager's own order rate x their own profit."""
    return r["per_post"]["avg"] * s["rate"] / 1000 * s["profit"] if s.get("rate") and s.get("profit") else None
def worth(s, plan):
    """In up to three parts: orders needed, how that compares with views, and the result at the manager's order rate.
    Does the plan pay for itself? Uses only the manager's figures and the plan. Sales are never predicted."""
    T = plan["totals"]; cost, v = T["spent"], T["expected_views"]; need = math.ceil(cost / s["profit"])
    f = dict(pr=F(inr(s["profit"]), "you"), need=F(plainnum(need), "calc"), cost=F(inr(cost), "price"), per=F(plainnum(about(v / need)), "calc"), pl=F(plainnum(about(T["low"] / need)), "calc"), v=F(num(v), "model"))
    t = "At {{pr}} profit an order, this plan needs {{need}} orders to cover its {{cost}}."; t2 = " That's one order for every {{per}} views if it gets the {{v}} I expect, or one for every {{pl}} if it lands at the low end."
    if s.get("rate"):
        k = s["rate"] / 1000; gap = v * k * s["profit"] - cost
        f.update(r=F(f"{s['rate']:.3g}", "you"), got=F(plainnum(about(v * k)), "calc"), gl=F(plainnum(about(T["low"] * k)), "calc"), gh=F(plainnum(about(T["high"] * k)), "calc"), gap=F(inr(about(abs(gap))), "calc"), nr=F(f"{need / max(1, v) * 1000:.2g}", "calc"))
        return [t, t2, " At your {{r}} orders per thousand views, that's about {{got}} orders, anywhere from {{gl}} to {{gh}}. " + ("It covers its cost with {{gap}} left over." if gap >= 0 else "It falls {{gap}} short, so these orders alone wouldn't pay for it. You'd need {{nr}} per thousand.")], f
    return [t, t2], f
def row(r, s):
    c = BY[r["id"]]; p = r["per_post"]; codes = {x["code"]: x["values"] for x in r["reasons"]}; t = main_topic(c, s["topics"])
    f = dict(avg=F(num(p["avg"]), "model"), mid=F(num(p["mid"]), "model"), low=F(num(p["low"]), "model"), high=F(num(p["high"]), "model"), usual=F(num(r["usual"]), "data"),
             price=F(inr(r["price_per_post"]), "price"), fit=F(pct(c["topics"].get(t, 0)), "data"), n=F(c["history_posts"], "data"),
             held=F(inr(r["held"]), "price"), fol=F(num(r["followers"]), "data"), day=F(r["checkpoint"]["day"], "calc"))
    topic = low(TOPIC.get(t, "your topic"))
    good = codes.get("good_on_topic"); pt = r.get("post_topic"); ask = low(TOPIC.get(pt, topic))
    if good: f["times"] = F(f"{good['times']:.1f} times", "data")
    if r["decision"] == "pilot": why = "Try one post first. The forecast is good, but their numbers need checking" + (", so I'm holding {{held}} until it reports." if r["held"] else ".")
    elif r["id"] in s["include"]: why = "In because you asked. I'm planning on about {{avg}} views a post."
    elif good: why = f"Their posts about {ask} get {{{{times}}}} their usual views."
    elif r["fit"] >= .6: why = f"Mostly posts about {topic}, so the fit is close. " + "I'm planning on about {{avg}} views a post."
    elif "above_usual" in codes: why = "I expect the next post to beat their usual {{usual}} views, landing nearer {{mid}}."
    elif r["price_per_post"] <= 12000: why = "A low-cost bet at {{price}} a post. " + f"{{{{fit}}}} of recent posts are about {topic}."
    else: why = f"I'm planning on about {{{{avg}}}} views a post, and {{{{fit}}}} of recent posts are about {topic}."
    doubt = None
    if r["decision"] == "pilot": doubt = None  # the flag itself is shown below
    elif "below_usual" in codes: doubt = "A typical post should land near {{mid}} views, below their usual {{usual}}." + (" The plan counts on the odd hit." if p["avg"] > 1.5 * p["mid"] else "")
    elif "unsure" in codes: doubt = "I'm unsure about reach. One post could get {{low}} views or {{high}}." if c["history_posts"] >= 15 else "I'm unsure about reach, with only {{n}} recent posts to judge from."
    flags = r["audit"]["flags"]
    audit = "{{flag}}" if flags else "The numbers look normal for an account this size." if not unfinished("audit") else "Not checked yet. This agent is still being built."
    scouted, tf = scout(r, ask); f.update(tf)
    agents = [
        ("Likely views", "Influencer Intel", "A typical post should get {{mid}} views. I'd allow for anything from {{low}} to {{high}}, a range that held about eight in ten past posts. Their usual is {{usual}}. I plan on {{avg}}, because posts sometimes take off and past plans were too hopeful, so I cut the forecast."),
        ("What to post", "Trend Scout", scouted),
        ("Trust and fit", "Campaign Auditor", audit + f" {{{{fit}}}} of recent posts are about {topic}.")]
    stop = ("If the first post gets fewer than {{low}} views by day {{day}}, " + ("stop there and " if r["posts"] > 1 or r["held"] else "") + "" + ("move the {{held}} I'm holding to the next creator in line." if r["held"] else "don't book the next one." if r["posts"] > 1 else "don't book them again."))
    return dict(id=r["id"], name=name(r["id"], s["topics"]), decision=r["decision"], posts=r["posts"], amount=r["amount"], held=r["held"], amount_text=inr(r["amount"]), held_text=inr(r["held"]),
        followers=num(r["followers"]), views=num(r["expected_views"]), ask=f"Ask for {ask}" + (" with " if asked_tags(r) else "."), tags=["#" + x["tag"] for x in asked_tags(r)], cpm=cpm(r["amount"], r["expected_views"]), fair=_fair(r, s, f), share=(r["amount"] + r["held"]) / s["budget"], topic=t, asked=r["id"] in s["include"],
        why=render(why, f), doubt=render(doubt, f) if doubt else None, agents=[dict(label=a, agent=b, text=_fill(x, f, flags)) for a, b, x in agents], jobs=_jobs(r, s), flag=[g for x in flags for g in tag(x["text"] + " ", "data")], stop=render(stop, f), flagged=bool(flags))

def _jobs(r, s):
    from core import cmo
    return [cmo.ROLES[k] for k in cmo.roles(r, s)]
def _all(w): return render("".join(w[0]), w[1])
def _fair(r, s, f):
    x = fair(r, s)
    return None if x is None else dict(over=r["price_per_post"] > x, text=render("At your order rate, a post is worth up to {{x}} to you. Theirs costs {{price}}.", {**f, "x": F(inr(about(x)), "calc")}))
def biggest_left_out(s, plan):
    got = {r["id"] for r in plan["picks"]}
    c = [c for c in DATA["creators"] if c["id"] not in got and c["id"] not in s["exclude"] and engine_fit(c, s["topics"]) >= .15]
    return max(c, key=lambda c: c["followers"], default=None)
def left_out(s, plan):
    out, seen = [], set()
    def add(cid, text, f):
        if cid not in seen: seen.add(cid); out.append(dict(id=cid, name=name(cid, s["topics"]), text=render(text, f)))
    b = biggest_left_out(s, plan)
    if b: add(b["id"], "The biggest name that fits, with {{fol}} followers. They cost {{price}} a post for about {{avg}} views.", dict(fol=F(num(b["followers"]), "data"), price=F(inr(b["price"]), "price"), avg=F(num(b["pred"]["avg"]), "model")))
    for r in plan["rejected"]:
        if r["reason"].startswith("avoid:"): add(r["id"], f"Good reach, but I found {low(join(RISK.get(x, x) for x in r['reason'][6:].split(',')))} in their posts.", {}); break
    for r in plan["rejected"]:
        if r["reason"] in ("budget", "share_limit") and len(out) < 3:
            add(r["id"], "Next in line. " + ("One post would go over the limit for a single creator." if r["reason"] == "share_limit" else "First to come in if you add money or someone drops out."), {})
    for r in plan["rejected"]:
        if r["reason"] == "no_payback" and len(out) < 3: add(r["id"], "Costs more than your own order rate and profit say they'd bring back.", {}); break
    for r in plan["rejected"]:
        if r["reason"] == "low_value" and len(out) < 3: add(r["id"], "Too few views for the price, at {{v}} per thousand rupees. I'd rather leave the money unspent.", dict(v=F(f"{r['views_per_rupee'] * 1000:,.0f}", "calc"))); break
    return out

def risks(s, plan):
    T = plan["totals"]; P = plan["picks"]; out = []
    if not P: return out
    top = max(P, key=lambda r: r["expected_views"]); sh = top["expected_views"] / max(1, T["expected_views"])
    out.append(render(f"{name(top['id'], s['topics'])} carries {{{{sh}}}} of the views I expect. If they have a quiet week, the total drops with them.", dict(sh=F(pct(sh), "calc"))))
    out.append(render("The model learned from ordinary posts, because none in the data are marked as ads. Sponsored posts may do worse.", {}))
    tail = [r for r in P if r["views_per_rupee"] < .5 * T["expected_views"] / max(1, T["spent"]) and r["decision"] == "back"]
    if len(tail) >= 2: out.append(render("The {{n}} weakest creators cost {{m}} together and bring {{v}} of the views. Drop them if you'd rather hold that money.", dict(n=F(len(tail), "calc"), m=F(inr(sum(r["amount"] for r in tail)), "price"), v=F(pct(sum(r["expected_views"] for r in tail) / T["expected_views"]), "calc"))))
    return out

def question(s, plan):
    """Ask one thing, and only when the answer would move a lot of the money."""
    from core import cmo
    if s.get("goal_pair") and plan["picks"]:
        g, h = s["goal_pair"]; return dict(text=f"Which matters more right now, {low(cmo.label(g))} or {low(cmo.label(h))}?", yes=dict(label=f"{cmo.label(g)} first", action={"type": "goal", "goal": g, "goal2": h}, effect=render("You mentioned both, and the plan can only put one first. Until you choose, I'm aiming for the most views.", {})), no=dict(label=f"{cmo.label(h)} first", action={"type": "goal", "goal": h, "goal2": g}))
    if s.get("asked") or not plan["picks"] or s.get("payback"): return None
    opts = []; tp = s["topics"]; T = plan["totals"]["expected_views"]
    def effect(alt):
        d = compare(plan, alt); dv = alt["totals"]["expected_views"] - T
        return d, render("{{n}} would change, and I'd expect about {{v}} views " + ("fewer." if dv < 0 else "more."), dict(n=F(count(len(d["added"]) + len(d["removed"]), "creator"), "calc"), v=F(num(abs(dv)), "model")))
    main = [t for t, w in tp.items() if w == max(tp.values())]; rest = [t for t in tp if t not in main]
    if rest:
        ns = {**s, "topics": {t: tp[t] for t in main}}; alt = plan_of(ns)
        if alt["picks"]:
            d, e = effect(alt); opts.append((d["money_moved"], dict(text=f"Must everyone mainly post about {(join(low(TOPIC[t]) for t in main))}, or are creators who post about {join(low(TOPIC[t]) for t in rest)} fine too?",
                yes=dict(label=f"Only {(join(low(TOPIC[t]) for t in main))}", action={"type": "topics", "set": {t: tp[t] for t in main}}, effect=e), no=dict(label="They're fine too"))))
    if not s.get("spread"):
        alt = plan_of({**s, "spread": True}); d, e = effect(alt)
        opts.append((d["money_moved"], dict(text="Would you rather spread the money wider, so no single creator matters as much?", yes=dict(label="Spread it wider", action={"type": "spread", "on": True}, effect=e), no=dict(label="Keep it as it is"))))
    opts = [o for o in opts if o[0] >= .25 * s["budget"]]
    return max(opts, key=lambda o: o[0])[1] if opts else None

PLATFORMS = {"instagram": "Instagram", "insta": "Instagram", "reels": "Instagram", "youtube": "YouTube", "facebook": "Facebook", "snapchat": "Snapchat", "linkedin": "LinkedIn"}
PLATFORM = r"\b(?:" + "|".join(PLATFORMS) + r")\b"
def reading(s):
    who = s.get("audience"); what = s.get("product"); tp = join(low(TOPIC[t]) for t in sorted(s["topics"], key=lambda t: -s["topics"][t]))
    x = ("You're launching " + what if what else "You're planning a campaign") + (" for " + who if who else "") + " with {{b}}."
    x += f" I'm looking at creators who post about {tp}" if tp else " I'm looking at creators on every topic"
    x += f", and staying away from {low(join(RISK[r].lower() for r in s['avoid']))}." if s["avoid"] else "."
    m = re.search(PLATFORM, s.get("text") or "", re.I)
    if m: x += f" You mentioned {PLATFORMS[m[0].lower()]}, but I only have TikTok data, so treat this as a TikTok plan."
    city = U.place_in(s.get("text"))
    if city: x += f" I can't aim at {city}, because my data doesn't show where viewers live. Ask each creator where theirs are before you book."
    return render(x, dict(b=F(inr(s["budget"]), "you")))

def view(s, plan):
    T = plan["totals"]; n = T["creators"]; pilots = sum(r["decision"] == "pilot" for r in plan["picks"])
    f = dict(n=F(count(n, "creator"), "calc"), v=F(num(T["expected_views"]), "model"), lo=F(num(T["low"]), "model"), hi=F(num(T["high"]), "model"), held=F(inr(T["held"]), "price"), p=F(pilots, "calc"), sp=F(inr(T["spent"]), "price"), left=F(inr(T["unspent"]), "calc"))
    hold = (" {{held}} stays on hold until the trial post reports." if T["held"] else "") + (" I'd leave {{left}} unspent, because nobody else who fits would earn enough views for it." if T["unspent"] > .05 * s["budget"] else "")
    from core import cmo
    return dict(focus=cmo.focus(s, plan), business=cmo.business(s, plan), agents=[act({"type": "evidence", "agent": x}, s, plan)[2]["_card"] for x in ("intel", "trend", "auditor")] if n else [], reading=reading(s), budget=s["budget"], budget_text=inr(s["budget"]),
        head=render("Back {{n}} and expect about {{v}} views.", f) if n else render("No creator fits this brief yet.", {}),
        sub=render("In our tests on past plans, about eight in ten real totals landed in a range like this one, {{lo}} to {{hi}}. Views are counted seven days after each post." + hold, f) if n else render("Try a wider topic, a bigger budget, or fewer things to avoid.", {}),
        under=render("In our tests on past plans, about eight in ten real totals landed in a range like this. Views are counted seven days after each post." + hold, f) if n else None,
        range=dict(low=T["low"], mid=T["expected_views"], high=T["high"], low_t=render("{{lo}}", f), mid_t=render("{{v}}", f), high_t=render("{{hi}}", f)) if n else None,
        worth=_all(worth(s, plan)) if s.get("profit") and n else None, cpm=cpm(T["spent"], T["expected_views"]),
        rows=[row(r, s) for r in plan["picks"]], held=T["held"], held_text=inr(T["held"]), unspent=T["unspent"], unspent_text=inr(T["unspent"]), spent_text=inr(T["spent"]), expected=T["expected_views"],
        left_out=left_out(s, plan), risks=risks(s, plan), question=question(s, plan), few="fewer_than_min_creators" in plan["warnings"] and n > 0,
        plan_date=plan["plan_date"], placeholders=META.get("placeholders", []), can_replay=(ROOT / "engine" / "outcomes.json").exists(), tests=[dict(title=c["title"], text=tag(c["text"], "test")) for c in (EVIDENCE or {}).get("checks", [])], test_dates=(EVIDENCE or {}).get("test_dates"))

def changes(old, new, s):
    if not old: return None
    A = {r["id"]: r for r in old["picks"]}; B = {r["id"]: r for r in new["picks"]}; d = compare(old, new); nm = lambda i: name(i, s["topics"])
    return dict(added=[dict(id=i, name=nm(i), text=inr(B[i]["amount"])) for i in d["added"]], removed=[dict(id=i, name=nm(i), text=inr(A[i]["amount"])) for i in d["removed"]],
                changed=[dict(id=x["id"], name=nm(x["id"]), frm=inr(x["from"]), to=inr(x["to"])) for x in d["changed"] if x["from"] != x["to"]])

# ---------- turns ----------
def cmo_fields():
    from core import cmo
    return dict(cmo.BUSINESS)
def new_state(text, a):
    tp = {k: v for k, v in (a.get("topics") or {}).items() if k in TOPIC}
    av = [r for r in dict.fromkeys((a.get("avoid") or []) + U.caution(tp)) if r in RISK]
    return dict(text=text[:600], product=a.get("product"), audience=a.get("audience"), topics=tp, avoid=av, budget=float(a["money"]), include=[], exclude=[], spread=False, no_mega=False, max_price=None, cap=None, min_followers=None, max_followers=None, asked=False, last=None, max_posts=None, profit=a.get("profit"), rate=None, asking=None, **{**cmo_fields(), **{k: a[k] for k in cmo_fields() if a.get(k) is not None}})

def _delta(old, new, s):
    """What moved, in one or two sentences, for any re-plan."""
    d = compare(old, new); dv = d["expected_views_change"]; o, n = old["totals"], new["totals"]
    f = dict(ov=F(num(o["expected_views"]), "model"), nv=F(num(n["expected_views"]), "model"), rm=F(count(len(d["removed"]), "creator"), "calc"), ad=F(count(len(d["added"]), "creator"), "calc"), mv=F(inr(d["money_moved"]), "calc"))
    cut = [x for x in d["changed"] if x["to"] < x["from"]]; up = [x for x in d["changed"] if x["to"] > x["from"]]
    f.update(ct=F(count(len(cut), "creator"), "calc"), up=F(count(len(up), "creator"), "calc"))
    bits = [x for x in ("dropped {{rm}}" if d["removed"] else "", "trimmed {{ct}}" if cut else "", "gave more to {{up}}" if up else "", "brought in {{ad}}" if d["added"] else "") if x]
    t = ("I " + join(bits) + ". ") if bits else "The picks stay the same. "
    return t + ("Expected views go from {{ov}} to {{nv}}." if abs(dv) > .005 * max(1, o["expected_views"]) and f["ov"]["v"] != f["nv"]["v"] else "Expected views stay about the same, at {{nv}}."), f

def _find(who, s, plan):
    if who in BY: return who
    if who == "biggest": b = biggest_left_out(s, plan); return b["id"] if b else None
    if who == "next": return next((r["id"] for r in plan["rejected"] if r["reason"] in ("budget", "share_limit")), plan["rejected"][0]["id"] if plan["rejected"] else None)
    return None
def _named(ids, plan):
    """"The top creator" and "the weakest" as they stand in this plan."""
    P = plan["picks"]; pick = {"top": lambda: max(P, key=lambda r: r["expected_views"]), "weakest": lambda: max(P, key=lambda r: r["amount"] / max(1, r["expected_views"]))}
    return [pick[i]()["id"] if i in pick else i for i in ids if i not in pick or P]

def act(a, s, plan):
    """One action on the state. Returns (new state, text with slots, facts, offers)."""
    s = {**s, "include": list(s["include"]), "exclude": list(s["exclude"]), "avoid": list(s["avoid"]), "topics": dict(s["topics"])}; k = a["type"]; a = {**a, "ids": _named(a["ids"], plan)} if isinstance(a.get("ids"), list) else a; nm = lambda i: name(i, s["topics"])
    def replan(lead, f=None, offers=()):
        new = plan_of(s); t, g = _delta(plan, new, s); return s, (lead + " " + t).strip(), {**(f or {}), **g}, list(offers), new
    same = lambda t, f=None, offers=(): (s, t, f or {}, list(offers), plan)
    if k == "budget":
        m = a.get("money")
        if not m or m < MIN_BUDGET or m > MAX_BUDGET: return same("I can plan for anything from {{a}} to {{b}}. What budget should I use?", dict(a=F(inr(MIN_BUDGET), "calc"), b=F(inr(MAX_BUDGET), "calc")))
        old = s["budget"]; s["budget"] = float(round(m)); new = plan_of(s); t, f = _delta(plan, new, s); f["b"] = F(inr(s["budget"]), "you"); ov, nv = plan["totals"]["expected_views"], new["totals"]["expected_views"]
        lead = "The budget is now {{b}}. "; tailtxt = ""
        if m < old and ov:
            f.update(bc=F(pct(1 - m / old), "calc"), vc=F(pct(max(0, 1 - nv / ov)), "calc")); tailtxt = " So {{bc}} less money costs {{vc}} of the views" + (", because the weakest value went first." if 1 - nv / ov < 1 - m / old - .02 else ". The strongest creators are also the dearest, so they had to be trimmed too." if 1 - nv / ov >= 1 - m / old else ".")
        return s, lead + t + tailtxt, f, [], new
    from core import cmo
    if k == "goal": return cmo.set_goal(a, s, plan, plan_of)
    if k == "figures": return cmo.figures(a, s, plan)
    if k == "aim": return cmo.aim(s, plan)
    if k == "payback": return cmo.payback(a, s, plan, plan_of)
    if k == "stage": return cmo.set_stage(a, s, plan, plan_of)
    if k == "forget": return cmo.forget(s, plan, plan_of)
    if k == "known": return cmo.known(s, plan)
    if k == "target": return cmo.target(a, s, plan)
    if k == "diagnose": return cmo.diagnose(a, s, plan)
    if k == "atrate": return cmo.at_rate(s, plan)
    if k == "brief": return cmo.brief(a, s, plan, a.get("write"))
    if k == "experiment": return cmo.experiment(s, plan)
    if k == "observed": return cmo.observed(a, s, plan)
    if k == "rates":
        if cmo.ok_num(a.get("ctr"), 1e-6, 1): s["ctr"] = a["ctr"]
        if cmo.ok_num(a.get("cvr"), 1e-6, 1): s["cvr"] = a["cvr"]
        if s.get("ctr") and s.get("cvr"): s["rate"] = s["ctr"] * s["cvr"] * 1000; return cmo.target({}, s, plan) if s.get("target") or s.get("target_orders") else cmo.at_rate(s, plan)
        return same("Thanks. And out of the people who click, what share of them buy?")
    if k == "roles":
        L = cmo.role_split(s, plan); f = {}
        if not L: return same("There's nobody in the plan yet.")
        for i, x in enumerate(L): f[f"n{i}"], f[f"m{i}"] = x["posts"], x["money"]
        return same("Here's a job for every post. " + " ".join(f"{x['name']}: {{{{n{i}}}}}, {{{{m{i}}}}}." for i, x in enumerate(L)) + " First posts get people to notice you, and later posts from the same creator explain more or ask for the order. This is my suggestion for the content. It doesn't come from the model and it moves no money.", f)
    if k in ("worth", "rate", "fair_fee"):
        if a.get("profit"): s["profit"] = float(a["profit"])
        if a.get("rate"):
            s.update(rate=float(a["rate"]), ctr=None, cvr=None)
            if (s.get("target") or s.get("target_orders")) and not s.get("profit") and .001 <= s["rate"] <= 1000: return cmo.target({}, s, plan)
        if not plan["picks"]: return same("There's nobody in the plan yet, so there's nothing to weigh up.")
        if not s.get("profit"): s["asking"] = "profit"; return same("I can work that out, but I won't guess your sales. How many rupees of profit do you make on one order, after your costs?")
        if s["profit"] < 1 or s["profit"] > 1e7: s["profit"] = None; s["asking"] = "profit"; return same("That doesn't look like the profit on one order. What is it in rupees?")
        if s.get("rate") and not .001 <= s["rate"] <= 1000: s["rate"] = None
        if not s.get("rate"):
            s["asking"] = "rate"; more = " About how many orders do you get from a thousand views? Use an old campaign if you have one, and I'll work out the most each creator is worth paying."
            t, f = worth(s, plan); return same(("".join(t) if k != "fair_fee" else "I have your profit.") + more, f)
        if k == "fair_fee" and a.get("ids"):
            i = a["ids"][0]; r = next((r for r in plan["picks"] if r["id"] == i), None); c = BY.get(i)
            if not c: return same("I can't find that creator. Check the number in their name.")
            x = fair(r or {"per_post": c["pred"]}, s); pr = c["price"]; s["last"] = i
            return same(f"At most {{{{x}}}} a post for {nm(i)}. That's my {{{{v}}}} planned views at your {{{{r}}}} orders per thousand and {{{{p}}}} profit. Their simulated price is {{{{c}}}}, so " + ("they're worth it on those figures." if pr <= x else "I'd bargain or pass."), dict(x=F(inr(about(x)), "calc"), v=F(num((r or {"per_post": c["pred"]})["per_post"]["avg"]), "model"), r=F(f"{s['rate']:.3g}", "you"), p=F(inr(s["profit"]), "you"), c=F(inr(pr), "price")))
        over = [r for r in plan["picks"] if r["price_per_post"] > fair(r, s)]; t, f = worth(s, plan); f.update(o=F(f"{len(over)} of {len(plan['picks'])}", "calc"))
        tail = " {{o}} creators cost more than that makes back. Open any creator to see the most they're worth paying." if over else " Every creator costs less than they should bring back. Open any of them to see the most they're worth paying."
        pays = [dict(label="Keep only creators who pay back", action={"type": "payback", "on": True})] if over and not s.get("payback") else []
        return same((t[2].strip() if k == "rate" else t[0] + t[2]) + tail, f, pays)
    if k == "cost":
        if not plan["picks"]: return same("There's nobody in the plan yet.")
        R = sorted(plan["picks"], key=lambda r: r["amount"] / max(1, r["expected_views"])); T = plan["totals"]; one = lambda r: F(cpm(r["amount"], r["expected_views"]), "price")
        return same("The plan pays about {{all}} for every thousand views, at simulated prices." + (f" {nm(R[0]['id'])} is the best value at {{{{a}}}}, and {nm(R[-1]['id'])} the dearest at {{{{b}}}}." if len(R) > 1 else ""), dict(all=F(cpm(T["spent"], T["expected_views"]), "price"), a=one(R[0]), b=one(R[-1])))
    if k == "budgets":
        B0 = s["budget"]; step = 100_000 if B0 >= 500_000 else 10_000 if B0 >= 50_000 else 5_000
        want = [float(x) for x in a.get("amounts") or [] if MIN_BUDGET <= x <= MAX_BUDGET and x != B0][:4] or [max(MIN_BUDGET, round(B0 * m / step) * step) for m in (.6, .8, 1.2)]
        L = []
        for b in sorted({B0, *want}):
            p = plan if b == B0 else plan_of({**s, "budget": b}); T = p["totals"]
            L.append(dict(budget=b, text=inr(b), views=T["expected_views"], low=T["low"], high=T["high"], views_t=num(T["expected_views"]), low_t=num(T["low"]), high_t=num(T["high"]), cpm=cpm(T["spent"], T["expected_views"]), creators=T["creators"], spent=T["spent"], now=b == B0))
        a1, b1 = L[-2], L[-1]; dv, dc = b1["views"] - a1["views"], b1["spent"] - a1["spent"]
        f = dict(_compare=L, x=F(a1["text"], "calc"), y=F(b1["text"], "calc"), dv=F(num(abs(dv)), "model"), m=F(cpm(dc, dv) if dv > 0 else "", "calc"), c=F(a1["cpm"], "calc"))
        if dv <= .01 * max(1, a1["views"]): t = "I planned each of these from scratch. Going from {{x}} to {{y}} adds almost nothing, so I'd keep the difference."
        else:
            x = dc / dv / (a1["spent"] / max(1, a1["views"]))
            t = "I planned each of these from scratch. Going from {{x}} to {{y}} adds about {{dv}} views, at {{m}} per thousand. Before that you pay {{c}}, so " + ("the extra money buys less." if x > 1.15 else "the extra money works even harder." if x < .87 else "the extra money works about as hard.")
        return same(t, f)
    if k == "why_not":
        cid = _find(a.get("who"), s, plan)
        if not cid: return same("I can't find that creator. Use the number in their name, or ask about the biggest one I left out.")
        s["last"] = cid; w = engine_why_not(DATA, brief_of(s), cid, plan)
        if w["status"] == "already_in_plan": return act({"type": "why", "who": cid}, s, plan)
        c = BY[cid]; f = dict(avg=F(num(c["pred"]["avg"]), "model"), price=F(inr(c["price"]), "price"), fol=F(num(c["followers"]), "data"), vpr=F(f"{w['views_per_rupee'] * 1000:,.0f}", "calc"), fit=F(pct(w["fit"]), "data"))
        stuck = w["forced_plan"] is None or not any(r["id"] == cid for r in w["forced_plan"]["picks"])
        if stuck and not w["reason"].startswith("avoid:"):
            t, g, o = blocked(w, s); return same(f"{nm(cid)} would bring about {{{{avg}}}} views for {{{{price}}}} a post, but I can't add them. " + t, {**f, **g}, o)
        if stuck:
            r = low(join(RISK.get(x, x) for x in w["reason"][6:].split(","))); f["rs"] = F(pct(max(c["risks"].get(x, 0) for x in w["reason"][6:].split(","))), "data")
            return same(f"{nm(cid)} reaches people, but {{{{rs}}}} of their recent posts touch on {r}, which we're avoiding. I won't add them unless you lift that rule.", f)
        new = w["forced_plan"]; dv = w["difference"]["expected_views_change"]; out = w["difference"]["removed"]
        avgv = plan["totals"]["expected_views"] / max(1, plan["totals"]["spent"]); f["pl"] = F(f"{avgv * 1000:,.0f}", "calc")
        t = f"{nm(cid)} would bring about {{{{avg}}}} views for {{{{price}}}} a post. That's {{{{vpr}}}} views per thousand rupees, against {{{{pl}}}} across the plan. "
        off = w["fit"] < plan["brief"]["min_fit"]
        if off: t += "But they rarely post about your topics, so those views would mostly come from people who aren't there for this. "
        f.update(dv=F(num(abs(dv)), "model"), rm=F(count(len(out), "creator"), "calc"))
        t += ("Adding them means dropping {{rm}}" if out else "I could add them without dropping anyone") + (", and I'd expect {{dv}} fewer views in total. I'd leave them out." if dv < 0 else ", and I'd expect {{dv}} more views in total. " + ("I'd still leave them out, because the match matters more here." if off else "It's a fair swap if you like them."))
        return same(t, f, [dict(label="Put them in anyway" if dv < 0 or off else "Put them in", action={"type": "include", "ids": [cid]}), dict(label="Leave them out", dismiss=True)])
    if k == "why":
        r = next((r for r in plan["picks"] if r["id"] == a.get("who")), None)
        if not r: return act({"type": "why_not", "who": a.get("who")}, s, plan)
        s["last"] = r["id"]; p = r["per_post"]; rank = 1 + sorted(plan["picks"], key=lambda x: -x["views_per_rupee"]).index(r)
        f = dict(avg=F(num(p["avg"]), "model"), price=F(inr(r["price_per_post"]), "price"), rk=F(f"{rank} of {len(plan['picks'])}", "calc"), usual=F(num(r["usual"]), "data"), mid=F(num(p["mid"]), "model"), lo=F(num(p["low"]), "model"), hi=F(num(p["high"]), "model"), fit=F(pct(r["fit"]), "data"))
        t = f"{nm(r['id'])} ranks {{{{rk}}}} in this plan for views per rupee, at about {{{{avg}}}} a post for {{{{price}}}}. A typical post should get {{{{mid}}}} views, against their usual {{{{usual}}}}. The doubt is the spread, from {{{{lo}}}} to {{{{hi}}}}."
        return same(t, f, [dict(label="Drop them", action={"type": "exclude", "ids": [r["id"]]})])
    if k == "include":
        ids = [i for i in a["ids"] if i in BY]
        if not ids: return same("I can't find that creator. Check the number in their name.")
        bad = [i for i in ids if any(BY[i]["risks"].get(r, 0) >= META.get("risk_share", .1) for r in s["avoid"])]
        if bad: return act({"type": "why_not", "who": bad[0]}, s, plan)
        if all(any(r["id"] == i for r in plan["picks"]) for i in ids): s["include"] = list(dict.fromkeys(s["include"] + ids)); s["last"] = ids[0]; return replan(f"{join(nm(i) for i in ids)} {'is' if len(ids) == 1 else 'are'} already in the plan, and I'll keep {'them' if len(ids) > 1 else 'that place'} through later changes.")
        was = s["include"], s["exclude"]; s["include"] = list(dict.fromkeys(s["include"] + ids)); s["exclude"] = [i for i in s["exclude"] if i not in ids]; new = plan_of(s)
        miss = [i for i in ids if not any(r["id"] == i for r in new["picks"])]
        if miss:
            s["include"], s["exclude"] = was; w = engine_why_not(DATA, brief_of(s), miss[0], plan)
            if len(ids) > 1 and w.get("forced_plan") and any(r["id"] == miss[0] for r in w["forced_plan"]["picks"]): return same(f"I can't fit all of them in at once. {nm(miss[0])} is the one left over, so try adding fewer.")
            t, g, o = blocked(w, s); return same(f"I can't add {nm(miss[0])}. " + t + " The plan hasn't changed.", g, o)
        return replan(f"{join(nm(i) for i in ids)} {'is' if len(ids) == 1 else 'are'} in.")
    if k == "exclude":
        ids = [i for i in a["ids"] if i in BY]; s["exclude"] = list(dict.fromkeys(s["exclude"] + ids)); s["include"] = [i for i in s["include"] if i not in ids]
        return replan(f"{join(nm(i) for i in ids)} {'is' if len(ids) == 1 else 'are'} out, and I won't suggest them again." if ids else "")
    if k == "topics":
        old = dict(s["topics"]); gone = [t for t in a.get("remove") or [] if t in TOPIC]; before = s["avoid"]
        if gone and not a.get("set") and not a.get("add") and not any(t in old for t in gone): return same(f"I'm not looking for creators who post about {join(low(TOPIC[t]) for t in gone)}, so nothing changes. Some creators still post about it now and then.")
        ok = lambda d: {t: float(w) for t, w in (d or {}).items() if t in TOPIC}
        if a.get("set"): s["topics"] = ok(a["set"]) or old
        s["topics"].update(ok(a.get("add")));
        for t in a.get("remove") or []: s["topics"].pop(t, None)
        if not s["topics"]: s["topics"] = old; return same("That would leave me with no topics to look for. What should creators post about instead?")
        s["avoid"] = list(dict.fromkeys(s["avoid"] + U.caution(s["topics"]))); s["asked"] = True; new = plan_of(s)
        if not new["picks"]: s["topics"] = old; s["avoid"] = before; return same("Nobody in the data posts enough about that, so I've kept the plan as it was.")
        return replan(f"I'm now looking for creators who post about {(join(low(TOPIC[t]) for t in s['topics']))}.")
    if k == "recast":
        w = a["what"]; was = U.topics_in(s.get(w) or ""); other = U.topics_in(s.get("audience" if w == "product" else "product") or ""); new = {t: v for t, v in U.topics_in(a["name"]).items() if t in TOPIC}
        base = {t: v for t, v in s["topics"].items() if t not in was or t in other} if was else s["topics"] if w == "audience" else {t: v for t, v in s["topics"].items() if t in other}
        for t, v in new.items(): base = {**base, t: max(v, base.get(t, 0))}
        old = s["topics"], s["avoid"], s.get(w); s["topics"], s[w] = base, a["name"]; kept = [r for r in s["avoid"] if r not in U.caution(old[0]) or r in U.risks_in(s.get("text") or "")]; s["avoid"] = list(dict.fromkeys(kept + U.caution(base)))
        if not plan_of(s)["picks"]: s["topics"], s["avoid"], s[w] = old; return same("Nobody in the data fits that within your limits, so I've kept the plan as it was.")
        return replan(f"The {w} is now {a['name']}. I'm looking for creators who post about {join(low(TOPIC[t]) for t in s['topics'])}.")
    if k == "followers":
        lo, hi = a.get("min"), a.get("max"); was = s.get("min_followers"), s.get("max_followers"); s.update(min_followers=lo or (None if hi and was[0] and was[0] > hi else was[0]), max_followers=hi or (None if lo and was[1] and was[1] < lo else was[1]))
        if a.get("off"): s.update(min_followers=None, max_followers=None); return replan("I've lifted the follower limit.")
        f = dict(fl=F(num(s["min_followers"] or 0), "you"), fh=F(num(s["max_followers"] or 0), "you")); new = plan_of(s)
        if not new["picks"]: s.update(min_followers=was[0], max_followers=was[1]); return same("Nobody who fits your brief has that many followers, so I've kept the plan as it was.", f)
        s["include"] = [i for i in s["include"] if (not s["min_followers"] or BY[i]["followers"] >= s["min_followers"]) and (not s["max_followers"] or BY[i]["followers"] <= s["max_followers"])]
        return replan(("Only creators with {{fl}} to {{fh}} followers now." if s["min_followers"] and s["max_followers"] else "Only creators with at least {{fl}} followers now." if s["min_followers"] else "Nobody with more than {{fh}} followers now."), f, [offer_("Lift the follower limit", {"type": "followers", "off": True})])
    if k == "lift":
        keys = {"max_price": ("max_price",), "followers": ("min_followers", "max_followers", "no_mega"), "cap": ("cap",), "max_posts": ("max_posts",)}; L = [x for w in a.get("which") or [] for x in keys.get(w, ()) if s.get(x)]
        if not L: return same("You haven't set a limit like that, so there's nothing to lift. My own limits still hold: {{sh}} of the budget and {{ps}} posts for any one creator.", dict(sh=F("35%", "calc"), ps=F(3, "calc")))
        s.update({x: False if x == "no_mega" else None for x in L}); return replan(f"I've lifted your {'limit' if len(L) == 1 else 'limits'} on {join(dict.fromkeys({'max_price': 'the price of a post', 'min_followers': 'followers', 'max_followers': 'followers', 'no_mega': 'very large creators', 'cap': 'money per creator', 'max_posts': 'posts per creator'}[x] for x in L))}.")
    if k == "cap":
        v = a.get("value"); old = s.get("cap")
        if not v: s["cap"] = None; return replan("I've lifted your limit per creator. My own limit of {{sh}} of the budget still holds.", dict(sh=F("35%", "calc")))
        most = v if v <= 1 else v / s["budget"]; f = dict(c=F(pct(v) + " of the budget" if v <= 1 else inr(v), "you"), sh=F("35%", "calc"))
        if most >= .35: return same("I never put more than {{sh}} of the budget on one creator, so your limit of {{c}} already holds.", f)
        s["cap"] = float(v)
        if not plan_of(s)["picks"]: s["cap"] = old; return same("No creator who fits costs that little, so I've kept the plan as it was.", f)
        s["asked"] = True; return replan("No creator gets more than {{c}} now.", f, [offer_("Lift that limit", {"type": "cap", "value": None})])
    if k == "avoid":
        s["avoid"] = list(dict.fromkeys(s["avoid"] + [r for r in a["risks"] if r in RISK])); return replan(f"I'll stay away from {join(RISK[r].lower() for r in s['avoid'])}.")
    if k == "allow":
        s["avoid"] = [r for r in s["avoid"] if r not in a["risks"]]; return replan("I've lifted that rule.")
    if k == "spread":
        s["spread"] = bool(a["on"]); s["asked"] = True; new = plan_of(s); top = lambda p: max((r["amount"] + r["held"] for r in p["picks"]), default=0)
        
        if not s["spread"] and not compare(plan, new)["money_moved"]: return same("This is already as bold as I'd go. It backs the strongest creators first, with up to {{top}} on one person, and my limit is {{sh}} of the budget each.", dict(top=F(inr(top(new)), "price"), sh=F(pct(plan["brief"]["max_share"]), "calc")))
        if s["spread"] and not compare(plan, new)["money_moved"]: return same("It's already spread as wide as the prices allow, with no creator getting more than {{top}}.", dict(top=F(inr(top(new)), "price")))
        return replan("The money is spread wider now, with no creator getting more than {{top}}." if s["spread"] else "I'm backing the strongest creators harder again, up to {{top}} each.", dict(top=F(inr(top(new)), "price")))
    if k == "no_mega": s["no_mega"] = True; return replan("No creators with a million followers or more.")
    if k == "ask":
        from core import answers
        if a.get("about") == "sales": return act({"type": "worth"}, s, plan)
        if a.get("about") == "enough":
            s, t, f, o, p = act({"type": "budgets"}, s, plan); return s, t + " Whether it's enough depends on your goal. Tell me your profit on one order and I can say if the plan pays for itself.", f, o, p
        r = answers.answer(a, s, plan)
        if not r: return act({"type": "other"}, s, plan)
        if a.get("ids") and a["ids"][0] in BY: s["last"] = a["ids"][0]
        return same(*r)
    if k == "max_posts":
        n = a.get("n"); s["max_posts"] = None if not n or n >= 3 else max(1, int(n)); new = plan_of(s)
        if n and n < 3 and not compare(plan, new)["money_moved"]: return same("Nobody in this plan gets more than that already.")
        return replan("No creator gets more than {{k}} now." if s["max_posts"] else "Creators can have up to {{k}} again.", dict(k=F(count(s["max_posts"] or 3, "post"), "you" if s["max_posts"] else "calc")))
    if k == "cheaper":
        pr = sorted({r["price_per_post"] for r in plan["picks"]})
        if len(pr) < 2: return same("Everyone in this plan costs the same per post, so there's no expensive one to remove.")
        return act({"type": "max_price", "money": pr[-2]}, {**s, "include": [i for i in s["include"] if BY[i]["price"] <= pr[-2]]}, plan)
    if k == "max_price" and not a.get("money"): s["max_price"] = None; return replan("I've lifted the price cap.")
    if k == "max_price" and a["money"] < CHEAPEST: return same("The cheapest post costs {{ch}}, so nobody would be left. Pick a limit of at least that.", dict(ch=F(inr(CHEAPEST), "price")))
    if k == "max_price": s["max_price"] = a["money"]; s["include"] = [i for i in s["include"] if BY[i]["price"] <= a["money"]]; return replan("Nobody over {{mp}} a post.", dict(mp=F(inr(a["money"]), "you")))
    if k == "keep": s["asked"] = True; return same("Good, I'll keep the plan as it is.")
    if k == "summary":
        if not plan["picks"]: return same("There's nobody in the plan yet.")
        T = plan["totals"]; r = max(plan["picks"], key=lambda r: r["amount"])
        return same("Spend {{sp}} on {{n}} and expect about {{v}} views, with {{lo}} to {{hi}} as the realistic range." + (" {{held}} stays back until a trial post reports." if T["held"] else "") + f" The biggest bet is {nm(r['id'])}, at {{{{a}}}}. Prices are simulated.", dict(sp=F(inr(T["spent"]), "price"), n=F(count(T["creators"], "creator"), "calc"), v=F(num(T["expected_views"]), "model"), lo=F(num(T["low"]), "model"), hi=F(num(T["high"]), "model"), held=F(inr(T["held"]), "price"), a=F(inr(r["amount"]), "price")))
    if k == "busy": return same("That one needs the language model, and it isn't answering right now. Try again in a minute. Budget changes, \"why not\" questions and risks still work straight away.")
    if k == "duo":
        ids = [i for i in dict.fromkeys(a.get("ids") or []) if i in BY][:2]
        if len(ids) < 2: return same("Name two creators by the numbers in their names, and I'll put them side by side.")
        s["last"] = ids[1]; got = {r["id"]: r for r in plan["picks"]}; C = [BY[i] for i in ids]; P = [c["pred"] for c in C]; fits = [engine_fit(c, s["topics"]) for c in C]
        hit = [[r for r in s["avoid"] if c["risks"].get(r, 0) >= META.get("risk_share", .1)] for c in C]; per = [c["price"] / max(1, p["avg"]) for c, p in zip(C, P)]
        cell = lambda v, src: [F(v, src)]; words = lambda t: [dict(t=t)]
        rows = [("Planned views a post", [cell(num(p["avg"]), "model") for p in P]), ("Likely range", [[F(num(p["low"]), "model"), dict(t=" to "), F(num(p["high"]), "model")] for p in P]), ("Their usual", [cell(num(c["usual"]), "data") for c in C]),
                ("Price a post", [cell(inr(c["price"]), "price") for c in C]), ("Per 1,000 views", [cell(cpm(c["price"], p["avg"]), "price") for c, p in zip(C, P)]), ("Followers", [cell(num(c["followers"]), "data") for c in C]),
                ("Fit with your topics", [words("Close" if x >= .6 else "Partly" if x >= .15 else "Rarely on topic") for x in fits]), ("Numbers", [words("Something to check" if c["audit"]["flags"] else "Look normal") for c in C]),
                ("In the plan", [words("Trial first" if i in got and got[i]["decision"] == "pilot" else "Yes" if i in got else "No, " + join(RISK[x].lower() for x in h) if h else "No") for i, h in zip(ids, hit)])]
        w = 0 if per[0] <= per[1] else 1; l = 1 - w; f = dict(_card=dict(kind="duo", names=[nm(i) for i in ids], rows=rows), a=F(cpm(C[w]["price"], P[w]["avg"]), "price"), b=F(cpm(C[l]["price"], P[l]["avg"]), "price"))
        t = f"{nm(ids[w])} gives you more for the money, at {{{{a}}}} per thousand views against {{{{b}}}}." if per[l] > 1.05 * per[w] else "There's little between them on price, at {{a}} and {{b}} per thousand views."
        if hit[w]: t += f" But they post about {join(RISK[x].lower() for x in hit[w])}, which you want to avoid."
        elif C[w]["audit"]["flags"]: t += " But their numbers need checking first, so I'd only trust them with one post."
        elif fits[w] < .15 <= fits[l]: t += f" But they rarely post about your topics, so {nm(ids[l])} suits this brief better."
        elif fits[w] < .6 * fits[l]: t += f" {nm(ids[l])} is the closer fit with your topics."
        return same(t, f)
    if k == "evidence":
        which = a.get("agent") if a.get("agent") in ("intel", "trend", "auditor") else "intel"; e = plan["agent_effect"][which]; P = plan["picks"]; num0 = lambda n: plainnum(n); ev = {c["id"]: c["text"] for c in (EVIDENCE or {}).get("checks", [])}
        moved = lambda: [x for x in ("brought in " + join(nm(i) for i in e["creators_added_by_agent"]) if e["creators_added_by_agent"] else "", "left out " + join(nm(i) for i in e["creators_removed_by_agent"]) if e["creators_removed_by_agent"] else "") if x]
        if which == "intel":
            title, up = "Influencer Intel", [r for r in P if r["usual"] and r["per_post"]["mid"] >= 1.1 * r["usual"]]; dn = [r for r in P if r["usual"] and r["per_post"]["mid"] <= .9 * r["usual"]]
            f = dict(n=F(num0(len(BY)), "data"), h=F(num0(sum(c["history_posts"] for c in BY.values())), "data"), up=F(count(len(up), "creator"), "model"), dn=F(len(dn), "model"), m=F(inr(e["money_moved"]), "calc"))
            L = [("Checked", "{{h}} recent posts by {{n}} creators, all from before the plan date."), ("Found", ("In this plan, {{up}} should beat their usual views and {{dn}} should fall below." if P else "Nobody fits this brief yet.")), ("Changed", "Ranking by each creator's recent average would have picked differently. My forecast " + ("; ".join(moved()) + "; and " if moved() else "") + "moved {{m}}.")]; t = "Influencer Intel is our own trained model. It forecasts each creator's next post."; test = ev.get("later_posts")
        elif which == "trend":
            title, tg = "Trend Scout", plan.get("campaign_tags") or []; f = dict(c=F(count(e.get("creators_given_rising_tags", 0), "creator"), "calc"), **{f"g{i}": faster(x["growth"]) for i, x in enumerate(tg)})
            L = [("Checked", "How often each hashtag is used from week to week, and which ones fit your topics."), ("Found", (join(f"#{x['tag']} should grow {{{{g{i}}}}} faster than a typical hashtag" for i, x in enumerate(tg)) + ".") if tg else "No rising hashtag fits this brief."), ("Changed", "I told {{c}} which hashtags to use. I moved no money, because rising hashtags didn't bring more views in our tests.")]; t = "Trend Scout forecasts which hashtags are growing and decides what to ask creators for."; test = ev.get("trend")
        else:
            title, fl = "Campaign Auditor", [c for c in BY.values() if c["audit"]["flags"]]; here = [r for r in P if r["audit"]["flags"]]; av = [c for c in BY.values() if any(c["risks"].get(x, 0) >= META.get("risk_share", .1) for x in s["avoid"]) and engine_fit(c, s["topics"]) >= .15]
            f = dict(n=F(num0(len(BY)), "data"), k=F(num0(len(fl)), "data"), av=F(count(len(av), "creator"), "data"), m=F(inr(e["money_moved"]), "calc"), held=F(inr(plan["totals"]["held"]), "price"))
            L = [("Checked", "Each of {{n}} creators against their own history: sudden bursts of views, long gaps, and posts that drift off topic. Also how often they post about things you're avoiding."),
                 ("Found", "{{k}} creators have numbers worth checking" + (f", including {join(nm(r['id']) for r in here)} in this plan." if here else ", none of them in this plan.") + (" {{av}} who fit your topics post about something you're avoiding." if av else "")),
                 ("Changed", (f"I cut {join(nm(r['id']) for r in here)} to one trial post" + (" and held back {{held}}. " if plan["totals"]["held"] else ". ") if here else "") + ("I " + join(moved()) + ", moving {{m}} in all." if moved() else "Overall I moved {{m}}." if e["money_moved"] else "Nobody in the plan had to change.") + (" This counts only unusual numbers. Your avoid rules always apply, whatever this agent finds." if av else ""))]; t = "Campaign Auditor looks for unusual numbers and for posts that could hurt the brand. A flag means check this, not that anyone cheated."; test = ev.get("auditor")
        rows = [(h, render(x, f)) for h, x in L] + ([("Tested", tag(test, "test"))] if test else [])
        return same(t, {"_card": dict(kind="evidence", title=title, rows=rows, note="The checks were run ahead of time by the code in the model folder, not live. What changed is worked out for this plan.")}, [dict(label=f"Show {n}", action={"type": "evidence", "agent": i}) for i, n in (("intel", "Influencer Intel"), ("trend", "Trend Scout"), ("auditor", "Campaign Auditor")) if i != which])
    if k == "agents":
        e = plan["agent_effect"]; L = []; f = {}
        for i, (key, nme, ph) in enumerate((("intel", "Influencer Intel", None), ("trend", "Trend Scout", "trends"), ("auditor", "Campaign Auditor", "audit"))):
            if key == "trend" and e[key].get("creators_given_rising_tags"):
                f["tn"] = F(count(e[key]["creators_given_rising_tags"], "creator"), "calc"); L.append("Trend Scout chose rising hashtags for {{tn}} without moving money"); continue
            mv = e[key]["money_moved"]; f[f"m{i}"] = F(inr(mv), "calc")
            L.append(f"{nme} {'moved {{m%d}}' % i if mv else 'changed nothing'}" + (" using placeholder figures" if ph and unfinished(ph) and mv else " and isn't finished yet" if ph and unfinished(ph) else ""))
        p = [r for r in plan["picks"] if r["decision"] == "pilot"]
        return same(f"Compared with the same plan without each agent: {join(L)}." + (f" They disagreed on {join(nm(r['id']) for r in p)}. The forecast was strong but the numbers looked unusual, so I settled on one trial post, with money for a second held back." if p else " They didn't disagree on anyone in this plan."), f, [dict(label=f"Show {n}", action={"type": "evidence", "agent": i}) for i, n in (("intel", "Influencer Intel"), ("trend", "Trend Scout"), ("auditor", "Campaign Auditor"))])
    if k == "trust":
        T = plan["totals"]; f = dict(lo=F(num(T["low"]), "model"), hi=F(num(T["high"]), "model")); t = "I'm fairly sure about the range, and much less sure about any single creator. Plan for somewhere between {{lo}} and {{hi}} views. "
        ev = {c["id"]: c["text"] for c in (EVIDENCE or {}).get("checks", [])}; t = "Plan for somewhere between {{lo}} and {{hi}} views, and don't bank on the middle. "
        for c in ("plan_range", "later_posts"):
            for g in tag(ev.get(c, ""), "test"):
                if "v" in g: f[f"e{len(f)}"] = g; t += f"{{{{e{len(f) - 1}}}}}"
                else: t += g["t"]
            t += " "
        return same(t + "All the test results are in the Risks and proof section. If it still feels risky, I can spread the money over more people." if not s["spread"] else t + "All the test results are in the Risks and proof section.", f, [] if s["spread"] else [dict(label="Spread it wider", action={"type": "spread", "on": True})])
    if k == "risks":
        R = risks(s, plan); f, t = {}, ""
        for i, segs in enumerate(R[:2]):
            for j, g in enumerate(segs):
                if "v" in g: f[f"r{i}{j}"] = g; t += f"{{{{r{i}{j}}}}}"
                else: t += g["t"]
            t += " "
        return same("Here's what worries me. " + t + ("" if s["spread"] else "Spreading the money wider would make the first one matter less."), f, [] if s["spread"] else [dict(label="Spread it wider", action={"type": "spread", "on": True})])
    if k == "prices": return same("Prices are simulated. They run from {{a}} a post for small accounts to {{b}} for those with a million followers or more. Get real quotes before you book, because the order of the picks depends on them.", dict(a=F(inr(min(c["price"] for c in DATA["creators"])), "price"), b=F(inr(max(c["price"] for c in DATA["creators"])), "price")))
    if k == "trends":
        tp = [t for t in a.get("topics") or {} if t in TREND and t not in s["topics"]] or list(s["topics"]); L = {x["tag"]: x for t in tp for x in TREND[t].get("rising_tags") or [] if x["growth"] > 1.005}
        L = sorted(L.values(), key=lambda x: -x["growth"])[:3]
        if not L: return same("I don't see a hashtag on those topics that I'd expect to grow faster than usual.")
        return same(f"The hashtags I expect to grow fastest there are {join('#' + x['tag'] + ', {{g%d}} faster than a typical one' % i if i == 0 else '#' + x['tag'] + ' ({{g%d}})' % i for i, x in enumerate(L))}, over the next four weeks. I use this to decide what creators should make. It doesn't move money, because rising hashtags didn't bring more views in our tests.", {f"g{i}": faster(x["growth"]) for i, x in enumerate(L)})
    if k == "audit":
        fl = [r for r in plan["picks"] if r["audit"]["flags"]]
        if unfinished("audit"): return same("I haven't checked anyone's numbers yet, because that agent is still being built. Treat every creator here as unchecked.")
        
        if fl:
            f, t = {}, ""
            for g in tag(fl[0]["audit"]["flags"][0]["text"], "data"):
                if "v" in g: f[f"a{len(f)}"] = g; t += f"{{{{a{len(f) - 1}}}}}"
                else: t += g["t"]
            return same(f"I'd check {join(nm(r['id']) for r in fl)} before spending more. {t} It's something to look into, not proof of anything.", f)
        return same("Nobody in this plan has unusual numbers for their size.")
    return same("I can't answer that from this plan. I can explain who I chose and why, what could go wrong, or what a change would cost.", {}, [dict(label="How did you choose?", action={"type": "ask", "about": "how_chosen"}), dict(label="What if they flop?", action={"type": "ask", "about": "flop"}), dict(label="Sum up the plan", action={"type": "summary"})])

def blocked(w, s):
    """Why a creator can't go in even when asked for, in the manager's terms, and the change that would allow it."""
    why = w["reason"]; c = BY[w["id"]]; b = brief_of(s); share = b.get("max_share", .35); f = dict(pp=F(inr(c["price"]), "price"))
    if why == "over_price" or (s.get("max_price") and c["price"] > s["max_price"]): return "A post costs {{pp}}, and you asked for no more than {{cap}}.", {**f, "cap": F(inr(s["max_price"]), "you")}, [dict(label="Lift the price cap", action={"type": "max_price", "money": None})]
    if why == "followers": return "They have {{fo}} followers, outside the limit you set.", {**f, "fo": F(num(c["followers"]), "data")}, [dict(label="Lift the follower limit", action={"type": "followers", "off": True})]
    if why == "share_limit" or c["price"] > share * s["budget"]:
        return "One post costs {{pp}}, and no creator can take more than {{sh}} of the budget, which is {{mx}}.", {**f, "sh": F(pct(share), "calc"), "mx": F(inr(share * s["budget"]), "calc")}, []
    if why == "mega_limit": return ("You asked for no very large creators." if s.get("no_mega") else "The plan can hold only {{mg}} creators at the top price of {{pp}}, and those places are taken."), {**f, "mg": F(2, "calc")}, []
    if why == "budget": return "A post costs {{pp}}, and the creators you've already asked for leave too little of the budget.", f, []
    return "They don't fit within the limits of this plan.", {}, []
def approval(plan):
    """A fingerprint of exactly what was approved: the brief, who gets what, and the forecast shown. It keeps the steps in order. It is not security."""
    x = [META["version"], plan["brief"], [[r["id"], r["decision"], r["posts"], r["amount"], r["held"], r["expected_views"], r["per_post"]["low"]] for r in plan["picks"]], plan["totals"]]
    return hashlib.sha256(json.dumps(x, sort_keys=True).encode()).hexdigest()[:24]
def outcome(s):
    """After approval: what the chosen creators' next posts really got, and what the trial rule would have done.
    A post whose count was never recorded adds nothing to the total, for both plans, and is reported as missing."""
    real = outcomes(); plan = plan_of(s); rows, tot, exp, inside, n, gone = [], 0, 0, 0, 0, 0
    for r in plan["picks"]:
        v = real.get(r["id"], []); got = v[:r["posts"]]; note = []
        if r["held"]:
            first = got[0] if got else None; ok = first is not None and first >= r["per_post"]["low"]
            note.append("Passed the trial, so I'd have released the held money." if ok else "The trial count is missing, so I'd have kept the held money." if got and first is None else "Missed the trial mark, so the held money stayed safe.")
            if ok: got = v[:1 + r["held"] // r["price_per_post"]]
        miss = sum(x is None for x in got); gone += miss; seen = [x for x in got if x is not None]
        if len(v) < r["posts"]: note.append("Posted less than planned in the next four weeks." if v else "Didn't post in the next four weeks.")
        if miss: note.append("Some view counts are missing, so this is too low.")
        n += len(seen); inside += sum(r["per_post"]["low"] <= x <= r["per_post"]["high"] for x in seen); tot += sum(seen); exp += r["expected_views"]
        rows.append(dict(id=r["id"], name=name(r["id"], s["topics"]), got=num(sum(seen)), expected=num(r["expected_views"]), ratio=sum(seen) / max(1, r["expected_views"]), note=" ".join(note)))
    T = plan["totals"]; f = dict(t=F(num(tot), "real"), e=F(num(exp), "model"), lo=F(num(T["low"]), "model"), hi=F(num(T["high"]), "model"), i=F(f"{inside} of {n}", "real"), g=F(gone, "real"))
    where = "inside the range I gave" if T["low"] <= tot <= T["high"] else "above the range I gave" if tot > T["high"] else "below the range I gave"
    diff = " and well below the {{e}} I expected" if tot < .7 * exp else " and well above the {{e}} I expected" if tot > 1.3 * exp else " and close to the {{e}} I expected"
    res = dict(rows=rows, head=render("These creators really got {{t}} views.", f), sub=render(f"That's {where}, {{{{lo}}}} to {{{{hi}}}},{diff}. " + "{{i}} posts landed inside their own range." + (f" {{{{g}}}} {'post has' if gone == 1 else 'posts have'} no recorded count." if gone else ""), f))
    m = most_followed_plan(DATA, brief_of(s)); mv = sum(x or 0 for r in m["picks"] for x in real.get(r["id"], [])[:r["posts"]])
    res["versus"] = dict(text=render("The same money on the most-followed creators who fit got {{m}}.", dict(m=F(num(mv), "real"))), ours=tot, theirs=mv)
    return res
