#!/usr/bin/env bash
# One command: data, training, all tests, and the files the app serves. About 12 minutes on 4 cores.
set -euo pipefail
cd "$(dirname "$0")"; mkdir -p models results; ./download.sh
python features.py            # post features, each dated before its post
python test_intel.py          # Influencer Intel: later posts, unseen creators, confidence
python test_llm.py            # language model guess (saved blind answers)
python trend.py               # Trend Scout: hashtags
python trend_groups.py        # Trend Scout: broad topics
python auditor.py             # Campaign Auditor: planted problems
python planfeat.py            # what was known on each planning date
python plan_model.py          # planning version of Influencer Intel
python policy.py              # planner rules compared on Oct-Dec plans
python final_plan_test.py test # plans against the most-followed, and with each agent removed
python trend_tags.py           # Trend Scout: hashtags it suggests in plans
python trend_views.py          # do rising hashtags raise views?
python calibrate.py           # how far whole plans miss
python strategies.py         # ways of choosing for other goals, measured the same way
python build.py               # engine/data.json, outcomes.json, evidence.json
python -m pytest -q tests
