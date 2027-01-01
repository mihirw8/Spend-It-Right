"""The local-only Instagram mode, on an invented spreadsheet. No real creator appears in this file."""
import io, pathlib, subprocess, sys, zipfile
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
import app as main
from recent import data as R, web as W
H = ["creator_name", "handle", "followers", "post_url", "post_type", "post_author_name", "post_date", "views", "likes", "caption", "date_checked"]
def reel(h, f, v, cap, l="", by="", kind="reel"): return [h.title(), h, f, f"https://www.instagram.com/reel/{h}{v}/", kind, by, "2026-12-28", v, l, cap, "2027-01-01"]
ROWS = [reel("potter_x", 60000, v, "New #homedecor planter <b>x</b> call +91 9000000000", v // 20) for v in (90000, 100000, 120000)] + [reel("lamp_y", 60000, 80000, "room decor")] + [reel("bag_z", 60000, v, "travel bag", l) for v, l in ((50000, 2500), (60000, 3000), (70000, 50))] + \
 [reel("tiny_t", 5000, 900, "furniture"), reel("silent_s", 20000, "", "home decor", kind="photo"), reel("joint_j", 20000, 999999, "home decor", by="Someone Else"), ["Gone", "gone_g", "", "", "", "", "", "", "", "", "2027-01-01"]]
def xlsx(rows):
    esc = lambda v: str(v).replace("&", "&amp;").replace("<", "&lt;"); b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z: z.writestr("xl/worksheets/sheet1.xml", '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>' + "".join(f'<row r="{i}">' + "".join(f'<c r="{chr(65 + j)}{i}" t="inlineStr"><is><t>{esc(v)}</t></is></c>' for j, v in enumerate(r) if v != "") + "</row>" for i, r in enumerate(rows, 1)) + "</sheetData></worksheet>")
    return b.getvalue()
@pytest.fixture
def c(tmp_path, monkeypatch):
    monkeypatch.setattr(W, "STORE", tmp_path / "d"); W._D.clear(); a = FastAPI(); assert W.attach(a); return TestClient(a, base_url="http://127.0.0.1:8000", headers={"x-local": "1"})
def ready(c): assert c.post("/recent/file", content=xlsx([H, *ROWS])).json()["file"]["usable"] == 4; return c
def ask(c, text, state=None, **k): return c.post("/recent/plan", json={"text": text, "state": state, **k}).json()
def test_plan_uses_the_middle_reel_and_gives_thin_evidence_one_trial(c):
    p = ask(ready(c), "home decor brand, 10 lakh")["plan"]; A, B = p["picks"]
    assert (A["est"], A["posts"], A["amount"]) == (100000, 2, 80000) and (B["posts"], B["reels"]) == (1, 1) and "barely a guess" in B["basis"] and [r["id"] for r in p["rest"]] == [4] and len(p["no_reel"]) == 1 and "not a forecast" in p["sub"]
def test_odd_likes_are_a_check_not_an_accusation(c): r = ask(ready(c), "travel bags, 10 lakh")["plan"]["picks"][0]; assert r["posts"] == 1 and "not an accusation" in r["check"]
def test_names_handles_links_and_captions_stay_hidden_until_asked(c):
    ready(c); q = "home decor brand, 10 lakh"; t = str(ask(c, q)) + str(c.get("/recent/status").json()) + str(c.get("/recent/all").json()); assert not any(x in t.lower() for x in ("potter", "lamp_y", "instagram.com", "9000000000", "<b>"))
    assert ask(c, q, names=True)["plan"]["picks"][0]["who"]["handle"] == "potter_x"; L = c.get("/recent/all?names=true").json()["all"]; r = L[0]; assert len(L) == 7 and r["who"]["url"].endswith("/potter_x/") and dict(r["insights"])["Middle reel"] == "100K views" and "[phone number]" in r["list"][0]["caption"] and "9000000000" not in str(L)
def test_no_match_is_said_plainly_and_follow_ups_work(c):
    assert c.get("/recent").status_code == 200; ready(c); p = ask(c, "sunscreen for college students, 10 lakh")["plan"]; assert not p["picks"] + p["rest"] and p["head"].startswith("Nobody here") and p["menu"]
    a = ask(c, "home decor brand, 10 lakh"); b = ask(c, "drop creator 1", a["state"]); assert [r["id"] for r in b["plan"]["picks"]] == [2] and ask(c, "cut the budget to 1 lakh", a["state"])["state"]["budget"] == 1e5 and "100K views" in ask(c, "why creator 1", a["state"])["say"] and "ask" in ask(c, "hmm", a["state"])
def test_bad_files_and_other_sites_are_refused(c):
    assert "missing" in c.post("/recent/file", content=b"a,b\n1,2").json()["error"] and "can't read" in c.post("/recent/file", content=b"PK rubbish").json()["error"]
    assert c.post("/recent/file", content=b"x", headers={"x-local": ""}).status_code == 403 and c.get("/recent/status", headers={"host": "evil.example"}).status_code == 403
def test_hosted_app_has_none_of_it(monkeypatch):
    h = TestClient(main.app); assert h.get("/recent/").status_code == 404 and "/recent" not in h.get("/").text; monkeypatch.setenv("VERCEL", "1"); assert W.attach(FastAPI()) is False
def test_no_spreadsheet_is_tracked():
    root = pathlib.Path(__file__).resolve().parent.parent; f = subprocess.run(["git", "ls-files"], cwd=root, capture_output=True, text=True).stdout.lower().split("\n"); assert not [x for x in f if x.endswith((".xlsx", ".xls")) or x.startswith("local_data")]
