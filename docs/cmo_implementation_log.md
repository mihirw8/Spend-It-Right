# Marketing-chief upgrade: implementation log

Rulebook: the final 9-page brief. The blueprint's references to the older 16-page brief (its weights, report length and freeze date) were not followed.
Trained model, predictions, published results and the default ranking: unchanged. `test_T03_default_plan_is_unchanged` checks the demo plan stays identical.

| ID | Feature | Status | Where | Checked by |
| --- | --- | --- | --- | --- |
| S01 | Business goal, English and Hinglish | verified | `core/business.py` goal_in, new_goal; goal strip in `public/app.js` | T01 |
| S02 | Plan follows the goal | verified | `engine/spendright/plan.py` STRATEGIES, min_return; `core/cmo.py` set_goal, payback | T02, T03, T15 |
| S03 | Company stage | verified, small version: one setting, advice, and a cautious default when sales are under pressure | `core/cmo.py` set_stage | T04 |
| S04 | A job for each post | verified, small version: a label, moves no money | `core/cmo.py` roles | T05 |
| S05 | Budget and risk preview | verified: existing comparison now follows the goal; "should I" never changes the plan | `core/brain.py` budgets | T06, T14 |
| S06 | Sales target calculator | verified | `core/cmo.py` economics, target | T07 |
| S07 | Where buyers drop off | verified | `core/cmo.py` diagnose | T08 |
| S08 | Creator brief | verified with templates; live language-model wording not tried with a real key here | `core/cmo.py` brief, `core/llm.py` creative | T09 |
| S09 | Experiments and reported results | verified: recommendation only, no automatic release | `core/cmo.py` experiment, observed | T10 |
| S10 | Memory in the session, with a reset | verified. Import, accounts and learning across campaigns: deferred | `core/cmo.py` facts, forget | T11, T16 |
| S11 | CEO/CFO memo | verified, prints on one A4 page for the demo plan | `core/cmo.py` memo, `/api/memo` | T12 |

T13 (every figure has a source) and T20 (no data, no plan) are also covered. T17 was checked in Chromium at 1366 and 390 pixels wide. T18 (time and cost per plan on screen) and T19 (volunteers) were not done.

## Measured
`model/strategies.py`, same method and past plans as `calibrate.py`. Ranges set on October to December plans, checked on the later ones.

| Way of choosing | Real views, tuning plans | Real views, later plans | Later plans inside the range |
| --- | --- | --- | --- |
| Default | 2.25M | 1.95M | 91% |
| Steady | 2.13M | 1.96M | 91% |
| Close topic fit | 1.98M | 1.64M | 89% |
| Cheapest views | 2.12M for 11% less money | 1.81M for 9% less money | 91% |

Steady views did not reliably lift the weakest results: the lowest tenth of plans got 174K against 178K on tuning plans, and 432K against 309K on later ones. The app says it isn't a proven protection.

## Known limits
- Goals are read by rules first. Unusual wording goes to the language model when a key is set.
- Sales, clicks, trust and loyalty are never predicted.
- The Auditor was not part of the strategy measurement, as in `calibrate.py`.
