# Where each number comes from

In the app, every underlined figure opens its source. This file lists those sources.

## The kinds of number

| Kind | What it covers | Where it comes from | Label in the app |
|---|---|---|---|
| **Real, known at planning time** | Usual views, past posts, topics, hashtags used | The post data, before 13 January 2025 | From real posts, recorded before the plan date |
| **Real, seen only after approval** | Views the planned posts really got by day 7 | `engine/outcomes.json`, posts from 13 January to 9 February 2025 | What the posts really got by day 7 |
| **Predicted** | Expected views, low and high ends, hashtag growth | Our trained models, saved in `engine/data.json` | Predicted by our trained model |
| **Simulated** | Price per post | A price list we assumed, based on followers (below) | Simulated price, not a real quote |
| **Worked out** | Totals, money held, cost per 1,000 views, what changed | Arithmetic on the figures above, in `engine/spendright/plan.py` and `core/` | Worked out from this plan |
| **Measured in tests** | Errors, share inside the range, comparison with baselines | `model/results/`, summarised in `engine/evidence.json` | Measured when we tested on later posts |
| **From the manager** | Budget, profit per order, order rate | The manager's own words | You told me this |

Some figures mix kinds. Cost per 1,000 views divides a **simulated** price by **predicted** views. The break-even order count uses the **simulated** plan cost and the manager's own profit per order.

The language model is never a source. It writes sentences with empty slots, and code fills them.

## Real data

| | |
|---|---|
| Source | [TikTok Creator and Video Engagement (1M)](https://huggingface.co/datasets/lingbow/tiktok-video-engagement-1m) on Hugging Face |
| Licence | CC BY-NC 4.0: non-commercial use, with credit |
| Dates | June 2024 to March 2025 |
| Size | 1,035,817 posts by 4,926 creators |
| Exact version | `model/download.sh` checks the files against saved checksums |
| Missing | Follower counts from 24 November to 1 December 2024 and from 18 January to 27 March 2025. No post is marked as an advert |
| Creators in the app | 2,076: those with a follower count, mostly English posts, and enough recent and older posts to predict from |
| Posts for the later check | 5,787, of which 324 have no recorded day-7 count |

Followers in the app are rounded to two figures, and creators have random numbers instead of names.

## Predicted

| Model | Trained on | Predicts |
|---|---|---|
| Influencer Intel, post version | 407,299 posts, 15 July to 1 December 2024 | Day-7 views of a post: low, middle and high. Used in the tests |
| Influencer Intel, planning version | 179,466 rows with plan dates up to 9 December 2024 | Average, low, middle and high views for a creator's next posts. **Used in the app** |
| Trend Scout | Weekly hashtag counts before 13 January 2025 | Each hashtag's growth over four weeks, against the typical hashtag |

The current data file is version `v1`, with a plan date of 13 January 2025 (`meta` in `engine/data.json`).

- **Expected views are cut to about 70%** of the raw forecast, because plans built on past dates were too hopeful.
- **The whole-plan range** is measured on 522 past plans, not added up from the creators' ranges.
- **Campaign Auditor flags** are calculated from real past posts with statistical checks. They are not predictions, and not proof of cheating. 70 of the 2,076 creators are flagged.

## Simulated

No real quotes were collected. Every creator costs the same as others with a similar number of followers:

| Followers | Price per post |
|---|---|
| Under 10,000 | ₹5,000 |
| 10,000 to 49,999 | ₹12,000 |
| 50,000 to 2,49,999 | ₹40,000 |
| 2,50,000 to 9,99,999 | ₹1,20,000 |
| 10,00,000 or more | ₹3,00,000 |

The brand and the campaign are also simulated. In the Auditor test we planted the problems ourselves, because real data has no labels for fake numbers.

## Test results

Each results file in `model/results/` is written by a script in [`model/`](model/README.md). The exception is `llm_guesses.txt`: those 200 guesses were made by Claude Opus 5.6, the assistant that helped build this project. It did not see the real results.
