"""Reads what a manager says about the business: the goal, a sales target, last campaign's numbers, the company's stage.
Rules only, so private figures never have to leave this server. Nothing here guesses a number."""
import re
from core.fmt import money, percent

# goal id -> words for it, English and Hinglish. Narrow goals come before the broad ones they contain.
GOALS = [
 ("retention", r"retention|repeat (?:customers?|purchases?|orders?|buyers?|sales)|(?:existing|old|current) customers|customer loyalty|loyal(?:ty)?(?: customers)?|come back (?:and|to) buy|purane customers?"),
 ("profit", r"profitab\w*|(?:make|more|maximi[sz]e|increase|earn|for|want|need|about|is|over|than) (?:a |the |our )?profits?|profits?\b(?= (?:matter|is|are|first|over|more|goal|focus|now))|munafa|break ?even|\broi\b|return on (?:investment|spend)|fayda"),
 ("acquisition", r"new (?:customers?|users?|buyers?)|customer acquisition|acqui(?:re|ring|sition)\b|sign ?-?ups?|leads\b|installs?\b|downloads?\b|naye (?:customers?|grahak)"),
 ("traffic", r"(?:web ?site|site|store|app|page) (?:visits?|visitors?|traffic|clicks?)|traffic|clicks?\b|visit(?:s|ors)? (?:to|on) (?:our|the|my) (?:web ?site|site|store|page)|link clicks"),
 ("efficient_exposure", r"(?:cheap\w*|low(?:est)?[- ]cost|low(?:est)? cost per|cost[- ]effective|cost[- ]efficient|efficient) ?(?:\w+ ){0,2}(?:views?|reach|exposure|impressions?)|(?:low|lower|lowest|reduce|less) (?:the )?cost per (?:view|thousand|1,?000)|sasta (?:views?|reach)"),
 ("reliable_visibility", r"(?:steady|reliable|consistent|predictable|dependable|stable|guaranteed|sure|safe) (?:\w+ )?(?:views?|reach|visibility|exposure|results?|numbers)|(?:no|avoid) (?:surprises|big swings|gambl\w+ on)|(?:reliability|consistency)\b"),
 ("trust", r"(?:build|gain|earn|win|brand|more|for|need|want|about|of|customer) (?:\w+ )?(?:trust|credibility)|(?:trust|credibility) (?:matter|is|first|over|more|in)|trustworth\w*|people (?:to )?(?:trust|believe)|bharosa"),
 ("consideration", r"(?:people|them|customers?|students?|buyers?|audience|everyone) (?:to |should |will )?(?:understand|learn|consider)|(?:educat\w+|teach\w*|explain\w*) (?:people|customers?|the product|our product|about|buyers?|them|students?)|product education|consideration|samjh\w*"),
 ("engagement", r"engage\w*|(?:more |get )?(?:comments|likes|shares)\b|interact\w*|build (?:a |our )?community|conversation with"),
 ("sales", r"sales?\b|sell(?:ing)?\b|revenue|orders?\b|purchases?\b|(?:people|them|students|customers|everyone|log) (?:to )?(?:buy|kharid\w*)|conver(?:t|sions?)\b|bikri|bech\w*|kharid\w*"),
 ("launch", r"(?:product |brand |big |strong |good |successful )launch\b(?! (?:a|an|our|my|the|new))|launch (?:well|buzz|hype)|buzz|hype"),
 ("awareness", r"aware\w*|(?:people|everyone|students|customers|them|log|sab) (?:to |should |must )?(?:\w+ )?(?:know|hear|recogni[sz]e|remember|notice|see|jaan\w*|pehchan\w*)|(?:get|be|become|make (?:us|it)) (?:\w+ )?(?:known|famous|noticed|popular)|visibil\w*|(?:get|spread) (?:the|our) (?:word|name)|brand (?:recall|recognition|building)|pehchan|jaan(?:e|ein|na|te)\b|naam (?:ho|bana)\w*|mash?hoor|reach\b(?! (?:out|college|students|people|working|young|women|men|parents))|exposure|views\b")]
IDS = [g for g, _ in GOALS]
_WANT = r"\b(?:want|wants|need|needs|goal|goals|focus|focus(?:es|ing|ed)?|priorit\w+|objective|aim|target|matters?|important|mainly|mostly|primarily|care|about|looking for|optimi[sz]e|maximi[sz]e|increase|boost|drive|improve|instead|first|rather|switch|change|chahiye|chahte|chahta|chahti|karna|karni|badha\w*|zyada|main|more|build|just|grow|go for|get (?:us|me|our|more)|make|help)\b"
_ENOUGH = r"(?:plenty of|enough|lots of|already (?:have|get|getting|got)|(?:don.?t|do not) (?:care|need|want|mind|worry)(?: about)?|not (?:about|for|looking for|worried about|interested in)?|no longer|forget|never mind|nahi)\s*(?:\w+ ){0,2}$"
def _hits(t):
    out, used = [], []
    for g, rx in GOALS:
        for m in re.finditer(rf"\b(?:{rx})", t):
            if not any(a < m.end() and m.start() < b for a, b in used): used.append(m.span()); out.append((m.start(), m.end(), g))
    return sorted(out)
def goal_in(text, first=False):
    """(main goal, second goal, needs asking). Two goals with no order between them are never ranked for the manager."""
    t = re.sub(r"[’`]", "'", (text or "").lower()); t = re.sub(r"\b(?:i mean|for now|right now)\b,?", " ", t); H = []
    t = re.sub(r"\b(goals?|focus|priority|aim|objective|target)((?:\s+(?:is|to|on|for|should be|now|be|as|from|=|:))*)\s+(trust|profits?)\b", r"\1\2 more \3", t)
    for a, b, g in _hits(t):
        before = re.split(r"[.;!?]|\bbut\b", t[:a])[-1]
        if re.search(_ENOUGH, before): continue
        if re.match(r"\s*(?:nahi|are fine|is fine|are enough|is enough|(?:doesn.?t|don.?t|do not|does not|isn.?t|aren.?t) (?:matter|a priority|important|our))", t[b:]): continue
        if g == "awareness" and t[a:b] == "views" and not re.search(r"(?:goal|focus|priorit|objective|matter|care|main)", t): continue   # "more views" alone asks for a better plan, not a new goal
        H.append((a, b, g))
    if first: H = [h for h in H if h[2] != "launch" or re.search(r"goal|focus|priorit|objective", t)]
    G = list(dict.fromkeys(g for _, _, g in H))
    if not G: return None, None, False
    if len(G) == 1: return G[0], None, False
    # an order stated outright
    for (a, b, g), (c, d, h) in ((x, y) for i, x in enumerate(H) for y in H[i + 1:] if x[2] != y[2]):
        mid = t[b:d]; lead = t[max(0, a - 12):a]
        gap = t[b:c]
        if re.search(r"\b(?:less|lower|kam)\b.*\bthan\b", gap) or re.search(r"\bless (?:\w+ )?$", lead) and "than" in gap: return h, g, False
        if re.search(r"\b(?:than|over|before|rather than|instead of|ahead of|then|later|followed by|se zyada|first)\b", gap) or re.search(r"^\W*(?:comes? |is |are )?first\b", gap): return g, h, False
        if re.match(r"[^.]*\b(?:secondary|second|later|next|can wait|after)\b", t[d:]): return g, h, False
    strong = [g for a, b, g in H if re.match(r"\s*(?:is|are|was|comes?|matters?)?\s*(?:\w+ )?(?:our|my|the)?\s*(?:main|first|top|biggest|number one|most important|real|key|mostly|priority|most)\b", t[b:]) or re.search(r"(?:main\w*|mostly|primar\w+|above all|most of all|especially|really|priority|important|goal|focus)(?: thing)?(?: (?:is|are|on|for))?\s*(?:\w+ )?$", t[:a])]
    if len(set(strong)) == 1: return strong[0], next(g for g in G if g != strong[0]), False
    return G[0], G[1], True
_Q = r"^\W*(?:so |and |but |ok |okay )?(?:why|what|how|who|which|when|where|is|are|will|would|can|could|does|do|did|should|shall|if)\b|\?|\bkya\b|\bkaise\b|\bkyu\w*"
def new_goal(text):
    """A later message that changes the goal, or None. Questions, and orders about creators, never do."""
    t = (text or "").lower().strip()
    if re.search(_Q, t) and not re.search(r"^(?:can|could) (?:you|we) (?:please )?(?:focus|optimi[sz]e|change|switch|go for|make)", t): return None
    if re.search(r"\b(?:creators?|influencers?|posts?)\b", t) and not re.search(r"goal|focus|switch to|aim for|priorit|objective|matters?|main", t): return None
    g, h, ask = goal_in(t)
    return (g, h, ask) if g and (re.search(_WANT, t) or len(t.split()) <= 3) else None

STAGES = [("turnaround", r"(?:sales|business|revenue|growth|we)(?: is| are|'re| has| have)? (?:\w+ )?(?:falling|dropping|down|declining|struggling|losing|shrinking|dropped|fallen)|turnaround|revive|comeback"),
 ("prelaunch", r"(?:haven.?t|not|before|yet to|about to) (?:\w+ )?launch\w*|pre-?launch|idea stage|(?:launch\w*|start\w*) next (?:week|month|quarter)"),
 ("early", r"(?:just|recently|newly) (?:launched|started|opened)|start-?up|new (?:brand|company|business)|early[- ]stage|small (?:brand|business|company)|first (?:product|year|campaign)|nobody knows (?:us|our)|d2c brand"),
 ("growth", r"growing (?:fast|quickly|brand|company|business|well)|scal(?:e|ing) up|growth[- ]stage|expanding|(?:series [abc])\b"),
 ("established", r"established|well[- ]known|market leader|(?:big|large|old|famous|leading) (?:brand|company|business)|(?:for|since) (?:\w+ )?(?:decades|\d{2} years|19\d\d)|household name")]
def stage_in(text):
    t = (text or "").lower(); return next((k for k, rx in STAGES if re.search(rf"\b(?:{rx})", t)), None)

_AMT = r"(?:₹|rs\.?|inr)?\s*\d[\d,]*(?:\.\d+)?\s*(?:crores?|cr|lakhs?|lacs?|l|k|thousand|million|m)?\b"
_S = r"(?:sales?|revenue|turnover|bikri|business|gmv)"
def target_in(text):
    """A sales target the manager names, and the message without it, so it's never mistaken for the budget. Rupees, or a number of orders."""
    t = text or ""
    for rx in (rf"({_AMT})\s*(?:rupees |rs )?(?:in|of|worth of|as|ka|ki|ke|from)?\s*(?:incremental |extra |more |new |additional |total |monthly |online )*{_S}\b(?:\s*(?:next|this|in a|per|a|every) (?:month|quarter|year|week))?", rf"\b(?:{_S}|sell(?:ing)?)\s*(?:target|goal|number)?\s*(?:is|of|worth|to|at|up to|about|around|=|:)?\s*(?:about |around )?({_AMT})(?:\s*(?:worth|next|this|in a|per) ?(?:month|quarter|year|week)?)?"):
        for m in re.finditer(rx, t, re.I):
            v = money(m[1], bare=10_000)
            if v and (re.search(r"₹|rs|inr|cr|la[kc]|[\dk ]l\b|k\b|thousand", m[1], re.I) or v >= 10_000) and not re.search(r"(?:budget|spend|spending|have|invest)\W*(?:is |of |about )?$", t[:m.start()], re.I): return dict(target=v), (t[:m.start()] + " " + t[m.end():]).strip()
    m = re.search(r"(?:want|need|get|target|goal|aim\w*|reach|chahiye|sell)\W+(?:\w+ ){0,4}?(\d[\d,]*)\s*(k|thousand|lakhs?)?\s*(?:more |new |extra )?(?:orders?|units|bottles|packs|pieces|sales|customers)\b(?! (?:per|from|for every|in every))", t, re.I)
    if m:
        v = float(m[1].replace(",", "")) * ({"k": 1e3, "t": 1e3, "l": 1e5}[m[2][0].lower()] if m[2] else 1)
        if v >= 1: return dict(target_orders=v), (t[:m.start()] + " " + t[m.end():]).strip()
    return {}, text
def aov_in(text, asked=False):
    """What one order brings in, before costs."""
    t = text or ""
    m = re.search(rf"(?:average order(?: value)?|order value|basket|ticket size|aov|each order|one order|per order|an order|selling price|sale price|mrp|(?:product|bottle|pack|unit|tube|it) (?:costs|sells (?:for|at)|is priced at)|price (?:is|of (?:one|a|each|the) \w+ is)|priced at|(?:sell|selling) (?:it|each|one|them) (?:for|at)|customers? pays?)\W*(?:is |are |of |about |around |at |comes to |worth )*({_AMT})", t, re.I) or re.search(rf"({_AMT})\s*(?:per|an|each|a|for one|for each) (?:order|bottle|pack|unit|piece|tube|box)\b", t, re.I)
    if m and not re.search(r"profit|margin|make|earn", t, re.I) and not re.search(r"\b(?:a|per|each) post\b", t, re.I): return money(m[1], bare=1)
    return money(t, bare=1) if asked and len(t) < 40 and not percent(t) else None
def extra_in(text):
    """The share of buyers who would not have bought anyway, only when the manager gives it."""
    t = (text or "").lower(); p = percent(t)
    if re.search(r"would (?:have )?(?:buy|bought|purchase\w*|come) anyway|anyway", t): x = p if p is not None else .5 if "half" in t else None; return None if x is None else round(1 - x, 4)
    return p if p and re.search(r"incremental|extra (?:buyers|orders|sales)|because of (?:the )?(?:campaign|creators)", t) else None
_M = r"(\d[\d,]*(?:\.\d+)?)\s*(k|thousand|lakhs?|million|m|l)?\s*"
_K = dict(views=r"(?:total )?(?:views|impressions|reach|plays)", clicks=r"(?:link |website |site )?(?:clicks?|visits?|visitors?)(?! per)", orders=r"(?:orders?|sales|purchases?|buyers?|customers|conversions?|sold)", carts=r"(?:add(?:ed|s)? to carts?|carts?)")
def results_in(text):
    """Last campaign's numbers, such as "100k views, 500 clicks, 5 orders". Also returns any metric given two different values."""
    t = re.sub(r"(?<=\d)\+", "", (text or "").lower()); t = re.sub(r"\b(?:no|zero) (?=orders?|sales|clicks?)", "0 ", t); got, clash = {}, []
    for k, rx in _K.items():
        v = []
        for m in re.finditer(rf"(?<![₹\d,.]){_M}(?:more |total |only )?{rx}\b", t):
            if re.search(r"(?:₹|rs\.? ?|inr ?)$", t[:m.start()]): continue
            v.append(float(m[1].replace(",", "")) * {"k": 1e3, "t": 1e3, "l": 1e5, "m": 1e6}.get((m[2] or " ")[0], 1))
        for m in re.finditer(rf"\b{rx}\s*(?:were|was|are|is|=|:)\s*(?:only |about )?{_M}", t): v.append(float(m[1].replace(",", "")) * {"k": 1e3, "t": 1e3, "l": 1e5, "m": 1e6}.get((m[2] or " ")[0], 1))
        v = list(dict.fromkeys(v))
        if v: got[k] = v[0]
        if len(v) > 1: clash.append(k)
    return got, clash
LEAK = r"(?:views?|reach|people (?:see|watch)|traffic|clicks?|visitors?).{0,40}\b(?:but|no|not|low|less|few|without|yet|still|nahi)\b.{0,24}(?:sales?|orders?|buy\w*|sell\w*|conver\w*|purchas\w*|clicks?|revenue)|(?:sales?|orders?|conversions?|revenue) (?:is|are|has been|have been|has|have|'re)? ?(?:so |very |too |really |still )?(?:low|down|falling|dropping|bad|poor|slow|dropped|declin\w*|weak|stuck|kam)\b|how (?:can|do|to|could|should) .{0,20}(?:more|increase|improve|boost|grow|get|fix) .{0,16}(?:sales|orders|customers|buyers|conversions?)|(?:nobody|no one|people (?:don.?t|aren.?t|not)|customers? (?:don.?t|aren.?t)|koi nahi) .{0,16}(?:buy\w*|order\w*|purchas\w*|kharid\w*)|low (?:sales|orders|conversions?|margins?)|(?:where|why) .{0,24}(?:losing|lose|drop\w*|leav\w*) .{0,16}(?:buyers?|customers?|sales?|people)|(?:margins?|profit) (?:is|are) (?:so |very |too )?(?:low|thin|small|tight)|(?:where|how|which step) .{0,16}(?:buyers?|customers?|people|sales) .{0,12}(?:drop|leav|los|lost|stop)\w*|find (?:the|my|our) (?:problem|leak)|what.?s (?:going )?wrong with (?:my|our) (?:sales|business|campaign|funnel)"
def leak(text): return bool(re.search(LEAK, (text or "").lower()))
def private(text):
    """True when a line holds the manager's own business figures. Those lines are kept out of what a language model is sent."""
    return bool(re.search(r"\d", text or "") and re.search(r"profit|margin|orders?\b|sales\b|revenue|aov|clicks|conver|turnover", text or "", re.I))

def rates_in(text):
    """"1% click and 3% of those buy". Each percentage must sit next to its own verb."""
    t = (text or "").lower(); c = re.search(r"(\d+(?:\.\d+)?)\s*(?:%|per ?cent)[^\d%,;]{0,24}\b(?:click|ctr)|\b(?:ctr|click(?:[- ]through)? rate)\D{0,8}(\d+(?:\.\d+)?)\s*(?:%|per ?cent)", t)
    q = re.search(r"(\d+(?:\.\d+)?)\s*(?:%|per ?cent)[^\d%,;]{0,24}\b(?:buy|order|purchase|convert)|\b(?:cvr|conversion(?: rate)?)\D{0,8}(\d+(?:\.\d+)?)\s*(?:%|per ?cent)", t)
    v = lambda m: float(m[1] or m[2]) / 100 if m else None
    return (v(c), v(q)) if c else (None, None)
def observed_in(text, ids):
    """"Creator 903 got 50k views": a result the manager reports, for one creator."""
    r, _ = results_in(text); return dict(id=ids[0], views=r["views"]) if len(ids) == 1 and set(r) == {"views"} and re.search(r"\b(?:got|has|had|reached|made|did|received|hit|only|came)\b", text, re.I) and not re.search(r"\?|\b(?:if|why|will|would|should)\b", text, re.I) else None
KEEP = {"followers", "cap", "budget", "spread", "no_mega", "avoid", "exclude", "include", "max_price", "max_posts", "cheaper", "allow"}
def read(text, s, later=True):
    """Every business fact in a message, as actions. None when there isn't one, so ordinary messages go on as before."""
    from core import understand as U
    A, asked = [], s.get("asking"); t = text or ""; ids = U.ids_in(t)
    if re.search(r"\b(?:reset|forget|clear|delete|erase|wipe)\b.{0,30}\b(?:business|details|context|memory|what (?:you know|i told)|everything about|my (?:numbers|figures|data))", t, re.I): return [{"type": "forget"}]
    if re.search(r"what (?:do|have) you (?:know|remember\w*|learn\w*)(?: about)? ?(?:us|me|my|our)?", t, re.I) and not ids: return [{"type": "known"}]
    if re.search(r"\bmemo\b|(?:ceo|cfo|finance|board|investor|management)\b.{0,24}\b(?:summary|report|page|version|document|note|approval|approve|convince|show)|(?:summary|report|page|document|write.?up|one.?pager)\b.{0,20}\b(?:for|to) (?:the |my |our )?(?:ceo|cfo|finance|board|management|investors?)|one.?pager", t, re.I): return [{"type": "memo"}]
    if re.search(r"\bbriefs?\b(?! (?:me|look|moment))|what (?:should|must|will|can) (?:creator )?\d+ (?:say|post|make)|what (?:should|must) (?:he|she|they|this creator) (?:say|film)|\bhook\b|call to action|\bcta\b|script for", t, re.I) and not re.search(r"\bbudget\b", t, re.I): return [{"type": "brief", "ids": ids}]
    if re.search(r"funnel|(?:what|which) (?:is|are)?.{0,16}\b(?:role|job|purpose)s?\b.{0,20}\b(?:post|creator)s?|what (?:is|are) (?:each|these|the|every) posts? for", t, re.I): return [{"type": "roles"}]
    if re.search(r"\bexperiments?\b|what (?:can|could|will|should) we (?:learn|test)|\ba/?b test|test (?:plan|first)|try (?:two|different) (?:messages|hooks|ideas)", t, re.I): return [{"type": "experiment"}]
    if re.search(r"\b(?:ceo|cfo)\b", t, re.I) and len(t.split()) <= 6: return [{"type": "memo"}]
    if re.search(r"what(?:.?s| is| are)? (?:my|our|the|your) (?:current |main |campaign |business )?goals?\b|what are (?:you|we) (?:aiming|optimi[sz]ing) for", t, re.I): return [{"type": "aim"}]
    if re.search(r"^why .*\bplan\b.*\bchang\w*|what (?:just )?changed", t, re.I): return [{"type": "history"}]
    m = re.search(r"^\W*(?:so |and |but |ok |okay )?(?:what (?:if|happens if|would happen if)|should|shall|suppose|would it be better)\b(.*)", t, re.I)
    if m:
        g, h, ask = goal_in(m[1])
        return [{"type": "goal", "goal": g, "goal2": h, "look": True}] if g and re.search(r"focus|goal|aim|priorit|switch|optimi[sz]e|go for|want|choose|pick", m[1], re.I) else None
    o = observed_in(t, ids)
    if o: return [{"type": "observed", **o}]
    got, clash = results_in(t); per = U.order_rate(t) if not (got.get("views", 0) >= 5000 or "clicks" in got) else None
    c, q = rates_in(t); tgt, rest = target_in(t); aov = aov_in(rest, asked == "aov"); more = extra_in(t); profit, _ = U.profit_in(rest)
    if c: A.append({"type": "rates", "ctr": c, "cvr": q})
    elif asked in ("clicks", "rate") and not got and not tgt and asked == "clicks" and len(t) < 30:
        n = re.search(_M, t.lower()); n = n and float(n[1].replace(",", "")) * {"k": 1e3, "t": 1e3, "l": 1e5, "m": 1e6}.get((n[2] or " ")[0], 1)
        if n is not None: A.append({"type": "diagnose", "seen": {"clicks": n}})
    elif per is None and (len(got) > 1 or got and (set(got) - {"views"} and s.get("seen") and not tgt)): A.append({"type": "diagnose", "seen": got, "clash": clash})
    elif leak(t) and not tgt: A.append({"type": "diagnose", "seen": got, "margin": bool(re.search(r"margin|profit", t, re.I))})
    if not tgt and re.search(r"\b(?:sales?|orders?|revenue) target|target (?:for|of) (?:sales|orders|revenue)|how many views .{0,40}\b(?:sales|orders|sell|target)|(?:sales|orders|target) .{0,24}how many views", t, re.I): tgt = {"ask": True}
    if tgt or aov or more is not None:
        if profit: A.append({"type": "worth", "profit": profit})
        if per: A.append({"type": "rate", "rate": per})
        A.append({"type": "target", **tgt, "aov": aov, "extra": more})
    g = new_goal(t) if later and not tgt else None
    if g and (profit or per or c or got or aov) and not re.search(r"goal|focus|priorit|want|need|aim\b", t, re.I): g = None   # "we make ₹200 per order" is a figure, not a goal
    if g and not (A and A[-1]["type"] == "diagnose"): A.insert(0, {"type": "goal", "goal": g[0], "goal2": g[1], "ask": g[2]})
    st = stage_in(t) if later and not re.search(_Q, t.lower()) else None
    if st and not (A and A[-1]["type"] == "diagnose" and st == "turnaround"): A.insert(0, {"type": "stage", "stage": st})
    if not A: return None
    # anything else asked for in the same message, such as a new budget
    others = []
    for x in re.split(r"[.;!](?!\d)|,(?!\d)|\band\b|\bbut\b|\bthen\b", rest if tgt else t):
        if len(x.strip()) < 5 or _hits(x.lower()) or results_in(x)[0] or aov_in(x) or stage_in(x) or U.profit_in(x)[0] or extra_in(x) is not None or any(rates_in(x)): continue
        others += [a for a in U.reply(x.strip(), {**s, "asking": None}) if a["type"] in KEEP]
    return others + A
def without_figures(text):
    """A first message with sales targets, past results and order values taken out, so none of them is read as the budget."""
    from core import understand as U
    _, t = target_in(text); _, t = U.profit_in(t); out = []
    for x in re.split(r"(?<=[.;!?])\s+|(?<=,)\s+(?=\d|we|our|i\b|last|and)", t):
        if len(results_in(x)[0]) > 1 or results_in(x)[0] and re.search(r"\b(?:got|had|last|were|only)\b", x, re.I) or aov_in(x): continue
        out.append(x)
    return " ".join(out)
