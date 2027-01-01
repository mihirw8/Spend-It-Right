"""Sentences with sourced figures. Text is written with {{slots}}; only code fills a slot, and each figure keeps where it came from."""
import re
SOURCES = {"you": "You said this", "model": "Predicted by our trained model", "data": "Recorded in the post data before the plan date",
           "price": "Simulated price, not a market rate", "calc": "Worked out from this plan", "test": "Measured in our tests on later posts",
           "real": "What the posts really got by day 7", "placeholder": "Placeholder figure, this agent is not finished yet"}
SLOT = re.compile(r"\{\{(\w+)\}\}")
def F(v, src): return {"v": str(v), "s": src}
def render(text, facts):
    """Turns 'Costs {{x}}.' into [{'t': 'Costs '}, {'v': '₹5,000', 's': 'price'}, {'t': '.'}]. Raises KeyError on an unknown slot."""
    out, i = [], 0
    for m in SLOT.finditer(text):
        if m.start() > i: out.append({"t": text[i:m.start()]})
        f = facts[m[1]]; out.append(dict(f)); i = m.end()
    if i < len(text): out.append({"t": text[i:]})
    return out
NUM = re.compile(r"₹?\d[\d,]*(?:\.\d+)?(?:%|[KM]\b)?")
def tag(text, src):
    """A finished sentence from our tests or data, with each figure in it given its source."""
    out, i = [], 0
    for m in NUM.finditer(text):
        v = m[0].rstrip(","); out += ([{"t": text[i:m.start()]}] if m.start() > i else []) + [F(v, src)]; i = m.start() + len(v)
    return out + ([{"t": text[i:]}] if i < len(text) else [])
def plain(segs): return "".join(s.get("t", s.get("v", "")) for s in segs)

_WORDNUM = re.compile(r"\b(two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|dozen|(?:thir|four|fif|six|seven|eigh|nine)teen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|lakhs?|crores?|million|billion|percent|per cent|half|twice|double|triple|third|quarter)\b", re.I)
def unsourced(text, facts):
    """Why a model-written reply cannot be shown: figures outside slots, or slots that do not exist. Empty list means it is safe."""
    bare = SLOT.sub(" ", text); bad = []
    if re.search(r"\d|₹|%", bare): bad.append("digits or symbols outside a slot")
    w = _WORDNUM.search(bare)
    if w: bad.append(f"number word '{w[0]}' outside a slot")
    bad += ["a slot name without its braces"] if re.search(r"\bnote_\w+|\bC\d{4}\b", bare) else []
    bad += [f"unknown slot {s}" for s in SLOT.findall(text) if s not in facts]
    return bad
