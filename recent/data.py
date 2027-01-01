"""Reads the spreadsheet and plans from it. One week per creator is too little for our trained model, which needs ten older posts,
so every estimate here is only the middle of a creator's own reels. Nothing in this file calls a language model or the internet."""
import csv, datetime, io, re, statistics, zipfile
import xml.etree.ElementTree as ET
from core.fmt import inr, num, pct

NEED = ["handle", "followers", "post_url", "post_type", "post_date", "views", "likes", "caption"]
MAX_SHARE, MIN_VALUE, MAX_MEGA = .35, .7, 2  # the same limits as the main planner
# what a caption has to mention -> topic. Hashtags are matched on parts, so #marbletulsipot counts as home.
WORDS = {"food": (r"food|recipe|restaurant|cook\w*|snacks?|dal ?bati|dal ?baati|biryani|dessert|दाल बाटी|रेस्टोरेंट|खाना", "food|recipe|restaurant|dalbati|biryani"), "coffee": (r"teas?|chai|coffee|home ?cafe|matcha|चाय", "coffee|homecafe|chai"),
 "home": (r"(?:room|home|house|wall) ?decor|decor|furniture|planters?|cozy home|hangings?|interiors?", "(?:home|room|wall|house)decor|furniture|planter|tulsipot|interior"), "art": (r"diy|crafts?\w*|craftsmanship|resin|paint(?:ed|ing)|handmade|hand ?painted|artisans?|upcycl\w*|demoulding", "^diy|diy$|craft|upcycl|resin|handmade"),
 "fashion": (r"jewels?|jewell?ery|outfits?|saree|shawl|gamosa|handwoven|textile|dresses|fashion|workout wear|ootd", "fashion|jewel|saree|ootd|outfit"), "fitness": (r"gym|workout|fitness|yoga", "gym|workout|fitness|yoga"), "travel": (r"travel\w*|trip|tour|thailand|hotel|beach|luggage|trek\w*", "travel|tour|trip|trek|beach"),
 "parenting": (r"bab(?:y|ies)|toddler|dad(?:dy)?|mom|parent\w*|toys?|kids?", "baby|daddy|parent|kids|daughter"), "tech": (r"phone|smartphone|laptop|gadgets?|samsung|iphone|earbuds", r"galaxyai|galaxys\d|samsung|iphone|tech|gadget"), "comedy": (r"funny|memes?|comedy", "funny|meme|comedy"), "books": (r"bookstagram|books?|reading", "bookstagram|books"),
 "sports": (r"kho ?-?kho|cricket|football|turnament|tournament|yoddha race", "sport|cricket|football|khokho"), "skincare": (r"skin ?care|sunscreen|spf|serum|moisturi[sz]er|acne", "skincare|sunscreen"), "makeup": (r"make ?up|lipstick|beauty|mascara|kajal", "makeup|beauty|mua"), "hair": (r"hair ?care|shampoo|hair oil|haircut", "haircare|haircut"),
 "health": (r"healthy|nutrition|wellness|protein", "healthy|nutrition|wellness"), "student": (r"college|campus|students?|hostel|exams?", "college|student|campus"), "lifestyle": (r"(?:mini )?vlogs?|day in my life|daily life", "vlog|dailylife"), "gaming": (r"gaming|gamer|esports|bgmi", "gaming|gamer|bgmi"),
 "music": (r"songs?|music|album", "newsong|music"), "dance": (r"dance|choreography", "dance"), "money": (r"invest\w*|finance|real estate|property|savings", "finance|realestate|investing"), "pets": (r"dogs?|puppy|cats?|kitten", "dogsof|catsof|pets")}
SHORT = {"food": "Food", "coffee": "Tea and coffee", "home": "Home", "art": "Craft", "fashion": "Fashion", "fitness": "Fitness", "travel": "Travel", "parenting": "Family", "tech": "Tech", "comedy": "Comedy", "books": "Books", "sports": "Sports", "lifestyle": "Daily life"}
LABEL = {"food": "food", "coffee": "tea or coffee", "home": "home decor", "art": "crafts", "fashion": "fashion or jewellery", "fitness": "fitness", "travel": "travel", "parenting": "babies or family", "tech": "phones or tech", "comedy": "comedy", "books": "books", "sports": "sport", "skincare": "skincare", "makeup": "makeup",
 "hair": "hair", "health": "health", "student": "student life", "lifestyle": "daily life vlogs", "gaming": "gaming", "music": "music", "dance": "dance", "money": "money", "pets": "pets", "screen": "film and TV", "mindset": "wellbeing", "shopping": "shopping", "relationships": "relationships", "cars": "cars"}
def topics_of(caption):
    """Topic -> the words in the caption that show it."""
    t = (caption or "").lower(); tags = re.findall(r"#(\w+)", t); body = re.sub(r"#\w+", " ", t); out = {}
    for k, (rx, tg) in WORDS.items():
        hits = [m[0] for m in re.finditer(rf"(?<!\w)(?:{rx})(?!\w)", body)] + ["#" + x for x in tags if re.search(tg, x)]
        if hits: out[k] = list(dict.fromkeys(hits))[:3]
    return out

# ---------- reading the file ----------
def _xlsx(raw):
    """First sheet that has the columns, as rows of text. Plain standard library, so there is nothing extra to install."""
    z = zipfile.ZipFile(io.BytesIO(raw)); nm = z.namelist()
    if sum(i.file_size for i in z.infolist()) > 60_000_000: raise ValueError("This spreadsheet is too large.")
    tx = lambda e: "".join(t.text or "" for t in e.iter() if t.tag.endswith("}t"))
    shared = [tx(x) for x in ET.fromstring(z.read("xl/sharedStrings.xml"))] if "xl/sharedStrings.xml" in nm else []
    for s in sorted(n for n in nm if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)):
        rows = []
        for r in (e for e in ET.fromstring(z.read(s)).iter() if e.tag.endswith("}row")):
            d = {}
            for c in r:
                col = 0
                for ch in re.match(r"[A-Z]+", c.get("r") or "A")[0]: col = col * 26 + ord(ch) - 64
                v = next((e.text for e in c if e.tag.endswith("}v")), None); k = c.get("t")
                d[col - 1] = tx(c) if k == "inlineStr" else shared[int(v)] if k == "s" and v is not None else v
            rows.append([d.get(i) for i in range(max(d, default=-1) + 1)])
        if rows and {"handle", "views"} <= {str(x or "").strip().lower() for x in rows[0]}: return rows
    raise ValueError("I can't find a sheet with the columns I need: " + ", ".join(NEED) + ".")
def _n(v):
    try: return float(str(v).replace(",", "")) if v not in (None, "") else None
    except ValueError: return None
def _day(v):
    n = _n(v)
    if n and 20000 < n < 80000: return datetime.date(1899, 12, 30) + datetime.timedelta(days=int(n))
    try: return datetime.date.fromisoformat(str(v)[:10])
    except ValueError: return None
def read(raw):
    """Creators from the file, each under a number. Names stay in 'who', which leaves this module only when asked for."""
    try: rows = _xlsx(raw) if raw[:2] == b"PK" else list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
    except (zipfile.BadZipFile, ET.ParseError, UnicodeDecodeError, KeyError, IndexError): raise ValueError("I can't read this file. Save it as .xlsx or .csv and try again.")
    head = [str(x or "").strip().lower() for x in rows[0]] if rows else []; miss = [c for c in NEED if c not in head]
    if miss: raise ValueError("These columns are missing: " + ", ".join(miss) + ".")
    C = {}; checked = None
    for r in rows[1:]:
        g = {h: (r[i] if i < len(r) else None) for i, h in enumerate(head)}; h = str(g["handle"] or "").strip()
        if not h: continue
        c = C.setdefault(h, dict(id=len(C) + 1, who=dict(name=g.get("creator_name") or h, handle=h, city=g.get("city")), followers=_n(g["followers"]), posts=[])); checked = checked or _day(g.get("date_checked"))
        if not g["post_url"]: continue
        v, l = _n(g["views"]), _n(g["likes"]); au = str(g.get("post_author_name") or "").strip()
        c["posts"].append(dict(comments=_n(g.get("comments")), shares=_n(g.get("shares")), caption=str(g["caption"] or ""), reel="reel" in str(g["post_type"]).lower(), url=str(g["post_url"]), day=_day(g["post_date"]), views=v, likes=l, own=not au or au.lower() in (str(g.get("creator_name") or "").strip().lower(), h.lower()), topics=topics_of(g["caption"]), brand=bool(re.search(r"#(?:with|team)[a-z]+|#\w*(?:samsung|ad|sponsored|gifted)\b|\bpaid partnership\b", str(g["caption"] or ""), re.I) or {m.lower().rstrip(".") for m in re.findall(r"(?<!\w)@([\w.]+)", str(g["caption"] or ""))} - {h.lower()})))
    if not C: raise ValueError("There are no creators in this file.")
    for c in C.values(): _judge(c)
    days = [p["day"] for c in C.values() for p in c["posts"] if p["day"]]
    return dict(creators=list(C.values()), checked=checked, first=min(days, default=None), last=max(days, default=None))
def price(f): return 5000 if f < 1e4 else 12000 if f < 5e4 else 40000 if f < 2.5e5 else 120000 if f < 1e6 else 300000  # the simulated list in NUMBERS.md
def _judge(c):
    """What one week can honestly say: the middle reel, how far apart the reels were, and a like rate that looks odd."""
    R = [p for p in c["posts"] if p["reel"] and p["views"] and p["own"]]; c["reels"] = R; c["est"] = statistics.median(p["views"] for p in R) if R else None
    c["price"] = price(c["followers"]) if c["followers"] else None; c["check"] = None
    L = [(p, p["likes"] / p["views"]) for p in c["posts"] if p["reel"] and p["views"] and p["likes"]]
    for p, x in L:
        o = [y for q, y in L if q is not p]
        if len(o) >= 2 and p in R and x < statistics.median(o) / 4: c["check"] = f"One reel has {num(p['views'])} views but likes on only {pct(x)} of them. On their other reels it's about {pct(statistics.median(o))}. Paid promotion could explain it. It's something to check, not an accusation."

# ---------- planning ----------
def say_join(xs): xs = list(xs); return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1] if xs else ""
def n_(n, w): return f"{n} {w}{'' if n == 1 else 's'}"
def product_topics(tp):
    """The product decides who fits. Words about the audience count only when there is nothing else to go on."""
    a = {k: v for k, v in tp.items() if k not in ("student", "lifestyle")}; return a or dict(tp)
def menu(D):
    """What this file can support, so nobody has to guess which prompts will find people."""
    out = {}
    for c in D["creators"]:
        if c["est"] and c["price"]:
            for k in {k for p in c["posts"] if p["own"] for k in p["topics"]}: out[k] = out.get(k, 0) + 1
    return [dict(topic=k, label=LABEL[k], n=n) for k, n in sorted(out.items(), key=lambda x: (-x[1], x[0]))]
def snippet(t):
    """The start of a caption, without phone numbers."""
    t = re.sub(r"\+?\d[\d\s-]{8,}\d", "[phone number]", re.sub(r"\s+", " ", t)).strip(); return t if len(t) <= 140 else t[:140].rsplit(" ", 1)[0] + "..."
def profile(c):
    U = f"https://www.instagram.com/{c['who']['handle']}/"; return dict(c["who"], url=U if re.fullmatch(r"[\w.]{1,40}", c["who"]["handle"]) else None)
def insights(c):
    """Plain facts from this week's posts. Joint posts on someone else's account are counted as posts but not in the averages."""
    R = c["reels"]; P = c["posts"]; n = sum(p["reel"] for p in P); own = [p for p in R if p["likes"]]; com = [p["comments"] for p in P if p["own"] and p["comments"] is not None]; out = [["Posted this week", say_join([n_(n, "reel")] * (n > 0) + [n_(len(P) - n, "photo post")] * (len(P) > n)) or "Nothing"]]
    if R: b = max(R, key=lambda p: p["views"]); out += [["Middle reel", num(c["est"]) + " views"], ["Best reel", f"{num(b['views'])} views" + (f" on {_d(b['day'])}" if b["day"] else "")]]
    if R and c["followers"]: out.append(["Middle reel against followers", pct(c["est"] / c["followers"]) if c["est"] < 3 * c["followers"] else f"{c['est'] / c['followers']:.0f} times"])
    if own: out.append(["Likes for every 100 views", f"{statistics.median(p['likes'] / p['views'] for p in own) * 100:.1f}"])
    if com: out.append(["Usual comments", num(statistics.median(com))])
    return out
def _d(x): return x.strftime("%d %b").lstrip("0") if x else ""
def posts(c, names, on=()):
    g = lambda p, k: num(p[k]) if p[k] is not None else None
    return [dict(day=_d(p["day"]), kind="Reel" if p["reel"] else "Photo post", joint=not p["own"], on=any(p is q for q in on), views=g(p, "views"), likes=g(p, "likes"), comments=g(p, "comments"), shares=g(p, "shares"), caption=snippet(p["caption"]) if names else None, url=p["url"] if names else None) for p in c["posts"]]
def everyone(D, names):
    """All creators in the file, most followed first, with no judgement about fit."""
    return [dict(id=c["id"], name=f"Creator {c['id']}", followers=num(c["followers"]) if c["followers"] else None, insights=insights(c) if c["followers"] else [], list=posts(c, names), check=c["check"], note=None if c["followers"] else "This profile wasn't available when the file was made.", who=profile(c) if names else None) for c in sorted(D["creators"], key=lambda c: -(c["followers"] or 0))]
def plan(D, s, names=False):
    B = s["budget"]; T = product_topics(s["topics"]); out, no_reel = [], []; nm = lambda c, k: f"{SHORT.get(k, LABEL.get(k, k).capitalize())} creator {c['id']}"
    for c in D["creators"]:
        hit = [(T[k], k, p) for p in c["posts"] if p["own"] for k in p["topics"] if k in T]
        if not hit or c["id"] in s["exclude"]: continue
        k = max(hit, key=lambda x: (x[0], sum(y[1] == x[1] for y in hit)))[1]; on = [p for p in c["posts"] if p["own"] and k in p["topics"]]
        if not c["est"] or not c["price"]: no_reel.append(nm(c, k)); continue
        R = c["reels"]; v = [p["views"] for p in R]; tr = [p for p in on if p in R]; words = list(dict.fromkeys(w for p in on for w in p["topics"][k]))[:4]
        r = dict(id=c["id"], name=nm(c, k), topic=k, followers=num(c["followers"]), est=c["est"], est_t=num(c["est"]), price=c["price"], price_t=inr(c["price"]), reels=len(R), posts=0, amount=0, per1000=inr(c["price"] / c["est"] * 1000), value=c["est"] / c["price"], check=c["check"],
            why=f"{n_(len(on), 'post')} this week {'touches' if len(on) == 1 else 'touch'} on {LABEL[k]}, going by {say_join(words)}." + (f" {'That reel' if len(on) == 1 else 'The one reel among them' if len(tr) == 1 else 'The reels among them'} got {say_join(num(p['views']) for p in tr)} views." if tr else ""), notes=[], insights=insights(c), list=posts(c, names, on))
        r["basis"] = f"The middle of their {len(v)} reels, which got {num(min(v))} to {num(max(v))}." if len(v) > 2 else f"Halfway between their two reels, {num(min(v))} and {num(max(v))}." if len(v) == 2 else "Only one reel this week, so this is barely a guess."
        wild = max(v) > 20 * min(v)
        if wild: r["notes"].append(f"Their reels swing from {num(min(v))} to {num(max(v))} views, so the next one could land anywhere.")
        r["wild"] = wild
        if any(p["brand"] for p in on): r["notes"].append("A matching post mentions another account or brand. Ask if they're free to work with you.")
        if T[k] < max(T.values()): r["notes"].append(f"They post about {LABEL[k]}, which is only close to your product.")
        if names: r["who"] = profile(c)
        out.append(r)
    left, mega = B, 0
    for r in sorted(out, key=lambda r: (-r["value"], r["id"])):
        big = r["price"] >= 300000; top = 1 if r["reels"] < 3 or r["check"] or r["wild"] else 2
        if r["value"] < MIN_VALUE: r["out"] = f"Poor value: {r['per1000']} for a thousand views. I stop at {inr(1000 / MIN_VALUE)}."; continue
        if r["price"] > MAX_SHARE * B: r["out"] = f"One post costs {r['price_t']}, more than {pct(MAX_SHARE)} of your budget."; continue
        if big and mega >= MAX_MEGA: r["out"] = "I already have two creators at the top price."; continue
        while r["posts"] < top and (r["posts"] + 1) * r["price"] <= MAX_SHARE * B and r["price"] <= left: r["posts"] += 1; left -= r["price"]
        if not r["posts"]: r["out"] = "The budget ran out before their turn."; continue
        mega += big; r["amount"] = r["posts"] * r["price"]; r["trial"] = top == 1
        if top == 1: r["notes"].insert(0, "One trial post only, because " + ("their numbers need checking." if r["check"] else "there are too few reels to judge from." if r["reels"] < 3 else "their views are so uneven."))
    P = sorted((r for r in out if r["posts"]), key=lambda r: -r["value"]); rest = sorted((r for r in out if not r["posts"]), key=lambda r: -r["value"]); tl = " or ".join(LABEL.get(k, k) for k, w in T.items() if w >= .7); V = sum(r["est"] * r["posts"] for r in P)
    for r in P + rest: r["amount_t"] = inr(r["amount"])
    head = f"Back {n_(len(P), 'creator')} for {inr(B - left)}." if P else f"{n_(len(rest), 'creator')} fit, but I wouldn't pay for {'any of them' if len(rest) > 1 else 'them'}." if rest else f"Nobody here posted about {tl} this week."
    sub = f"If each new reel does as well as their middle reel this week, that's about {num(V)} views. This is a rough sum, not a forecast." if P else "Here is why, creator by creator. A bigger budget can help where price is the problem." if rest else "I won't suggest someone who doesn't fit. Here's what these creators did post about."
    if len(P) > 1 and (t := max(P, key=lambda r: r["est"] * r["posts"]))["est"] * t["posts"] > .6 * V: sub += f" Most of it rests on {t['name']}."
    if P and left: sub += f" {inr(left)} is left. The others don't fit or cost too much for their views, and anyone I can't judge yet gets one post."
    return dict(head=head, sub=sub, looking=tl, budget=inr(B), picks=P, rest=rest, no_reel=no_reel, menu=menu(D))
def about(D):
    U = [c for c in D["creators"] if c["est"] and c["price"]]; d = lambda x: f"{x.day} {x:%B}" if x else "an unknown date"
    return dict(creators=len(D["creators"]), usable=len(U), reels=sum(len(c["reels"]) for c in U), when=f"{d(D['first'])} to {d(D['last'])}", checked=d(D["checked"]))
