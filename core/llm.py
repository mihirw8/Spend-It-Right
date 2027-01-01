"""Claude reads the manager's message and answers open questions. It never supplies a figure:
amounts are quoted from the manager and parsed by core/fmt.py, and answers use {{slots}} that code fills.
Any failure returns None and the rules in understand.py take over, so the app keeps working."""
import os, logging
from typing import List, Literal, Optional
from pydantic import BaseModel
from core.fmt import money, percent
from core.say import unsourced

MODEL = os.getenv("LLM_MODEL", "claude-opus-5-6")
log = logging.getLogger("llm"); _client = None
def ready(): return bool(os.getenv("ANTHROPIC_API_KEY"))
def client():
    global _client
    if _client is None:
        import anthropic; _client = anthropic.Anthropic(timeout=25, max_retries=1)
    return _client

class Topic(BaseModel):
    id: str
    importance: Literal["high", "medium", "low"]
class Action(BaseModel):
    type: Literal["budget", "why_not", "why", "include", "exclude", "topics", "avoid", "allow", "spread_wider", "bet_bigger", "no_mega", "max_price", "keep", "agents", "undo", "approve"]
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

W = {"high": 1.0, "medium": .7, "low": .4}
def _ask(system, content, shape):
    r = client().messages.parse(model=MODEL, max_tokens=4000, system=system, messages=[{"role": "user", "content": content}], output_format=shape, output_config={"effort": "low"})
    if r.stop_reason != "end_turn": raise RuntimeError(f"stopped: {r.stop_reason}")
    return r.parsed_output
def _quoted(q, text):
    """Only trust an amount the manager really typed."""
    return q if q and q.lower().strip() in text.lower() else None

def goal(text, topics, risks):
    sys = f"""A brand manager describes a campaign. Work out what they are launching, who for, which creator topics suit it, and what to avoid.
Topic ids: {topics}
Risk ids: {risks}
Pick two to four topics that this audience really watches, with the product's own topic as high. Put in avoid only what the manager rules out or what would clearly hurt this brand.
product and audience are short noun phrases in the manager's words, lower case, without an article, or null. money_quote is the exact words they used for the budget, such as "₹10 lakh", or null if they gave none. Never work out or guess an amount."""
    try: g = _ask(sys, text, Goal)
    except Exception as e: log.warning("goal fell back to rules: %s", type(e).__name__); return None
    q = _quoted(g.money_quote, text)
    return {"type": "goal", "product": g.product, "audience": g.audience, "topics": {t.id: W[t.importance] for t in g.topics}, "avoid": g.avoid, "money": money(q or text, bare=1000 if q else 10_000)}

def reply(text, state, sheet, facts, history, topics, risks):
    """Returns (actions, answer) or None. answer is text with {{slots}} that has passed the no-invented-figures check."""
    sys = f"""You work beside a brand manager on a creator spending plan. Read their message and return actions, an answer, or both.

Actions change the plan or open a prepared explanation. Our planner does the arithmetic and explains the result, so leave answer null when an action covers the message.
- budget: money_change plus money_quote, the manager's exact words for the amount or percentage ("₹6,00,000", "20%").
- why_not: someone left out. creators has the id, or "biggest" for the most followed or most famous one, or "next" for the next in line or when they don't say who. why: someone in the plan.
- include, exclude: creators by id. "Them" means {state.get('last') or 'nobody yet'}.
- topics: what creators post about. avoid, allow: risk ids to rule out or permit.
- spread_wider, bet_bigger: less or more money on each creator. no_mega: no creators above a million followers. max_price: a limit per post, in money_quote.
- keep: they are happy with the current choice. agents: what each agent changed or where they disagreed. undo. approve: only when they clearly sign off the plan.
Topic ids: {topics}
Risk ids: {risks}

Use answer for questions the actions don't cover. Write two to four short sentences, plain and direct, as a colleague would: answer first, then the reason, then the doubt if there is one. Say so when the sheet can't answer it.
Every figure in an answer must be a slot from the sheet, written like {{{{budget}}}}. Don't write digits, rupee signs, percentages or number words yourself, and don't work out new figures. Creator names contain numbers, so write them as slots too. Flagged numbers are something to check, never an accusation. Prices are simulated. Use no markdown and no em dashes."""
    base = f"PLAN SHEET (slot = value)\n{sheet}\n\nRECENT CONVERSATION\n{history or 'none'}\n\nMANAGER'S MESSAGE\n{text}"; extra = ""
    for _ in range(2):
        try: r = _ask(sys, base + extra, Reply)
        except Exception as e: log.warning("reply fell back to rules: %s", type(e).__name__); return None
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
    return {"type": k}
