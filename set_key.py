"""Saves your free Gemini key in .env on this computer and checks that it works. Run: python set_key.py"""
import getpass, os, pathlib
key = getpass.getpass("Paste your Gemini key and press Enter (it stays hidden): ").strip()
if not key: raise SystemExit("No key entered, so nothing changed.")
env = pathlib.Path(__file__).resolve().parent / ".env"
old = env.read_text(encoding="utf-8-sig").splitlines() if env.exists() else []
env.write_text("\n".join([l for l in old if not l.startswith("GEMINI_API_KEY=")] + [f"GEMINI_API_KEY={key}"]) + "\n", encoding="utf-8")
os.environ["GEMINI_API_KEY"] = key; os.environ["LLM_PROVIDER"] = "gemini"
from core import llm
problem = llm.check()
print("The key works. Start or restart the app to use it." if not problem else f"The key is saved, but the test failed: {problem}")
