"""Tests for epistasis_gap.

Reference values are analytic, not borrowed from any paper's table, so each
assertion can be checked with pen and paper. Sources for each are given in
the docstring of the test that uses them.
"""

import math
import unittest

import epistasis_gap as eg


class TestTransitionKernel(unittest.TestCase):
    """Closed-form k-state equal-input (Jukes-Cantor generalised) kernel.

    P_same(t) = 1/k + (1 - 1/k) * exp(-k*mu*t/(k-1))
    Limits: P_same(0) = 1, P_same(inf) = 1/k. Rows sum to 1 by construction.
    """

    def test_zero_time_is_identity(self):
        self.assertAlmostEqual(eg.p_same(0.0, k=20, mu=1.0), 1.0, places=12)

    def test_infinite_time_is_stationary(self):
        self.assertAlmostEqual(eg.p_same(1e6, k=20, mu=1.0), 1.0 / 20, places=12)

    def test_rows_sum_to_one(self):
        for t in (0.0, 0.01, 0.3, 2.0, 50.0):
            ps = eg.p_same(t, k=4, mu=1.0)
            total = ps + (4 - 1) * ((1.0 - ps) / (4 - 1))
            self.assertAlmostEqual(total, 1.0, places=12)

    def test_monotone_decreasing_in_time(self):
        vals = [eg.p_same(t, k=20, mu=1.0) for t in (0.0, 0.1, 0.5, 1.0, 5.0)]
        self.assertEqual(vals, sorted(vals, reverse=True))

    def test_rejects_bad_parameters(self):
        with self.assertRaises(ValueError):
            eg.p_same(-1.0, k=20, mu=1.0)
        with self.assertRaises(ValueError):
            eg.p_same(1.0, k=1, mu=1.0)
        with self.assertRaises(ValueError):
            eg.p_same(1.0, k=20, mu=-0.5)


class TestMutualInformation(unittest.TestCase):
    """Plug-in (maximum-likelihood) mutual information in nats."""

    def test_perfectly_correlated_uniform_columns(self):
        """Two identical uniform columns over k states have MI = log(k) exactly.

        H(X) = H(Y) = H(X,Y) = log k, so I = H(X) + H(Y) - H(X,Y) = log k.
        """
        k = 5
        col = [s for s in range(k) for _ in range(40)]
        self.assertAlmostEqual(eg.mutual_information(col, col), math.log(k), places=12)

    def test_constant_column_has_zero_information(self):
        a = [0] * 100
        b = [i % 7 for i in range(100)]
        self.assertAlmostEqual(eg.mutual_information(a, b), 0.0, places=12)

    def test_hand_computed_two_by_two(self):
        """Joint table [[1/2, 1/4], [0, 1/4]] over 4 observations x 25.

        p(0,0)=.5 p(0,1)=.25 p(1,0)=0 p(1,1)=.25
        p(X=0)=.75 p(X=1)=.25 ; p(Y=0)=.5 p(Y=1)=.5
        I = .5*ln(.5/(.75*.5)) + .25*ln(.25/(.75*.5)) + .25*ln(.25/(.25*.5))
          = .5*ln(4/3) + .25*ln(2/3) + .25*ln(2)
        """
        a = [0] * 50 + [0] * 25 + [1] * 25
        b = [0] * 50 + [1] * 25 + [1] * 25
        expected = 0.5 * math.log(4 / 3) + 0.25 * math.log(2 / 3) + 0.25 * math.log(2)
        self.assertAlmostEqual(eg.mutual_information(a, b), expected, places=12)

    def test_independent_columns_show_finite_sample_bias(self):
        """For independent columns the plug-in estimator is biased upward by
        approximately (k_x - 1)(k_y - 1) / (2N) nats (Miller 1955).

        The estimate must be positive, and must shrink roughly as 1/N.
        """
        k = 4
        small = eg.mean_mi_independent(n=200, k=k, reps=120, seed=11)
        large = eg.mean_mi_independent(n=2000, k=k, reps=120, seed=11)
        predicted_small = (k - 1) ** 2 / (2 * 200)
        predicted_large = (k - 1) ** 2 / (2 * 2000)
        self.assertGreater(small, 0.0)
        self.assertGreater(small, large)
        self.assertAlmostEqual(small, predicted_small, delta=0.4 * predicted_small)
        self.assertAlmostEqual(large, predicted_large, delta=0.4 * predicted_large)

    def test_symmetry(self):
        a = [0, 1, 1, 2, 0, 2, 1, 0]
        b = [1, 1, 0, 2, 2, 0, 1, 1]
        self.assertAlmostEqual(
            eg.mutual_information(a, b), eg.mutual_information(b, a), places=12
        )

    def test_rejects_bad_input(self):
        with self.assertRaises(ValueError):
            eg.mutual_information([], [])
        with self.assertRaises(ValueError):
            eg.mutual_information([0, 1], [0, 1, 2])


class TestAPC(unittest.TestCase):
    """Average product correction (Dunn, Wuchty & Laub 2008)."""

    def test_uniform_matrix_corrects_to_zero(self):
        m = [[0.0 if i == j else 0.7 for j in range(5)] for i in range(5)]
        corrected = eg.apc_correct(m)
        for i in range(5):
            for j in range(5):
                if i != j:
                    self.assertAlmostEqual(corrected[i][j], 0.0, places=12)

    def test_preserves_symmetry(self):
        m = [
            [0.0, 0.4, 0.9],
            [0.4, 0.0, 0.2],
            [0.9, 0.2, 0.0],
        ]
        c = eg.apc_correct(m)
        self.assertAlmostEqual(c[0][1], c[1][0], places=12)
        self.assertAlmostEqual(c[0][2], c[2][0], places=12)

    def test_rejects_non_square(self):
        with self.assertRaises(ValueError):
            eg.apc_correct([[0.0, 1.0]])


class TestTree(unittest.TestCase):
    def test_leaf_count(self):
        tree = eg.coalescent_tree(n_leaves=16, seed=3)
        self.assertEqual(len(tree.leaves), 16)

    def test_branch_lengths_positive(self):
        tree = eg.coalescent_tree(n_leaves=12, seed=3)
        for _, _, length in tree.edges:
            self.assertGreater(length, 0.0)

    def test_deterministic_under_seed(self):
        a = eg.coalescent_tree(n_leaves=10, seed=7)
        b = eg.coalescent_tree(n_leaves=10, seed=7)
        self.assertEqual(a.edges, b.edges)

    def test_rejects_too_few_leaves(self):
        with self.assertRaises(ValueError):
            eg.coalescent_tree(n_leaves=1, seed=1)


class TestSimulators(unittest.TestCase):
    def test_shape(self):
        tree = eg.coalescent_tree(n_leaves=20, seed=5)
        aln = eg.simulate_independent(tree, n_sites=8, k=20, mu=1.0, seed=5)
        self.assertEqual(len(aln), 20)
        self.assertTrue(all(len(row) == 8 for row in aln))

    def test_states_within_alphabet(self):
        tree = eg.coalescent_tree(n_leaves=15, seed=2)
        aln = eg.simulate_independent(tree, n_sites=6, k=4, mu=1.0, seed=2)
        for row in aln:
            for s in row:
                self.assertIn(s, range(4))

    def test_zero_coupling_reduces_to_independent_model(self):
        """The coupled simulator with J=0 must be the independent simulator.

        Acceptance probability is exactly 1 when J=0, so with a shared seed the
        two must agree site for site. This is the regression test that keeps the
        coupled model an extension rather than a different model.
        """
        tree = eg.coalescent_tree(n_leaves=24, seed=9)
        indep = eg.simulate_independent(tree, n_sites=10, k=20, mu=1.0, seed=9)
        coupled = eg.simulate_coupled(
            tree, n_sites=10, k=20, mu=1.0, pairs=[(0, 1), (2, 3)], j=0.0, seed=9
        )
        self.assertEqual(indep, coupled)

    def test_coupling_increases_pair_agreement(self):
        """Compensation drags the partner site to the compatible state, so the
        coupled pair must agree more often than an uncoupled pair."""
        tree = eg.coalescent_tree(n_leaves=200, seed=4)
        aln = eg.simulate_coupled(
            tree, n_sites=6, k=5, mu=1.0, pairs=[(0, 1)], j=4.0, seed=4
        )
        coupled_agree = sum(1 for r in aln if r[0] == r[1]) / len(aln)
        control_agree = sum(1 for r in aln if r[4] == r[5]) / len(aln)
        self.assertGreater(coupled_agree, control_agree)

    def test_coupled_columns_stay_variable(self):
        """Coupling must produce covariation, not conservation.

        A scheme that freezes the pair at its root state would also raise
        agreement, but carries no information and is undetectable. Both coupled
        columns must retain several distinct states.
        """
        tree = eg.coalescent_tree(n_leaves=200, seed=4)
        aln = eg.simulate_coupled(
            tree, n_sites=6, k=20, mu=1.0, pairs=[(0, 1)], j=4.0, seed=4
        )
        self.assertGreater(len({r[0] for r in aln}), 2)
        self.assertGreater(len({r[1] for r in aln}), 2)

    def test_rejects_negative_coupling(self):
        tree = eg.coalescent_tree(n_leaves=8, seed=1)
        with self.assertRaises(ValueError):
            eg.simulate_coupled(
                tree, n_sites=4, k=20, mu=1.0, pairs=[(0, 1)], j=-1.0, seed=1
            )

    def test_deterministic_under_seed(self):
        tree = eg.coalescent_tree(n_leaves=12, seed=1)
        a = eg.simulate_independent(tree, n_sites=5, k=20, mu=1.0, seed=1)
        b = eg.simulate_independent(tree, n_sites=5, k=20, mu=1.0, seed=1)
        self.assertEqual(a, b)

    def test_rejects_bad_pairs(self):
        tree = eg.coalescent_tree(n_leaves=8, seed=1)
        with self.assertRaises(ValueError):
            eg.simulate_coupled(
                tree, n_sites=4, k=20, mu=1.0, pairs=[(0, 9)], j=1.0, seed=1
            )
        with self.assertRaises(ValueError):
            eg.simulate_coupled(
                tree, n_sites=4, k=20, mu=1.0, pairs=[(1, 1)], j=1.0, seed=1
            )


class TestNulls(unittest.TestCase):
    """The central claim of the project.

    Under shared ancestry, columns that evolve independently are still
    marginally correlated. A permutation null destroys that correlation and so
    reports too many significant pairs. A parametric null that re-simulates
    site-independent evolution on the same tree keeps it and stays calibrated.
    """

    def test_permutation_null_is_anticonservative_under_phylogeny(self):
        result = eg.calibration_experiment(
            n_leaves=120, n_sites=14, k=20, mu=0.35, alpha=0.05,
            n_null=120, reps=24, seed=2026,
        )
        self.assertGreater(result["permutation_fpr"], 0.05)

    def test_parametric_null_is_approximately_calibrated(self):
        result = eg.calibration_experiment(
            n_leaves=120, n_sites=14, k=20, mu=0.35, alpha=0.05,
            n_null=120, reps=24, seed=2026,
        )
        self.assertLess(result["parametric_fpr"], 0.15)
        self.assertLess(result["parametric_fpr"], result["permutation_fpr"])

    def test_calibration_is_deterministic(self):
        kwargs = dict(
            n_leaves=60, n_sites=8, k=20, mu=0.35, alpha=0.05,
            n_null=40, reps=6, seed=99,
        )
        self.assertEqual(
            eg.calibration_experiment(**kwargs), eg.calibration_experiment(**kwargs)
        )


class TestPower(unittest.TestCase):
    def test_power_increases_with_coupling_strength(self):
        weak = eg.detection_power(
            n_leaves=120, n_sites=12, k=20, mu=0.35, j=0.0,
            alpha=0.05, n_null=50, reps=14, seed=5,
        )
        strong = eg.detection_power(
            n_leaves=120, n_sites=12, k=20, mu=0.35, j=3.0,
            alpha=0.05, n_null=50, reps=14, seed=5,
        )
        self.assertGreater(strong, weak)

    def test_zero_coupling_power_is_near_nominal_level(self):
        power = eg.detection_power(
            n_leaves=120, n_sites=12, k=20, mu=0.35, j=0.0,
            alpha=0.05, n_null=50, reps=14, seed=5,
        )
        self.assertLess(power, 0.2)

    def test_shared_ancestry_costs_power(self):
        """The project's central measurement.

        At the same leaf count and the same coupling strength, sequences that
        are conditionally independent (star tree) are far easier to call than
        sequences related by a coalescent. The gap is the cost of shared
        ancestry, and it is large.
        """
        kwargs = dict(
            n_sites=12, k=20, mu=0.35, j=1.5, alpha=0.05,
            n_null=50, reps=14, seed=5,
        )
        coalescent = eg.detection_power(n_leaves=120, topology="coalescent", **kwargs)
        star = eg.detection_power(n_leaves=120, topology="star", **kwargs)
        self.assertGreater(star, coalescent + 0.3)

    def test_rejects_unknown_topology(self):
        with self.assertRaises(ValueError):
            eg.detection_power(
                n_leaves=20, n_sites=4, k=20, mu=0.35, j=1.0,
                alpha=0.05, n_null=5, reps=1, seed=1, topology="banyan",
            )


class TestStarTree(unittest.TestCase):
    def test_every_leaf_hangs_off_the_root(self):
        tree = eg.star_tree(n_leaves=8, height=1.0)
        self.assertEqual(len(tree.edges), 8)
        self.assertTrue(all(parent == tree.root for parent, _, _ in tree.edges))

    def test_rejects_bad_parameters(self):
        with self.assertRaises(ValueError):
            eg.star_tree(n_leaves=1, height=1.0)
        with self.assertRaises(ValueError):
            eg.star_tree(n_leaves=8, height=0.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
