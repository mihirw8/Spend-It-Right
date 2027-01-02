"""Messages that were once misread: each was found by trying the app, and each keeps its right answer here."""
import functools, os, pathlib, random, sys
import pytest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
for k in ("GROQ_API_KEY", "GEMINI_API_KEY", "ANTHROPIC_API_KEY"): os.environ.pop(k, None)
from fastapi.testclient import TestClient
import app as web
from core import brain as B, llm, say, understand as U
C = TestClient(web.app); SUN = "Launch a new sunscreen for college students with 10 lakh"
@pytest.fixture(autouse=True)
def no_model(monkeypatch): monkeypatch.setattr(llm, "candidates", lambda: [])
@functools.lru_cache
def first(text=SUN): return C.post("/api/turn", json={"text": text}).json()
def tell(text, state=None): return C.post("/api/turn", json={"text": text, "state": state or first()["state"]}).json()
def words(r): return say.plain(r["reply"])

@pytest.mark.parametrize("text", ["I need 20 lakh views", "can you get me 5 million views", "no creators with over 1 million followers", "only creators with under 50k followers", "at least 1 lakh followers", "pay half now and half later",
    "no more than 2 lakh per creator", "max 1 lakh on one creator", "nobody should get more than 20% of the budget", "max 20000 per post", "what if views are half of what you expect?", "pay 50% in advance"])
def test_only_a_budget_changes_the_budget(text): assert tell(text)["state"]["budget"] == 1e6

@pytest.mark.parametrize("text,budget", [("add 50000 to the budget", 10.5e5), ("take 3 lakh off", 7e5), ("2 lakh ka budget badhao", 12e5), ("I only have 2 lakh left", 2e5), ("spend only half", 5e5), ("increase by 2 lakh", 12e5), ("no more than 5 lakh in total", 5e5), ("give me 20% more budget", 12e5), ("budget badha do 15 lakh", 15e5)])
def test_budget_changes(text, budget): assert tell(text)["state"]["budget"] == budget

def test_limits_per_creator_and_on_followers():
    for text, most in (("no more than 2 lakh per creator", 2e5), ("nobody should get more than 20% of the budget", 2e5), ("max 1 lakh on one creator", 1e5)):
        r = tell(text); assert r["view"]["rows"] and all(x["amount"] + x["held"] <= most for x in r["view"]["rows"]), text
    F = lambda r: [B.BY[x["id"]]["followers"] for x in r["view"]["rows"]]
    r = tell("only creators with under 50k followers"); assert max(F(r)) <= 5e4; assert min(F(tell("at least 1 lakh followers"))) >= 1e5 and min(F(tell("no creators with less than 10k followers"))) >= 1e4
    q = tell("add creator 1341", r["state"]); assert "outside the limit" in words(q) and not q["state"]["include"]
    q = tell("remove the follower limit", r["state"]); assert q["state"]["max_followers"] is None and max(F(q)) > 5e4
    assert all(x["amount"] <= 2e4 * x["posts"] for x in tell("max 20000 per post")["view"]["rows"]) and "cheapest post" in words(tell("set max 2000 per post"))

def test_two_orders_in_one_message_are_both_carried_out():
    s = tell("cut the budget to 6 lakh and drop creator 571")["state"]; assert s["budget"] == 6e5 and s["exclude"] == ["C0571"]
    s = tell("make the budget 7.5 lakhs and avoid politics")["state"]; assert s["budget"] == 7.5e5 and "politics" in s["avoid"]
    s = tell("drop creator 571, spread it wider and avoid politics")["state"]; assert s["exclude"] == ["C0571"] and s["spread"] and "politics" in s["avoid"]
    assert not tell("should I cut the budget to 6 lakh and drop creator 571?")["changes"] and U.ids_in("remove creators 571 and 903") == ["C0571", "C0903"]

def test_topics_leave_when_asked_and_never_arrive_by_mistake():
    assert "gaming" not in tell("we don't want gaming content")["state"]["topics"] and "student" not in tell("remove student creators")["state"]["topics"] and not tell("which creators are from food")["changes"]
def test_a_new_audience_replaces_the_old_one():
    r = tell("change the audience to mothers"); assert r["state"]["audience"] == "mothers" and "parenting" in r["state"]["topics"] and "student" not in r["state"]["topics"] and "skincare" in r["state"]["topics"] and "for mothers" in say.plain(r["view"]["reading"])
    assert tell("change product to lipstick")["state"]["product"] == "lipstick" and tell("it's for teenage boys")["state"]["audience"] == "teenage boys"

@pytest.mark.parametrize("text,part", [("what if the top creator drops out?", "Daily life creator 1341 brings nothing"), ("what if the trial fails?", "You'd stop with Beauty creator 856"), ("is this better than chatgpt?", "0.755"), ("how did you predict the views?", "trained model"), ("pay half now and half later", "Book one post with each"),
    ("how many followers does creator 903 have?", "690K followers"), ("budget 0", "₹20,000"), ("set the budget to 100", "₹20,000"), ("ye creator kyu chuna", "I started with"), ("sabse accha creator kaun hai", "best value"), ("add creator 903", "already in the plan"), ("show me a riskier plan", "as bold as I'd go"), ("yes", "changed nothing"), ("get me 1 million views", "already expects")])
def test_questions_get_their_own_answer(text, part): assert part in words(tell(text)), words(tell(text))
def test_named_by_place_in_the_plan():
    assert tell("remove the top creator")["state"]["exclude"] == ["C1341"]; w = tell("remove the weakest creator")["state"]["exclude"]; assert len(w) == 1 and w != ["C1341"]
    r = tell("un-drop creator 571", tell("drop creator 571")["state"]); assert r["state"]["include"] == ["C0571"] and not r["state"]["exclude"]
def test_a_views_target_names_a_budget_that_reaches_it():
    r = tell("I need 20 lakh views"); b = r["offers"][0]["action"]["money"]; assert B.plan_of({**first()["state"], "budget": b})["totals"]["expected_views"] >= 2e6 and not r["changes"]
def test_goals_said_as_one_word():
    for text, g in (("focus on trust", "trust"), ("our goal is trust", "trust"), ("switch goal to profit", "profit")): assert tell(text)["state"]["goal"] == g, text
    assert tell("I don't trust this, feels risky")["state"]["goal"] is None
def test_unsure_about_who_when_nobody_is_on_trial(): s = first("Launch a new protein bar for gym goers with 8 lakh"); r = tell("who are you unsure about and why?", s["state"]); assert "least sure about is" in words(r)

def test_first_messages():
    S = lambda t: first(t)["state"]
    s = S("We make 40% margin on ₹499 sunscreen, 10 lakh budget, students"); assert "skincare" in s["topics"] and round(s["profit"], 1) == 199.6
    s = S("50 lakh for sunscreen but only reach women above 30"); assert (s["product"], s["audience"]) == ("sunscreen", "women above 30")
    s = S("launching sunscreen 10 lakh for 3 months for students aged 18-24"); assert (s["product"], s["audience"]) == ("sunscreen", "students aged 18-24")
    assert S("saree collection for diwali 10,00,000")["audience"] == "diwali" and list(S("Spend 2.5 lakh on dog food")["topics"]) == ["pets"] and "food" in S("ice cream for kids in summer 6 lakh")["topics"] and "skincare" in S("We need 20 lakh in sales, budget 5 lakh, selling face cream")["topics"]
    assert S("sunscreen for students, reach 20 lakh people, budget 5 lakh")["budget"] == 5e5
    r = first("$50000 for a skincare serum"); assert "rupees" in r["ask"]; r = C.post("/api/turn", json={"text": "8 lakh", "goal": r["goal"]}).json(); assert r["state"]["budget"] == 8e5
    assert "couldn't match" in first("zorbs for plumbers 5 lakh")["ask"] and "What are you launching" in first("10 lakh")["ask"]

def test_limits_hold_on_random_campaigns():
    R = random.Random(5); ids = list(B.BY)
    for _ in range(60):
        s = B.new_state("x", dict(topics={t: 1 for t in R.sample(list(B.TOPIC), 2)}, money=R.choice([2e4, 1e5, 5e5, 1e6, 5e6, 5e7]), avoid=R.sample(list(B.RISK), 1)))
        s.update(cap=R.choice([None, .1, 5e4, 2e5]), min_followers=R.choice([None, 1e4]), max_followers=R.choice([None, 5e4, 1e6]), max_price=R.choice([None, 2e4]), max_posts=R.choice([None, 1, 2]), include=R.sample(ids, 2), exclude=[], goal=R.choice([None, "trust", "reliable_visibility", "efficient_exposure"])); s["exclude"] = [i for i in R.sample(ids, 9) if i not in s["include"]]
        p = B.plan_of(s); T = p["totals"]; assert abs(T["spent"] + T["held"] + T["unspent"] - s["budget"]) < 2 and T["unspent"] >= 0
        for r in p["picks"]:
            f = B.BY[r["id"]]["followers"]; top = .35 if not s["cap"] else min(.35, s["cap"] if s["cap"] <= 1 else s["cap"] / s["budget"])
            assert r["amount"] + r["held"] <= top * s["budget"] + 1 and (s["min_followers"] or 0) <= f <= (s["max_followers"] or 1e12) and r["price_per_post"] <= (s["max_price"] or 1e12) and r["posts"] <= (s["max_posts"] or 3) and r["id"] not in s["exclude"]
def test_a_model_cannot_turn_views_into_a_budget():
    a = llm.Action(type="budget", money_quote="5 million", money_change="set_to"); assert llm._action(a, "could we get to 5 million views", {"budget": 1e6}) is None
    a = llm.Action(type="budget", money_quote="2 lakh", money_change="set_to"); assert llm._action(a, "no more than 2 lakh per creator please", {"budget": 1e6}) is None
