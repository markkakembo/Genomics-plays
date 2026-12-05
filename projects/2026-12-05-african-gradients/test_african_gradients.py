"""Tests for african_gradients: data integrity first, then estimator behaviour."""
import unittest
import african_gradients as ag


class DataIntegrity(unittest.TestCase):
    """The frozen snapshot must be arithmetically consistent with the published panel sizes."""

    def setUp(self):
        self.d = ag.load()
        self.afr = self.d["meta"]["african_panels"] + self.d["meta"]["diaspora_panels"]

    def test_autosomal_frequencies_are_exact_counts(self):
        # Every autosomal frequency must be k/n for the published chromosome count.
        for lo in self.d["loci"]:
            if lo["x_linked"]:
                continue
            for p in self.afr:
                f = lo["freq"][p]
                n = ag.PANEL_CHROMOSOMES[p]
                self.assertAlmostEqual(f * n, round(f * n), places=7,
                                       msg=f"{lo['rsid']} {p}={f} is not a multiple of 1/{n}")

    def test_x_linked_locus_has_smaller_denominator(self):
        # Males carry one X, so the X locus cannot have the full diploid count.
        lo = next(l for l in self.d["loci"] if l["x_linked"])
        found = 0
        for p in self.d["meta"]["african_panels"]:
            n = ag.observed_denominator(lo["freq"][p])
            if n is None:
                continue
            found += 1
            self.assertLess(n, ag.PANEL_CHROMOSOMES[p],
                            msg=f"{p}: X denominator {n} should be below diploid "
                                f"{ag.PANEL_CHROMOSOMES[p]}")
        self.assertGreaterEqual(found, 4)

    def test_every_frequency_is_a_proportion(self):
        for lo in self.d["loci"]:
            for p, f in lo["freq"].items():
                self.assertGreaterEqual(f, 0.0)
                self.assertLessEqual(f, 1.0)

    def test_duffy_null_is_fixed_across_africa(self):
        lo = next(l for l in self.d["loci"] if l["rsid"] == "rs2814778")
        for p in self.d["meta"]["african_panels"]:
            self.assertGreaterEqual(lo["freq"][p], 0.99, msg=f"Duffy-null not near fixation in {p}")
        self.assertLess(lo["freq"]["EAS"], 0.01)

    def test_lactase_variant_is_east_african_only(self):
        lo = next(l for l in self.d["loci"] if l["rsid"] == "rs145946881")
        self.assertGreater(lo["freq"]["LWK"], 0.0)
        for p in ["YRI", "ESN", "GWD", "MSL", "EUR", "EAS", "SAS"]:
            self.assertEqual(lo["freq"][p], 0.0, msg=f"-14010 should be absent from {p}")


class Estimator(unittest.TestCase):
    def test_matches_hand_computed_value(self):
        # APOL1 G1, ESN (p=0.494949..., n=198) vs LWK (p=0.055556..., n=198),
        # worked through Hudson's estimator by hand to 4 decimal places.
        f = ag.locus_fst(0.494949494949495, 198, 0.0555555555555556, 198)
        self.assertAlmostEqual(f, 0.3865, places=4)

    def test_symmetric(self):
        a = ag.locus_fst(0.2, 100, 0.7, 150)
        b = ag.locus_fst(0.7, 150, 0.2, 100)
        self.assertAlmostEqual(a, b, places=12)

    def test_identical_frequencies_give_negative_fst(self):
        # With the finite-sample correction, no true differentiation reads below zero.
        self.assertLess(ag.locus_fst(0.3, 100, 0.3, 100), 0.0)

    def test_monomorphic_pair_is_undefined(self):
        self.assertIsNone(ag.locus_fst(1.0, 100, 1.0, 100))
        self.assertIsNone(ag.locus_fst(0.0, 100, 0.0, 100))

    def test_fixed_difference_approaches_one(self):
        self.assertGreater(ag.locus_fst(1.0, 1000, 0.0, 1000), 0.99)

    def test_tiny_samples_rejected(self):
        with self.assertRaises(ValueError):
            ag.hudson_terms(0.5, 1, 0.5, 100)

    def test_heterozygosity_peaks_at_one_half(self):
        self.assertAlmostEqual(ag.heterozygosity(0.5), 0.5)
        self.assertEqual(ag.heterozygosity(0.0), 0.0)
        self.assertLess(ag.heterozygosity(0.1), ag.heterozygosity(0.3))

    def test_denominator_undefined_when_monomorphic(self):
        self.assertIsNone(ag.observed_denominator(0.0))
        self.assertIsNone(ag.observed_denominator(1.0))
        self.assertEqual(ag.observed_denominator(0.25), 4)

    def test_ratio_of_averages_is_not_average_of_ratios(self):
        # The reason panel_fst sums numerators and denominators separately.
        loci = ag.load()["loci"]
        roa, used = ag.panel_fst(loci, "ESN", "LWK")
        ratios = []
        for lo in loci:
            if lo["x_linked"]:
                continue
            f = ag.locus_fst(lo["freq"]["ESN"], ag.PANEL_CHROMOSOMES["ESN"],
                             lo["freq"]["LWK"], ag.PANEL_CHROMOSOMES["LWK"])
            if f is not None:
                ratios.append(f)
        aor = sum(ratios) / len(ratios)
        self.assertEqual(used, len(ratios))
        self.assertNotAlmostEqual(roa, aor, places=3)


class Findings(unittest.TestCase):
    def setUp(self):
        self.res = ag.analyse()

    def test_apol1_g1_is_the_strongest_outlier(self):
        top = max(self.res["per_locus"], key=lambda r: r["max_african_fst"] or -1)
        self.assertEqual(top["rsid"], "rs73885319")
        self.assertGreater(top["fold_over_baseline"], 20.0)

    def test_apol1_g1_outlier_pair_is_nigeria_versus_kenya(self):
        g1 = next(r for r in self.res["per_locus"] if r["rsid"] == "rs73885319")
        self.assertEqual(set(g1["max_african_pair"]), {"ESN", "LWK"})

    def test_uniformly_selected_loci_are_not_outliers(self):
        # Sickle and Duffy-null sit at or below the genome-wide baseline:
        # similar frequencies everywhere means little differentiation.
        for rsid in ["rs334", "rs2814778"]:
            r = next(x for x in self.res["per_locus"] if x["rsid"] == rsid)
            self.assertLess(r["max_african_fst"], self.res["baseline_within_africa"])

    def test_four_loci_exceed_the_baseline(self):
        over = [r for r in self.res["per_locus"]
                if (r["max_african_fst"] or 0) > self.res["baseline_within_africa"]]
        self.assertEqual(len(over), 4)

    def test_concentration_identifies_the_right_peak_panel(self):
        peaks = {r["rsid"]: r["concentration"]["highest"] for r in self.res["per_locus"]}
        self.assertEqual(peaks["rs73885319"], "ESN")
        self.assertEqual(peaks["rs145946881"], "LWK")


if __name__ == "__main__":
    unittest.main()
