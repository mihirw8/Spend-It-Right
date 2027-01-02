"""A language model reads the manager's message and answers open questions. It never supplies a figure:
amounts are quoted from the manager and parsed by core/fmt.py, and answers use {{slots}} that code fills.
Any failure returns None and the rules in understand.py take over, so the app keeps working.

Several models sit behind ask(): Groq (GROQ_API_KEY, fast), Google Gemini (GEMINI_API_KEY) and Claude (ANTHROPIC_API_KEY).
Every model with a key is used, fastest first. If one is slow, full or broken, the next one is asked at once."""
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

KEYS = {"groq": "GROQ_API_KEY", "gemini": "GEMINI_API_KEY", "claude": "ANTHROPIC_API_KEY"}
# Free limits are counted per model, so a second model from the same provider is real spare room.
MODELS = {"groq": ["openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b"], "gemini": ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"], "claude": ["claude-opus-5-6"]}
def candidates():
    """(provider, model) pairs in the order to try them. LLM_PROVIDER moves one provider to the front, LLM_MODEL sets its model."""
    have = [p for p, k in KEYS.items() if os.getenv(k)]; want = os.getenv("LLM_PROVIDER", "").lower()
    if want in have: have.sort(key=lambda p: p != want)
    L = [(p, m) for p in have for m in MODELS[p]]; own = os.getenv("LLM_MODEL")
    return [(have[0], own)] + [x for x in L if x != (have[0], own)] if own and have else L
def model(): return next((m for _, m in candidates()), None)
def ready(): return bool(candidates())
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
    about: Optional[Literal[tuple(ABOUT())]] = None
    posts: Optional[int] = None
    money_quote: Optional[str] = None
    money_change: Optional[Literal["set_to", "add", "subtract", "halve", "double"]] = None
    creators: List[str] = []
    topics_mode: Optional[Literal["replace", "add", "remove"]] = None
    topics: List[Topic] = []
    risks: List[str] = []
class Goal(BaseModel):
    product: Optional[str]
    audience: Optional[str]
    topics: List[Topic]
    avoid: List[str]
    money_quote: Optional[str]
class Reply(BaseModel):
    actions: List[Action] = []
    answer: Optional[str] = None

W = {"high": 1.0, "medium": .7, "low": .5}
LIMIT = 10   # seconds for one answer, however many models it takes
HEDGE = 2.5  # if a model hasn't answered by then, ask the next one too and use whichever is first
_pool = concurrent.futures.ThreadPoolExecutor(16); _rest = {}
class Full(RuntimeError):
    """A free limit was reached. wait is how long the provider asked for."""
    def __init__(self, wait=30): super().__init__("free limit reached for now"); self.wait = wait
class Refused(RuntimeError): """The key or the model name was not accepted, so trying again soon is pointless."""
def awake(): return [c for c in candidates() if _rest.get(c, 0) <= time.monotonic()]
def resting(): return not awake()
def _ask(system, content, shape, who): return {"groq": _groq, "gemini": _gemini, "claude": _claude}[who[0]](system, content, shape, who[1])
def ask(system, content, shape, limit=None):
    """The first good answer from any model. A model that fails rests on its own; the others carry on."""
    t = time.monotonic(); end = t + (limit or LIMIT); left = awake(); run = {}; why = "every model is resting"
    while left or run:
        if left: who = left.pop(0); run[_pool.submit(_ask, system, content, shape, who)] = (who, time.monotonic())
        done, _ = concurrent.futures.wait(run, max(0, min(HEDGE if left else LIMIT, end - time.monotonic())), concurrent.futures.FIRST_COMPLETED)
        for d in done:
            who, began = run.pop(d)
            try: r = d.result()
            except Exception as e:
                why = str(e)[:200] or type(e).__name__; _rest[who] = time.monotonic() + (min(e.wait, 900) if isinstance(e, Full) else 600 if isinstance(e, Refused) else 15)
                log.warning("%s skipped after %.1f s: %s", who[1], time.monotonic() - began, why)
            else: log.info("%s answered in %.1f s", who[1], time.monotonic() - t); return r
        if time.monotonic() >= end:
            for who, _ in run.values(): _rest[who] = time.monotonic() + 15
            why = f"no answer in {time.monotonic() - t:.0f} seconds"; break
    log.warning("no model answered, so the rules did: %s", why); raise RuntimeError(why)
_find = socket.getaddrinfo
def _v4_first(*a, **k): return sorted(_find(*a, **k), key=lambda x: x[0] != socket.AF_INET)
socket.getaddrinfo = _v4_first  # Python tries addresses one by one, so a broken IPv6 route would hold up every request
def _claude(system, content, shape, model):
    r = client().messages.parse(model=model, max_tokens=4000, system=system, messages=[{"role": "user", "content": content}], output_format=shape, output_config={"effort": "low"})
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
def _post(url, body, headers):
    """One JSON request. Limits and refused keys get their own errors, so ask() knows how long to leave a model alone."""
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", "User-Agent": "python-app/1.0", **headers})  # some hosts block Python's own name
    try:
        with urllib.request.urlopen(req, timeout=LIMIT) as r: return json.load(r)
    except urllib.error.HTTPError as e:
        try: why = json.load(e)["error"]["message"].splitlines()[0][:160]
        except Exception: why = "no details"
        if e.code == 429:
            try: wait = float((e.headers or {}).get("retry-after"))
            except (TypeError, ValueError): wait = 30
            raise Full(wait) from None
        raise (Refused if e.code in (400, 401, 403, 404) else RuntimeError)(f"{e.code}: {why}") from None
def _groq(system, content, shape, model):
    sc = shape.model_json_schema(); sc = _strict(_flat(sc, sc.get("$defs", {})))
    d = _post("https://api.groq.com/openai/v1/chat/completions", {"model": model, "messages": [{"role": "system", "content": system}, {"role": "user", "content": content}], "max_completion_tokens": 1200, "temperature": .4,
        "response_format": {"type": "json_schema", "json_schema": {"name": "answer", "strict": True, "schema": sc}}, **({"reasoning_effort": "medium" if shape is Written and "120b" in model else "low", "include_reasoning": False} if "gpt-oss" in model else {"reasoning_effort": "none"} if "qwen" in model else {})}, {"Authorization": f"Bearer {os.environ['GROQ_API_KEY']}"})
    c = (d.get("choices") or [{}])[0]
    if c.get("finish_reason") != "stop": raise RuntimeError(f"stopped: {c.get('finish_reason')}")
    return shape.model_validate_json(c["message"]["content"])
def _strict(x):
    """Groq's strict mode wants every field required and nothing extra."""
    if isinstance(x, list): return [_strict(y) for y in x]
    if not isinstance(x, dict): return x
    x = {k: _strict(v) for k, v in x.items()}
    return {**x, "required": list(x["properties"]), "additionalProperties": False} if isinstance(x.get("properties"), dict) else x
def _gemini(system, content, shape, model):
    sc = shape.model_json_schema()
    d = _post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent", {"systemInstruction": {"parts": [{"text": system}]}, "contents": [{"role": "user", "parts": [{"text": content}]}],
            "generationConfig": {"maxOutputTokens": 2000, "responseMimeType": "application/json", "responseJsonSchema": _flat(sc, sc.get("$defs", {})), "thinkingConfig": {"thinkingLevel": "minimal"}}}, {"x-goog-api-key": os.environ["GEMINI_API_KEY"]})
    c = (d.get("candidates") or [{}])[0]
    if c.get("finishReason") != "STOP": raise RuntimeError(f"stopped: {c.get('finishReason') or d.get('promptFeedback', {}).get('blockReason')}")
    return shape.model_validate_json("".join(p.get("text", "") for p in c["content"]["parts"] if not p.get("thought")))
def check():
    """One tiny request to every model with a key, for set_key.py. Returns (model, seconds, problem or None) for each."""
    out = []
    for who in candidates():
        t = time.monotonic()
        try: _ask("Reply with the topic the message is about.", "A new sunscreen, budget ₹5 lakh", Goal, who); bad = None
        except Exception as e: bad = str(e) or type(e).__name__
        out.append((who[1], time.monotonic() - t, bad))
    return out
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

RULES = """Write two to five short sentences, plain and direct, the way a good colleague talks. Answer the exact question first, then give the reason, then the doubt if there is one. Use the conversation so a follow-up makes sense, and don't repeat what you already said. If the manager is worried or unhappy, take the worry seriously and say what would ease it.
Every figure must be a slot, written like {{budget}} or {{C0123_price}}. Never write digits, rupee signs, percentages or number words yourself, and never work out a new figure. Creator names contain numbers, so write them as slots too, like {{C0123_name}}.
A slot means only what its column, or the note around it, says. Never use it for anything else, and never fill a gap with the nearest slot. Every reason or comparison must be something the sheet or the notes show. If they don't show it, leave it out.
Nobody set a limit on how many creators there are. Followers don't decide views here: the plan goes by the views forecast for each creator, so never say a bigger following reaches more people or brings more views.
What you know: public TikTok posts up to January 2025, our own view forecasts, and simulated prices. What nobody here knows: who watches, their age, gender, city or country, real prices, other platforms, and how many sales a post brings. When the question depends on one of those, say so plainly and say what the manager could do instead. Never say hashtags bring more views, because our test found they don't. Flagged numbers are something to check, never an accusation. Never promise a result. General marketing advice is welcome when it helps, as long as you call it advice. If the question has nothing to do with this campaign, say so kindly and bring it back to the plan.
Use no markdown, no lists and no em dashes."""
class Written(BaseModel):
    answer: str
NEG = r"\b(?:no|not|never|cannot|without|nothing|nobody|neither|nor|unlikely)\b|n['’]t\b"
BANNED = [(r"\b(?:most|highest|bigg?\w*|larg\w*|huge|more|higher)\b.{0,12}\b(?:follow\w+|audience|accounts?)\b.*\b(?:so|means?|brings?|reach\w*|gets?|generates?)\b.*\b(?:views?|audience|reach\w*|people)\b|\bpopular creators?\b.*\bmore likely\b", "followers don't decide views"),
          (r"\b(?:capped|limited|limit|cap)\b.{0,12}(?:\bat |\bto )?\{\{(?:creators|note_n|note_wn|one_post_each_creators|spread_wider_creators)\}\}", "nobody limits the number of creators"), (r"\b(?:remaining|leftover|left over|unspent|uncommitted)\b.{0,8}\{\{(?:budget|spent)\}\}", "the whole budget isn't what's left"), (r"hashtags?\b.*\b(?:bring|get|drive|boost|increase|raise|add|mean|more)\w*\b.*\bviews", "hashtags don't bring more views"), (r"\b(?:fake|bots?|fraud\w*|cheat\w*|bought (?:followers|views|likes))\b", "don't accuse anyone"),
          (r"\bguarantee|\bpromise|\bfor certain\b|\bdefinitely will\b", "don't promise a result"), (r"\b(?:will|should|expect|likely)\b.*\b(?:sales|orders|revenue|sell)\b", "don't predict sales")]
def problems(text, facts):
    top = ["that share belongs to the few biggest creators, so name them"] if re.search(r"\{\{note_t[pv]\}\}", text) and not re.search(r"_name\}\}|\b(?:top|biggest|largest|few)\b", text) else []
    return unsourced(text, facts) + top + [why for rx, why in BANNED if re.search(rx, text, re.I) and not re.search(NEG, text, re.I)]
def tidy(text, facts):
    """Small slips that don't need a second request: a single brace, markdown, or a figure typed out that is exactly one on the sheet."""
    t = re.sub(r"(?<!\{)\{(\w+)\}(?!\})", r"{{\1}}", text or ""); t = re.sub(r"\*\*|`|^#+ ", "", t); t = " ".join(re.sub(r"\s*\u2014\s*", ", ", t).split())
    t = re.sub(r"(?<![{\w])(\w+_\w+)(?![\w}])", lambda m: f"{{{{{m[1]}}}}}" if m[1] in facts else m[0], t); t = re.sub(r"(?<=\}\}) \[[^\]]{1,40}\]", "", t)
    names = [k for k in facts if k.endswith("_name")]; solid = [k for k in facts if k not in names and re.search(r"\d", facts[k]["v"]) and len(facts[k]["v"]) > 2]
    for k in names + sorted(solid, key=lambda k: -len(facts[k]["v"])):
        t = "".join(x if x.startswith("{{") else re.sub(rf"(?<![\w.,₹]){re.escape(facts[k]['v'])}(?![\w%]|[.,]\d)", f"{{{{{k}}}}}", x, flags=re.I) for x in re.split(r"(\{\{\w+\}\})", t))
    return t
def safe(text, facts):
    """(the text that may be shown or None, what was wrong). A bad sentence after a good start is dropped; a bad start needs another try."""
    t = tidy(text, facts); parts = [x for x in re.split(r"(?<=[.!?])\s+", t) if x]; bad = [problems(x, facts) for x in parts]
    if len(parts) > 1 and not re.search(r"[.!?]['\")]?$", parts[-1]): parts.pop(); bad.pop()   # cut off in the middle of a sentence
    if not parts: return None, ["empty answer"]
    if bad[0]: return None, sum(bad, [])
    return re.sub(r"(?<=\}\}) (creators?|posts?)\b", lambda m: "" if re.search(r" (?:creators?|posts?)$", facts[re.findall(r"\{\{(\w+)\}\}", m.string[:m.start()])[-1]]["v"]) else m[0], " ".join(x for x, b in zip(parts, bad) if not b)), []  # "13 creators creators"

def write(text, sheet, facts, notes, history):
    """An answer written for this exact question. notes is what the planner worked out for it, already in slots. None if no model gives a clean one."""
    sys = "You are the planner beside a brand manager who is deciding which creators to pay. Answer their message.\n" + RULES + "\nThe planner's notes were worked out for this question and may include the result of a real re-plan, so build your answer from them when they fit. Each slot there is followed by its value in square brackets, so you can see what it means; write the slot without the brackets. If they answer a different question, ignore them and use the plan sheet. Don't copy their wording."
    base = f"PLAN SHEET\n{sheet}\n\nRECENT CONVERSATION\n{history or 'none'}\n\nPLANNER'S NOTES\n{notes or 'none'}\n\nMANAGER'S MESSAGE\n{text}"; extra = ""; t0 = time.monotonic()
    for turn in range(2):
        left = LIMIT - (time.monotonic() - t0)
        if turn and left < 3: return None
        try: r = ask(sys, base + extra, Written, left)
        except Exception: return None
        good, bad = safe(r.answer, facts)
        if good: return good
        log.info("answer sent back: %s", "; ".join(bad)); extra = f"\n\nYour last answer was rejected: {'; '.join(bad)}. Write it again, using only slots for figures."
    return None

def reply(text, state, sheet, facts, history, topics, risks):
    """Returns (actions, answer) or None. answer is text with {{slots}} that has passed the no-invented-figures check."""
    sys = f"""You work beside a brand manager on a creator spending plan. Read their message and return actions, an answer, or both.

The manager may write loosely, in imperfect English or in Hinglish. Work out what they mean. A question or worry ("why so many posts from one creator", "too risky?") never changes the plan by itself. Change the plan only when they tell you to.
Actions change the plan or look something up. Our planner does the arithmetic. Leave answer null when an action changes the plan. For a question, set the closest action if one fits, and always write answer too.
- budget: money_change plus money_quote, the manager's exact words for the amount or percentage ("₹6,00,000", "20%").
- why_not: someone left out. creators has the id, or "biggest" for the most followed or most famous one, or "next" for the next in line or when they don't say who. why: someone in the plan.
- include, exclude: creators by id. "Them" means the last creator discussed.
- topics: what creators post about. avoid, allow: risk ids to rule out or permit.
- spread_wider, bet_bigger: less or more money on each creator. no_mega: no creators above a million followers. max_price: a limit per post, in money_quote.
- pays_for_itself: whether the plan is worth it, break-even, return, or orders needed. fair_fee: the most a creator is worth paying, with ids if named. compare_budgets: what other budgets would buy, without changing the budget. cost_per_view: cost per view or best value. compare_creators: two creators side by side, both ids in creators. history: what has changed since the first plan.
- question: a question or worry about the plan. Set about to the closest id below, or leave it null when none is close, and creators if they name one.
{chr(10).join(f'  {k}: {v}' for k, v in ABOUT().items())}
- post_limit: they clearly ask for a limit on posts per creator. Set posts.
- set_goal: they tell you what the campaign is for. Set goal: efficient_exposure is the cheapest views, reliable_visibility is steady views, consideration is understanding the product, acquisition is new customers. Only when they state it, never from a question.
- diagnose: they have views or visits but few sales and wonder why. sales_target: they want to know what a sales figure would take. creator_brief: what one creator should film or say, with their id in creators. memo: a page for a CEO, CFO or boss to sign. post_roles: what each post is for. experiment: what to test first.
- keep: they are happy with the current choice. agents: what each agent changed or where they disagreed. undo. approve: only when they clearly sign off the plan.
Topic ids: {topics}
Risk ids: {risks}

How to write answer:
""" + RULES
    base = f"PLAN SHEET\n{sheet}\nLast creator discussed: {state.get('last') or 'nobody yet'}\n\nRECENT CONVERSATION\n{history or 'none'}\n\nMANAGER'S MESSAGE\n{text}"; extra = ""; t0 = time.monotonic()
    for turn in range(2):
        left = LIMIT - (time.monotonic() - t0)
        if turn and left < 3: return None
        try: r = ask(sys, base + extra, Reply, left)
        except Exception: return None
        acts = [x for x in (_action(a, text, state) for a in r.actions) if x]; good, bad = safe(r.answer, facts) if r.answer else (None, [])
        if acts or good: return acts, good
        if not bad: return None
        extra = f"\n\nYour last answer was rejected: {'; '.join(bad)}. Write it again, using only slots for figures."
    return None

def _action(a, text, state):
    k = a.type; B = state["budget"]; q = _quoted(a.money_quote, text)
    if k == "budget":
        p, c = percent(q), a.money_change
        if c == "halve": m = B / 2
        elif c == "double": m = B * 2
        elif p is not None: m = B * (1 + p) if c == "add" else B * (1 - p) if c == "subtract" else B * p
        else:
            v = money(q, bare=1000) if q and money(U.spoken(text), bare=1000) else None   # "5 million views" is not a budget
            if v is None or U.each_limit(text.lower()): return None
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
