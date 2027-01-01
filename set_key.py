"""Saves a free Groq or Gemini key in .env on this computer and checks that it works. Run it once for each key: python set_key.py"""
import getpass, os, pathlib
key = getpass.getpass("Paste your Groq or Gemini key and press Enter (it stays hidden): ").strip()
if not key: raise SystemExit("No key entered, so nothing changed.")
name = "GROQ_API_KEY" if key.startswith("gsk_") else "ANTHROPIC_API_KEY" if key.startswith("sk-ant-") else "GEMINI_API_KEY"
env = pathlib.Path(__file__).resolve().parent / ".env"
old = env.read_text(encoding="utf-8-sig").splitlines() if env.exists() else []
env.write_text("\n".join([l for l in old if not l.startswith(name + "=")] + [f"{name}={key}"]) + "\n", encoding="utf-8")
os.environ[name] = key
from core import llm
print(f"Saved as {name}. Testing every model you have a key for:")
good = 0
for model, seconds, problem in llm.check(): good += not problem; print(f"  {model}: " + (f"works, {seconds:.1f} seconds" if not problem else f"failed, {problem}"))
print("Start or restart the app to use it." if good else "None of them answered yet. Check the key and try again.")
