# Spend It Right: the planning app

A brand manager types one sentence. The app returns a creator spending plan they can question, change and approve.

## Run it
Needs Python 3.11 or newer and Git. The same commands work on Windows, macOS and Linux:
```
git clone https://github.com/mihirw8/Spend-It-Right.git
cd Spend-It-Right
python -m pip install -r requirements.txt uvicorn
python -m uvicorn app:app --port 8000
```
Then open http://localhost:8000. Press Ctrl+C in the terminal to stop it.

To run the tests: `python -m pip install pytest httpx2`, then `python -m pytest tests`.
### Language model
The app works without a key, using the rules in `core/understand.py`. To have a language model read messages and answer open questions, make a free Gemini key at https://aistudio.google.com/apikey, then run `python set_key.py` and paste it. The key goes into `.env`, which Git ignores. Restart the app afterwards.

| Setting | Meaning |
|---|---|
| `GEMINI_API_KEY` | Google Gemini. Default model `gemini-3.5-flash-lite` |
| `ANTHROPIC_API_KEY` | Claude. Default model `claude-opus-5-6`, which needs 30-day data retention |
| `LLM_PROVIDER` | `gemini` or `claude`, when both keys are set |
| `LLM_MODEL` | Another model from the same provider |

On Gemini's free tier, Google may use what you type to improve its products and people may read it, so don't enter confidential campaigns. The free limits are small. When they run out, the rules take over and the terminal says so. Google's terms don't allow the free tier for apps offered to users in the EEA, UK or Switzerland.

## Deploy
Import the repository in Vercel and add the key under Environment Variables. `app.py` is the entry point and `public/` is served as static files. The service limits each address to 60 language model calls an hour, counted per running instance. With a paid key, also set a spend limit with the provider, because the link is public.

## How it fits together
```
manager's words -> understand (language model, or rules) -> actions -> planner (engine/) -> plan -> sentences with sourced figures -> page
```
| File | Job |
|---|---|
| `app.py` | Web service. Stateless: the browser sends the plan's settings with each message |
| `core/llm.py` | The language model turns words into actions and answers open questions |
| `core/understand.py` | The same job with rules, used when there is no key or the model fails |
| `core/brain.py` | Applies actions, calls the planner, explains what changed, picks the one question worth asking |
| `core/say.py` | Every figure is a slot filled by code and tagged with its source |
| `core/fmt.py` | Reads "₹10 lakh", writes "₹10,00,000" |
| `engine/` | The trained model's saved predictions and the planner. Copied from the prediction work, not edited here |
| `public/` | The page: plain HTML, CSS and JavaScript, no build step |

## Rules the code enforces
- **The language model cannot invent a figure.** An answer containing a digit, rupee sign, percentage or number word outside a slot is rejected, retried once, then dropped.
- **A budget must be the manager's own words.** The model quotes the amount; code checks the quote is in the message and does the arithmetic.
- **Sales are never predicted.** "Will it pay for itself?" and the most a creator is worth paying use only the profit and order rate the manager gives. Until then the app asks, and shows neither.
- **One question at most.** The app re-plans under each answer and asks only if at least a quarter of the budget would move.
- **Later results stay out of planning.** `outcomes.json` is read only by `/api/outcome`, after approval.
- **Unfinished agents are labelled** while `data.json` lists them under `meta.placeholders`.
