# TrialGap | Da Vinci's Poet

An educational, dependency-free Python audit of the mismatch between clinical trial enrolment and a chosen disease-burden reference.

## Why now?
Lou et al., *Global inequalities in clinical trial participation*, Nature, published 2 December 2026. https://doi.org/10.1038/s41586-026-11334-5. The authors report that geographic factors dominate variation in trial participation across their dataset. This motivates a simple independent demonstration, not a reproduction of their regression or Gini analyses.

## Run
Python 3.10+; no dependencies or network access.
```sh
python trialgap.py example.csv
python -m unittest -v
```

All example data are synthetic. A has 80% of enrolment and 20% of burden; B has the reverse. Their representation ratios are 4 and 0.25. The share mismatch is 60%.

## Mathematics
For mutually exclusive groups, p_i = enrolment_i / total enrolment and q_i = burden_i / total burden. The ratio p_i/q_i measures relative representation. The total variation distance D = 0.5 sum |p_i-q_i| measures the fraction of enrolment share that would have to be redistributed to match the reference shares exactly, with total enrolment fixed. It ranges from zero to one. This is not the paper's Gini coefficient or necessarily its exact PBR implementation.

Use consistent time windows, disease definitions, and burden units. CSV columns: group,enrolment,burden. Burden must be a positive integer, enrolment a nonnegative integer, group labels unique, and total enrolment positive. Exact rational arithmetic is used internally.

## Limitations
Burden proportionality is an illustrative reference, not a universal ethical or clinical target. Trial eligibility, design, treatment effect heterogeneity, geography, disease severity and infrastructure matter. This tool cannot establish causality, clinical generalizability, or optimal funding allocation. No real trial records were used. The cited study also has geographic missingness and imputed allocation of some multinational enrolment. No claim of reproducing its results.

Five local unit tests passed on the synthetic implementation: alignment, mismatch, ratios, scale invariance, and invalid inputs. MIT license, see repository root LICENSE.
