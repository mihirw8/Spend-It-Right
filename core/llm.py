"""A language model reads the manager's message and answers open questions. It never supplies a figure:
amounts are quoted from the manager and parsed by core/fmt.py, and answers use {{slots}} that code fills.
Any failure returns None and the rules in understand.py take over, so the app keeps working.

Two providers sit behind _ask(): Google Gemini (free tier, set GEMINI_API_KEY) and Claude (set ANTHROPIC_API_KEY).
If both keys are set, Gemini is used unless LLM_PROVIDER=claude."""
import concurrent.futures, json, logging, os, pathlib, re, socket, time, urllib.error, urllib.request
from typing import List, Literal, Optional
from pydantic import BaseModel
from core.answers import ABOUT
from core.fmt import money, percent
from core.say import unsourced
from core import understand as U

log = logging.getLogger("uvicorn.error"); _client = None
ENV = pathlib.Path(__file__).resolve().parent.parent / ".env"
if ENV.exists():  # local runs only: set_key.py writes this file and Git ignores it
    for line in ENV.read_text(encoding="utf-8-sig", errors="ignore").splitlines():
        k, eq, v = line.partition("=")
        if eq and not k.strip().startswith("#"): os.environ.setdefault(k.strip(), v.strip().strip("\"'"))

DEFAULT = {"gemini": "gemini-3.5-flash-lite", "claude": "claude-opus-5-6"}
def provider():
    have = [p for p, k in (("gemini", "GEMINI_API_KEY"), ("claude", "ANTHROPIC_API_KEY")) if os.getenv(k)]
    want = os.getenv("LLM_PROVIDER", "").lower(); return want if want in have else have[0] if have else None
def model(): return os.getenv("LLM_MODEL") or DEFAULT.get(provider())
def ready(): return provider() is not None
def client():
    global _client
    if _client is None:
        import anthropic; _client = anthropic.Anthropic(timeout=LIMIT, max_retries=0)
    return _client

class Topic(BaseModel):
    id: str
    importance: Literal["high", "medium", "low"]
class Action(BaseModel):
    type: Literal["budget", "why_not", "why", "include", "exclude", "topics", "avoid", "allow", "spread_wider", "bet_bigger", "no_mega", "max_price", "keep", "agents", "pays_for_itself", "fair_fee", "compare_budgets", "cost_per_view", "compare_creators", "history", "question", "post_limit", "undo", "approve", "set_goal", "diagnose", "sales_target", "creator_brief", "memo", "post_roles", "experiment"]
    goal: Optional[Literal["awareness", "launch", "efficient_exposure", "reliable_visibility", "consideration", "trust", "engagement", "traffic", "acquisition", "sales", "profit", "retention"]] = None
    about: Optional[Literal[tuple(ABOUT())]]
    posts: Optional[int]
    money_quote: Optional[str]
    money_change: Optional[Literal["set_to", "add", "subtract", "halve", "double"]]
    creators: List[str]
    topics_mode: Optional[Literal["replace", "add", "remove"]]
    topics: List[Topic]
    risks: List[str]
class Goal(BaseModel):
    product: Optional[str]
    audience: Optional[str]
    topics: List[Topic]
    avoid: List[str]
    money_quote: Optional[str]
class Reply(BaseModel):
    actions: List[Action]
    answer: Optional[str]

W = {"high": 1.0, "medium": .7, "low": .5}
LIMIT = 12  # seconds. The free tier can take 5 to 9 on a busy day, and nobody should wait much longer than that
REST = 60   # after a failure, answer by rules for this long instead of making every message wait
_pool = concurrent.futures.ThreadPoolExecutor(8); _rest_until = 0.0
def resting(): return time.monotonic() < _rest_until
def _ask(system, content, shape): return (_gemini if provider() == "gemini" else _claude)(system, content, shape)
def ask(system, content, shape):
    """_ask() with a hard time limit, a short rest after any failure, and its time in the log."""
    global _rest_until
    t = time.monotonic()
    try: r = _pool.submit(_ask, system, content, shape).result(LIMIT)
    except Exception as e:
        _rest_until = time.monotonic() + REST; why = f"no answer in {LIMIT} seconds" if isinstance(e, concurrent.futures.TimeoutError) else str(e)[:200] or type(e).__name__
        log.warning("language model skipped after %.1f s, rules used for the next minute: %s", time.monotonic() - t, why); raise
    log.info("language model answered in %.1f s", time.monotonic() - t); return r
_find = socket.getaddrinfo
def _v4_first(*a, **k): return sorted(_find(*a, **k), key=lambda x: x[0] != socket.AF_INET)
socket.getaddrinfo = _v4_first  # Python tries addresses one by one, so a broken IPv6 route would hold up every request
def _claude(system, content, shape):
    r = client().messages.parse(model=model(), max_tokens=4000, system=system, messages=[{"role": "user", "content": content}], output_format=shape, output_config={"effort": "low"})
    if r.stop_reason != "end_turn": raise RuntimeError(f"stopped: {r.stop_reason}")
    return r.parsed_output
def _flat(x, defs):
    """Pydantic's JSON schema in the plain subset Gemini documents: no $ref, and null as a type instead of anyOf."""
    if isinstance(x, list): return [_flat(y, defs) for y in x]
    if not isinstance(x, dict): return x
    if "$ref" in x: return _flat(defs[x["$ref"].split("/")[-1]], defs)
    if "anyOf" in x:
        real = [_flat(y, defs) for y in x["anyOf"] if y.get("type") != "null"][0]; real["type"] = [real["type"], "null"]
        if "enum" in real: real["enum"] = real["enum"] + [None]
        return real
    return {k: {n: _flat(y, defs) for n, y in v.items()} if k == "properties" else _flat(v, defs) for k, v in x.items() if k not in ("$defs", "title", "default")}
def _gemini(system, content, shape):
    sc = shape.model_json_schema()
    body = {"systemInstruction": {"parts": [{"text": system}]}, "contents": [{"role": "user", "parts": [{"text": content}]}],
            "generationConfig": {"maxOutputTokens": 4000, "responseMimeType": "application/json", "responseJsonSchema": _flat(sc, sc.get("$defs", {})), "thinkingConfig": {"thinkingLevel": "minimal"}}}
    req = urllib.request.Request(f"https://generativelanguage.googleapis.com/v1beta/models/{model()}:generateContent", json.dumps(body).encode(), {"Content-Type": "application/json", "x-goog-api-key": os.environ["GEMINI_API_KEY"]})
    try:
        with urllib.request.urlopen(req, timeout=LIMIT) as r: d = json.load(r)
    except urllib.error.HTTPError as e:
        try: why = json.load(e)["error"]["message"].splitlines()[0][:160]
        except Exception: why = "no details"
        raise RuntimeError("free limit reached for now" if e.code == 429 else f"{e.code}: {why}") from None
    c = (d.get("candidates") or [{}])[0]
    if c.get("finishReason") != "STOP": raise RuntimeError(f"stopped: {c.get('finishReason') or d.get('promptFeedback', {}).get('blockReason')}")
    return shape.model_validate_json("".join(p.get("text", "") for p in c["content"]["parts"] if not p.get("thought")))
def check():
    """One tiny request, for set_key.py. Returns None when the key works, or the reason it doesn't."""
    try: _ask("Reply with the topic the message is about.", "A new sunscreen, budget ₹5 lakh", Goal); return None
    except Exception as e: return str(e) or type(e).__name__
def _quoted(q, text):
    """Only trust an amount the manager really typed."""
    return q if q and q.lower().strip() in text.lower() else None

def goal(text, topics, risks):
    sys = f"""A brand manager describes a campaign. Work out what they are launching, who for, which creator topics suit it, and what to avoid.
Topic ids: {topics}
Risk ids: {risks}
Pick two to four topics that this audience really watches, with the product's own topic as high. Put in avoid only what the manager rules out or what would clearly hurt this brand.
product and audience are short noun phrases in the manager's words, lower case, without an article, or null. money_quote is the exact words they used for the budget, such as "₹10 lakh", or null if they gave none. Never work out or guess an amount."""
    try: g = ask(sys, text, Goal)
    except Exception: return None
    q = _quoted(g.money_quote, text)
    return {"type": "goal", "product": g.product, "audience": g.audience, "topics": {t.id: W[t.importance] for t in g.topics}, "avoid": g.avoid, "money": money(q or U.profit_in(text)[1], bare=1000 if q else 10_000)}

class Lines(BaseModel):
    opening: str
    message: str
    call_to_action: str
CLAIM = re.compile(r"\b(?:best|number one|guarantee\w*|proven|clinical\w*|dermatolog\w*|doctor\w*|cure\w*|heal\w*|treat\w*|prevent\w*|cancer|safest|miracle|instant\w*|permanent\w*|approved by|scientific\w*|risk[- ]free|better than|lose weight|burn fat|free|discount|sale|off)\b", re.I)
def creative(x):
    """A hook, a message and a call to action for one post. It sees the product and topic only, never a figure or a creator. None if it breaks a rule."""
    sys = """Write three short lines for a creator who will make one short video about a product.
opening: what happens or is said in the first three seconds, as an instruction to the creator. message: the single idea the video should leave behind. call_to_action: what viewers are asked to do.
Write each as one plain sentence, specific to the product and audience. Use no digits, prices, discounts, statistics, health or performance claims, comparisons with other brands or promises. Don't say anything about the creator's style or audience. Don't mention anything on the avoid list. No hashtags, no quotation marks, no em dashes."""
    try: r = ask(sys, json.dumps(x), Lines)
    except Exception: return None
    L = [" ".join(t.split()) for t in (r.opening, r.message, r.call_to_action)]
    ok = all(8 < len(t) < 220 and not re.search(r"[\d₹%#\u2014<>]", t) and not CLAIM.search(t) and not U.risks_in(t) for t in L)
    return L if ok else None

def reply(text, state, sheet, facts, history, topics, risks):
    """Returns (actions, answer) or None. answer is text with {{slots}} that has passed the no-invented-figures check."""
    sys = f"""You work beside a brand manager on a creator spending plan. Read their message and return actions, an answer, or both.

The manager may write loosely or in imperfect English. Work out what they mean. A question or worry ("why so many posts from one creator", "too risky?") never changes the plan by itself: answer it with question, and the offer to change comes with the answer. Change the plan only when they tell you to.
Actions change the plan or open a prepared explanation. Our planner does the arithmetic and explains the result, so leave answer null when an action covers the message.
- budget: money_change plus money_quote, the manager's exact words for the amount or percentage ("₹6,00,000", "20%").
- why_not: someone left out. creators has the id, or "biggest" for the most followed or most famous one, or "next" for the next in line or when they don't say who. why: someone in the plan.
- include, exclude: creators by id. "Them" means {state.get('last') or 'nobody yet'}.
- topics: what creators post about. avoid, allow: risk ids to rule out or permit.
- spread_wider, bet_bigger: less or more money on each creator. no_mega: no creators above a million followers. max_price: a limit per post, in money_quote.
- pays_for_itself: whether the plan is worth it, break-even, return, or orders needed. fair_fee: the most a creator is worth paying, with ids if named. compare_budgets: what other budgets would buy, without changing the budget. cost_per_view: cost per view or best value. compare_creators: two creators side by side, both ids in creators. history: what has changed since the first plan.
- question: a question or worry about the plan, in any wording or broken English. Set about to the closest id below, and creators if they name one. These answers come from the plan's real figures, so prefer them to writing your own.
{chr(10).join(f'  {k}: {v}' for k, v in ABOUT().items())}
- post_limit: they clearly ask for a limit on posts per creator. Set posts.
- set_goal: they tell you what the campaign is for. Set goal: efficient_exposure is the cheapest views, reliable_visibility is steady views, consideration is understanding the product, acquisition is new customers. Only when they state it, never from a question.
- diagnose: they have views or visits but few sales and wonder why. sales_target: they want to know what a sales figure would take. creator_brief: what one creator should film or say, with their id in creators. memo: a page for a CEO, CFO or boss to sign. post_roles: what each post is for. experiment: what to test first.
- keep: they are happy with the current choice. agents: what each agent changed or where they disagreed. undo. approve: only when they clearly sign off the plan.
Topic ids: {topics}
Risk ids: {risks}

Use answer for questions the actions don't cover. Write two to four short sentences, plain and direct, as a colleague would: answer first, then the reason, then the doubt if there is one. Say so when the sheet can't answer it.
Every figure in an answer must be a slot from the sheet, written like {{{{budget}}}}. Don't write digits, rupee signs, percentages or number words yourself, and don't work out new figures. Creator names contain numbers, so write them as slots too. Flagged numbers are something to check, never an accusation. Prices are simulated. Use no markdown and no em dashes."""
    base = f"PLAN SHEET (slot = value)\n{sheet}\n\nRECENT CONVERSATION\n{history or 'none'}\n\nMANAGER'S MESSAGE\n{text}"; extra = ""; t0 = time.monotonic()
    for turn in range(2):
        if turn and time.monotonic() - t0 > 5: return None
        try: r = ask(sys, base + extra, Reply)
        except Exception: return None
        acts = [x for x in (_action(a, text, state) for a in r.actions) if x]
        bad = unsourced(r.answer, facts) if r.answer else []
        if not bad: return (acts, r.answer) if acts or r.answer else None
        if acts: return acts, None
        extra = f"\n\nYour last answer was rejected: {'; '.join(bad)}. Write it again using only slots for figures."
    return None

def _action(a, text, state):
    k = a.type; B = state["budget"]; q = _quoted(a.money_quote, text)
    if k == "budget":
        p, c = percent(q), a.money_change
        if c == "halve": m = B / 2
        elif c == "double": m = B * 2
        elif p is not None: m = B * (1 + p) if c == "add" else B * (1 - p) if c == "subtract" else B * p
        else:
            v = money(q, bare=1000) if q else None
            if v is None: return None
            m = B + v if c == "add" else B - v if c == "subtract" else v
        return {"type": "budget", "money": m}
    if k == "max_price": v = money(q, bare=500) if q else None; return {"type": k, "money": v} if v else None
    if k in ("why_not", "why"): return {"type": k, "who": (a.creators or ["next"])[0]}
    if k in ("include", "exclude"): return {"type": k, "ids": a.creators} if a.creators else None
    if k == "topics":
        t = {x.id: W[x.importance] for x in a.topics}
        return {"type": k, "remove": list(t)} if a.topics_mode == "remove" else {"type": k, "set" if a.topics_mode == "replace" else "add": t} if t else None
    if k in ("avoid", "allow"): return {"type": k, "risks": a.risks} if a.risks else None
    if k in ("spread_wider", "bet_bigger"): return {"type": "spread", "on": k == "spread_wider"}
    if k == "question": return {"type": "ask", "about": a.about, "ids": a.creators} if a.about else None
    if k == "post_limit": return {"type": "max_posts", "n": a.posts} if a.posts and a.posts > 0 and re.search(rf"\b(?:{a.posts}|one|two|three|single|only|once|twice)\b", text, re.I) else None
    if k == "pays_for_itself": return {"type": "worth"}
    if k == "set_goal": return {"type": "goal", "goal": a.goal} if a.goal else None
    if k == "diagnose": return {"type": "diagnose"}
    if k == "sales_target": return {"type": "target"}
    if k == "creator_brief": return {"type": "brief", "ids": a.creators}
    if k == "post_roles": return {"type": "roles"}
    if k == "fair_fee": return {"type": k, "ids": a.creators}
    if k == "compare_budgets": return {"type": "budgets", "amounts": U.amounts(text)}
    if k == "compare_creators": return {"type": "duo", "ids": a.creators + ([state["last"]] if len(a.creators) == 1 and state.get("last") else [])}
    if k == "cost_per_view": return {"type": "cost"}
    return {"type": k}
