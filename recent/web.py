"""Pages for the local-only mode. attach() is called only by `python app.py`, so the hosted app has none of this."""
import os, pathlib, re
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from starlette.routing import Mount, Route
from core import understand as U
from core.brain import MIN_BUDGET, MAX_BUDGET
from core.fmt import inr, money
from recent import data as R

HERE = pathlib.Path(__file__).parent; STORE = HERE.parent / "local_data"; MAX_BYTES = 15_000_000
web = FastAPI(docs_url=None, redoc_url=None, openapi_url=None); _D = {}
@web.middleware("http")
async def only_this_computer(req: Request, call_next):
    """Another website open in the same browser must not be able to read or send anything here."""
    if (req.headers.get("host") or "").rsplit(":", 1)[0] not in ("127.0.0.1", "localhost") or (req.method == "POST" and req.headers.get("x-local") != "1"): return JSONResponse({"error": "This page only works on the computer running it."}, 403)
    r = await call_next(req); r.headers["Cache-Control"] = "no-store"; r.headers["Referrer-Policy"] = "no-referrer"; r.headers["Content-Security-Policy"] = "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'"; return r
def loaded():
    """The newest spreadsheet in local_data, read again only when it changes."""
    f = max((p for p in STORE.glob("*") if p.suffix.lower() in (".xlsx", ".csv") and not p.name.startswith("~$")), key=lambda p: p.stat().st_mtime, default=None) if STORE.exists() else None
    if not f: return None
    k = (str(f), f.stat().st_mtime)
    if _D.get("k") != k: _D.update(k=k, d=R.read(f.read_bytes()))
    return _D["d"]
@web.get("/")
def page(): return FileResponse(HERE / "index.html")
@web.get("/page.js")
def script(): return FileResponse(HERE / "page.js", media_type="text/javascript")
@web.get("/status")
def status():
    try: d = loaded()
    except ValueError as e: return {"error": str(e)}
    return {"file": R.about(d), "menu": R.menu(d)} if d else {"file": None}
@web.post("/file")
async def file(req: Request):
    raw = await req.body()
    if len(raw) > MAX_BYTES: return JSONResponse({"error": "This file is too large."}, 400)
    try: R.read(raw)
    except ValueError as e: return JSONResponse({"error": str(e)}, 400)
    STORE.mkdir(exist_ok=True); p = STORE / ("recent.xlsx" if raw[:2] == b"PK" else "recent.csv"); p.write_bytes(raw); return status()

def turn(d, text, s, names):
    """One message in, one plan out. Rules only: nothing typed or read here is sent to a language model."""
    t = text.lower(); say = None; g = U.goal(text); known = {c["id"] for c in d["creators"]}
    ids = [int(x) for x in re.findall(r"\bcreators?\s+(\d{1,4})\b", t) if int(x) in known]; q = re.search(r"\?|^(?:why|how|what|is|are|can i|should|who)\b", t)
    if s and ids and re.search(r"\b(?:drop|remove|without|exclude|don'?t (?:want|like))\b", t): s["exclude"] = sorted({*s["exclude"], *ids}); say = "Done. " + R.say_join(f"Creator {i}" for i in ids) + (" is out." if len(ids) == 1 else " are out.")
    elif s and ids and re.search(r"\b(?:add|include|bring back|put back)\b", t) and set(ids) & set(s["exclude"]): s["exclude"] = [i for i in s["exclude"] if i not in ids]; say = "Back in the running. They still have to be worth the price."
    elif s and ids:
        p = R.plan(d, s, names); r = next((r for r in p["picks"] + p["rest"] if r["id"] == ids[0]), None)
        say = f"{r['name']}: {r['why']} I'd count on about {r['est_t']} views a post. {r['basis']} " + (r.get("out") or " ".join(r["notes"])) if r else f"Creator {ids[0]} didn't post about {' or '.join(R.LABEL.get(k, k) for k in R.product_topics(s['topics']))} this week, or I have no reel views to judge them by."
    elif s and not g["topics"] and (b := [a for a in U.reply(text, {"budget": s["budget"], "topics": {}}) if a["type"] == "budget"]):
        if not MIN_BUDGET <= b[0]["money"] <= MAX_BUDGET: return {"ask": f"I can plan for anything from {inr(MIN_BUDGET)} to {inr(MAX_BUDGET)}."}
        s["budget"] = b[0]["money"]; say = f"The budget is now {inr(s['budget'])}."
    elif s and q and not money(text): say = "Every figure here comes from your spreadsheet: real views from one week of each creator's own reels. I take the middle one as a rough estimate and divide by a simulated price. Our trained model isn't used, because it needs at least ten older posts. Ask about one creator by number, change the budget, or describe another product."
    elif g["topics"]:
        b = g["money"] or (s or {}).get("budget")
        if not b: return {"ask": "What can you spend in total? Put it in the same sentence, like ₹10 lakh."}
        if not MIN_BUDGET <= b <= MAX_BUDGET: return {"ask": f"I can plan for anything from {inr(MIN_BUDGET)} to {inr(MAX_BUDGET)}."}
        s = {"topics": g["topics"], "budget": b, "exclude": []}
    else: return {"ask": "Tell me the product and the budget, like: a tea brand, ₹10 lakh." if not s else "I didn't catch that. Name a product, change the budget, or ask about a creator by number."}
    return {"state": s, "say": say, "plan": R.plan(d, s, names)}
@web.get("/all")
def everyone(names: bool = False):
    try: d = loaded()
    except ValueError as e: return JSONResponse({"error": str(e)}, 400)
    return {"all": R.everyone(d, names) if d else []}
@web.post("/plan")
async def plan(req: Request):
    try: d = loaded()
    except ValueError as e: return JSONResponse({"error": str(e)}, 400)
    if not d: return JSONResponse({"error": "Choose your spreadsheet first."}, 400)
    j = await req.json(); s = j.get("state"); names = j.get("names") is True
    try: s = {"topics": {k: float(v) for k, v in s["topics"].items() if k in R.LABEL}, "budget": min(MAX_BUDGET, max(MIN_BUDGET, float(s["budget"]))), "exclude": [int(x) for x in s["exclude"]][:500]} if s else None
    except (KeyError, TypeError, ValueError, AttributeError): s = None
    text = str(j.get("text") or "").strip()[:600]
    if not text and s: return {"state": s, "plan": R.plan(d, s, names)}
    return turn(d, text, s, names)

def attach(app):
    """Adds /recent and a link to it on the start page. Refuses on a host."""
    if os.environ.get("VERCEL"): return False
    html = (HERE.parent / "public" / "index.html").read_text(encoding="utf-8"); cut = '<p class="fine">'
    home = html.replace(cut, '<p class="fine"><a href="/recent/" style="color:#fff">Try it on your recent Instagram creators</a> (only on this computer)</p>\n    ' + cut, 1)
    app.router.routes[:0] = [Route("/", lambda req: HTMLResponse(home)), Route("/recent", lambda req: RedirectResponse("/recent/")), Mount("/recent", web)]; return True
