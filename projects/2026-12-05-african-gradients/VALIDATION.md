# Validation

Four independent checks, none of which rely on the analysis agreeing with itself.

## 1. The input data is re-pullable by anyone

Every frequency comes from Ensembl's public REST endpoint and can be re-fetched without this repository:

```sh
curl "https://rest.ensembl.org/variation/human/rs73885319?content-type=application/json;pops=1"
python african_gradients.py fetch --rsid rs73885319
```

The same frequencies are independently viewable in the Ensembl genome browser and, for the autosomal loci, in gnomAD. Two sources that did not come from each other must agree before any number here is trusted.

## 2. The snapshot is arithmetically provable count data

A fabricated or mistyped frequency will almost never be an exact multiple of 1/n. `test_autosomal_frequencies_are_exact_counts` asserts that all 70 autosomal frequency records are exact integer multiples of 1/n for the published 1000 Genomes phase 3 panel sizes — YRI 216, LWK 198, GWD 226, MSL 170, ESN 198, ACB 192, ASW 122 chromosomes. They are.

The X-linked G6PD locus must *fail* that test and does: `test_x_linked_locus_has_smaller_denominator` recovers its denominators arithmetically and confirms each is below the diploid count, because males contribute one X. A snapshot that passed both tests would be evidence of fabrication.

## 3. The estimator reproduces a hand computation

APOL1 G1, Esan (p = 0.494949..., n = 198) against Luhya (p = 0.055556..., n = 198), worked through Hudson's estimator by hand:

```
num = (0.439394)^2 - (0.494949 x 0.505051)/197 - (0.055556 x 0.944444)/197
    = 0.193067 - 0.0012690 - 0.0002663 = 0.1915317
den = (0.494949 x 0.944444) + (0.055556 x 0.505051)
    = 0.467452 + 0.028058 = 0.495510
F_ST = 0.1915317 / 0.495510 = 0.38653
```

`test_matches_hand_computed_value` pins the code to 0.3865 to four places.

## 4. The results must match what the literature already established

These loci were chosen because their geography is independently known. The analysis is only credible if it recovers facts that were published before it ran:

| Published expectation | What this analysis gives | Agrees |
|---|---|---|
| Duffy-null near fixation across sub-Saharan Africa, near-absent in Europe and Asia | 100% in GWD/MSL/ESN/LWK, 99.5% YRI, 0.6% EUR, 0% EAS/SAS | yes |
| HbS at roughly 10-15% across West African populations | 10.1-13.9% across all five African panels | yes |
| APOL1 G1 and G2 largely restricted to West African ancestry, uncommon in East Africa | G1 49.5% ESN, 37.5% YRI vs. 5.6% LWK; zero in EUR/EAS/SAS | yes |
| LCT -14010 is East African and pastoralist-associated, distinct from the European -13910 allele | 8.6% LWK, exactly 0% in all four West African panels and all non-African pools | yes |
| G6PD A- common in sub-Saharan Africa, absent elsewhere | 13.5% AFR, 0% EUR/EAS/SAS | yes |

## What would falsify the central claim

The claim is that **selection at these loci has differentiated African populations far more than the genome background has.** It fails if any of the following hold:

1. **APOL1 G1 F_ST falls near the baseline.** If the true within-Africa differentiation at G1 were around 0.008 rather than 0.3865, there is no local-selection signal and the headline collapses. This is directly testable by adding panels: if G1 in Central and Southern African populations turns out to sit between the Nigerian and Kenyan values on a smooth cline, drift along a gradient becomes the simpler explanation.
2. **The baseline is wrong by two orders of magnitude.** The fold-changes depend on 0.0080. A genome-wide within-Africa F_ST near 0.3 would erase every outlier. Published within-Africa estimates cluster around 0.01-0.03, so this is unlikely, but the number is borrowed and should be recomputed from the same panel under the same estimator before the fold-changes are quoted as precise.
3. **The outliers are ascertainment.** If these variants entered the 1000 Genomes call set through a discovery process biased toward frequency differences between the sampled panels, the F_ST values are inflated by design. Checking this requires the raw sequence data, not the frequency summary.
4. **The denominators disagree with the published panel sizes.** Then the snapshot is not what it claims and nothing downstream survives. Check 2 covers this.

## Status of the external check

Checks 1 through 4 pass as of 2026-12-05. The strongest outstanding weakness is the borrowed baseline (falsifier 2) and the West African skew of the panel (falsifier 1). Both are fixed the same way: recompute genome-wide F_ST and re-run the panel against African Genome Variation Project or H3Africa cohorts covering Central, Southern and North Africa. Until then the direction of the result is solid and the exact fold-changes are indicative.

19 tests pass. No network access is required to reproduce the analysis.
