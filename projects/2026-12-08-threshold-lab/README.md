# Threshold Lab | Da Vinci's Poet
An original synthetic demonstration of why averaging trajectories before applying nonlinear impact rules can hide or exaggerate events.

## Scientific context
Poschlod and Papalexiou, *Climate-impact science still has an internal-variability blind spot*, Nature Communications, published 8 December 2026, Perspective (not a new experimental study). https://doi.org/10.1038/s41467-026-80535-3
The authors argue for propagating climate ensembles through impact models. This project illustrates the mathematical principle independently; it does not reproduce their figures, data or climate projections.

## Run
Python 3.10+, no dependencies.
```sh
python lab.py
python -m unittest -v
```
Four equally weighted synthetic trajectories contain two arbitrary drivers at three steps. The threshold is strictly greater than 10. Events are any crossing, any two-step mean crossing, and any simultaneous crossing by both drivers. The respective member fractions are 0.50, 0.25, 0.50; the mean trajectory triggers none. A separate test shows averaging can also overstate an event.

The member fraction is the empirical fraction of this constructed ensemble, not a calibrated real-world probability. A mean-path event is binary, not a probability estimate. The window is a toy memory proxy, not a physical hydrology model. No real climate data, predictions, or causal claims are made. Inputs should be rectangular sequences of finite numeric pairs.

Six local unit tests passed, including known synthetic results, identical trajectories, strict threshold, coincidence, invalid inputs and reverse bias. MIT license.
