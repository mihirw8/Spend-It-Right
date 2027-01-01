# Prediction engine: how the app uses it

`spendright/plan.py` is standard library only. Import it in the service. `data.json` holds every creator's saved predictions. Replace the file to update the model; the format below stays fixed (new keys may be added).

```python
from spendright.plan import load, make_plan, compare, why_not
data = load("data.json")
brief = {"budget": 1000000, "topics": {"skincare": 1, "student": .7}, "avoid": ["medical"]}
plan  = make_plan(data, brief)
cut   = make_plan(data, {**brief, "budget": 600000}); diff = compare(plan, cut)
ask   = why_not(data, brief, "C1285", plan)
```

## Brief (all keys optional)
budget (rupees), topics {topic id: importance 0-1}, avoid [risk id], include [creator id], exclude [creator id], max_share (0.35), max_posts (3), max_mega (2), min_creators (4), min_fit (0.15), max_price (per post), min_value (0.7 expected views per rupee; money that cannot reach it stays unspent), agents {trend, intel, auditor: bool}.
Topic and risk ids with labels are in `data["meta"]`. The language model only maps the manager's words to these ids and limits. It never supplies results.

## Plan
- picks[]: id, decision (back | pilot), posts, price_per_post, amount, held, followers, expected_views (all posts), per_post {low, mid, high, avg}, usual, vs_usual, fit, post_topic (what to ask them to post about), topic_growth, audit {status: clear | check, score, flags[{code, text, values}]}, views_per_rupee, reasons[{code, agent, values}], checkpoint.
- totals: budget, spent, held, unspent, creators, posts, expected_views, low, high. low/high is an 80% range for the whole plan. Never add up the creators' ranges.
- rejected[]: strongest candidates left out, with reason: budget | share_limit | mega_limit | avoid:<risk> | over_price | low_value. Use as "next in line".
- agent_effect {trend, intel, auditor}: who each agent added or removed, and rupees moved.
- warnings: fewer_than_min_creators, no_creator_fits.
- compare(old, new): added, removed, changed[{id, from, to}], money_moved, expected_views_change, spent_change.
- most_followed_plan(data, brief): same shape (picks, totals) for the follow-the-biggest rule used in our test.
- why_not: reason, the creator's numbers, lowest_in_plan (views per rupee to beat), forced_plan and difference. forced_plan is null when the creator breaks an "avoid" rule.

All views are predicted or recorded views 7 days after posting. All prices are SIMULATED and must be labelled. Plan date ("today") is 13 January 2025. `low`-`high` is an 80% range; `mid` is the typical post; `avg` is the average we plan on. Viral posts pull it up, and we cut it by about 30% because past plans were over-optimistic, so it can sit below `mid`. It drives the plan.
Ids are aliases. Never show handles, captions or video ids.

## Other files
- outcomes.json: real day-7 views of each creator's next posts (up to three, published 13 January to 9 February 2025). Read it only after approval. Fewer than three entries means the creator posted less; null means the count is missing.
- evidence.json: headline test results, one plain sentence each, including where we do not win.
- data.json trends[]: growth (share of posts over the next four weeks against the last four), growth_low, growth_high, weekly_share_percent (12 weeks, oldest first), rising_tags.
- creators[].topic_record[topic]: how this creator's posts on a topic compare with their usual ({times, posts}).
