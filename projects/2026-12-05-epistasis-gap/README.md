# epistasis-gap | Da Vinci's Poet

A dependency-free Python measurement of how hard it is to prove that two protein sites are coupled, once you account for the fact that the sequences you are counting share ancestors.

## Why now?

Koehl, Prillo, Cao, Liu, Xiong, Weng, Savage and Song, *A general framework for modelling realistic protein evolution in time*, **Nature**, published 2 December 2026. https://doi.org/10.1038/s41586-026-11370-1

Their PEINT framework drops the assumption that protein sites evolve independently, and argues that independent-sites simulation produces trajectories that do not look like real evolution. That argument rests on a measurement: something has to be able to tell coupled evolution from uncoupled evolution. This project builds that measurement, calibrates it, and reports what it costs. It is not a reproduction of PEINT, does not reimplement it, and uses none of its code, weights or data.

The question asked here is narrower than theirs and deliberately so: **given an alignment, how much evidence do you actually have that a pair of sites is coupled?**

## The problem this exists to show

Sequences in an alignment are not independent samples. They are tips of a tree, and two of them may differ only because of one recent split. Shared ancestry therefore induces correlation between alignment *columns* even when every site evolves in complete independence of every other.

So the obvious test — shuffle the columns, see whether the observed mutual information beats the shuffled distribution — answers the wrong question. It asks whether the columns are correlated. They are, and they would be under a model with no coupling in it at all.

## Run

Python 3.10+. No dependencies, no network, no data files, no model weights.

```sh
python epistasis_gap.py demo
python -m unittest -v
```

The demo takes about 23 seconds and the test suite about 26 seconds on one core. Every number below is reproducible from seed 2026.

## What it measures

**Simulation.** Sequences evolve down a Kingman coalescent tree under the k-state equal-input (generalised Jukes–Cantor) model, which has a closed-form transition probability

```
P_same(t) = 1/k + (1 - 1/k) · exp(-k·mu·t / (k-1))
```

so no matrix exponential is needed. Coupled pairs evolve by **compensatory substitution**: when one site of the pair changes, its partner follows it to the compatible state with probability `p = 1 - exp(-J)`. At `J = 0` this is exactly the independent-sites model, state for state, under the same seed — a test enforces that identity.

**Statistic.** Plug-in mutual information between columns, in nats.

**Two competing nulls.**
- *Permutation*: shuffle each column independently. Destroys all inter-column structure, phylogenetic correlation included.
- *Parametric*: re-simulate strictly site-independent evolution **on the same tree**. Keeps the phylogenetic correlation and removes only the coupling.

## Results

All at k=20, 12 sites, mu=0.35, alpha=0.05, 50 null replicates, 14 trials per cell, seed 2026.

**1. The permutation null is catastrophically anticonservative, and gets worse with more sequences.** Data simulated with no coupling whatsoever, so every flagged pair is a false positive:

| sequences | permutation FPR | parametric FPR |
|---|---|---|
| 40 | 0.558 | 0.055 |
| 120 | 0.690 | 0.049 |
| 320 | 0.754 | 0.060 |

At a nominal 5% level the permutation null flags 56–75% of uncoupled pairs — a 11- to 15-fold inflation. Adding sequences makes it *worse*, because deeper sampling means more shared ancestry to mistake for signal. The parametric null sits on the nominal rate.

**2. Power rises with coupling strength and then hits a ceiling**, at 120 sequences on a coalescent tree:

| J | p(compensate) | power |
|---|---|---|
| 0.0 | 0.000 | 0.071 |
| 0.5 | 0.393 | 0.500 |
| 1.5 | 0.777 | 0.857 |
| 3.0 | 0.950 | 0.929 |
| 6.0 | 0.998 | 0.929 |

Power saturates at 0.929 and does not reach 1 even when the partner site follows 99.8% of the time.

**3. The ceiling is the tree, not the coupling.** Same leaf count, same coupling, star tree (conditionally independent sequences) against coalescent:

| J | coalescent | star |
|---|---|---|
| 0.5 | 0.500 | 1.000 |
| 1.5 | 0.857 | 1.000 |
| 3.0 | 0.929 | 1.000 |

**4. More sequences barely help.** At fixed J=1.5:

| sequences | coalescent | star |
|---|---|---|
| 40 | 0.714 | 1.000 |
| 80 | 0.714 | 1.000 |
| 160 | 0.714 | 1.000 |
| 320 | 0.786 | 1.000 |

Eight times the sequences bought 0.07 of power. Under a coalescent, new lineages attach to recent common ancestors and carry almost no information that the existing sample does not already hold. The binding constraint on detecting site coupling is the tree's effective sample size, not the row count of the alignment.

## Verification

Reference values are analytic rather than copied from any paper's table, so each can be checked on paper:

- MI of two identical uniform columns over k states is exactly `log k` nats
- MI involving a constant column is exactly 0
- a hand-computed 2×2 joint table, asserted to 12 decimal places
- finite-sample MI bias between independent columns converges to `(k-1)²/2N` nats (Miller 1955), checked at N=200 and N=2000
- `P_same(0) = 1`, `P_same(inf) = 1/k`, monotone decreasing in t
- the coupled simulator at J=0 is byte-identical to the independent simulator
- APC of a matrix with equal entries is exactly 0

**35 tests pass, 0 failures** (`python -m unittest`, 25.8 s).

## A note on APC

Average product correction (Dunn, Wuchty & Laub 2008) is standard in coevolution analysis and is included here, but it is **not** used in the detection statistic, because in this simulation it removes signal rather than background. At 60 sites with one truly coupled pair, raw MI ranks that pair 9th of 1770 while APC-corrected MI ranks it 263rd.

This is not a claim that APC is harmful on real alignments. APC targets site-specific variability, and every site in this simulation shares one rate, so there is no such variability to remove — while the confounder that does dominate here, shared ancestry, is not what APC was built to handle. The lesson is narrower and more useful: a heuristic correction is not a substitute for a correctly specified null, and the two address different problems.

## Limitations

The coupling model is a caricature. Real contacts tolerate a set of compatible residue pairs rather than requiring identity, compensation is neither instantaneous nor certain, and real epistasis extends well beyond pairs. The substitution model is equal-input with a single rate across all sites, so it has neither the empirical exchangeabilities of WAG or LG nor any rate heterogeneity; both would change the numbers. No indels are modelled, and no real alignment, structure or tree is used anywhere — all data are simulated. The parametric null assumes the tree is known, which in practice it is not; tree estimation error would widen the null further and lower power again. The power figures are proportions from 14 trials per cell and carry sampling error of roughly ±0.12; they are reported to show the size and direction of effects, not as precise estimates. Nothing here validates or challenges any result in the PEINT paper.

## Sources

- Koehl A., Prillo S., Cao Y., Liu M., Xiong J., Weng L., Savage D.F., Song Y.S. *A general framework for modelling realistic protein evolution in time.* Nature (2026). https://doi.org/10.1038/s41586-026-11370-1
- Felsenstein J. *Phylogenies and the comparative method.* Am Nat 125:1–15 (1985) — the canonical statement that related taxa are not independent observations.
- Kingman J.F.C. *The coalescent.* Stoch Process Appl 13:235–248 (1982).
- Jukes T.H. & Cantor C.R. *Evolution of protein molecules.* In Mammalian Protein Metabolism (1969).
- Miller G.A. *Note on the bias of information estimates.* In Information Theory in Psychology (1955).
- Dunn S.D., Wuchty S. & Laub M.T. *Mutual information without the influence of phylogeny or entropy dramatically improves residue contact prediction.* Bioinformatics 24:333–340 (2008).

MIT license, see repository root LICENSE.
