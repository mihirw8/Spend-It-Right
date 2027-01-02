import pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import pytest
from fastapi.testclient import TestClient
import app as web
from core import brain as B, understand as U, llm, say, fmt
import os
for k in ("GEMINI_API_KEY", "ANTHROPIC_API_KEY", "LLM_PROVIDER"): os.environ.pop(k, None)  # tests never call a real model
C = TestClient(web.app); GOAL = "We are launching a sunscreen for college students and we have ₹10 lakh."
def start(): return C.post("/api/turn", json={"text": GOAL}).json()
def tell(r, text, **k): return C.post("/api/turn", json={"text": text, "state": r["state"], **k}).json()
def ok(r): return C.post("/api/approve", json=r["state"]).json()["approval"]
def text(r): return say.plain(r["reply"])

@pytest.mark.parametrize("t,v", [("₹10,00,000", 1e6), ("10 lakh", 1e6), ("Rs 6L", 6e5), ("1.5 crore", 1.5e7), ("50k", 5e4), ("six lakh", 6e5), ("600000", 6e5), ("ages 18 to 30", None), ("2 posts", None), ("₹ 500", 500)])
def test_money(t, v): assert fmt.money(t) == v
def test_format(): assert [fmt.inr(x) for x in (500, 5000, 100000, 1e6, 12345678)] == ["₹500", "₹5,000", "₹1,00,000", "₹10,00,000", "₹1,23,45,678"]
def test_first_plan_from_one_sentence():
    r = start(); v = r["view"]
    assert r["state"]["budget"] == 1e6 and "skincare" in r["state"]["topics"] and "student" in r["state"]["topics"] and "medical" in r["state"]["avoid"]
    assert len(v["rows"]) >= 4 and sum(x["amount"] + x["held"] for x in v["rows"]) + v["unspent"] == 1e6
def test_asks_only_for_what_is_missing():
    r = C.post("/api/turn", json={"text": "A sunscreen for college students"}).json(); assert "spend" in r["ask"]
    assert C.post("/api/turn", json={"text": "10 lakh", "goal": r["goal"]}).json()["state"]["budget"] == 1e6
def test_budget_cut_updates_plan():
    r = tell(start(), "Cut the budget to ₹6,00,000"); assert r["state"]["budget"] == 6e5 and r["changes"] and "₹6,00,000" in text(r)
    assert sum(x["amount"] + x["held"] for x in r["view"]["rows"]) <= 6e5
def test_why_not_then_include():
    a = start(); r = tell(a, "Why not this creator?"); assert r["offers"] and r["state"]["topics"] == a["state"]["topics"] and not r["changes"]
    i = tell(r, "Put them in anyway"); assert r["state"]["last"] in [x["id"] for x in i["view"]["rows"]]
def test_drop_stays_out():
    a = start(); cid = a["view"]["rows"][0]["id"]; r = tell(a, f"drop creator {int(cid[1:])}"); assert cid not in [x["id"] for x in r["view"]["rows"]]
    assert cid not in [x["id"] for x in tell(r, "cut by 20%")["view"]["rows"]]
def test_risky_creator_is_refused():
    a = start(); bad = next(c["id"] for c in B.DATA["creators"] if c["risks"].get("medical", 0) >= .1); r = tell(a, "x", action={"type": "include", "ids": [bad]})
    assert bad not in [x["id"] for x in r["view"]["rows"]] and "avoiding" in text(r)
def test_every_figure_has_a_source():
    def walk(x):
        if isinstance(x, list) and x and isinstance(x[0], dict) and ("t" in x[0] or "v" in x[0]):
            for g in x:
                if "v" in g: assert g["s"] in say.SOURCES
                else: assert not re.search(r"₹|\d%|\d[KM]\b", g["t"]), g
        elif isinstance(x, list): [walk(y) for y in x]
        elif isinstance(x, dict): [walk(y) for y in x.values()]
    a = start(); walk(a["view"])
    for q in ("cut to 5 lakh", "why not the biggest one?", "what could go wrong?", "how sure are you?", "what did each agent change?", "what about prices?", "only gaming"): r = tell(a, q); walk(r["view"]); walk(r["reply"])
def test_undo_approve_and_nonsense():
    a = start(); assert tell(a, "undo") == {"do": "undo"} and tell(a, "Looks good, approve it") == {"do": "approve"}
    r = tell(a, "qwerty"); assert not r["changes"] and "can't answer that" in text(r)
@pytest.mark.parametrize("act", [{"type": "budget"}, {"type": "budget", "money": -5}, {"type": "include"}, {"type": "zzz"}, {}, {"type": "topics", "set": {"nope": 1}}, {"type": "why_not", "who": "C9999"}])
def test_bad_actions_do_not_break(act): a = start(); assert C.post("/api/turn", json={"text": "x", "state": a["state"], "action": act}).status_code == 200
def test_no_handles_or_captions():
    assert not re.search(r"@|tiktok\.com|video_id|caption", C.post("/api/turn", json={"text": GOAL}).text)
@pytest.fixture(autouse=True)
def rested(monkeypatch): monkeypatch.setattr(llm, "_rest", {}); [monkeypatch.delenv(k, raising=False) for k in [*llm.KEYS.values(), "LLM_PROVIDER", "LLM_MODEL"]]
# language model path, with a stand-in client
def fake(monkeypatch, *replies):
    it = iter(replies); monkeypatch.setattr(llm, "candidates", lambda: [("x", "one")]); monkeypatch.setattr(llm, "_ask", lambda *a: (_ for _ in ()).throw(x) if isinstance(x := next(it), Exception) else x)
def A(**k): return llm.Action(**{**dict(type="keep", about=None, posts=None, money_quote=None, money_change=None, creators=[], topics_mode=None, topics=[], risks=[]), **k})
def test_model_cannot_invent_figures(monkeypatch):
    a = start(); fake(monkeypatch, llm.Reply(actions=[], answer="Expect 5 million views."), llm.Reply(actions=[], answer="Expect {{expected}} views."))
    assert text(tell(a, "Give me one line for my boss")).startswith(f"Expect {fmt.num(a['view']['expected'])} views.")
def test_model_twice_wrong_falls_back(monkeypatch):
    a = start(); bad = llm.Reply(actions=[], answer="About ₹5 each."); fake(monkeypatch, bad, bad); assert "₹5" not in text(tell(a, "give me a line"))
def test_model_amount_must_be_typed_by_manager(monkeypatch):
    a = start(); fake(monkeypatch, llm.Reply(actions=[A(type="budget", money_quote="₹3,00,000", money_change="set_to")], answer=None)); assert tell(a, "spend less")["state"]["budget"] == 1e6
def test_model_failure_uses_rules(monkeypatch):
    a = start(); monkeypatch.setenv("ANTHROPIC_API_KEY", "x"); monkeypatch.setattr(llm, "client", lambda: (_ for _ in ()).throw(RuntimeError())); assert tell(a, "Cut the budget to ₹6,00,000")["state"]["budget"] == 6e5
def test_trial_money_follows_the_real_result(monkeypatch):
    """The Auditor flags two creators; one passes its trial, one misses. Only the first gets the held money."""
    s = start()["state"]; picks = [r for r in B.plan_of(s)["picks"] if r["posts"] >= 2 and not r["held"]][:2]
    data = {**B.DATA, "creators": [{**c, "audit": {"status": "check", "score": .01, "flags": [{"code": "x", "text": "Followers jumped.", "values": {}}]}} if c["id"] in [p["id"] for p in picks] else c for c in B.DATA["creators"]]}
    monkeypatch.setattr(B, "DATA", data); p = B.plan_of(s); held = [r for r in p["picks"] if r["held"]]; mine = {x["id"] for x in picks}; both = [r for r in held if r["id"] in mine]; assert len(both) == 2
    a, b = both; monkeypatch.setattr(B, "_OUT", {a["id"]: [a["per_post"]["high"], 1000], b["id"]: [0, 9999]}); n = {r["id"]: r["note"] for r in B.outcome(s)["rows"]}
    assert "released" in n[a["id"]] and "stayed safe" in n[b["id"]] and B.view(s, p)["held"] == sum(r["held"] for r in held)
    monkeypatch.setattr(B, "_OUT", {a["id"]: [None, 1000]}); o = B.outcome(s); n = {r["id"]: r["note"] for r in o["rows"]}
    assert "count is missing" in n[a["id"]] and "released" not in n[a["id"]] and "0 of 0" in say.plain(o["sub"])
def test_gemini_request_and_reply(monkeypatch):
    """The request uses only the documented schema subset, and the reply is parsed and checked like Claude's."""
    import io, json
    a = start(); monkeypatch.setenv("GEMINI_API_KEY", "k"); monkeypatch.delenv("LLM_PROVIDER", raising=False); sent = {}
    act = dict(type="budget", money_quote="₹6,00,000", money_change="set_to", creators=[], topics_mode=None, topics=[], risks=[])
    def urlopen(req, timeout): sent.update(json.loads(req.data), url=req.full_url); return io.BytesIO(json.dumps({"candidates": [{"finishReason": "STOP", "content": {"parts": [{"text": json.dumps({"actions": [act], "answer": None})}]}}]}).encode())
    monkeypatch.setattr(llm.urllib.request, "urlopen", urlopen); r = tell(a, "Could we do it for ₹6,00,000 instead, because finance asked?")
    assert r["state"]["budget"] == 6e5 and "gemini-3.5-flash-lite" in sent["url"]; assert not re.search(r"\$ref|\$defs|anyOf", json.dumps(sent["generationConfig"]))
def test_gemini_limit_falls_back_to_rules(monkeypatch):
    import io, urllib.error
    a = start(); monkeypatch.setenv("GEMINI_API_KEY", "k")
    def urlopen(req, timeout): raise urllib.error.HTTPError(req.full_url, 429, "x", {}, io.BytesIO(b"{}"))
    monkeypatch.setattr(llm.urllib.request, "urlopen", urlopen); assert tell(a, "Cut the budget to ₹6,00,000")["state"]["budget"] == 6e5
def test_demo_brief_has_a_settled_disagreement_and_an_honest_replay():
    a = start(); pilot = [r for r in a["view"]["rows"] if r["decision"] == "pilot"]; assert pilot and pilot[0]["flag"] and pilot[0]["held"]
    o = C.post("/api/outcome", json={"state": a["state"], "approval": ok(a)}).json(); print(say.plain(o["head"]), say.plain(o["sub"]), say.plain(o["versus"]["text"])); assert o["versus"]["ours"] > 0
def test_later_results_never_reach_planning(monkeypatch):
    monkeypatch.setattr(B, "outcomes", lambda: (_ for _ in ()).throw(AssertionError("read before approval"))); a = start()
    for q in ("cut to 5 lakh", "why not the biggest one?", "how sure are you?"): tell(a, q)
def test_summaries_give_the_range_and_explain_leftover_money(monkeypatch):
    a = tell(start(), "Make the budget ₹7,00,000"); p = B.plan_of(a["state"]); T = p["totals"]; lo, hi = fmt.num(T["low"]), fmt.num(T["high"])
    ans = "The plan spends {{spent}} out of {{budget}}. We expect {{expected}} total views. There is still {{unspent}} left to allocate."
    fake(monkeypatch, llm.Reply(actions=[], answer=ans), llm.Reply(actions=[], answer="Expect {{expected}} views, from {{total_low}} to {{total_high}}."))
    r = text(tell(a, "Explain this plan to my boss in two lines")); print(r); assert lo in r and hi in r and "allocate" not in r and fmt.inr(T["unspent"]) in r
    assert text(tell(a, "Shorter please")).count(lo) == 1
    from app import finish
    for left, says in ((4000, "can't buy another post"), (90000, "no other post is worth its price")): assert says in finish("{{unspent}} is free.", {"totals": {**T, "unspent": left}}, {})
def test_pays_for_itself_uses_only_the_managers_figures():
    a = start(); b = tell(a, "Is it worth it?"); assert "won't guess" in text(b) and b["state"]["asking"] == "profit" and not b["view"]["worth"]
    b = tell(b, "₹150"); assert b["state"]["profit"] == 150 and b["state"]["budget"] == a["state"]["budget"] and b["state"]["asking"] == "rate"
    T = B.plan_of(b["state"])["totals"]; assert fmt.inr(-(-T["spent"] // 150))[1:] in text(b)
    b = tell(b, "about 2"); assert b["state"]["rate"] == 2 and all(r["fair"] for r in b["view"]["rows"])
    r, e = B.plan_of(b["state"])["picks"][0], b["view"]["rows"][0]["fair"]; assert e["over"] == (r["price_per_post"] > r["per_post"]["avg"] * 2 / 1000 * 150)
    assert tell(b, "make it ₹6 lakh")["state"]["budget"] == 6e5
def test_profit_and_order_rates_in_plain_words():
    P = lambda t: U.profit_in(t)[0]; R = U.order_rate
    assert P("we make ₹200 on each order") == 200 and P("our margin is 40% on a ₹500 bottle") == 200 and P("we have ₹10 lakh and make 150 per sale") == 150 and P("make the budget ₹6,00,000") is None and P("make it ₹6 lakh") is None
    assert R("2 orders per 1,000 views") == 2 and R("1 in 500 views") == 2 and R("one order for every 2k views") == .5 and R("0.3% of views") == pytest.approx(3) and R("3", True) == 3 and R("cut 20%") is None
    assert U.goal("We make ₹200 profit per order. Launching protein bars with ₹5 lakh")["money"] == 5e5
def test_compare_budgets_is_a_real_replan_and_changes_nothing():
    a = start(); b = tell(a, "Compare 6, 8 and 12 lakh"); c = {x["budget"]: x for x in b["compare"]}; assert set(c) == {6e5, 8e5, 1e6, 12e5} and b["state"]["budget"] == a["state"]["budget"]
    assert c[6e5]["views"] == B.plan_of({**a["state"], "budget": 6e5})["totals"]["expected_views"]; assert len(tell(a, "Compare budgets")["compare"]) == 4
def test_trend_scout_shapes_the_ask_but_never_promises_views():
    a = start(); r = a["view"]["rows"]; assert all(x["tags"] for x in r) and "#beautyhacks" in r[0]["tags"]; seen = " ".join(say.plain(g["text"]) for x in r for g in x["agents"])
    assert "likely to rise" not in seen and "didn't add views" in seen; assert "chose rising hashtags for" in text(tell(a, "What did each agent change?")); assert "#beautyhacks" in text(tell(a, "Is skincare trending?"))
def test_plain_requests_never_wait_for_the_model(monkeypatch):
    monkeypatch.setattr(llm, "candidates", lambda: [("x", "one")]); monkeypatch.setattr(llm, "ask", lambda *a: pytest.fail("asked the model"))
    for g in U.EXAMPLES: assert C.post("/api/turn", json={"text": g}).json()["view"]["rows"]
    a = start()
    for q in ("Cut the budget to ₹6,00,000", "Will it pay for itself?", "₹150", "Make it safer", "drop creator 903", "only gaming creators"): a = tell(a, q); assert "can't answer that" not in text(a), q
def test_slow_model_is_cut_off_then_rested(monkeypatch):
    import time
    a = start(); n = []; monkeypatch.setattr(llm, "candidates", lambda: [("x", "one")]); monkeypatch.setattr(llm, "LIMIT", .2); monkeypatch.setattr(llm, "_ask", lambda *x: n.append(1) or time.sleep(.5))
    t = time.time(); assert "Spend ₹" in text(tell(a, "Explain this plan to my boss in two lines")) and time.time() - t < .9
    assert "isn't answering" in text(tell(a, "Could a festival tie-in help us here?")) and len(n) == 1
def test_unsure_goals_still_go_to_the_model(monkeypatch):
    assert U.sure_goal("We're launching an office chair for students, ₹5 lakh") is None and U.sure_goal("We're launching a face wash for college students with ₹5 lakh")
def test_each_agent_shows_checked_found_changed():
    a = start()
    for k in ("intel", "trend", "auditor"):
        r = C.post("/api/turn", json={"text": "x", "state": a["state"], "action": {"type": "evidence", "agent": k}}).json(); c = r["card"]
        assert [h for h, _ in c["rows"]] == ["Checked", "Found", "Changed", "Tested"] and "not live" in c["note"] and "{{" not in str(c) and r["state"]["budget"] == a["state"]["budget"]; print(k, [say.plain(x) for _, x in c["rows"]])
    assert tell(a, "show the auditor's evidence")["card"]["title"] == "Campaign Auditor"
def test_two_creators_side_by_side():
    a = start(); r = tell(a, "Compare creators 903 and 571"); d = r["card"]; assert d["names"][0].endswith("903") and d["names"][1].endswith("571") and "per thousand" in text(r) and all(len(x) == 2 for _, x in d["rows"]); print(text(r))
    for q in ("creator 903 vs creator 571", "compare creator 903 with 1274", "which is better, creator 903 or 856?"): r = tell(a, q); assert r["card"]["kind"] == "duo"; print(text(r))
    assert tell(a, "drop creators 903 and 571")["state"]["exclude"] == ["C0903", "C0571"]; assert tell(a, "show the history") == {"do": "history"}

# ---------- loosely worded questions ----------
ASKED = {"posts_each": ["why too many posts from same creator", "why so many posts from one creator?", "why same creator again and again", "why you giving 2 posts to same influencer", "i see the same person many times, why", "reduce number of posts"],
 "few_creators": ["why so few creators", "why only 10 creators", "too less creators"], "many_creators": ["why so many creators", "why 10 creators"], "expensive": ["why this one costs so much", "why creator 1341 is so expensive"],
 "money_on_one": ["too much money on one creator", "why so much money to creator 903"], "flop": ["what if they flop", "what if it does not work", "what if creator 1341 flops", "what will happen if creator 903 does not post"],
 "unspent": ["why not spend everything", "use the full budget", "why is there money left", "why didnt you use the whole 10 lakhs"], "big_names": ["why no big influencers", "why are there no famous creators", "why small creators"],
 "how_chosen": ["why these creators", "how did you choose them"], "best": ["who is the best creator"], "weakest": ["which one should i remove"], "low_views": ["why views are so low"], "more_views": ["how can i get more views"], "range": ["why is the range so big"],
 "held": ["why is creator 856 on trial", "why is money on hold"], "what_to_post": ["what should they post", "best hashtag to use"], "when": ["when will i see results"], "topics_why": ["why makeup creators for sunscreen", "why not only skincare creators"],
 "enough": ["is 10 lakh enough", "should i increase budget"], "next_step": ["what is the next step"], "platform": ["what about instagram"], "names": ["tell me their names"], "audience": ["why creators not from india"], "real": ["is this real data"], "without": ["should i remove creator 903", "what if i remove 903"],
 "totals": ["how many posts in total", "how much views will i get"], "good_plan": ["is this good plan", "why should i believe you"], "price_how": ["why simulated price"], "vs_famous": ["compare with most followed"], "set_count": ["i want only 5 creators"], "most_money": ["who is getting the most money"], "avoided": ["what did you avoid"], "expected": ["what does expected views mean"], "hello": ["hi"], "thanks": ["thanks"]}
def test_loose_questions_get_a_direct_answer_and_change_nothing():
    a = start()
    for k, L in ASKED.items():
        for q in L:
            hit = U.sure_reply(q, a["state"]); assert hit and hit[0].get("about") == k, (q, hit)
            r = tell(a, q); t = text(r); assert r["view"]["budget"] == a["view"]["budget"] and [c["id"] for c in r["view"]["rows"]] == [c["id"] for c in a["view"]["rows"]], q
            assert "can't answer that" not in t and "{{" not in t and "\u2014" not in t, (q, t)
def test_offered_change_matches_what_was_promised():
    a = start(); r = tell(a, "why too many posts from same creator"); o = r["offers"][0]; assert o["label"] == "One post each"
    b = C.post("/api/turn", json={"text": o["label"], "state": r["state"], "action": o["action"]}).json(); assert all(c["posts"] == 1 for c in b["view"]["rows"]) and fmt.num(b["view"]["expected"]) in text(r)
    assert tell(b, "cut the budget to 8 lakh")["state"]["max_posts"] == 1 and tell(a, "max 2 posts per creator")["state"]["max_posts"] == 2
def test_should_and_what_if_look_ahead_without_changing():
    a = start()
    for q in ("what if i give only 5 lakh", "should i remove creator 903", "should i spread it more", "what if i remove 903"): r = tell(a, q); assert {k: v for k, v in r["state"].items() if k != "last"} == {k: v for k, v in a["state"].items() if k != "last"}, q
def test_model_sends_questions_to_worked_answers(monkeypatch):
    a = start(); q = "honestly I am looking at this list and it feels like the very same faces keep coming up over and over"; assert U.sure_reply(q, a["state"]) is None
    fake(monkeypatch, llm.Reply(actions=[A(type="question", about="posts_each")], answer="They are good."), llm.Written(answer="Because they earn it. One each would give {{note_wv}} views.")); r = tell(a, q); assert text(r).startswith("Because they earn it") and r["by"] == "ai" and r["offers"][0]["label"] == "One post each"
    fake(monkeypatch, llm.Reply(actions=[A(type="exclude", creators=["C0903"])], answer=None)); assert not tell(a, "should I really be dropping that beauty person 903 from my list or is it better to hold on")["state"]["exclude"]
def test_bare_numbers_are_creators_only_when_they_can_be():
    assert U.ids_in("why not 1274") == ["C1274"] and not U.ids_in("make the budget 950") and not U.ids_in("i make 250 profit per order") and not U.ids_in("why you left 3000")

# ---------- approval, blocked creators and honest labels ----------
def test_results_need_approval_of_this_exact_plan():
    a = start(); k = ok(a); see = lambda r, k: C.post("/api/outcome", json={"state": r["state"], "approval": k}).status_code
    assert C.post("/api/outcome", json=a["state"]).status_code == 422 and see(a, "") == 409 and see(a, k) == 200
    b = tell(a, "cut the budget to 6 lakh"); assert see(b, k) == 409 and see(b, ok(b)) == 200 and see(a, ok(b)) == 409
    assert see(tell(a, "why too many posts from same creator"), k) == 200  # asking a question doesn't undo an approval
    assert C.post("/api/approve", json={**a["state"], "topics": {"pets": 1}, "max_price": 1}).status_code == 400
@pytest.mark.parametrize("why,words", [("over_price", "asked for no more than"), ("share_limit", "of the budget"), ("budget", "already asked for"), ("mega_limit", "top price")])
def test_why_not_names_the_real_blocker(monkeypatch, why, words):
    a = start(); a["state"]["max_price"] = 2e5 if why == "over_price" else None; cid = "C0611"; real = B.engine_why_not
    monkeypatch.setattr(B, "engine_why_not", lambda *x: {**real(*x), "status": why, "reason": why, "forced_plan": None, "difference": None})
    r = tell(a, "why not creator 611"); assert words in text(r) and "can't add them" in text(r) and not r["changes"]; assert not any(o.get("action", {}).get("type") == "include" for o in r["offers"]); print(text(r))
def test_failed_include_changes_nothing_and_says_why():
    a = tell(start(), "cut the budget to 2 lakh"); a["state"]["exclude"] = ["C1274"]; r = tell(a, "add creator 1274")
    assert r["state"]["exclude"] == ["C1274"] and not r["state"]["include"] and "₹3,00,000" in text(r) and "35%" in text(r) and "hasn't changed" in text(r)
def test_range_is_past_evidence_and_sources_are_labelled():
    a = start(); page = C.get("/").text + C.get("/app.js").text; assert "past TikTok posts" in page and "not real quotes" in page
    for t in [say.plain(a["view"]["under"]), *(text(tell(a, q)) for q in ("why is the range so big", "what does expected views mean", "are you sure about 1.8M"))]: assert "past plans" in t and "should land" not in t and "eight times in ten" not in t, t
    assert "TikTok" in text(tell(a, "can you do this on instagram")) and "TikTok" in text(tell(a, "what about youtube shorts"))
    b = C.post("/api/turn", json={"text": "Launching a sunscreen on Instagram for college students, ₹10 lakh"}).json(); assert "only have TikTok data" in say.plain(b["view"]["reading"]) and "TikTok" not in say.plain(a["view"]["reading"])
def test_price_limit_beats_a_request_to_add_someone():
    b = tell(start(), "max ₹50,000 per post")
    for q in ("add creator 1341", "why not creator 1341"): r = tell(b, q); assert "asked for no more than ₹50,000" in text(r) and not r["state"]["include"] and all(x["amount"] <= 5e4 * x["posts"] for x in r["view"]["rows"]) and r["offers"][0]["label"] == "Lift the price cap"
    r = C.post("/api/turn", json={"text": "x", "state": r["state"], "action": r["offers"][0]["action"]}).json(); assert r["state"]["max_price"] is None
def test_auditor_is_not_credited_for_avoid_rules():
    a = start(); r = C.post("/api/turn", json={"text": "x", "state": a["state"], "action": {"type": "evidence", "agent": "auditor"}}).json(); assert "avoid rules always apply" in say.plain(dict(r["card"]["rows"])["Changed"])

# ---------- answers written for the question, from any of several models ----------
def models(monkeypatch, **how):
    """Stand-in models by name. Each is a reply, an error, or a function."""
    seen = []; monkeypatch.setattr(llm, "candidates", lambda: [("x", k) for k in how])
    def run(system, content, shape, who): seen.append((who[1], content)); h = how[who[1]]; h = h(shape) if callable(h) else h; return (_ for _ in ()).throw(h) if isinstance(h, Exception) else h
    monkeypatch.setattr(llm, "_ask", run); return seen
W = lambda t: llm.Written(answer=t)
def test_known_questions_are_answered_in_the_models_own_words(monkeypatch):
    a = start(); seen = models(monkeypatch, one=W("Because {{C1341_name}} is worth repeating. One post each would bring {{note_wv}} views."))
    r = tell(a, "why too many posts from same creator"); assert text(r).startswith("Because Daily life creator 1341 is worth repeating") and r["by"] == "ai" and r["offers"] and len(seen) == 1
    assert "{{note_wv}} [" in seen[0][1] and "too many posts" in seen[0][1] and r["state"]["budget"] == a["state"]["budget"]
def test_a_full_model_hands_over_at_once_and_rests_alone(monkeypatch):
    a = start(); seen = models(monkeypatch, one=llm.Full(60), two=W("From the second model."))
    assert text(tell(a, "why so few creators")) == "From the second model." and text(tell(a, "why are views so low")) == "From the second model." and [n for n, _ in seen] == ["one", "two", "two"]
def test_a_slow_model_is_overtaken(monkeypatch):
    import time
    a = start(); monkeypatch.setattr(llm, "HEDGE", .1); models(monkeypatch, one=lambda s: time.sleep(1) or W("Late."), two=W("Quick.")); t = time.time(); assert text(tell(a, "why so few creators")) == "Quick." and time.time() - t < .9
def test_no_model_means_the_planners_own_answer_and_says_so(monkeypatch):
    a = start(); models(monkeypatch, one=RuntimeError("down")); r = tell(a, "why too many posts from same creator"); assert "second post" in text(r) and r["by"] == "rules" and tell(start(), "cut the budget to 6 lakh")["by"] is None
def test_written_answers_are_checked_line_by_line():
    f = {"expected": say.F("1.8M", "model"), "C0903_name": say.F("Beauty creator 903", "data")}
    assert llm.safe("Expect **1.8M** views from beauty creator 903.", f)[0] == "Expect {{expected}} views from {{C0903_name}}." and llm.safe("Yes. That is 42% better.", f)[0] == "Yes."
    for bad in ("Expect 5 million views.", "Their followers are fake.", "Hashtags will bring you more views.", "I guarantee {expected} views.", "You will get more sales."): assert llm.safe(bad, f)[0] is None, bad
    for good in ("I can't guarantee {{expected}} views.", "Hashtags don't bring more views.", "I can't say whether they are fake."): assert llm.safe(good, f)[0] == good
def test_private_figures_never_reach_a_model(monkeypatch):
    a = start(); seen = models(monkeypatch, one=W("Fine.")); b = tell(a, "we make ₹237 profit per order and get 0.413 orders per 1,000 views"); b = tell(b, "will it pay for itself?")
    r = C.post("/api/turn", json={"text": "why so few creators", "state": b["state"], "history": ["Manager: we make ₹237 profit per order"]}).json(); assert text(r) == "Fine." and seen and "237" not in seen[-1][1] and "0.413" not in str(seen)
def test_groq_request_and_reply(monkeypatch):
    import io, json
    a = start(); monkeypatch.setenv("GROQ_API_KEY", "k"); monkeypatch.setenv("GEMINI_API_KEY", "g"); sent = {}; assert [p for p, _ in llm.candidates()] == ["groq"] * 3 + ["gemini"] * 2
    def urlopen(req, timeout): sent.update(json.loads(req.data), url=req.full_url); return io.BytesIO(json.dumps({"choices": [{"finish_reason": "stop", "message": {"content": json.dumps({"actions": [], "answer": "Yes, {{expected}} views."})}}]}).encode())
    monkeypatch.setattr(llm.urllib.request, "urlopen", urlopen); assert text(tell(a, "Could a festival tie-in help us here?")).startswith("Yes, ") and "groq.com" in sent["url"]
    def strict(x): assert not isinstance(x, dict) or "properties" not in x or x["additionalProperties"] is False and set(x["required"]) == set(x["properties"]); [strict(y) for y in (x.values() if isinstance(x, dict) else x if isinstance(x, list) else [])]
    sc = sent["response_format"]["json_schema"]["schema"]; strict(sc); assert not re.search(r"\$ref|\$defs|anyOf", json.dumps(sc)); assert len(json.dumps(sent)) < 20000
def test_first_messages_keep_the_people_and_own_up_about_places():
    g = U.goal("I want college students to notice our new sunscreen, 10 lakh"); assert g["audience"] == "college students" and g["product"] == "sunscreen"
    r = C.post("/api/turn", json={"text": "sunscreen for college students in Pune, 10 lakh"}).json(); assert "can't aim at Pune" in say.plain(r["view"]["reading"])

def test_live_answers_found_wrong_on_vercel(monkeypatch):
    for q, k in (("is a big follower count worth paying for?", "vs_famous"), ("why only ten creators?", "few_creators"), ("why not put everything on one creator?", "money_on_one"), ("why are some of the creators so small?", "big_names")): assert U.sure_reply(q, start()["state"])[0]["about"] == k, q
    F = {"C0571_name": {"v": "Student life creator 571"}, "C0571_followers": {"v": "990K"}, "note_wn": {"v": "13 creators"}, "creators": {"v": "10"}}
    assert llm.safe("{{C0571_name}} has the highest follower count of {{C0571_followers}}, so each post reaches the largest audience.", F)[0] is None and llm.safe("We capped it at {{creators}} creators.", F)[0] is None
    assert llm.safe("Spreading it gives {{note_wn}} creators instead of {{creators}} creators.", F)[0] == "Spreading it gives {{note_wn}} instead of {{creators}} creators." and llm.safe("A bigger following doesn't mean more views.", F)[0]
    sent = []; monkeypatch.setattr(llm, "ready", lambda: True); monkeypatch.setattr(llm, "resting", lambda: False); monkeypatch.setattr(llm, "write", lambda *a: sent.append(a[3])); tell(start(), "why so few creators?"); assert "{{note_wn}} [13 creators]" in sent[0]
    F = {"note_y": {"v": "2025"}, "budget": {"v": "₹10,00,000"}}; assert llm.safe("Posts go up to early note_y.", F)[0] == "Posts go up to early {{note_y}}." and llm.safe("{{budget}} [₹10,00,000] is the budget.", F)[0] == "{{budget}} is the budget."
    for bad in ("Posts go up to note_z.", "It needs thirteen creators.", "Spread the remaining {{budget}} wider."): assert llm.safe(bad, F)[0] is None, bad
    assert llm.safe("That is fine. We can look at creators to be", F)[0] == "That is fine."
    F = {"note_tp": {"v": "73%"}, "creators": {"v": "10"}, "C1341_name": {"v": "Daily life creator 1341"}}; assert llm.safe("{{creators}} creators take {{note_tp}} of the spend.", F)[0] is None and llm.safe("{{C1341_name}} and others take {{note_tp}} of the spend.", F)[0]

def test_goal_and_profit_boxes_on_the_first_screen(monkeypatch):
    say_ = "We're launching a sunscreen for college students and we have ₹10 lakh."; P = lambda **k: C.post("/api/turn", json={"text": say_, **k}).json()
    r = P(aim="trust", unit="₹150"); assert r["state"]["goal"] == "trust" and r["state"]["profit"] == 150 and r["view"]["focus"]["note"] == "" and r["view"]["worth"]
    assert P()["view"]["focus"]["note"].startswith("assumed") and not P()["view"]["worth"] and P(unit="1,200")["state"]["profit"] == 1200
    for bad in ("lots", "15%", "0", "-"): assert P(aim="sales", unit=bad)["field"] == "unit", bad
    assert C.post("/api/turn", json={"text": say_, "aim": "fame"}).status_code == 422
    seen = []; monkeypatch.setattr(llm, "ready", lambda: True); monkeypatch.setattr(llm, "resting", lambda: False); monkeypatch.setattr(llm, "goal", lambda *a: seen.append(str(a))); monkeypatch.setattr(llm, "write", lambda *a: seen.append(str(a))); monkeypatch.setattr(llm, "reply", lambda *a: seen.append(str(a)))
    r = P(aim="sales", unit="₹7,531", text="Launching a thing for college students with skincare, ₹10 lakh"); tell(r, "why so few creators?"); assert seen and not re.search(r"7,?531", " ".join(seen))
    page = C.get("/").text; assert set(re.findall(r'<option value="(\w+)"', page)) == set(web.cmo.GOALS)

def test_the_moving_scene_shows_the_real_example_plan():
    import json; root = pathlib.Path(__file__).parent.parent; src = (root / "hero/hero.js").read_text(encoding="utf-8"); L = json.loads(re.search(r"const PLAN = (\[\[.*?\]\]);", src)[1]); a = start(); b = tell(a, "Cut the budget to ₹6 lakh")
    K = lambda v: round(float(v[:-1]) * (1000 if v[-1] == "M" else 1), 1)
    for r, m, v in ((a, 1, 2), (b, 3, 4)): assert [(x[m], x[v]) for x in L if x[m] and x[0] != "hold"] == [(y["amount"], K(y["views"])) for y in r["view"]["rows"]] and sum(x[m] for x in L if x[0] == "hold") == r["view"]["held"]
    page = C.get("/").text + C.get("/app.js").text; assert a["view"]["expected"] // 1e5 == 17 and "1.8M" in page and "<b>1.0M</b>" in page and C.get("/hero.js").status_code == 200
