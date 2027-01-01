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
budget (rupees), topics {topic id: importance 0-1}, avoid [risk id], include [creator id], exclude [creator id], max_share (0.35), max_posts (2), max_mega (2), min_creators (4), min_fit (0.15), max_price (per post), agents {trend, intel, auditor: bool}.
Topic and risk ids with labels are in `data["meta"]`. The language model only maps the manager's words to these ids and limits. It never supplies results.

## Plan
- picks[]: id, decision (back | pilot), posts, price_per_post, amount, held, followers, expected_views (all posts), per_post {low, mid, high, avg}, usual, vs_usual, fit, topic_growth, audit {status: clear | check, score, flags[{code, text, values}]}, views_per_rupee, reasons[{code, agent, values}], checkpoint.
- totals: budget, spent, held, unspent, creators, posts, expected_views, low, high. low/high is an 80% range for the whole plan. Never add up the creators' ranges.
- rejected[]: strongest candidates left out, with reason: budget | share_limit | mega_limit | avoid:<risk> | over_price. Use as "next in line".
- agent_effect {trend, intel, auditor}: who each agent added or removed, and rupees moved.
- warnings: fewer_than_min_creators, no_creator_fits.
- compare(old, new): added, removed, changed[{id, from, to}], money_moved, expected_views_change, spent_change.
- why_not: reason, the creator's numbers, lowest_in_plan (views per rupee to beat), forced_plan and difference. forced_plan is null when the creator breaks an "avoid" rule.

All views are predicted or recorded views 7 days after posting. All prices are SIMULATED and must be labelled. Plan date ("today") is 13 January 2025. `low`-`high` is an 80% range; `mid` is the typical post; `avg` is the average, pulled up by viral posts, and drives the plan.
Ids are aliases. Never show handles, captions or video ids.
