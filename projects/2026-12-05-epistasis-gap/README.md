# epistasis-gap | Da Vinci's Poet

A measurement of how hard it is to prove that two protein sites are coupled, once you account for the fact that the sequences you are counting share ancestors.

Two parts. A dependency-free simulation study (`epistasis_gap.py`), and a check of that study against a real protein family and an experimental crystal structure (`validate_real.py`). **The real-data check contradicts part of the simulation study, and that is reported below rather than buried.**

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

That last sentence is true of simulated data and **false of real alignments**. See the real-data check below.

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

## Real-data check: the simulation study does not fully survive

Everything above is data this project generated itself, which is the obvious thing to attack. So the same idea was run against ground truth produced by neither this project nor its author.

**Data.** The 1atzA alignment, 3068 sequences x 75 columns, from the CCMpred example set; and the experimental structure of 1ATZ chain A from the Richardson lab's Top500 curated set. The script verifies from the sequence itself that alignment column *i* corresponds to PDB residue 925+*i*, rather than assuming it. Contacts are Cbeta-Cbeta < 8 A at sequence separation >= 5: 127 of them, with no missing coordinates.

```sh
curl -O https://raw.githubusercontent.com/soedinglab/CCMpred/master/example/1atzA.aln
curl -o 1atzAH.pdb https://raw.githubusercontent.com/rlabduke/reference_data/master/Top500/top500H/1atzAH
pip install numpy
python validate_real.py --alignment 1atzA.aln --structure 1atzAH.pdb
```

**Method.** 1000 sequences subsampled at seed 2026, columns above 50% gaps dropped (72 of 75 kept), 2278 pairs scored of which 122 are contacts (5.4% base rate). A neighbour-joining tree is estimated from the alignment, each column gets its own composition and its own substitution rate fitted by maximum likelihood on how agreement decays with distance, and 200 site-independent alignments are simulated on that tree. Four scores are compared on identical data: raw MI, MI+APC, sequence-reweighted MI+APC (the field's standard phylogeny correction, 80% identity, 500.5 effective sequences of 1000), and the parametric-null z-score.

### Result 1: the permutation null is even worse than simulated. Confirmed.

On the 2156 non-contact pairs, at a nominal 5% level:

| null | fraction flagged |
|---|---|
| permutation | **0.993** |
| parametric (this project) | 0.735 |

A permutation test calls essentially every pair in a real alignment significant. The simulation study said 56–75%; reality says 99.3%. This is the project's main claim and it holds, more strongly in the field than on paper.

### Result 2: the parametric null's calibration does not transfer. Not confirmed.

0.735 is a large improvement on 0.993, and it is nowhere near the nominal 0.05 that the same null achieves on simulated data. A null that is exactly right when you generated the data is badly miscalibrated when you did not.

Two causes are separable and one is not. Indels are **not** the explanation: restricting to columns with at most 2% gaps leaves the figure at 0.752. Part of the remainder is genuine — residues that are not in contact are still coupled indirectly, through chains of contacts, which is the entire reason DCA methods were invented to replace MI. The rest is model misspecification: an equal-input substitution model has none of the empirical exchangeability structure of WAG or LG, and the tree is estimated rather than known. **This design cannot separate those two, so no fraction is claimed for either.**

### Result 3: better calibration did not buy better predictions. Falsified.

The hypothesis worth testing was that a correctly calibrated null would rank contacts better. It does not.

| score | P@L/10 | P@L/5 | P@L/2 | AUC |
|---|---|---|---|---|
| MI | 0.143 | 0.067 | 0.081 | 0.410 |
| MI+APC | 0.429 | 0.333 | 0.243 | 0.559 |
| reweighted+APC | 0.429 | 0.333 | 0.216 | **0.644** |
| null-z (this project) | 0.143 | 0.133 | 0.108 | 0.552 |

Sequence reweighting — cruder, cheaper, and not a calibrated null at all — wins. The parametric null beats raw MI (0.552 against 0.410) and loses to both corrections that the field already uses. Raw MI is worse than random (AUC 0.410) because contacts sit in the conserved core, where entropy and therefore MI are low.

This holds at every gap threshold tried:

| max gap | columns | pairs | permutation flagged | parametric flagged | MI | MI+APC | reweighted+APC | null-z |
|---|---|---|---|---|---|---|---|---|
| 2% | 37 | 544 | 0.985 | 0.752 | 0.449 | 0.490 | **0.630** | 0.495 |
| 5% | 56 | 1330 | 0.991 | 0.702 | 0.351 | 0.475 | **0.565** | 0.494 |
| 20% | 67 | 1953 | 0.992 | 0.732 | 0.407 | 0.549 | **0.649** | 0.540 |
| 50% | 72 | 2278 | 0.993 | 0.735 | 0.410 | 0.559 | **0.644** | 0.552 |

(AUC in the four right-hand columns.)

### What this is worth

Calibration and discrimination are different goals, and this is a clean demonstration that improving the first does not deliver the second. The surviving contribution is the negative one: **do not use a permutation null on an alignment.** It flags 99% of non-contacting pairs, and no amount of multiple-testing correction repairs a null that wrong.

The specific next test, which would separate the two causes left tangled in Result 2: rerun the null under an empirical exchangeability matrix (LG or WAG) with gamma-distributed rates instead of equal-input, and under a maximum-likelihood tree instead of neighbour-joining. If calibration moves substantially, the substitution model is the culprit; if it does not, the residual is genuine indirect coupling and MI is simply the wrong statistic — which is what DCA has assumed since 2011.

**Caveats specific to this check.** One protein family, one structure. 1000 of 3068 sequences. Non-contact is a proxy for uncoupled and a biased one. The comparison is between MI-based scores only; it says nothing about plmDCA, CCMpred or any modern contact predictor, all of which would beat every row in that table. No claim is made about PEINT, which is not an MI method and was not run.

## Verification

Reference values are analytic rather than copied from any paper's table, so each can be checked on paper:

- MI of two identical uniform columns over k states is exactly `log k` nats
- MI involving a constant column is exactly 0
- a hand-computed 2×2 joint table, asserted to 12 decimal places
- finite-sample MI bias between independent columns converges to `(k-1)²/2N` nats (Miller 1955), checked at N=200 and N=2000
- `P_same(0) = 1`, `P_same(inf) = 1/k`, monotone decreasing in t
- the coupled simulator at J=0 is byte-identical to the independent simulator
- APC of a matrix with equal entries is exactly 0

**35 tests pass, 0 failures** (`python -m unittest`, 25.1 s). These cover the simulation study. `validate_real.py` is validated differently: it verifies the alignment-to-structure mapping from the sequence and aborts if it does not match, and its result is a measurement against external ground truth rather than an assertion.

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

- Top500 curated experimental structures, Richardson laboratory. https://github.com/rlabduke/reference_data
- Seemann M., Vorberg S., Soeding J. *CCMpred — fast and precise prediction of protein residue-residue contacts from correlated mutations.* Bioinformatics 30:3128–3130 (2014). Source of the 1atzA example alignment.

## Requirements

`epistasis_gap.py` and its tests need only the Python 3.10+ standard library. `validate_real.py` additionally needs numpy and the two data files above.

MIT license, see repository root LICENSE.
