"""The marketing-chief layer: goals, sales targets, where buyers drop off, creator briefs and the memo.
Predictions come only from the trained model. Money and orders are plain arithmetic on the manager's own figures, never sent anywhere
and never filled in with a typical value. Anything that is judgement rather than measurement is labelled as a suggestion."""
import math, re
from core import brain as B
from core.fmt import inr, num, pct
from core.say import F, render, tag

# goal -> what it's called, what it asks for, how creators are ranked for it, and what can honestly be measured
GOALS = {
 "awareness": ("Awareness", "be seen by as many people as the money allows", "views"),
 "launch": ("Launch", "get a new product seen quickly", "views"),
 "efficient_exposure": ("Cheapest views", "pay as little as possible for each view", "efficient"),
 "reliable_visibility": ("Steady views", "avoid creators who swing between hits and misses", "steady"),
 "consideration": ("Product understanding", "reach people who already watch this kind of content", "fit"),
 "trust": ("Trust", "be recommended by creators who really post about this", "fit"),
 "engagement": ("Comments and shares", "get people to respond, not just watch", "views"),
 "traffic": ("Website visits", "send people to your site or store", "views"),
 "acquisition": ("New customers", "win people who haven't bought before", "views"),
 "sales": ("Sales", "turn views into orders", "views"),
 "profit": ("Profit", "earn back more than the campaign costs", "views"),
 "retention": ("Repeat customers", "bring existing customers back", "views")}
MONEY = ("sales", "profit", "acquisition")
STAGES = {"prelaunch": "Not launched yet", "early": "Just starting", "growth": "Growing", "established": "Well known", "turnaround": "Sales under pressure"}
def usual(s): return strategy(s) == "views" and not s.get("payback")  # True when this is the way of planning that the published tests measured
def label(g): return GOALS[g][0]
def goal_of(s):
    """The goal in force and how I know it. A stage can only suggest a goal when the manager hasn't given one."""
    if s.get("goal") in GOALS: return s["goal"], "you"
    return ("reliable_visibility", "stage") if s.get("stage") == "turnaround" else ("awareness", "assumed")
def strategy(s): return GOALS[goal_of(s)[0]][2]
def pays_at(s): return 1000 / (s["rate"] * s["profit"]) if s.get("rate") and s.get("profit") else None  # views a rupee has to buy before it comes back
def extend(b, s):
    """Adds the goal to the planner's brief. For awareness with nothing else set, the plan is exactly the tested default."""
    g, how = goal_of(s); st = strategy(s)
    b["goal"] = g
    if st != "views": b["strategy"] = st
    if s.get("payback") and pays_at(s): b["min_return"] = pays_at(s)
    return b

def _low(p): return sum(r["per_post"]["low"] * r["posts"] for r in p["picks"])
def _fit(p): return sum(r["fit"] * r["amount"] for r in p["picks"]) / max(1, p["totals"]["spent"])
def tested(st):
    """What this way of choosing did on past plans, in one sentence, or nothing if it wasn't measured."""
    x = (B.STRATEGY or {}).get(st); v = (B.STRATEGY or {}).get("views")
    if not x or st == "views": return "", {}
    return x.get("text", ""), {k: F(y, "test") for k, y in (x.get("figures") or {}).items()}
WHY = {"views": "", "steady": "I now rank creators by their low forecast, so the ones likeliest to hold up in a bad week come first.", "fit": "I now favour creators who mostly post about your topics, even if they bring fewer views.", "efficient": "I've dropped anyone who gives less than half the plan's average views for the money."}
CANT = {"sales": "I can predict views, but I have no data that links a creator to orders, so I won't pretend some of them sell better.", "acquisition": "I can predict views, but nothing in my data shows who becomes a customer.", "profit": "I can predict views, but not profit, so I need your own figures for that part.",
        "traffic": "I can predict views, but nothing in my data shows who clicks.", "engagement": "My forecasts are for views. I haven't tested one for comments or shares.", "retention": "Creator posts mostly reach new people, and I can't tell who has bought from you before.", "launch": "A launch needs to be seen first, and that's what this plan already aims for.", "awareness": "Views are what I can predict best, so this is my main way of planning."}
NEXT = {"traffic": "Give each creator their own link, so you can see who sends people.", "engagement": "Ask each creator to end on a question people will want to answer.", "retention": "I'd put most of a repeat-customer budget into messages to past buyers, and use this plan only as a reminder.", "launch": "Book the first posts close together, so people see you more than once in a week."}
def set_goal(a, s, plan, replan):
    g, h = a.get("goal"), a.get("goal2"); g = g if g in GOALS else None; h = h if h in GOALS and h != g else None
    if not g: return s, "I don't know that goal. You can aim for awareness, steady views, cheaper views, trust or sales.", {}, [], plan
    if a.get("ask") and h:
        s["goal_pair"] = [g, h]
        return s, f"Those two pull in different directions, so I need to know which comes first: {B.low(label(g))} or {B.low(label(h))}?", {}, [dict(label=f"{label(x)} first", action={"type": "goal", "goal": x, "goal2": y}) for x, y in ((g, h), (h, g))], plan
    if a.get("look"):   # "should I" and "what if" get the real consequence and a button, never a change
        _, t, f, _, new = set_goal({"goal": g, "goal2": h}, dict(s), plan, replan); t = t.replace("Your main goal is now ", "If you aimed for ", 1).replace(". ", ", this is what would happen. ", 1); i = t.find(" What profit do you"); t = t if i < 0 else t[:i]
        return s, t + " Nothing has changed yet.", f, [dict(label=f"Aim for {B.low(label(g))}", action={"type": "goal", "goal": g, "goal2": h})], plan
    s.update(goal=g, goal2=h, goal_pair=None); st = strategy(s)
    if g not in MONEY: s["payback"] = False
    new = replan(s); f = {}; off = []; t = f"Your main goal is now {B.low(label(g))}" + (f", with {B.low(label(h))} second. " if h else ". ")
    if not new["picks"]: return s, t + "Nobody fits it within your limits, so there's no plan to show.", f, [], new
    d = B.compare(plan, new); same = not (d["added"] or d["removed"] or d["changed"]); a0, b0 = plan["totals"], new["totals"]
    f.update(ov=F(num(a0["expected_views"]), "model"), nv=F(num(b0["expected_views"]), "model"), ol=F(num(_low(plan)), "model"), nl=F(num(_low(new)), "model"), of=F(pct(_fit(plan)), "data"), nf=F(pct(_fit(new)), "data"), oc=F(B.cpm(a0["spent"], a0["expected_views"]), "price"), nc=F(B.cpm(b0["spent"], b0["expected_views"]), "price"),
             i=F(B.count(len(d["added"]), "creator"), "calc"), o=F(B.count(len(d["removed"]), "creator"), "calc"), left=F(inr(b0["unspent"]), "calc"))
    if st != "views":
        t += WHY[st] + " " + ("It changes nothing here, because the same creators already come out on top." if same else ("{{o}} went out" + (" and {{i}} came in. " if d["added"] else ". ") if d["removed"] else "{{i}} came in. " if d["added"] else "The same people get different amounts. "))
        if not same: t += {"steady": "Their low forecasts add up to {{nl}} views, against {{ol}} before. In exchange I expect {{nv}} in total instead of {{ov}}." if _low(new) > _low(plan) else "Their low forecasts add up to {{nl}} views, against {{ol}} before, so this goal doesn't pay off on this brief.",
                            "fit": "About {{nf}} of what these creators post is on your topics, against {{of}} before. The price is fewer views: I expect {{nv}} instead of {{ov}}." if b0["expected_views"] < .99 * a0["expected_views"] else "About {{nf}} of what these creators post is on your topics, against {{of}} before, for about the same views, {{nv}}.",
                            "efficient": "A thousand views now cost {{nc}} instead of {{oc}}, and {{left}} stays unspent. I expect {{nv}} views in total, against {{ov}} before."}[st]
        if st == "steady" and not same and b0["low"] < a0["low"]: t += " The low end for the whole plan is no better, at {{pl}} against {{pw}}, because fewer creators share the risk." if b0["creators"] < a0["creators"] else " The low end for the whole plan is no better, at {{pl}} against {{pw}}."; f.update(pl=F(num(b0["low"]), "model"), pw=F(num(a0["low"]), "model"))
        x, fx = tested(st); t += " " + x if x and not same else ""; f.update(fx)
        if st == "steady" and not same and b0["low"] < .95 * a0["low"]: t += " On this brief I'd stay with the most views."
        if g == "trust": t += " Close topics are my stand-in for trust, because I can't measure trust itself."
        if g == "consideration": t += " That's a judgement about who will listen, not something I can measure."
        if g != "awareness": off.append(dict(label="Go back to most views", action={"type": "goal", "goal": "awareness"}))
    else:
        t += ("The creators stay the same. " if same else "I'm back to ranking by views for the money. ") + CANT.get(g, "")
        if same and g in MONEY + ("traffic",): t += " Until you can measure it, more views for the money is the best start."
        if not same: t += " I expect {{nv}} views, against {{ov}} before."
        if g in NEXT: t += " " + NEXT[g]
        if g in MONEY:
            if pays_at(s): t += " You've given me your profit and order rate, so I can go further and keep only the creators who pay back."; off.append(dict(label="Keep only creators who pay back", action={"type": "payback", "on": True}))
            else: s["asking"] = "rate" if s.get("profit") else "profit"; t += " How many orders do you usually get from a thousand views? With that I can plan around who pays back." if s.get("profit") else " What profit do you make on one order, after your costs? With that and your order rate, I can keep only the creators who pay for themselves."
    return s, t, f, off, new

def payback(a, s, plan, replan):
    """Drops everyone who costs more than the manager's own figures say they bring back. This is where a sales goal really changes the plan."""
    if not a.get("on"): s["payback"] = False; new = replan(s); return s, "Creators no longer have to pay back. I expect {{v}} views.", dict(v=F(num(new["totals"]["expected_views"]), "model")), [], new
    if not pays_at(s): s["asking"] = "rate" if s.get("profit") else "profit"; return s, "I need two of your own figures first: the profit on one order, and how many orders you get from a thousand views. " + ("What's the order rate?" if s.get("profit") else "What's the profit?"), {}, [], plan
    s["payback"] = True; new = replan(s); k = pays_at(s); f = dict(r=F(f"{s['rate']:.3g}", "you"), p=F(inr(s["profit"]), "you"), m=F(inr(1000 / k), "calc"), v=F(num(new["totals"]["expected_views"]), "model"), ov=F(num(plan["totals"]["expected_views"]), "model"), o=F(B.count(len(B.compare(plan, new)["removed"]), "creator"), "calc"), sp=F(inr(new["totals"]["spent"]), "price"), left=F(inr(new["totals"]["unspent"]), "calc"))
    if not new["picks"]:
        s["payback"] = False; best = max(B.DATA["creators"], key=lambda c: c["pred"]["avg"] / c["price"] if B.engine_fit(c, s["topics"]) >= .15 else 0); f["need"] = F(f"{1000 * plan['totals']['spent'] / max(1, plan['totals']['expected_views']) / s['profit']:.2g}", "calc")
        return s, "On your figures nobody pays back. A thousand views earn you {{m}}, and every creator who fits costs more than that. I wouldn't spend this budget for sales yet. The plan as a whole needs about {{need}} orders per thousand views, so fix that step first. I've left the plan as it was.", f, [dict(label="Where do buyers drop off?", action={"type": "diagnose"})], plan
    same = not B.compare(plan, new)["money_moved"]
    return s, ("Everyone in the plan already pays back on your figures, so nothing changes." if same else "A thousand views earn you {{m}}, at {{r}} orders and {{p}} profit each. I kept only creators who cost less than that. {{o}} went out, the plan spends {{sp}} and {{left}} stays with you. I expect {{v}} views, against {{ov}} before.") + (" That's too few people for a real campaign, so I'd work on the order rate first, or test with this one before spending more." if len(new["picks"]) < new["brief"]["min_creators"] and not same else "") + " This rests on your order rate, not on a sales forecast.", f, [] if same else [dict(label="Put everyone back", action={"type": "payback", "on": False})], new

def whole(x): return B.plainnum(x)
def up(x): return math.ceil(round(x, 6))
def rate_of(s):
    """Orders per view from the manager's own figures: both steps if known, otherwise the overall rate."""
    return s["ctr"] * s["cvr"] if s.get("ctr") and s.get("cvr") else s["rate"] / 1000 if s.get("rate") else None
def economics(V=None, c=None, q=None, a=1.0, aov=None, m=None, target=None, orders=None, fees=0.0, other=0.0, roi=None):
    """Plain campaign arithmetic. Anything that can't be worked out from what was given is None, never a guess."""
    k = c * q if c is not None and q is not None else None; o = {}; div = lambda x, y: x / y if x is not None and y else None
    o["orders"] = V * k if V is not None and k is not None else None; o["extra_orders"] = o["orders"] * a if o["orders"] is not None else None
    o["need_orders"] = up(target / aov) if target and aov else up(orders) if orders else None
    o["need_views"] = up(o["need_orders"] / (k * a)) if o["need_orders"] and k and a else None
    cost = fees + other; o["break_even_orders"] = up(cost / m) if m and cost else None
    G = o["extra_orders"] * m if o["extra_orders"] is not None and m is not None else o["need_orders"] * m if V is None and o["need_orders"] and m is not None else None; o["contribution"] = G
    o["roi"] = div(G - cost, cost) if G is not None else None; o["roas"] = div(o["extra_orders"] * aov if o["extra_orders"] is not None and aov else None, cost); o["cac"] = div(cost, o["extra_orders"])
    o["break_even_fee"] = max(0, G - other) if G is not None else None; o["max_fee"] = max(0, G / (1 + roi) - other) if G is not None and roi is not None and roi > -1 else None
    return o
def ok_num(x, lo, hi): return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and lo <= x <= hi
def sig(x): return f"{x:.3g}" if x < 100 else whole(x)
def target(a, s, plan):
    for k, lo, hi in (("target", 1, 1e11), ("target_orders", 1, 1e9), ("aov", 1, 1e7), ("extra", 0, 1)):
        if ok_num(a.get(k), lo, hi): s[k] = float(a[k]); s.update({"target": {"target_orders": None}, "target_orders": {"target": None}}.get(k, {}))
    if (s.get("target") or s.get("target_orders")) and not s.get("goal"): s["goal"] = "sales"; plan = B.plan_of(s)
    f = {}; T = plan["totals"]; same = lambda t, off=(): (s, t, f, list(off), plan)
    if not s.get("target") and not s.get("target_orders"): return same("Got it, I'll use that. What sales figure are you aiming for? For example, \"I want ₹5 lakh in sales\".".replace("₹5 lakh", "{{eg}}") if f.update(eg=F("₹5 lakh", "calc")) is None else "")
    if s.get("target"): f["tg"] = F(inr(s["target"]), "you")
    if s.get("target") and not s.get("aov"): s["asking"] = "aov"; return same("I can turn {{tg}} of sales into the views you'd need, using only your own numbers. What does a customer pay for one order, on average?")
    e = economics(target=s.get("target"), aov=s.get("aov"), orders=s.get("target_orders")); need = e["need_orders"]; f.update(n=F(whole(need), "calc" if s.get("target") else "you"), ao=F(inr(s["aov"]), "you") if s.get("aov") else F("", "calc"))
    lead = "{{tg}} in sales is {{n}} orders at {{ao}} each. " if s.get("target") else "You're aiming for {{n}} orders. "; k = rate_of(s)
    if not k: s["asking"] = "rate"; return same(lead + "How many orders do you usually get from a thousand views? Your last campaign's views, clicks and orders work too. I won't assume a typical rate.")
    x = s.get("extra"); x = 1.0 if x is None else x
    if not x: return same(lead + "But if every buyer would have bought anyway, no number of views reaches the target.")
    nv = up(need / (k * x)); v = T["expected_views"]; got = v * k * x; r = nv / max(1, v)
    f.update(k=F(sig(k * 1000), "you" if not (s.get("ctr") and s.get("cvr")) else "calc"), nv=F(num(nv), "calc"), v=F(num(v), "model"), sh=F(pct(v / nv), "calc"), got=F(whole(B.about(got)) if got >= 1 else "less than one", "calc"), gl=F(whole(B.about(T["low"] * k * x)), "calc"), gh=F(whole(B.about(T["high"] * k * x)), "calc"), nk=F(f"{need / max(1, v * x) * 1000:.2g}", "calc"))
    rows = [("Your target", [f["tg"] if s.get("target") else F(whole(need) + " orders", "you")])] + ([("One order brings in", [f["ao"]])] if s.get("aov") else []) + [("Orders needed", [f["n"]])]
    if s.get("ctr") and s.get("cvr"): rows += [("Viewers who click", [F(pct(s["ctr"]), "you")]), ("Clickers who buy", [F(pct(s["cvr"]), "you")])]
    rows += [("Orders per thousand views", [f["k"]])] + ([("Buyers who wouldn't have bought anyway", [F(pct(x), "you")])] if s.get("extra") is not None else []) + [("Views needed", [F(whole(nv), "calc")]), ("This plan expects", [f["v"], dict(t=" views")])]
    if s.get("profit"):
        g = need * s["profit"]; rows.append(("Most the whole campaign can cost at that target", [F(inr(g), "calc")]))
    f["_card"] = dict(kind="proof", rows=rows, note="Worked out from your own figures. It isn't a sales forecast." + ("" if s.get("extra") is not None else " It counts every buyer as extra. If some would have bought anyway, you need more views. Tell me the share and I'll adjust it."))
    t = lead + "At {{k}} orders per thousand views, that takes about {{nv}} views. "
    if not plan["picks"]: return same(t + "There's no plan yet to compare that with.")
    if r <= 1: t += "This plan expects {{v}}, which would be about {{got}} orders. So the target is within reach, though at the low end you'd get {{gl}}."
    else: t += "This plan expects {{v}}, or {{sh}} of that, which would be about {{got}} orders and anywhere from {{gl}} to {{gh}}. " + ("I wouldn't try to close that gap with budget. To reach it with this plan, you'd need {{nk}} orders per thousand views." if r > 1.5 else "It's close enough that a better page or offer could close the gap.")
    return same(t, [dict(label="Where do buyers drop off?", action={"type": "diagnose"}), dict(label="Compare budgets", action={"type": "budgets"})])

def _one_in(x): return f"one in {whole(B.about(1 / x))}" if x and x < .5 else pct(x)
def diagnose(a, s, plan):
    """Where buyers may be dropping off, from the manager's own counts. Causes are offered as things to check, never as findings."""
    new = {k: v for k, v in (a.get("seen") or {}).items() if k in ("views", "clicks", "orders", "carts") and ok_num(v, 0, 1e12)}
    seen = {**({} if "views" in new and len(new) > 1 else s.get("seen") or {}), **new}; f = {}; off = []
    same = lambda t: (s, t, f, off, plan)
    if a.get("clash"): return same(f"You've given me two different numbers for {B.join(a['clash'])}. Which one is right, and are they from the same campaign?")
    V, C, O = (seen.get(k) for k in ("views", "clicks", "orders"))
    if V is not None and C is not None and C > V or C is not None and O is not None and O > C or C is None and V is not None and O is not None and O > V:
        return same("Those numbers don't fit together, because each step should be smaller than the one before. Are views, clicks and orders all from the same campaign and the same dates?")
    if a.get("margin") and not new: s["asking"] = "profit"; return same("Then more sales may not help, so check whether each order makes enough before buying more views. What profit do you make on one order, after your costs?")
    s["seen"] = seen
    if C is None and not (V and O is not None):
        if V is None and O is None: s["asking"] = None; return same("There are three places to lose a buyer. They watch but don't click, which points at the message or the offer. They click but don't buy, which points at the page, the price or the checkout. Or they buy, and the order earns too little. Tell me the views, clicks and orders from your last campaign, and I'll show you which step loses the most.")
        s["asking"] = "clicks"; return same("I can't tell yet which step is losing people. How many of them clicked through to your site or product page?")
    f.update(V=F(num(V) if V else "", "you"), C=F(whole(C) if C is not None else "", "you"), O=F(whole(O) if O is not None else "", "you")); rows = []
    if C is None:
        if V: s["rate"] = O / V * 1000 or None; f["k"] = F(sig(O / V * 1000), "calc"); s["asking"] = "clicks"
        return same("That's {{k}} orders per thousand views. To see where the others drop off, I need one more number: how many of them clicked through to your site or product page?")
    ctr = C / V if V else None; cvr = O / C if C and O is not None else None
    if ctr is not None: f["ct"] = F(pct(ctr), "calc"); f["nc"] = F(whole(V - C), "calc"); rows.append(("Watched, then clicked", [f["ct"], dict(t=", or "), F(_one_in(ctr), "calc")] if ctr else [f["ct"]]))
    if cvr is not None: f["cv"] = F(pct(cvr), "calc"); f["no"] = F(whole(C - O), "calc"); rows.append(("Clicked, then ordered", [f["cv"], dict(t=", or "), F(_one_in(cvr), "calc")] if cvr else [f["cv"]]))
    if ctr and cvr is not None: s["ctr"], s["cvr"] = ctr, cvr or None; s["rate"] = (ctr * cvr * 1000) or None; f["k"] = F(sig(ctr * cvr * 1000), "calc"); rows.append(("Orders per thousand views", [f["k"]]))
    t = ("{{ct}} of viewers clicked" if ctr is not None else "{{C}} people clicked") + (", and {{cv}} of those ordered. " if cvr is not None else ". ")
    if O is None: s["asking"] = None; return same(t + "How many of them ordered? With that I can compare the two steps.")
    if C < 30: t += "Almost nobody reached your page, so I'd look at the post first: is the product clear early on, is there a reason to click, and does the link work?"; rows.append(("Check first", [dict(t="The link, the call to action, and whether the product shows early in the video.")]))
    elif O == 0: t += "{{C}} visits and no orders is worth checking at once. I'd place a test order myself, then look at the price, the delivery cost and the checkout."; rows.append(("Check first", [dict(t="That an order can be placed at all, and that orders are being counted.")]))
    else: t += "I'd start with the page, because {{no}} people were interested enough to click and still left. Check that the price, the delivery cost and the offer match what the creator said."; rows.append(("Check first", [dict(t="The product page: price, delivery cost, reviews, and whether it matches the video.")]))
    if O: rows.append(("Then check", [dict(t="The video's message and call to action. Twice the clicks would help just as much as twice the orders per click.")]))
    few = 0 < O < 30
    if few: t += " {{O}} orders is a small number to judge from, so treat these rates as rough."
    t += " More views won't fix either step. I'd change one thing and try it with a single post before spending the full budget." if s.get("goal") in MONEY + ("traffic", None) else " I'd test a change with one post before spending the full budget."
    f["_card"] = dict(kind="proof", rows=rows, note="These are things to check, not proven causes. I can't call either rate low without your own earlier campaigns to compare with.")
    if s.get("rate"): off.append(dict(label="What would this plan bring at that rate?", action={"type": "atrate"}))
    return same(t)
def at_rate(s, plan):
    k = rate_of(s); T = plan["totals"]
    if not k or not plan["picks"]: return s, "I need your views and orders from an earlier campaign for that.", {}, [], plan
    f = dict(k=F(sig(k * 1000), "calc" if s.get("seen") else "you"), v=F(num(T["expected_views"]), "model"), o=F(whole(B.about(T["expected_views"] * k)), "calc"), l=F(whole(B.about(T["low"] * k)), "calc"), h=F(whole(B.about(T["high"] * k)), "calc"), sp=F(inr(T["spent"]), "price"), per=F(inr(B.about(T["spent"] / max(1e-9, T["expected_views"] * k))), "calc"))
    if not s.get("profit"): s["asking"] = "profit"
    return s, "At {{k}} orders per thousand views, this plan's {{v}} views would bring about {{o}} orders, anywhere from {{l}} to {{h}}. At {{sp}} in fees, that's about {{per}} spent for each order. " + ("" if s.get("profit") else "What profit do you make on one order? Then I can say whether that's worth it."), f, [dict(label="Will it pay for itself?", action={"type": "worth"})] if s.get("profit") else [], plan

# ---------- the Business section: the same sums as in chat, laid out with a box for each figure ----------
FIELDS = {"target": (("target", "Sales you want", "₹5 lakh"), ("aov", "What one order brings in", "₹500"), ("rate", "Orders per 1,000 views", "2")), "pay": (("profit", "Profit on one order", "₹150"), ("rate", "Orders per 1,000 views", "2")), "leak": (("views", "Views", "1,00,000"), ("clicks", "Clicks to your page", "500"), ("orders", "Orders", "5"))}
LIMITS = {"target": (1, 1e11), "target_orders": (1, 1e9), "aov": (1, 1e7), "rate": (.001, 1000), "profit": (1, 1e7), "views": (0, 1e12), "clicks": (0, 1e12), "orders": (0, 1e12)}
def figures(a, s, plan):
    """Figures typed into the boxes of one Business card. An emptied box is forgotten. One bad figure leaves everything as it was."""
    from core.fmt import money
    g = a.get("group"); got = a.get("values") or {}; same = lambda t: (s, t, {}, [], plan); new = {}
    if g not in FIELDS: return same("I don't know those figures.")
    for k, name, _ in FIELDS[g]:
        t = str(got.get(k) or "").strip()[:40]; key = "target_orders" if k == "target" and re.search(r"order|unit", t, re.I) else k; v = money(t, bare=0) if t else None
        if t and (v is None or "-" in t or not ok_num(v, *LIMITS[key])): return same(f"I can't use what's in \"{name}\". Please give it as a plain number.")
        new[key] = v
    if g == "leak":
        s["seen"] = None; seen = {k: v for k, v in new.items() if v is not None}
        if not seen: s.update(ctr=None, cvr=None); return same("I've cleared those figures.")
        before = {k: s.get(k) for k in ("rate", "ctr", "cvr")}; r = diagnose({"seen": seen}, s, plan); r[0]["asking"] = None
        if not r[0].get("seen"): r[0].update(before)
        return r
    if "rate" in new and (new["rate"] is None or not s.get("rate") or abs(new["rate"] - float(sig(s["rate"]).replace(",", ""))) > 1e-9): s.update(rate=new["rate"], ctr=None, cvr=None, seen=None)
    new.pop("rate", None)
    if g == "target": s.update(target=new.get("target"), target_orders=new.get("target_orders"), aov=new.get("aov"))
    else: s["profit"] = new["profit"]
    if s.get("payback") and not pays_at(s): s["payback"] = False
    plan = B.plan_of(s)
    if g == "target": r = target({}, s, plan) if s.get("target") or s.get("target_orders") else (s, "Add the sales you want and I'll work out the views it would take.", {}, [], plan)
    else: r = B.act({"type": "worth"}, s, plan)
    r[0]["asking"] = None; return r
def business(s, plan):
    """What the three Business cards show. Anything that needs a figure the manager hasn't given is left out, never filled in."""
    T, P = plan["totals"], plan["picks"]; v = T["expected_views"]; k = rate_of(s); seen = s.get("seen") or {}; x = 1.0 if s.get("extra") is None else s["extra"]
    val = dict(target=inr(s["target"]) if s.get("target") else whole(s["target_orders"]) + " orders" if s.get("target_orders") else "", aov=inr(s["aov"]) if s.get("aov") else "", rate=sig(s["rate"]) if s.get("rate") else "", profit=inr(s["profit"]) if s.get("profit") else "", **{i: whole(seen[i]) if i in seen else "" for i in ("views", "clicks", "orders")})
    box = lambda g: [dict(id=i, label=n, eg=e, value=val[i]) for i, n, e in FIELDS[g]]; big = lambda n, t, src, kind="": dict(label=n, fig=F(t, src), kind=kind); out = {}
    o, say, share = [], "Add your figures and I'll work out the orders and views it would take.", None
    e = economics(target=s.get("target"), aov=s.get("aov"), orders=s.get("target_orders"))["need_orders"]
    if e:
        o.append(big("Orders needed", whole(e), "calc" if s.get("target") else "you")); say = "Add your orders per 1,000 views to see how many views that takes."
        if k and x and P:
            nv = up(e / (k * x)); share = min(1, v / nv); o += [big("Views needed", num(nv), "calc"), big("This plan expects", num(v), "model", "view")]; say = "This plan's expected views would be enough, if your order rate holds." if v >= nv else "This plan's expected views fall short. I'd raise the order rate before the budget." if nv > 1.5 * v else "It's close. A better page or offer could close the gap."
    elif s.get("target"): say = "Add what one order brings in, so I can turn sales into orders."
    out["target"] = dict(big=o, say=say, share=share, share_text=F(pct(v / nv), "calc") if share is not None else None, boxes=box("target"))
    o, say, over = [], "Add your profit on one order to see how many orders would cover this plan.", False
    if s.get("profit") and P:
        need = math.ceil(T["spent"] / s["profit"]); o.append(big("Orders to cover the cost", whole(need), "calc")); say = "Add your orders per 1,000 views to see whether the plan gets there."
        if s.get("rate"):
            q = s["rate"] / 1000; gap = v * q * s["profit"] - T["spent"]; o += [big("Orders at your rate", whole(B.about(v * q)), "calc"), big("Left over" if gap >= 0 else "Short by", inr(B.about(abs(gap))), "calc", "good" if gap >= 0 else "bad")]; over = any(r["price_per_post"] > B.fair(r, s) for r in P)
            say = "At your order rate, this plan covers its cost." if gap >= 0 else "At your order rate, this plan costs more than it brings back."
    out["pay"] = dict(big=o, say=say, boxes=box("pay"), keep=over and not s.get("payback"), kept=bool(s.get("payback")))
    V, C, O = (seen.get(i) for i in ("views", "clicks", "orders")); o, say = [], "Add the numbers from your last campaign to see which step loses the most people."
    if V and C is not None: o.append(big("Viewers who clicked", pct(C / V), "calc"))
    if C and O is not None: o.append(big("Clickers who ordered", pct(O / C), "calc"))
    if len(o) == 2: say = ("Check the post and its link first. Almost nobody reached your page." if C < 30 else "Check the page first: price, delivery cost and whether it matches the video. " + ("Nobody who clicked went on to order." if not O else "Most people who clicked left without ordering." if O < C / 2 else "")).strip() + " It's a place to look, not a proven cause."
    elif seen: say = "Add all three numbers and I can compare the two steps."
    out["leak"] = dict(big=o, say=say, boxes=box("leak"), steps=[dict(name=n, fig=F(whole(seen[i]), "you")) for i, n in (("views", "Watched"), ("clicks", "Clicked"), ("orders", "Ordered"))] if len(o) == 2 else [])
    return out

# ---------- what each post is for ----------
ROLES = {"discover": "Get noticed", "understand": "Explain the product", "buy": "Ask for the order"}
def roles(r, s):
    """One job for each of a creator's posts. This is a suggestion about content. It doesn't come from the model and moves no money."""
    g, _ = goal_of(s); close = r["fit"] >= .6; n = r["posts"]; L = ["understand" if close and g in ("consideration", "trust") else "discover"]
    if n > 1: L.append("buy" if n == 2 and g in MONEY + ("traffic",) else "understand")
    if n > 2: L.append("buy" if g in MONEY + ("traffic",) or close and g not in ("awareness", "launch") else "understand" if g != "awareness" else "discover")
    return L
def role_split(s, plan):
    o = {k: [0, 0] for k in ROLES}
    for r in plan["picks"]:
        for k in roles(r, s): o[k][0] += 1; o[k][1] += r["price_per_post"]
    return [dict(id=k, name=ROLES[k], posts=F(B.count(n, "post"), "calc"), money=F(inr(m), "price"), amount=m) for k, (n, m) in o.items() if n]

# ---------- creator brief ----------
LINES = {  # hook, message, call to action. Written by us as editorial suggestions, never as something a creator is known to do well
 "discover": ("Open on a moment {aud} will recognise, and show {prod} in the first few seconds.", "This is {prod}, and this is who it's for. One idea only.", "Say the name out loud and put it on screen, so people remember it."),
 "understand": ("Start with the question {aud} actually ask about {kind}, then answer it with {prod} in hand.", "What {prod} does and how to use it, shown rather than listed.", "Ask people to put their questions in the comments."),
 "buy": ("Start with the problem {prod} solves, and say what it costs early on.", "Why to try {prod} now, using only an offer you've approved.", "Send people to one link or code that belongs to this creator.")}
WATCH = {"awareness": "Views after seven days, against this creator's own mark.", "sales": "Orders from this creator's own link or code.", "profit": "Orders from this creator's own link or code, against the fee.", "acquisition": "First-time orders from this creator's own link or code.", "traffic": "Visits from this creator's own link.", "engagement": "Comments and shares, counted after seven days.", "consideration": "Questions in the comments, and views after seven days.", "trust": "What people say in the comments, and views after seven days.", "retention": "Orders from past customers who used this creator's code."}
def article(x): return x if x.split()[0].lower() in ("our", "your", "the", "a", "an", "my") else "your " + x
def brief(a, s, plan, write=None):
    P = plan["picks"]; same = lambda t, f=None, off=(): (s, t, f or {}, list(off), plan)
    if not P: return same("There's nobody in the plan to brief yet.")
    ids = [i for i in a.get("ids") or [] if i in B.BY] or ([s["last"]] if s.get("last") and a.get("them") else []); r = next((r for r in P if ids and r["id"] == ids[0]), None)
    if ids and not r: return same(f"{B.name(ids[0], s['topics'])} isn't in this plan, so there's nothing to brief them on.", {}, [dict(label="Why not them?", action={"type": "why_not", "who": ids[0]})])
    r = r or max(P, key=lambda r: r["amount"]); s["last"] = r["id"]; g, _ = goal_of(s); role = roles(r, s)[0]; nm = B.name(r["id"], s["topics"])
    topic = B.low(B.TOPIC.get(r.get("post_topic"), "your topic")); aud = s.get("audience") or "your customers"; prod = article(s.get("product") or "product"); x = dict(aud=aud, prod=prod, kind=topic)
    lines = [l.format(**x) for l in LINES[role]]; made = write(dict(product=s.get("product"), audience=s.get("audience"), topic=topic, job=ROLES[role], goal=label(g), avoid=[B.RISK[k] for k in s["avoid"]])) if write else None
    if made: lines = made
    rec = B.BY[r["id"]]["topic_record"].get(r.get("post_topic")); tags = B.asked_tags(r); L = roles(r, s)
    rows = [("Goal", [dict(t=label(g) + ". This post's job: " + B.low(ROLES[role]) + ".")]), ("Make", [F(B.count(r["posts"], "video"), "calc"), dict(t=f" about {topic}, for "), F(inr(r["amount"]), "price"), dict(t=" in all." + (" Only this trial post for now." if r["held"] else ""))]),
            ("Opening", [dict(t=lines[0])]), ("Message", [dict(t=lines[1])]), ("Call to action", [dict(t=lines[2])])]
    if len(L) > 1: rows.append(("Later posts", [dict(t="Then " + ", then ".join(B.low(ROLES[k]) for k in L[1:]) + ".")]))
    if tags: rows.append(("Hashtags", [dict(t=", ".join("#" + t["tag"] for t in tags))]))
    rows += [("Must include", [dict(t="A clear \"paid partnership\" label. Product facts you've approved in writing. I don't have any yet, so add them here.")]),
             ("Never", [dict(t=("Nothing about " + B.join(B.low(B.RISK[k]) for k in s["avoid"]) + ". " if s["avoid"] else "") + "No promises about results, and no comparison with another brand.")]),
             ("Measure", [dict(t=WATCH.get(g, WATCH["awareness"]))]), ("Stop if", B.row(r, s)["stop"])]
    if rec and rec["times"] >= 1.1: rows.insert(2, ("Why this topic", [dict(t=f"Their posts about {topic} got "), F(f"{rec['times']:.1f} times", "data"), dict(t=" their usual views, over "), F(B.count(rec["posts"], "post"), "data"), dict(t=".")]))
    who = "The opening, message and call to action were drafted by the language model" if made else "The opening, message and call to action are our own suggestions"
    f = dict(_card=dict(kind="brief", title=f"Brief for {nm}", rows=rows, note=who + ", not predictions. Have someone at your brand check the wording before it goes out. I don't contact creators."))
    rest = [q for q in P if q["id"] != r["id"]][:2]
    return same(f"Here's a brief for {nm}. Change anything you like before you send it.", f, [dict(label=f"Brief for {B.name(q['id'], s['topics'])}", action={"type": "brief", "ids": [q["id"]]}) for q in rest])

# ---------- experiments and results the manager reports ----------
def experiment(s, plan):
    P = plan["picks"]
    if not P: return s, "There's nobody in the plan to test with yet.", {}, [], plan
    pil = next((r for r in P if r["held"]), None); two = sorted((r for r in P if r["decision"] != "pilot"), key=lambda r: (r["price_per_post"], -r["fit"]))[:2]; r = pil or two[0]; nm = lambda q: B.name(q["id"], s["topics"])
    f = dict(c=F(inr(r["price_per_post"]), "price"), lo=F(num(r["per_post"]["low"]), "model"), d=F(r["checkpoint"]["day"], "calc"), h=F(inr(r["held"]), "price")); g, _ = goal_of(s)
    rows = [("Question", [dict(t=f"Are {nm(r)}'s views real enough to pay for more?" if pil else f"Does one paid post from {nm(r)} do as well as their ordinary ones?")]), ("Try", render("One post, for {{c}}.", f)), ("Look at", render("Views after {{d}} days.", f)), ("Go on if", render("It reaches {{lo}} views, the low end of their forecast.", f)), ("If not", render("Keep the {{h}} I'm holding and give it to the next creator in line." if pil else "Don't book their next post.", f))]
    if len(two) > 1: f["tc"] = F(inr(sum(q["price_per_post"] for q in two)), "price"); rows.append(("A second test", render(f"Give {nm(two[0])} and {nm(two[1])} different openings, one that shows a problem and one that shows the product, for {{{{tc}}}} together. It's a hint, not proof, because the creators differ too.", f)))
    f["_card"] = dict(kind="proof", rows=rows, note="You decide at the checkpoint. Nothing is released or paid on its own.")
    return s, f"I'd start with {nm(r)}, before most of the money is committed. Tell me the result when it's in, like \"creator {int(r['id'][1:])} got {{{{eg}}}} views\", and I'll say whether to go on.", {**f, "eg": F(num(r["per_post"]["mid"]), "model")}, [], plan
def observed(a, s, plan):
    """A result the manager types in. It leads to a recommendation only. It changes no forecast, releases no money and trains nothing."""
    r = next((r for r in plan["picks"] if r["id"] == a.get("id")), None); v = a.get("views")
    if not r: return s, "That creator isn't in this plan, so I have no mark to compare it with.", {}, [], plan
    if not ok_num(v, 0, 1e10): return s, "I need the number of views that post has, as a plain number.", {}, [], plan
    s["results"] = {**(s.get("results") or {}), r["id"]: float(v)}; p = r["per_post"]; nm = B.name(r["id"], s["topics"]); more = r["posts"] - 1 or (r["held"] and 1)
    f = dict(v=F(num(v), "you"), lo=F(num(p["low"]), "model"), hi=F(num(p["high"]), "model"), mid=F(num(p["mid"]), "model"), h=F(inr(r["held"]), "price"), d=F(r["checkpoint"]["day"], "calc"))
    t = f"{nm} got {{{{v}}}} views. " + ("That's below their mark of {{lo}}, so I'd " + ("keep the {{h}} on hold and look at the next creator in line." if r["held"] else "stop there and not book the next post." if more else "not book them again.") if v < p["low"] else "That's above their mark of {{lo}}" + (", and even above the {{hi}} I thought possible. Don't count on it happening twice. " if v > p["high"] else ". ") + ("I'd release the {{h}} and book the second post." if r["held"] else "I'd go ahead with the next post." if more else "They'd be worth booking again."))
    return s, t + " This only counts if the post has been up for {{d}} full days. It's your figure, and I haven't changed the plan. That's your decision.", f, [], plan

# ---------- what I know about the business ----------
def facts(s):
    g, how = goal_of(s); o = []; add = lambda k, t, v=None, src="you": o.append(dict(id=k, name=t, text=[F(v, src)] if v is not None else []))
    if how == "you": o.append(dict(id="goal", name="Goal", text=[dict(t=label(g) + (f", then {B.low(label(s['goal2']))}" if s.get("goal2") else ""))]))
    if s.get("stage"): o.append(dict(id="stage", name="Stage", text=[dict(t=STAGES[s["stage"]])]))
    if s.get("target"): add("target", "Sales target", inr(s["target"]))
    if s.get("target_orders"): add("target", "Order target", whole(s["target_orders"]))
    if s.get("aov"): add("aov", "One order brings in", inr(s["aov"]))
    if s.get("profit"): add("profit", "Profit on one order", inr(s["profit"]))
    if s.get("ctr"): add("ctr", "Viewers who click", pct(s["ctr"]), "calc" if s.get("seen") else "you")
    if s.get("cvr"): add("cvr", "Clickers who buy", pct(s["cvr"]), "calc" if s.get("seen") else "you")
    if s.get("rate"): add("rate", "Orders per thousand views", sig(s["rate"]), "calc" if s.get("seen") else "you")
    for i, v in (s.get("results") or {}).items(): add("r" + i, B.name(i, s["topics"]) + " got", num(v) + " views")
    return o
BUSINESS = dict(goal=None, goal2=None, goal_pair=None, stage=None, target=None, target_orders=None, aov=None, ctr=None, cvr=None, extra=None, seen=None, payback=False, results=None)
def forget(s, plan, replan):
    s.update(BUSINESS, profit=None, rate=None, asking=None); new = replan(s)
    return s, "Done. I've forgotten your goal, your stage and every business figure. Your product, budget and creator choices stay." + (" The plan is back to aiming for the most views." if B.compare(plan, new)["money_moved"] else ""), {}, [], new
def known(s, plan):
    L = facts(s)
    if not L: return s, "Only what you're launching and your budget. If you tell me your goal, or what an order is worth to you, I can plan around it.", {}, [], plan
    return s, "Here's what you've told me about the business. It stays in this browser with the plan, and I use it only for this plan.", dict(_card=dict(kind="proof", rows=[(x["name"], x["text"]) for x in L], note="I don't learn from it, and nobody else sees it.")), [dict(label="Forget all of it", action={"type": "forget"})], plan
STAGE_SAY = {"prelaunch": "Before launch there's nothing to buy yet, so views and name recognition come first.", "early": "At this stage most people haven't heard of you, so being seen comes before selling.", "growth": "You have some demand already, so it's worth giving each creator a link and learning who brings orders.", "established": "People already know you, so a clear reason to buy now matters more than being seen again.", "turnaround": "With sales under pressure, I'd avoid big gambles and find out where buyers drop off before spending more."}
def set_stage(a, s, plan, replan):
    if a.get("stage") not in STAGES: return s, "I didn't catch that. Are you not launched yet, just starting, growing, or well known?", {}, [dict(label=v, action={"type": "stage", "stage": k}) for k, v in STAGES.items()], plan
    s["stage"] = a["stage"]; new = replan(s); t = STAGE_SAY[s["stage"]]; off = []
    if s.get("goal"): t += f" Your goal stays {B.low(label(s['goal']))}, as you told me."
    elif B.compare(plan, new)["money_moved"]: t += " So until you name a goal, I'm aiming for steady views, and the plan has changed to match."; off = [dict(label="Aim for most views instead", action={"type": "goal", "goal": "awareness"})]
    if s["stage"] in ("turnaround", "growth"): off.append(dict(label="Where do buyers drop off?", action={"type": "diagnose"}))
    return s, t, {}, off, new

def aim(s, plan):
    g, how = goal_of(s); return s, f"{label(g)}. That means the plan should {GOALS[g][1]}." + (f" {label(s['goal2'])} comes second." if s.get("goal2") else "") + {"you": "", "assumed": " I assumed that, because you haven't named a goal. Tell me if it's something else.", "stage": " I assumed that, because you said sales are under pressure."}[how] + " " + (WHY[strategy(s)] or "I rank creators by planned views for the money."), {}, [], plan
def focus(s, plan):
    """The strip at the top of the plan: what I'm aiming for, whether that's been said or assumed, and what else I could aim for."""
    g, how = goal_of(s); note = {"you": "", "assumed": "assumed, as you haven't named a goal", "stage": "assumed, because sales are under pressure"}[how]
    main = ("awareness", "reliable_visibility", "efficient_exposure", "trust", "sales")
    return dict(id=g, label=label(g), second=label(s["goal2"]) if s.get("goal2") else None, note=note, aim=GOALS[g][1], stage=STAGES.get(s.get("stage")), payback=bool(s.get("payback") and pays_at(s)), pair=[dict(id=x, label=label(x)) for x in s.get("goal_pair") or []],
        options=[dict(id=x, label=label(x), on=x == g) for x in dict.fromkeys((*main, g))], stages=[dict(id=k, label=v, on=k == s.get("stage")) for k, v in STAGES.items()], roles=role_split(s, plan), known=facts(s))

# ---------- the memo ----------
_WE = [(r"\bI'm\b", "we're"), (r"\bI'(d|ll|ve)\b", r"we'\1"), (r"\bI\b", "we"), (r"\b[Yy]ou're\b", "we're"), (r"\byou\b", "we"), (r"\b[Yy]our\b", "our"), (r"\bme\b", "us")]
def we(segs):
    """The same sentences in the company's voice, because the manager is the one who sends the memo."""
    out, start = [], True
    for g in segs:
        if "t" in g:
            t = g["t"]
            for rx, to in _WE: t = re.sub(rx, to, t)
            t = re.sub(r"(^|[.!?:] )(we|our)\b", lambda m: m[1] + m[2].capitalize() if m[1] or start else m[0], t); g = {**g, "t": t}
        out.append(g); start = g.get("t", "").endswith((": ", ". "))
    return out
def memo(s, plan, approval=None):
    """One page for a CEO or CFO, built from the same plan object that's on screen. No figure is retyped and no model rewrites it."""
    T = plan["totals"]; P = plan["picks"]; g, how = goal_of(s); mark = B.approval(plan); signed = bool(approval) and approval == mark; f = dict(b=F(inr(T["budget"]), "you"), sp=F(inr(T["spent"]), "price"), h=F(inr(T["held"]), "price"), u=F(inr(T["unspent"]), "calc"), n=F(B.count(len(P), "creator"), "calc"), ps=F(B.count(T["posts"], "post"), "calc"), v=F(num(T["expected_views"]), "model"), lo=F(num(T["low"]), "model"), hi=F(num(T["high"]), "model"), c=F(B.cpm(T["spent"], T["expected_views"]), "price"))
    R = lambda t, x=None: render(t, {**f, **(x or {})}); top = sorted(P, key=lambda r: -r["amount"]); S = []; add = lambda h, *L: S.append(dict(title=h, lines=[we(x) for x in L if x]))
    add("Decision", R(("Approved: " if signed else "For approval: ") + "spend {{sp}} on {{n}} and {{ps}}." + (" {{h}} is held until a trial post reports." if T["held"] else "") + (" {{u}} of the {{b}} budget stays unspent." if T["unspent"] else "")))
    add("Goal", [dict(t=f"{label(g)}: {GOALS[g][1]}." + (f" {label(s['goal2'])} comes second." if s.get("goal2") else "") + (" This goal was assumed, not stated." if how != "you" else "") + (f" Company stage: {B.low(STAGES[s['stage']])}." if s.get("stage") else ""))], B.reading(s), [dict(t="Measured by views seven days after each post. " + (CANT[g] if g in CANT and g != "awareness" else ""))])
    add("What to expect", R("About {{v}} views, at {{c}} per thousand. In tests on past plans, about eight in ten real totals landed in a range like {{lo}} to {{hi}}."))
    add("Why these creators", *[[dict(t=x["name"] + ": ")] + x["why"] for x in (B.row(r, s) for r in top[:3])])
    lo_ = B.left_out(s, plan)[:1]; add("Considered and rejected", *[[dict(t=x["name"] + ". ")] + x["text"] for x in lo_])
    fl = [r for r in P if r["audit"]["flags"]]
    add("Risks", *B.risks(s, plan)[:2], *[[dict(t=B.name(r["id"], s["topics"]) + ": ")] + tag(r["audit"]["flags"][0]["text"], "data") + [dict(t=" That's something to check, not an accusation, so they get one trial post.")] for r in fl[:1]])
    if s.get("profit"):
        w = B.worth(s, plan); add("Will it pay for itself?", render("".join(w[0]), w[1]), [dict(t="Based on the company's own figures. This is not a sales forecast.")])
    add("How we'll decide to go on", R("Book one post with each creator first. After seven days, stop with anyone below their own mark." + (" Release the {{h}} only if the trial post passes." if T["held"] else "")))
    add("Limits of this plan", [dict(t="Prices are simulated, not quotes. Forecasts come from our own model, trained on public TikTok posts, as if today were 13 January 2025. No post in that data is marked as an ad, so paid posts may do worse.")])
    return dict(title="Creator campaign: " + (s.get("product") or "investment memo"), status="Approved" if signed else "Draft, not approved", approved=signed, mark=mark[:8], data=B.META["version"], sections=S, total=dict(spent=T["spent"], held=T["held"], unspent=T["unspent"], budget=T["budget"]),
        table=[dict(name=B.name(r["id"], s["topics"]), posts=r["posts"], amount=inr(r["amount"]), held=inr(r["held"]) if r["held"] else "", views=num(r["expected_views"]), job=", then ".join(B.low(ROLES[k]) for k in dict.fromkeys(roles(r, s)))) for r in top], sums=dict(posts=T["posts"], amount=inr(T["spent"]), held=inr(T["held"]) if T["held"] else "", views=num(T["expected_views"])))
