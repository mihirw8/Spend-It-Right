"""Web service. Stateless: the browser sends the plan's settings with each message, so any instance can answer."""
import os, re, time, pathlib, collections
from typing import Any, Dict, List, Literal, Optional
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from core import brain as B, understand as U, business as G, cmo, llm
from core.say import F, render, plain
from core.fmt import inr, num, pct

app = FastAPI(title="Spend It Right"); PUB = pathlib.Path(__file__).parent / "public"
HITS = collections.defaultdict(collections.deque); PER_HOUR = 60
def may_use_llm(ip):
    """A public link must not be able to run up the bill. Past the limit the rules answer instead."""
    q, now = HITS[ip], time.time()
    while q and now - q[0] > 3600: q.popleft()
    if len(q) >= PER_HOUR or not llm.ready() or llm.resting(): return False
    q.append(now); return True

class State(BaseModel):
    text: str = Field("", max_length=600); product: Optional[str] = Field(None, max_length=80); audience: Optional[str] = Field(None, max_length=80)
    topics: Dict[str, float] = {}; avoid: List[str] = []; budget: float = Field(ge=B.MIN_BUDGET, le=B.MAX_BUDGET)
    include: List[str] = Field([], max_length=60); exclude: List[str] = Field([], max_length=300); spread: bool = False; no_mega: bool = False
    max_price: Optional[float] = Field(None, gt=0); cap: Optional[float] = Field(None, gt=0, le=B.MAX_BUDGET); min_followers: Optional[float] = Field(None, gt=0, le=1e10); max_followers: Optional[float] = Field(None, gt=0, le=1e10); asked: bool = False; last: Optional[str] = None
    max_posts: Optional[int] = Field(None, ge=1, le=3); profit: Optional[float] = Field(None, gt=0, le=1e7); rate: Optional[float] = Field(None, gt=0, le=1000); asking: Optional[Literal["profit", "rate", "aov", "clicks"]] = None
    goal: Optional[Literal[tuple(cmo.GOALS)]] = None; goal2: Optional[Literal[tuple(cmo.GOALS)]] = None; goal_pair: Optional[List[Literal[tuple(cmo.GOALS)]]] = Field(None, min_length=2, max_length=2); stage: Optional[Literal[tuple(cmo.STAGES)]] = None
    target: Optional[float] = Field(None, gt=0, le=1e11); target_orders: Optional[float] = Field(None, gt=0, le=1e9); aov: Optional[float] = Field(None, gt=0, le=1e7); ctr: Optional[float] = Field(None, gt=0, le=1); cvr: Optional[float] = Field(None, gt=0, le=1); extra: Optional[float] = Field(None, ge=0, le=1)
    seen: Optional[Dict[Literal["views", "clicks", "orders", "carts"], float]] = None; payback: bool = False; results: Optional[Dict[str, float]] = Field(None, max_length=60)
    def clean(self):
        s = self.model_dump(); s["topics"] = {k: min(1, max(.05, v)) for k, v in s["topics"].items() if k in B.TOPIC}; s["avoid"] = [r for r in s["avoid"] if r in B.RISK]
        s["results"] = {i: v for i, v in (s["results"] or {}).items() if i in B.BY and cmo.ok_num(v, 0, 1e10)} or None; s["seen"] = {k: v for k, v in (s["seen"] or {}).items() if cmo.ok_num(v, 0, 1e12)} or None
        for k in ("include", "exclude"): s[k] = [i for i in s[k] if i in B.BY]
        return s
class Turn(BaseModel):
    text: str = Field("", max_length=600); state: Optional[State] = None; action: Optional[Dict[str, Any]] = None
    history: List[str] = Field([], max_length=8); goal: Optional[str] = Field(None, max_length=600)
    aim: Optional[Literal[tuple(cmo.GOALS)]] = None; unit: Optional[str] = Field(None, max_length=40)   # the two optional boxes on the first screen. unit is the profit on one order, read only by rules

LABELS_T = ", ".join(f"{k} ({v})" for k, v in B.TOPIC.items()); LABELS_R = ", ".join(f"{k} ({v})" for k, v in B.RISK.items())
COLS = ("name", "price", "typical", "low", "high", "planned", "usual", "followers", "fit", "posts", "amount", "total_views", "cost_per_1000")
def sheet(s, p, focus=()):
    """Everything the language model may mention, as named slots. Kept short, because free limits count every word sent."""
    T = p["totals"]; f = dict(budget=F(inr(s["budget"]), "you"), expected=F(num(T["expected_views"]), "model"), total_low=F(num(T["low"]), "model"), total_high=F(num(T["high"]), "model"), spent=F(inr(T["spent"]), "price"), held=F(inr(T["held"]), "price"), unspent=F(inr(T["unspent"]), "calc"), creators=F(T["creators"], "calc"), posts=F(T["posts"], "calc"), cost_per_1000=F(B.cpm(T["spent"], T["expected_views"]), "price"))
    g, how = cmo.goal_of(s); rows = []
    f["max_posts_each"] = F(p["brief"]["max_posts"], "calc"); f["max_share"] = F(pct(p["brief"]["max_share"]), "calc")
    for k, ch in (("one_post_each", {"max_posts": 1}), ("spread_wider", {"spread": True})): q = B.plan_of({**s, **ch})["totals"]; f[f"{k}_views"] = F(num(q["expected_views"]), "model"); f[f"{k}_creators"] = F(q["creators"], "calc")
    for n, x in enumerate(p.get("campaign_tags") or []): f[f"tag{n}"] = F("#" + x["tag"], "model"); f[f"tag{n}_faster"] = F(pct(x["growth"] - 1), "model")
    L = ["slot = value", "; ".join(f"{k} = {v['v']}" for k, v in f.items())]
    def add(c, where, r=None):
        i = c["id"]; x = c["pred"]; g = {"name": F(B.name(i, s["topics"]), "data"), "price": F(inr(c["price"]), "price"), "typical": F(num(x["mid"]), "model"), "low": F(num(x["low"]), "model"), "high": F(num(x["high"]), "model"), "planned": F(num(x["avg"]), "model"), "usual": F(num(c["usual"]), "data"), "followers": F(num(c["followers"]), "data"), "fit": F(pct(B.engine_fit(c, s["topics"])), "data")}
        if r: g.update(posts=F(r["posts"], "calc"), amount=F(inr(r["amount"]), "price"), total_views=F(num(r["expected_views"]), "model"))
        g["cost_per_1000"] = F(B.cpm(c["price"], x["avg"]), "price"); f.update({f"{i}_{k}": v for k, v in g.items()})
        rows.append(f"{i} | {where} | " + " | ".join(g[k]["v"] if k in g else "-" for k in COLS) + (" | numbers to check: " + " ".join(z["text"] for z in c["audit"]["flags"]) if c["audit"]["flags"] else ""))
    for r in p["picks"][:20]: add(B.BY[r["id"]], "in the plan" if r["decision"] != "pilot" else "on trial, one post first", r)
    out = [r for r in p["rejected"] if r["id"] in focus] + p["rejected"][:3]
    for r in {r["id"]: r for r in out}.values(): add(B.BY[r["id"]], "left out, " + r["reason"])
    for i in focus:
        if i in B.BY and f"{i}_name" not in f: add(B.BY[i], "left out, rarely posts about these topics" if B.engine_fit(B.BY[i], s["topics"]) < p["brief"]["min_fit"] else "left out")
    L += [f"Creators. A slot is the id, an underscore and the column, such as {rows[0].split(' ')[0] if rows else 'C0001'}_price.", "id | status | " + " | ".join(COLS), *rows]
    if p["picks"]: m = max(r["amount"] for r in p["picks"]); L.append("Most money goes to: " + ", ".join(f"{{{{{r['id']}_name}}}}" for r in p["picks"] if r["amount"] == m) + (", the same amount each." if sum(r["amount"] == m for r in p["picks"]) > 1 else "."))
    L += [f"Campaign: {' '.join(x for x in (s.get('product'), 'for ' + s['audience'] if s.get('audience') else '') if x) or 'not named'}. Topics: {', '.join(B.TOPIC[t] for t in s['topics']) or 'any'}. Avoiding: {', '.join(B.RISK[r] for r in s['avoid']) or 'nothing'}. Goal: {cmo.label(g)} ({'stated' if how == 'you' else 'assumed'}). Creators are ranked by {B.STRATEGIES[cmo.strategy(s)]}.",   # the manager's own sales figures stay on this server
        "planned is what the plan counts on per post, typical the middle result, low to high an 80% range: about eight in ten past results landed in a range like it. usual is what the creator got before. Views are counted seven days after posting.",
        "one_post_each and spread_wider show the plan if each creator got one post, or if the money were spread over more people. max_posts_each and max_share are the most one creator can get. A repeat post is in the plan when it beats the next creator's first post on value, and it's booked only if the first does well. unspent is money the plan can't use well. tag slots are hashtags every creator is asked for, and tag_faster is how much faster than a typical hashtag it should grow in use."]
    return "\n".join(L), f
QUIET = {"hello", "thanks"}
TALK = {"ask", "why", "why_not", "cost", "budgets", "duo", "summary", "trust", "risks", "prices", "trends", "audit", "agents", "other", "busy"}   # questions: the planner works out the facts, the model writes the answer
def own_words(text, acts, notes, found, s, p, hist):
    """The answer to a question, written for it. Returns None when the prepared wording should stand."""
    ids = list(dict.fromkeys([i for a in acts for i in (a.get("ids") or []) + [a.get("who")] if i in B.BY] + U.ids_in(text) + [s.get("last")] + [i for i in B.BY if re.search(rf"creator {int(i[1:])}\b", notes)]))
    sh, facts = sheet(s, p, [i for i in ids if i][:8]); facts = {**facts, **{f"note_{k}": v for k, v in found.items() if isinstance(v, dict) and "v" in v}}
    notes = re.sub(r"\{\{(\w+)\}\}", r"{{note_\1}}", notes)
    for k in [k for k in facts if k.endswith("_name")]: notes = re.sub(rf"\b{re.escape(facts[k]['v'])}\b", f"{{{{{k}}}}}", notes)
    if any(a["type"] in ("other", "busy") for a in acts): notes = ""
    notes = " ".join(x for x in re.split(r"(?<=[.!?])\s+", notes) if "over-optimistic" not in x and ("model's error" not in x or re.search(r"accura|test|prov|proof|error|evidence|model|predict|forecast", text, re.I)))   # already allowed for in every view figure, and easy to misread as accuracy
    got = llm.write(text, sh, facts, re.sub(r"\{\{(\w+)\}\}", lambda m: f"{m[0]} [{facts[m[1]]['v']}]" if m[1] in facts else m[0], notes), hist)
    return render(finish(got, p, facts, re.search(r"left|spen[dt]|money|budget|summar|total|explain", text, re.I)), facts) if got else None

def finish(answer, p, facts, money=True):
    """Two things every model-written summary must get right: a total comes with its range, and leftover money with its reason."""
    T = p["totals"]; parts = re.split(r"(?<=[.!?])\s+", answer.strip()); left = any("{{unspent}}" in x for x in parts)
    if left and not money and (rest := [x for x in parts if "{{unspent}}" not in x]): parts, left = rest, False  # nobody asked about the leftover
    if left:
        parts = [x for x in parts if "{{unspent}}" not in x or "{{spent}}" in x]; facts["cheapest"] = F(inr(B.CHEAPEST), "price")
        if T["held"] and not any("{{held}}" in x for x in parts): parts.append("{{held}} is on hold until the trial post reports.")
        parts.append("The {{unspent}} left over can't buy another post, because the cheapest one costs {{cheapest}}." if T["unspent"] < B.CHEAPEST else "I'd keep the other {{unspent}} unspent, because no other post is worth its price within your limits.")
    text = " ".join(parts)
    if "{{expected}}" in text and not ("{{total_low}}" in text and "{{total_high}}" in text): text += " On past plans, about eight in ten real totals landed in a range like this one, {{total_low}} to {{total_high}}."
    return text

def out(s, p, old=None, say=None, offers=(), **k):
    return dict(state=s, view=B.view(s, p), changes=B.changes(old, p, s) if old and old is not p else None, reply=say, offers=list(offers), **k)

def opening(text):
    """The goal, stage and business figures already in the first message."""
    g, h, ask = G.goal_in(text, first=True); t, rest = G.target_in(text); seen, clash = G.results_in(text); a = {**t}
    if g: a.update(dict(goal_pair=[g, h]) if ask else dict(goal=g, goal2=h))
    elif t: a["goal"] = "sales"
    if G.stage_in(text): a["stage"] = G.stage_in(text)
    if v := G.aov_in(rest): a["aov"] = v
    if len(seen) > 1 and not clash: a["seen"] = seen
    return a

@app.post("/api/turn")
def turn(t: Turn, req: Request):
    ip = (req.headers.get("x-forwarded-for") or (req.client.host if req.client else "")).split(",")[0]; text = t.text.strip()
    if t.state is None:
        full = f"{t.goal}. {text}" if t.goal else text; unit = (t.unit or "").strip(); each = None if "%" in unit else U.money(unit.lower(), bare=1)
        if unit and not (each and 1 <= each <= 1e7): return {"ask": "I couldn't read that profit. Type it in rupees, like 150, or leave it blank.", "field": "unit"}
        if not full: return JSONResponse({"error": "empty"}, 400)
        lean = G.without_figures(full)  # sales targets and past results are read here by rules, and never sent to a language model
        g = U.sure_goal(full) or U.sure_goal(lean) or (llm.goal(lean, LABELS_T, LABELS_R) if may_use_llm(ip) else None) or U.goal(lean)
        cut = {k: v for k, v in U.goal(full)["topics"].items() if k not in U.goal(lean)["topics"]}   # a product named only next to a private figure, as in "40% margin on sunscreen"
        tp = {k: v for k, v in {**cut, **g["topics"]}.items() if k in B.TOPIC}
        if U.foreign(full): return {"ask": "I plan in rupees. What's your budget in ₹?", "goal": U.foreign(full)[:600]}
        if not tp: return {"ask": "I couldn't match that to a topic in my data. What does your buyer like most: beauty, fashion, food, fitness, tech, gaming, travel, home or family?" if t.goal or U.names_something(full) else "What are you launching, and who is it for?", "goal": full[:600]}
        if not g["money"]: return {"ask": "What can you spend in total?", "goal": full[:600]}
        if not B.MIN_BUDGET <= g["money"] <= B.MAX_BUDGET: return {"ask": f"I can plan for anything from {inr(B.MIN_BUDGET)} to {inr(B.MAX_BUDGET)}. What can you spend?", "goal": full[:600]}
        g["topics"] = tp; g["profit"] = U.profit_in(full)[0]; g.update(opening(full))
        if t.aim: said = g.get("goal"); g.update(goal=t.aim, goal2=said if said and said != t.aim else g.get("goal2") if g.get("goal2") != t.aim else None); g.pop("goal_pair", None)   # a goal picked on the first screen comes before one read from the sentence
        g["profit"] = each or g["profit"]; s = B.new_state(full, g); p = B.plan_of(s); return out(s, p)
    s = t.state.clean(); p = B.plan_of(s); first = p; acts, answer, facts = None, None, {}; began = time.monotonic(); by = None
    hist = "\n".join(h[:400] for h in t.history if not G.private(h)); asked_llm = failed = False
    if t.action: acts = [t.action]
    elif biz := G.read(text, s): acts = biz
    elif own := U.own_numbers(text, s): acts = own
    elif sure := U.sure_reply(text, s): acts = sure
    elif may_use_llm(ip):
        asked_llm = True; sh, facts = sheet(s, p, [i for i in U.ids_in(text) + [s.get("last")] if i]); r = llm.reply(text, s, sh, facts, hist, LABELS_T, LABELS_R); failed = r is None
        if r:
            acts, answer = r
            if not U.compound(text): acts = U.hold(text, acts)
    if acts is None:
        acts = U.reply(text, s)
        if llm.ready() and llm.resting() and acts == [{"type": "other"}]: acts = [{"type": "busy"}]
    say, offers, compare, card = [], [], None, None; s["asking"] = None; notes, found = "", {}
    for a in acts[:4]:
        if a.get("type") == "brief" and "write" not in a and may_use_llm(ip): a = {**a, "write": llm.creative}
        if a.get("type") in ("undo", "approve", "history", "memo"): return {"do": a["type"]}
        try: s, tx, f, offers, p = B.act(a, s, p)
        except (KeyError, TypeError, ValueError, AttributeError): s, tx, f, offers, p = B.act({"type": "other"}, s, p)
        notes = f"{notes} {tx}".strip(); found.update(f)
        compare = f.pop("_compare", None) or compare; card = f.pop("_card", None) or card; say += ([{"t": " "}] if say else []) + render(tx, f)
    kinds = {a.get("type") for a in acts}; question = not t.action and p is first and kinds <= TALK and not G.private(text) and not any(a.get("about") in QUIET for a in acts)
    if question and (asked_llm or may_use_llm(ip)):
        slow = time.monotonic() - began > 3.5; mine = own_words(text, acts, notes, found, s, p, hist) if acts and not failed and not (slow and answer) else None
        if not mine and answer: mine = render(finish(answer, p, facts), facts)
        say = mine or say; by = "ai" if mine else None if kinds == {"busy"} else "rules"
    elif question and llm.ready(): by = "rules"
    return out(s, p, first, say, offers, compare=compare, card=card, by=by)

@app.post("/api/approve")
def approve(s: State):
    """Approves the plan these settings make. The answer names that exact plan, and results are shown for no other."""
    p = B.plan_of(s.clean())
    return {"approval": B.approval(p)} if p["picks"] else JSONResponse({"error": "nothing to approve"}, 400)
class Memo(BaseModel): state: State; approval: Optional[str] = Field(None, max_length=64)
@app.post("/api/memo")
def memo(m: Memo):
    """The one-page memo for this exact plan. It only says approved when the approval belongs to this plan."""
    s = m.state.clean(); p = B.plan_of(s)
    return cmo.memo(s, p, m.approval) if p["picks"] else JSONResponse({"error": "nothing to write up"}, 400)
class Approved(BaseModel): state: State; approval: str = Field(max_length=64)
@app.post("/api/outcome")
def outcome(a: Approved):
    if not B._opt("outcomes.json"): return JSONResponse({"error": "no results"}, 404)
    s = a.state.clean()
    if a.approval != B.approval(B.plan_of(s)): return JSONResponse({"error": "not approved"}, 409)
    return B.outcome(s)
@app.get("/api/health")
def health(): return {"ok": True, "language_model": llm.model(), "models": [m for _, m in llm.candidates()], "data": B.META["version"], "placeholders": B.META.get("placeholders", [])}
@app.get("/", include_in_schema=False)
def home(): return FileResponse(PUB / "index.html") if (PUB / "index.html").exists() else RedirectResponse("/index.html")
if not os.getenv("VERCEL") and PUB.exists(): app.mount("/", StaticFiles(directory=PUB), name="public")  # Vercel serves public/ itself and may leave it out of the function

if __name__ == "__main__":  # python app.py
    import socket, sys, uvicorn
    with socket.socket() as k:
        k.settimeout(1)
        if k.connect_ex(("127.0.0.1", 8000)) == 0: sys.exit("An older copy of the app is still running, so your browser would keep showing the old version.\nClose the other terminal window running it (or press Ctrl+C there), then run this again.")
    from recent.web import attach  # local-only mode for your own spreadsheet; the hosted app never runs this line
    attach(app)
    print("Open http://127.0.0.1:8000"); uvicorn.run(app, host="127.0.0.1", port=8000, timeout_keep_alive=120)
