"""Rupee and view formatting, and the only place where money written in words becomes a number."""
import re

def inr(n):
    n = int(round(n)); s = str(abs(n)); head, tail = s[:-3], s[-3:]
    while len(head) > 2: tail = head[-2:] + "," + tail; head = head[:-2]
    return ("-" if n < 0 else "") + "₹" + (head + "," + tail if head else tail)

def num(n):
    n = float(n)
    if n >= 999_500: return f"{n/1e6:.1f}M"
    if n >= 9_950: return f"{n/1e3:.0f}K"
    if n >= 1_000: return f"{n/1e3:.1f}K"
    return f"{n:.0f}"

def pct(x): return f"{x*100:.0f}%" if abs(x) >= .0995 else f"{x*100:.1f}%"

UNIT = {"crore": 1e7, "crores": 1e7, "cr": 1e7, "lakh": 1e5, "lakhs": 1e5, "lac": 1e5, "lacs": 1e5, "l": 1e5,
        "k": 1e3, "thousand": 1e3, "m": 1e6, "million": 1e6}
WORD = {"half a": .5, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
        "ten": 10, "twelve": 12, "fifteen": 15, "twenty": 20, "twenty five": 25, "thirty": 30, "forty": 40, "fifty": 50}
_U = "|".join(sorted(UNIT, key=len, reverse=True))
_W = "|".join(sorted(WORD, key=len, reverse=True))
_NUM = re.compile(rf"(₹|rs\.?|inr)?\s*(\d[\d,]*(?:\.\d+)?)\s*({_U})?\b", re.I)
_WRD = re.compile(rf"\b({_W})\s+({_U})\b", re.I)

def money(text, bare=10_000):
    """First amount of money in the text. A plain number counts only with a rupee sign, a unit, or if it is at least `bare`."""
    for m in _NUM.finditer(text or ""):
        v = float(m[2].replace(",", "")) * UNIT.get((m[3] or "").lower(), 1)
        if m[1] or m[3] or v >= bare: return v
    m = _WRD.search((text or "").lower().replace("-", " "))
    return WORD[m[1]] * UNIT[m[2]] if m else None

def percent(text):
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:%|per ?cent)", text or "", re.I)
    return float(m[1]) / 100 if m else None
