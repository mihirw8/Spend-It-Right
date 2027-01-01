# Model, agents and tests

One command rebuilds every number in the report and every file the app serves:

```bash
pip install -r requirements.txt
./reproduce.sh
```

It downloads about 285 MB of public data and takes roughly 12 minutes on 4 cores with 16 GB of memory. Results are written to `results/`.

## Data

[TikTok Creator and Video Engagement (1M)](https://huggingface.co/datasets/lingbow/tiktok-video-engagement-1m): 1,035,817 posts by 4,926 creators, June 2024 to March 2025, CC BY-NC 4.0. It records each post's views on each of its first 30 days, and each creator's followers by day.

Known gaps: follower counts are missing from 24 November to 1 December 2024 and from 18 January to 27 March 2025, so some are weeks old on later test dates. No post is marked as an ad. The dataset page does not explain how creators were sampled. Creator prices are simulated.

## What each file does

| File | Role |
| --- | --- |
| `features.py` | Describes each post using only what was known the day before it |
| `intel.py`, `test_intel.py` | Influencer Intel: gradient-boosted trees for the typical, low and high result |
| `test_llm.py` | Compares with a language model's blind guesses (`results/llm_guesses.txt`) |
| `trend.py`, `trend_groups.py` | Trend Scout: which hashtags and broad topics will grow over four weeks |
| `trend_tags.py` | Trend Scout in the plan: which rising hashtags to ask each creator for, tested against the ones they use most |
| `trend_views.py` | Checks whether rising hashtags raise views. They do not |
| `test_saves.py` | Checks whether saves per view would improve the model. They do not, so it leaves them out |
| `auditor.py` | Campaign Auditor: sudden bursts, missing stretches, off-topic posts |
| `planfeat.py`, `plan_model.py` | Influencer Intel on a planning date, before captions exist |
| `policy.py`, `final_plan_test.py` | Chooses planner rules on October to December plans, tests on January and February |
| `calibrate.py` | Measures how far whole plans miss, and corrects for it |
| `strategies.py` | Measures the other ways of choosing (steady, close topic fit, cheapest views) on the same past plans. The default and its results are untouched |
| `build.py` | Writes `engine/data.json`, `outcomes.json` and `evidence.json` |

## Dates

| Use | Posts or plans |
| --- | --- |
| Train | Posts from 15 July to 1 December 2024 |
| Tune | Posts from 10 December 2024 to 4 January 2025; plans from 7 October to 9 December 2024 |
| Test | Posts from 13 January to 13 March 2025; plans on five Mondays from 13 January 2025 |

Ten percent of creators are kept out of training and tuning. Plan models are retrained so that every training result is older than the plan date.

## How disagreements are settled

Influencer Intel sets a creator's value: expected views per rupee. Trend Scout decides what each creator is asked to make: the two fastest-rising hashtags on the brief, plus one rising hashtag the creator already uses. It never moves money, because posts with rising hashtags did not get more views in either period. An earlier version tilted values by broad topic forecasts; that was removed because those forecasts lost to assuming no change. If the Auditor finds unusual numbers, the value is halved and the creator gets one paid pilot post, with the money for a second post held until day 7. Breaking an "avoid" rule excludes a creator whatever the forecast.

## Does it still work on recent posts?

`test_recent.py` runs the unchanged model, trained only on 2024 posts, on 14,777 posts from October 2026 by 2,296 creators it has never seen. Nothing was tuned on them. Results are in `results/recent.json`.

| Average error (log scale, lower is better) | October 2026 | January to March 2025 |
| --- | --- | --- |
| Influencer Intel | 0.858 | 0.613 |
| Middle of the creator's last 10 posts | 0.881 | 0.668 |
| Average of the creator's last 10 posts | 1.351 | 0.912 |
| Real result inside the 80% range | 82.9% | 81.0% |

The two columns are not like for like. The recent file, [TikTok-Video-2.0m+](https://huggingface.co/datasets/ScrapeExchange/tiktok-video-2m-plus) (CC BY-SA 4.0), holds each post's total views when collected, at least 52 days after posting, instead of day-7 views, and its creators are sampled differently. It has no daily view history or follower count on the day of posting, so those inputs are blank. It tests single-post forecasts only, not spending plans. Run `./download_recent.sh` (1.7 GB), then `python test_recent.py` after `features.py` and `test_intel.py`. It is not part of `reproduce.sh`.

`recent_next.py` forecasts each of those creators' next post, before its caption exists, using what they usually post. On the same October posts that way scores 0.873, against 0.881 for the middle of the last 10 posts and 1.351 for their average, and 81.7% of real results fall inside the range. So for a next post it beats the recent average clearly and the middle value only barely. `recent_page.py` turns the forecasts into a private page with names; it refuses to save inside this repository.

## Known limits

- The model misses most viral hits, and its ranges are wide.
- The lead over planners that use recent results is not certain. A few viral posts move the totals.
- The five test plans overlap in time. An earlier planner had been tried on the same dates.
- Broad topic forecasts did not beat assuming no change in the test period.
- An early version of the plan test leaked which posts would be published, through their topic. It was found and fixed before any result was reported; the plan model no longer sees topics.
- The language model guesses were made by Claude Opus 5.6 inside the working session, which also built the model. It saw the facts listed in `test_llm.py`, not the results.
- Creator aliases are random on each rebuild unless `alias_secret.npy` is kept, so they cannot be traced back from this repository.
