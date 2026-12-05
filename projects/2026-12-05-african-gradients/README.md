# african-gradients | Da Vinci's Poet

A dependency-free measurement of how differently natural selection has acted **within** Africa, using six well-characterised selection loci and published 1000 Genomes allele frequencies.

## The question

Africa is usually treated as one genetic block in contrast to everywhere else. That framing is a measurement artefact: it compares continents and never asks how much structure sits inside the one continent where our species spent most of its history.

So: **do known selection loci differentiate African populations more than the genome background does?** If selection pressures were continent-wide, the answer is no. If they tracked local ecology — a specific parasite, a specific subsistence economy — the answer should be a loud yes at exactly those loci.

This is a classic F_ST outlier test. It needs a baseline, and the baseline must come from somewhere other than this panel.

## Result

Three regimes, cleanly separated.

| locus | gene | what it does | max African F_ST | vs. baseline |
|---|---|---|---|---|
| rs73885319 | APOL1 | G1 Ser342Gly | **0.3865** | **48x** |
| rs1050828 | G6PD | A- Val68Met (X) | 0.1099 | 14x |
| rs145946881 | MCM6/LCT | lactase persistence -14010 | 0.0812 | 10x |
| rs71785313 | APOL1 | G2 two-codon deletion | 0.0512 | 6.4x |
| rs334 | HBB | HbS sickle Glu6Val | 0.0020 | 0.2x |
| rs2814778 | ACKR1 | Duffy-null FY*O | 0.0000 | 0.0x |

Genome-wide within-Africa baseline F_ST = 0.0080 (YRI vs. LWK). Continental CEU vs. YRI = 0.071.

**Regime 1 — swept to fixation, so no differentiation left.** Duffy-null is at 100% in the Mandinka, Mende, Esan and Luhya panels and 99.5% in Yoruba, and near-zero outside Africa. F_ST is 0.0000 not because selection was weak but because it finished everywhere. A completed sweep erases its own signal in a differentiation statistic.

**Regime 2 — uniform balancing selection.** Sickle sits between 10% and 14% in every one of the five African panels. F_ST = 0.0020, *below* the genome background. Falciparum malaria pressed on all of them, and the heterozygote-advantage equilibrium landed in the same place.

**Regime 3 — local selection.** APOL1 G1 runs from 49.5% in the Esan of Nigeria to 5.6% in the Luhya of Kenya. Its F_ST of 0.3865 is 48 times the within-Africa background and **five times the entire CEU-vs-Yoruba continental value**. Two populations on one continent are more differentiated at this one locus than Europeans and West Africans are across their whole genomes. The lactase variant is starker in kind if not in degree: 8.6% in the Luhya and *exactly zero* in all four West African panels, plus zero in Europe, East Asia and South Asia. It is a different mutation from the European -13910 variant doing the same job — convergent evolution, visible in a frequency table.

The pairwise panel F_ST column in `report` is the same six loci averaged. Esan vs. Luhya tops it at 0.2048. That number is **not** a population distance and must never be read as one; it is differentiation at six loci chosen precisely because they are unusual.

## Why this one matters clinically

APOL1 G1 and G2 are the kidney-disease risk alleles. Two risk copies carry a large increase in risk of focal segmental glomerulosclerosis, hypertension-attributed end-stage kidney disease and HIV-associated nephropathy. The alleles persist because, in the heterozygote, APOL1 lyses *Trypanosoma brucei rhodesiense* — the same bargain malaria struck with sickle, made with a different parasite.

The geography therefore has a clinical consequence: "African ancestry" is the wrong unit for APOL1 risk. A 0.3865 F_ST between Nigeria and Kenya at this locus says that a West African and an East African patient do not share a prior, and a dialysis cohort recruited in one place cannot be assumed to carry the allele frequency of another.

## Run

Python 3.10+. No dependencies. No network needed for the analysis.

```sh
python african_gradients.py report      # the table above
python african_gradients.py json        # machine-readable
python african_gradients.py fetch --rsid rs334   # re-pull from Ensembl (needs network)
python -m unittest -v                   # 19 tests
```

## Method

Hudson's F_ST estimator in the form Bhatia, Patterson, Sankararaman and Price (2013) recommend for unequal sample sizes, with the finite-sample correction:

```
num = (p1-p2)^2 - p1(1-p1)/(n1-1) - p2(1-p2)/(n2-1)
den = p1(1-p2) + p2(1-p1)
```

Across loci it is the **ratio of averages** (sum of numerators over sum of denominators), not the average of per-locus ratios, which is biased. `test_ratio_of_averages_is_not_average_of_ratios` demonstrates the two disagree on this data, which is why the distinction is in the code.

The correction makes F_ST negative when two panels have identical frequencies; that is correct behaviour for an unbiased estimator and is asserted in the tests rather than clipped away. Loci where both panels are monomorphic for the same allele have den = 0 and are dropped, which is why Duffy-null contributes to no pairwise panel estimate.

G6PD is X-linked, so its denominators are not twice the panel size. The code recovers each denominator arithmetically from the reported frequency and the tests confirm the X values fall below the diploid counts. This doubles as a data-integrity check: every autosomal frequency in the snapshot is an exact integer multiple of 1/n for the published panel size, so the snapshot is genuine count data and not a transcription.

## Limitations

**The sample is not Africa.** The 1000 Genomes African panels are Yoruba and Esan (Nigeria), Mandinka (Gambia), Mende (Sierra Leone) and Luhya (Kenya). Four of five are West African. There is no Central African, North African, Southern African, Nilotic, Khoe-San or Pygmy panel. The continent holds more genetic diversity than the rest of the world combined and this panel samples a corner of it. Every number here is conditioned on that corner, and the true within-Africa differentiation at these loci is almost certainly larger than what is reported. The African Genome Variation Project, H3Africa and AADR are the resources that would fix it.

**Six loci cannot describe a genome.** These were selected for being under selection. Nothing here estimates demographic history, relatedness, ancestry proportions or genome-wide distance, and the pairwise table must not be used that way.

**Selection is inferred, not demonstrated.** An F_ST outlier is consistent with local selection; it does not prove it. Drift in a structured population, ascertainment in the panel design and admixture can all raise locus-specific F_ST. The selective agents named in `panel_frequencies.json` come from the published literature on each locus, not from this analysis.

**Baseline mismatch.** The 0.0080 baseline is a genome-wide YRI-vs-LWK estimate from an independent cohort study using its own SNP set and estimator. It is the right order of magnitude for within-Africa background differentiation but is not an estimate computed from this panel under this estimator, so the fold-change figures are indicative rather than exact.

**Nothing here is a migration route.** Allele frequency geography constrains history; it does not draw arrows on a map. Dates and routes for the expansion out of East Africa come from ancient DNA, archaeology and paleoclimate, carry wide and contested uncertainty, and are a different epistemic class from a frequency table. Any map layer built on this data should say which of the two it is showing.

## Data

`panel_frequencies.json` is a frozen snapshot: 78 frequency records, 6 loci, 13 populations, from the Ensembl REST `/variation/human/{rsid}?pops=1` endpoint, 1000GENOMES:phase_3 frequency set, retrieved 2026-12-05. Re-pull any locus with the `fetch` command to confirm.

## Downstream

`make_atlas_layer.py` derives `atlas_genomics.json` from the snapshot and nothing else, so the
genomics layers in [Ubuntu Atlas](https://claude.ai/artifact/Q15roaja36MZtt9g8vFDi1) — APOL1
kidney risk, sickle, Duffy-null, G6PD, lactase persistence, and a layer showing which countries
are in the reference panel at all — trace back to the same 78 frequency records, with no value
typed twice. The atlas also carries the migration narrative that this analysis deliberately does
not make: corridors there are schematic and labelled as a different kind of claim from a
frequency table.

```sh
python make_atlas_layer.py
```

Expected two-risk-copy share under Hardy-Weinberg: Nigeria 28.0%, Gambia 19.2%, Sierra Leone
9.4%, Kenya 2.1%. A thirteen-fold spread in expected high-risk genotype frequency between two
African countries, which is the clinical consequence of the F_ST result above.

See [VALIDATION.md](VALIDATION.md) for the external checks and what would falsify the result. MIT license, see repository root LICENSE.
