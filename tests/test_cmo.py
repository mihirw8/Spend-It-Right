"""The marketing-chief features. Test numbers follow CMO-T01 to T20 in the blueprint. Figures typed in here are made up for the test."""
import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).parent))
import json, pytest
from test_app import C, B, U, llm, say, fmt, web, start, tell, ok, text, fake, GOAL, rested
from core import business as G, cmo
def act(r, **a): return C.post("/api/turn", json={"text": "x", "state": r["state"], "action": a}).json()
def ids(r): return [x["id"] for x in r["view"]["rows"]]
def cards(r): return {h: say.plain(x) for h, x in r["card"]["rows"]}

@pytest.mark.parametrize("t,g,h,ask", [("I want sales", "sales", None, False), ("i want people to know us", "awareness", None, False), ("For now, awareness matters more than sales", "awareness", "sales", False), ("more visibility than sales", "awareness", "sales", False),
    ("we have plenty of views now; sales are our main priority", "sales", None, False), ("we need sales and awareness", "sales", "awareness", True), ("humein sales chahiye", "sales", None, False), ("log hume jaane", "awareness", None, False), ("I want steady views", "reliable_visibility", None, False),
    ("i want cheap views", "efficient_exposure", None, False), ("build trust in our brand", "trust", None, False), ("we care less about awareness than sales", "sales", "awareness", False), ("increase profit", "profit", None, False), ("not sales, just awareness", "awareness", None, False)])
def test_T01_goal_in_the_managers_words(t, g, h, ask): assert G.new_goal(t) == (g, h, ask)
@pytest.mark.parametrize("t", ["will it bring sales?", "how can i get more views", "make it safer", "cut the budget to 6 lakh", "add more popular creators", "only skincare creators", "what if sales drop"])
def test_T01_questions_and_orders_are_not_goals(t): assert G.new_goal(t) is None
def test_T01_bare_brief_is_assumed_and_shown():
    f = start()["view"]["focus"]; assert f["id"] == "awareness" and "assumed" in f["note"]
    r = C.post("/api/turn", json={"text": "Launching a sunscreen for students, ₹10 lakh. We want sales and awareness"}).json(); assert "Which matters more" in r["view"]["question"]["text"] and r["state"]["goal"] is None
    n = act(r, **r["view"]["question"]["no"]["action"]); assert n["state"]["goal"] == "awareness" and n["state"]["goal2"] == "sales" and n["state"]["goal_pair"] is None
def test_T02_goal_changes_the_ranking_and_says_when_it_does_not():
    a = start(); r = tell(a, "I want steady views"); assert ids(r) != ids(a) and r["changes"] and "low forecasts add up to" in text(r); p, q = B.plan_of(a["state"]), B.plan_of(r["state"]); assert cmo._low(q) > cmo._low(p)
    r = tell(a, "build trust in our brand"); assert cmo._fit(B.plan_of(r["state"])) > cmo._fit(p) and "can't measure trust" in text(r)
    r = tell(a, "I want the cheapest views"); q = B.plan_of(r["state"]); assert q["totals"]["spent"] / q["totals"]["expected_views"] < p["totals"]["spent"] / p["totals"]["expected_views"]
    r = tell(a, "I want sales"); assert ids(r) == ids(a) and "creators stay the same" in text(r) and "no data" in text(r)
def test_T03_default_plan_is_unchanged():
    """Awareness, stated or assumed, is exactly the planner every published result was measured with."""
    s = start()["state"]; p = B.make_plan(B.DATA, {k: s[k] for k in ("budget", "topics", "avoid", "include", "exclude")}); k = lambda p: [(r["id"], r["posts"], r["amount"], r["held"]) for r in p["picks"]]
    assert k(p) == k(B.plan_of(s)) == k(B.plan_of({**s, "goal": "awareness"})) and p["totals"] == B.plan_of(s)["totals"] and p["totals"]["expected_views"] == 1762008
@pytest.mark.parametrize("st", list(B.STRATEGIES))
def test_T15_every_strategy_keeps_every_limit(st):
    s = start()["state"]
    for extra in ({}, {"max_price": 5e4}, {"max_mega": 0, "max_posts": 1}, {"budget": 3e5}):
        b = {**B.brief_of(s), **extra, "strategy": st}; p = B.make_plan(B.DATA, b); T = p["totals"]; assert abs(T["spent"] + T["held"] + T["unspent"] - b["budget"]) < 1 and T["unspent"] >= 0
        assert sum(r["price_per_post"] >= 3e5 for r in p["picks"]) <= b.get("max_mega", 2)
        for r in p["picks"]:
            c = B.BY[r["id"]]; assert r["amount"] + r["held"] <= .35 * b["budget"] + 1 and r["posts"] <= b.get("max_posts", 3) and r["price_per_post"] <= (b.get("max_price") or 1e9) and not any(c["risks"].get(k, 0) >= .1 for k in s["avoid"]) and (r["decision"] == "pilot") == (c["audit"]["status"] == "check")
    with pytest.raises(ValueError): B.make_plan(B.DATA, {**B.brief_of(s), "strategy": "magic"})
def test_T02_sales_goal_with_own_figures_keeps_only_creators_who_pay_back():
    a = tell(tell(tell(start(), "I want sales"), "₹300"), "2 orders per 1,000 views"); assert a["offers"][0]["label"] == "Keep only creators who pay back"
    b = act(a, **a["offers"][0]["action"]); assert b["state"]["payback"] and len(ids(b)) < len(ids(a)) and "not on a sales forecast" in text(b)
    assert all(r["per_post"]["avg"] * 2 / 1000 * 300 >= r["price_per_post"] for r in B.plan_of(b["state"])["picks"])
    poor = act({"state": {**a["state"], "profit": 1.0}}, type="payback", on=True); assert "nobody pays back" in text(poor) and ids(poor) == ids(a) and not poor["state"]["payback"]
def test_T04_stage_is_kept_and_a_stated_goal_wins():
    a = tell(start(), "we just launched"); assert a["state"]["stage"] == "early"; b = tell(a, "cut the budget to 8 lakh"); assert b["state"]["stage"] == "early"
    r = act(start(), type="stage", stage="turnaround"); assert r["view"]["focus"]["id"] == "reliable_visibility" and "assumed" in r["view"]["focus"]["note"]
    r = act(tell(start(), "I want sales"), type="stage", stage="turnaround"); assert r["view"]["focus"]["id"] == "sales"
def test_T05_every_post_has_one_job_and_the_money_adds_up():
    for g in cmo.GOALS:
        s = {**start()["state"], "goal": g}; p = B.plan_of(s); L = cmo.role_split(s, p); assert sum(x["amount"] for x in L) == p["totals"]["spent"] and sum(len(cmo.roles(r, s)) for r in p["picks"]) == p["totals"]["posts"]
def test_T06_budget_comparison_follows_the_goal():
    a = tell(start(), "I want steady views"); r = tell(a, "Compare budgets"); x = {c["budget"]: c for c in r["compare"]}; assert x[6e5]["views"] == B.plan_of({**a["state"], "budget": 6e5})["totals"]["expected_views"] and r["state"]["budget"] == 1e6
def test_T07_formulas():
    e = cmo.economics; x = e(c=.01, q=.03, a=.5, aov=500, m=200, target=5e5); assert x["need_orders"] == 1000 and x["need_views"] == 6_666_667 and x["contribution"] == 200_000 and x["break_even_fee"] == 200_000
    assert e(c=.01, q=.03, a=1, aov=500, target=5e5)["need_views"] == 3_333_334
    y = e(V=1_200_000, c=.01, q=.03, a=1, m=200, other=5000, roi=.5); assert y["contribution"] == pytest.approx(72000) and y["max_fee"] == pytest.approx(43000) and y["break_even_fee"] == pytest.approx(67000)
    z = e(V=1000, c=0, q=.1, a=1, m=0, aov=0, target=100); assert z["need_orders"] is None and z["need_views"] is None and z["cac"] is None and z["roas"] is None and z["break_even_orders"] is None and z["max_fee"] is None
def test_T07_sales_target_in_chat():
    a = tell(start(), "I want ₹5 lakh in sales"); assert a["state"]["budget"] == 1e6 and a["state"]["asking"] == "aov" and "only your own numbers" in text(a)
    a = tell(a, "₹500"); assert "1,000 orders" in text(a) and "won't assume" in text(a); a = tell(a, "1% click and 3% buy"); assert cards(a)["Views needed"] == "33,33,334" and a["state"]["budget"] == 1e6
    a = tell(a, "half would have bought anyway"); assert cards(a)["Views needed"] == "66,66,667" and a["state"]["budget"] == 1e6 and "isn't a sales forecast" in a["card"]["note"]
    r = C.post("/api/turn", json={"text": "We have ₹10 lakh for a face wash for college students and want ₹5 lakh in sales"}).json(); assert r["state"]["budget"] == 1e6 and r["state"]["target"] == 5e5 and r["state"]["goal"] == "sales"
def test_T08_diagnosis():
    a = start(); r = tell(a, "high views, low sales"); assert "Tell me the views, clicks and orders" in text(r) and "card" in r and not r["card"]
    r = tell(a, "Our reels got 100k views, 500 clicks, 5 orders"); c = cards(r); assert c["Watched, then clicked"].startswith("0.5%") and c["Clicked, then ordered"].startswith("1.0%") and "not proven" in r["card"]["note"] and "More views won't fix" in text(tell(tell(a, "I want sales"), "100k views, 500 clicks, 5 orders")); assert r["view"]["budget"] == a["view"]["budget"] and ids(r) == ids(a)
    assert "two different numbers" in text(tell(a, "we got 100k views, then 200k views, and 5 orders")) and "don't fit together" in text(tell(a, "100 views, 500 clicks, 5 orders")) and r["state"]["rate"] == pytest.approx(.05)
    assert "profit" in text(tell(a, "our margins are too low")) and "no orders" in text(tell(a, "50k views, 400 clicks, 0 orders")); assert tell(tell(a, "20k views and 10 orders"), "300")["state"]["ctr"] == .015
@pytest.mark.parametrize("q", ["Where do buyers drop off?", "I have a sales target", "Write a brief for the biggest bet", "what is each post for", "what should we test first? what can we learn", "what do you know about us"])
def test_suggested_messages_all_get_an_answer(q): assert "can't answer that" not in text(tell(start(), q))
def test_T09_brief():
    a = start(); r = tell(a, "write a brief for creator 903"); c = cards(r); p = next(x for x in B.plan_of(a["state"])["picks"] if x["id"] == "C0903")
    assert fmt.inr(p["amount"]) in c["Make"] and B.low(B.TOPIC[p["post_topic"]]) in c["Make"] and "paid partnership" in c["Must include"] and "medical" in c["Never"] and "Awareness" in c["Goal"] and "our own suggestions" in r["card"]["note"]; assert "isn't in this plan" in text(tell(a, "brief for creator 3"))
def test_T09_model_wording_is_checked(monkeypatch):
    a = start(); L = llm.Lines; good = L(opening="Hold the bottle up to the morning sun on the walk to class.", message="Sunscreen can be part of an ordinary college morning.", call_to_action="Ask viewers to say what time their first class starts.")
    fake(monkeypatch, good, good.model_copy(update={"message": "It is clinically proven to cure acne for every student."}), good.model_copy(update={"message": "Get 50 percent off when you buy it today, friends."}), RuntimeError("down"))
    r = tell(a, "write a brief for creator 903"); assert cards(r)["Opening"] == good.opening and "language model" in r["card"]["note"]
    for _ in range(2): assert "our own suggestions" in tell(a, "write a brief for creator 903")["card"]["note"]
    monkeypatch.setattr(llm, "_rest", {}); assert cards(tell(a, "write a brief for creator 903"))["Message"]
def test_T10_reported_results_only_recommend():
    a = start(); low = tell(a, "creator 903 got 5k views"); high = tell(a, "creator 903 got 200k views"); assert "stop there" in text(low) and "go ahead" in text(high) and "haven't changed the plan" in text(low)
    assert ids(low) == ids(a) and B.approval(B.plan_of(low["state"])) == B.approval(B.plan_of(a["state"])); assert "mark" in text(tell(a, "creator 3 got 5k views")); assert "trial" not in text(high)
    assert C.post("/api/turn", json={"text": "x", "state": a["state"], "action": {"type": "observed", "id": "C0903", "views": "lots"}}).status_code == 200
def test_T11_memory_lasts_resets_and_rejects_rubbish():
    a = tell(tell(start(), "I want steady views"), "we make ₹200 per order"); b = tell(a, "cut the budget to 8 lakh"); assert b["state"]["goal"] == "reliable_visibility" and b["state"]["profit"] == 200
    r = tell(b, "forget my business details"); assert r["state"]["goal"] is None and r["state"]["profit"] is None and r["state"]["budget"] == 8e5 and "most views" in text(r) and start()["state"]["goal"] is None
    for bad in ({"goal": "world domination"}, {"ctr": 5}, {"aov": -1}, {"extra": 2}, {"stage": "x"}, {"goal_pair": ["sales"]}): assert C.post("/api/turn", json={"text": "hi", "state": {**b["state"], **bad}}).status_code == 422
def test_T12_memo_matches_the_plan_and_its_approval():
    a = start(); m = lambda r, k=None: C.post("/api/memo", json={"state": r["state"], "approval": k}).json(); T = B.plan_of(a["state"])["totals"]; d = m(a); k = ok(a)
    assert not d["approved"] and "Draft" in d["status"] and d["sums"]["amount"] == fmt.inr(T["spent"]) and d["total"]["spent"] + d["total"]["held"] + d["total"]["unspent"] == 1e6 and sum(x["posts"] for x in d["table"]) == T["posts"] and m(a, k)["approved"]
    b = tell(a, "I want steady views"); assert not m(b, k)["approved"] and m(b, ok(b))["approved"]; words = json.dumps(d); assert "simulated" in words and "not an accusation" in words and "@" not in words and "{{" not in words
    for s in d["sections"]:
        for l in s["lines"]:
            for g in l: assert "v" in g and g["s"] in say.SOURCES or "t" in g
    assert "Will it pay" not in words and "not a sales forecast" in json.dumps(m(tell(a, "we make ₹200 per order"))); assert tell(a, "make a memo for my CFO") == {"do": "memo"}
def test_T14_two_changes_in_one_message():
    r = tell(start(), "make the budget 6 lakh and focus on steady views"); assert r["state"]["budget"] == 6e5 and r["state"]["goal"] == "reliable_visibility"
def test_T16_private_figures_never_reach_the_model(monkeypatch):
    seen = []; monkeypatch.setattr(llm, "_rest", {}); monkeypatch.setattr(llm, "candidates", lambda: [("x", "one")]); monkeypatch.setattr(llm, "_ask", lambda s, c, shape, who: seen.append(s + c) or (_ for _ in ()).throw(RuntimeError()))
    a = tell(tell(start(), "we make ₹237 per order"), "our average order is ₹811"); assert not seen
    tell(a, "Could a festival tie-in help us here, or is it a distraction?", history=["Manager: we make ₹237 per order", "You: At ₹237 profit an order"]); assert seen and "237" not in seen[0] and "811" not in seen[0]
    monkeypatch.setattr(llm, "_rest", {}); C.post("/api/turn", json={"text": "An office chair for students, ₹10 lakh. Last time we got 90k views, 411 clicks and 7 orders. We want ₹6 lakh in sales"}); assert "411" not in seen[-1] and "6 lakh" not in seen[-1]
def test_T13_every_figure_has_a_source_in_new_answers():
    a = start()
    for q in ("I want sales", "I want steady views", "trust matters most", "100k views, 500 clicks, 5 orders", "what is each post for", "write a brief for creator 903", "what can we test first"):
        r = tell(a, q)
        for L in [r["reply"]] + [x for _, x in (r["card"] or {"rows": []})["rows"]]:
            for g in L: assert g["s"] in say.SOURCES if "v" in g else not __import__("re").search(r"\d", g["t"].replace("creator ", "").translate({}) if not __import__("re").search(r"creator \d+", g["t"]) else ""), g
def test_T20_no_data_means_no_plan():
    assert "ask" in C.post("/api/turn", json={"text": "qwerty asdf, ₹10 lakh, I want sales"}).json()

# ---------- the Business section ----------
def box(r, g, **v): return act(r, type="figures", group=g, values=v)
def nums(r, g): return {x["label"]: x["fig"]["v"] for x in r["view"]["business"][g]["big"]}
def test_business_boxes_do_the_same_sums_as_chat():
    a = start(); assert not any(a["view"]["business"][g]["big"] for g in cmo.FIELDS) and len(a["view"]["agents"]) == 3
    t = box(a, "target", target="5 lakh", aov="500", rate="0.3"); assert nums(t, "target")["Orders needed"] == "1,000" and nums(t, "target")["Views needed"] == "3.3M" and t["state"]["budget"] == 1e6 and t["state"]["asking"] is None
    c = tell(tell(tell(a, "I want ₹5 lakh in sales"), "₹500"), "0.3 orders per 1,000 views"); assert nums(c, "target") == nums(t, "target")
    p = box(t, "pay", profit="₹150", rate="2"); assert nums(p, "pay")["Short by"] == "₹4,56,000" and p["view"]["business"]["pay"]["keep"] and p["state"]["target"] == 5e5
    l = box(a, "leak", views="1,00,000", clicks="500", orders="5"); assert nums(l, "leak") == {"Viewers who clicked": "0.5%", "Clickers who ordered": "1.0%"} and len(l["view"]["business"]["leak"]["steps"]) == 3 and l["state"]["rate"] == pytest.approx(.05)
def test_business_boxes_refuse_rubbish_and_can_be_emptied():
    a = box(start(), "pay", profit="150", rate="2")
    for g, v in (("pay", {"profit": "lots", "rate": "2"}), ("pay", {"profit": "-5", "rate": "2"}), ("pay", {"profit": "150", "rate": "99999"}), ("zzz", {})): r = box(a, g, **v); assert r["state"]["profit"] == 150 and r["state"]["rate"] == 2
    assert "don't fit together" in text(box(a, "leak", views="100", clicks="500", orders="5")); r = box(a, "leak", views="100", clicks="500", orders="5"); assert r["state"]["rate"] == 2 and not r["state"]["seen"]
    r = box(a, "pay", profit="", rate=""); assert r["state"]["profit"] is None and r["state"]["rate"] is None and not r["view"]["business"]["pay"]["big"]
    same = box(box(a, "leak", views="100000", clicks="500", orders="5"), "pay", profit="200", rate="0.05"); assert same["state"]["ctr"] == .005  # an untouched rate box keeps the two steps behind it
