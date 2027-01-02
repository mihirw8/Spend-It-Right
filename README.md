# Spend It Right: a co-pilot for creator budgets

**Live app:** https://spend-it-right-sigma.vercel.app

A brand manager types one sentence and a budget. The app returns a creator spending plan they can question, change and approve. Its forecasts come from **our own model, trained on real posts and tested on later ones**.

| Look here for | Where |
|---|---|
| The trained model, the three agents and every test | [`model/`](model/README.md) |
| The five-page report | [`report/report.pdf`](report/report.pdf) |
| Which numbers are real, predicted or simulated | [`NUMBERS.md`](NUMBERS.md) |
| How to run the app | [Run it](#run-it) |

## The model and how it did
Influencer Intel is a LightGBM model trained on 407,299 posts from 15 July to 1 December 2024. We tested it on 195,407 posts from 13 January to 13 March 2025, using only what was known before each post.

| Check | Our result | Compared with |
|---|---|---|
| Prediction error on later posts (lower is better) | **0.613** | 0.912 for the creator's recent average, 0.668 for their recent median |
| Error for creators never seen in training | **0.619** | 0.877 recent average, 0.661 recent median |
| Error on 200 posts a language model also guessed | **0.709** | 0.755 for the language model |
| Real results inside the 80% range | **81%** | 80% is the target |
| Real views from five plans of ₹10,00,000 | **51.1M** | 34.5M for the most-followed creators |
| Trend Scout: suggested hashtags that became fast growers | **39%** | 17% for the hashtags those creators use most |
| Campaign Auditor: planted problems found | **5.8 of 10** | 2.1 for a simple rule |

Error is the average gap between predicted and real views on a log scale.

**Where it falls short.** It misses most viral posts. Its lead over a planner that uses the recent median is not certain. The sunscreen example expected 1.8M views and really got 786K, against 368K for the most-followed creators. Rising hashtags did not bring extra views, so Trend Scout never moves money. The [report](report/report.pdf) covers these in full.

**Reproduce it.** `cd model && pip install -r requirements.txt && ./reproduce.sh` downloads the data, trains every model and repeats every test in about 12 minutes. It needs macOS, Linux or WSL.

## The plan screen
The first screen takes one sentence. A goal dropdown and a profit per order box are optional. The plan is one scrolling page beside the chat, with a menu that jumps to each part: Overview, Creators, Business, Risks and proof, and Memo and briefs. The Business section has a box for each figure only the manager knows, such as the sales target, the value of one order and last campaign's clicks. An empty box stays empty: the app never fills in a business figure. Each colour has one job: indigo for the app, orange for main buttons, teal for views and forecasts, amber for risk and money on hold, green for approved.

## Goals: what changes and what doesn't
Say what the campaign is for, in chat or in the first sentence, and the plan follows. With no goal named, the app assumes awareness and says so.

| Goal | How creators are chosen |
| --- | --- |
| Awareness, launch | Most planned views per rupee. This is the tested default, and every published result uses it |
| Steady views | Best low forecast per rupee |
| Trust, product understanding | Planned views per rupee times the square of topic fit, a stand-in, because trust itself isn't in the data |
| Cheapest views | The default, without creators who give under half the plan's average |
| Sales, profit, new customers | The same creators, because nothing in the data links a creator to orders. With the manager's own profit and order rate, the plan can keep only creators who pay back |
| Website visits, comments, repeat customers | The same creators, with advice on what to measure |

No goal lifts a limit or an avoid rule. `model/strategies.py` measured the three other ways on 488 past plans and 244 later ones ([results](model/results/strategies.json)). On later plans, steady views brought 1% more real views than the default and close topic fit 16% fewer, and cheapest views cost 2% less per thousand. Steady views is therefore a cautious preference, not a proven protection.

Sales targets, drop-off and payback are arithmetic on figures the manager types. They are read by rules on the server and are left out of what a language model is sent.

## Data
[TikTok Creator and Video Engagement (1M)](https://huggingface.co/datasets/lingbow/tiktok-video-engagement-1m): 1,035,817 posts by 4,926 creators, June 2024 to March 2025. Its licence is [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/), which allows non-commercial use with credit. The raw data is not in this repository, and creators appear under random numbers. Creator prices are simulated.

The app treats 13 January 2025 as today on purpose. Follower counts are missing after 17 January, and we need real later posts to check each plan.

## System design
```mermaid
flowchart TB
  subgraph offline["Before the app runs: model/"]
    D[("1,035,817 public posts")] --> FE["Features known before each post"]
    FE --> II["Influencer Intel<br/>LightGBM: low, middle, high"]
    D --> TS["Trend Scout<br/>hashtag growth forecast"]
    D --> CA["Campaign Auditor<br/>bursts, gaps, off-topic posts"]
    II --> B["build.py"]
    TS --> B
    CA --> B
  end
  B --> DJ[("engine/data.json<br/>predictions for 2,076 creators")]
  subgraph live["While the manager talks: app.py and core/"]
    M["Manager's words"] --> U["Understand<br/>language model, or rules"]
    U --> A["Actions: budget, topics, avoid, include"]
    A --> P["Planner<br/>engine/spendright/plan.py"]
    P --> S["Sentences with slots<br/>code fills every figure"]
    S --> W["Page: plan, reasons, risks<br/>each question or change starts again at the top"]
  end
  DJ --> P
```
| Agent | What it decides |
|---|---|
| Influencer Intel | How many views each creator's next posts should get. This drives who is paid |
| Trend Scout | Which rising hashtags each creator is asked to make posts for |
| Campaign Auditor | Who gets only one trial post until their numbers check out, and which posts are risky for the manager's "avoid" rules. Those rules always apply |

When a strong forecast meets suspicious numbers, the plan pays for one trial post and holds the money for a second until day 7.

## Run it
Needs Python 3.11 or newer and Git. The same commands work on Windows, macOS and Linux:
```
git clone https://github.com/mihirw8/Spend-It-Right.git
cd Spend-It-Right
python -m pip install -r requirements.txt
python app.py
```
Then open http://127.0.0.1:8000. Press Ctrl+C in the terminal to stop it.

To run the tests: `python -m pip install pytest httpx2`, then `python -m pytest tests`.
### Language model
The app works without a key, using the rules in `core/understand.py`. To have a language model read messages and write the answers, make a free Groq key at https://console.groq.com/keys, then run `python set_key.py` and paste it. Run it again for a free Gemini key from https://aistudio.google.com/apikey, which then works as the backup. The command tests each model and shows how long it took. Keys go into `.env`, which Git ignores. Restart the app afterwards.

For a question, the planner first works out the facts, including a real re-plan where one helps. The model then writes an answer to that exact question, using the plan, those facts and the last few messages. Plain orders such as "cut the budget to ₹6 lakh" are carried out by rules, so they don't wait. Every model with a key is used, fastest first. If one hasn't answered in 2.5 seconds, the next one is asked too, and a full or broken model rests by itself. If none answers in 10 seconds, the planner's own wording is shown, and the page says so.

**Trying your own recent creators.** When you run `python app.py`, the start page also links to a local-only page at http://127.0.0.1:8000/recent/. Choose a spreadsheet of recent Instagram posts there and describe a product. It uses the middle of each creator's own reels as a rough estimate, not the trained model. Names and links show there; tick "Hide names for recording" before a demo. The file stays in `local_data/`, which Git ignores, nothing from it goes to a language model, and the hosted app doesn't include this page.

| Setting | Meaning |
|---|---|
| `GROQ_API_KEY` | Groq. Uses `openai/gpt-oss-120b`, then `qwen/qwen3.8-27b`, then `openai/gpt-oss-20b` |
| `GEMINI_API_KEY` | Google Gemini. Uses `gemini-3.5-flash-lite`, then `gemini-3.1-flash-lite` |
| `ANTHROPIC_API_KEY` | Claude. Default model `claude-opus-5-6`, which needs 30-day data retention |
| `LLM_PROVIDER` | `groq`, `gemini` or `claude`, to try that one first |
| `LLM_MODEL` | Another model to try first, from the first provider |

On Gemini's free tier, Google may use what you type to improve its products and people may read it, so don't enter confidential campaigns. Free limits are small and change often. On 1 January 2027 Groq's page listed 10 requests a minute, 100 a day and 8,000 tokens a minute for each model. The terminal says which model answered and why any was skipped. Google's terms don't allow the free tier for apps offered to users in the EEA, UK or Switzerland.

## Deploy
Import the repository in Vercel and add `GROQ_API_KEY` and `GEMINI_API_KEY` under Environment Variables. Keep the detected FastAPI preset and the root folder. `app.py` is the entry point, and Vercel serves `public/` itself. After changing a key, redeploy. Open `/api/health` on the live link to see which models have a key. The service limits each address to 60 messages with a language model an hour, counted per running instance. With a paid key, also set a spend limit with the provider, because the link is public.

## How the code fits together
```
manager's words -> understand (language model, or rules) -> actions -> planner (engine/) -> plan -> sentences with sourced figures -> page
```
| File | Job |
|---|---|
| `app.py` | Web service. Stateless: the browser sends the plan's settings with each message |
| `core/llm.py` | The language model turns words into actions and writes the answers |
| `core/understand.py` | The same job with rules, used when there is no key or the model fails |
| `core/brain.py` | Applies actions, calls the planner, explains what changed, picks the one question worth asking |
| `core/say.py` | Every figure is a slot filled by code and tagged with its source |
| `core/fmt.py` | Reads "₹10 lakh", writes "₹10,00,000" |
| `engine/` | The planner, and the trained model's saved predictions. `model/build.py` writes the JSON files, so don't edit them by hand |
| `model/` | Training, the three agents, every test and the saved results |
| `report/` | The report and the script that builds it from the saved results |
| `public/` | The page: plain HTML, CSS and JavaScript, no build step |

## Rules the code enforces
- **The language model cannot invent a figure.** An answer containing a digit, rupee sign, percentage or number word outside a slot is rejected, retried once, then dropped. A typed figure is accepted only when it exactly matches one in the plan, and it's shown with that figure's source. Lines that promise a result, predict sales, accuse a creator or credit hashtags with views are rejected too.
- **A budget must be the manager's own words.** The model quotes the amount; code checks the quote is in the message and does the arithmetic.
- **Sales are never predicted.** "Will it pay for itself?" and the most a creator is worth paying use only the profit and order rate the manager gives. Until then the app asks, and shows neither.
- **The manager's limits always hold.** Price per post, money per creator, follower range, posts per creator, avoid rules and dropped creators are limits in the planner, not suggestions. `tests/test_wording.py` checks them on random campaigns, along with every message that was once misread.
- **One question at most.** The app re-plans under each answer and asks only if at least a quarter of the budget would move.
- **Later results stay out of planning.** `outcomes.json` is read only by `/api/outcome`. It first checks that the exact plan was approved through `/api/approve`, so a changed plan has to be approved again. This keeps the steps in order. It is not access control.
- **Unfinished agents are labelled** while `data.json` lists them under `meta.placeholders`.
