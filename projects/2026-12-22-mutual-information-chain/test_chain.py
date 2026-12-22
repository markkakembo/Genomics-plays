"""Tests. Run: python -m unittest -v   (standard library only)"""
import math
import unittest
from fractions import Fraction as Fr

import certificate as cert
import chain


class ReferenceValues(unittest.TestCase):
    def test_question_n3_values(self):
        # Source: numerical evidence in https://mathoverflow.net/questions/418877 (n = 3):
        # 0.0027 at p=0.38, 0.0043 at p=0.44, 0.0075 at p=0.52.
        # The question does not state its unit; bits reproduce its digits (nats do not).
        for k, want, p_want in ((1, 0.0027, 0.38), (2, 0.0043, 0.44), (3, 0.0075, 0.52)):
            c, p = chain.capacity(3, k)
            self.assertAlmostEqual(c / math.log(2), want, delta=0.00006)
            self.assertAlmostEqual(p, p_want, delta=0.011)


class KnownAnswers(unittest.TestCase):
    def test_law_n2(self):
        # 2X1 is 0 or 2; X1+X2 is binomial(2, p)
        self.assertEqual(chain.law(2, 2, 0.25), [0.75, 0.0, 0.25])
        self.assertEqual(chain.law(2, 1, 0.25), [0.5625, 0.375, 0.0625])

    def test_z_channel(self):
        # q = (1, 1/2): capacity of the Z-channel with crossover 1/2 is log2(5/4) bits, at p = 2/5
        c, p = chain.capacity(1, 1, lambda s: 1.0 if s == 0 else 0.5)
        self.assertAlmostEqual(c, math.log(1.25), places=10)
        self.assertAlmostEqual(p, 0.4, places=4)

    def test_no_information_at_the_ends(self):
        for p in (0.0, 1.0):
            self.assertAlmostEqual(chain.information(7, 3, p), 0.0, places=14)

    def test_bad_arguments(self):
        for n, k, p in ((3, 0, .5), (3, 4, .5), (3, 1, -.1), (3, 1, 1.1)):
            with self.assertRaises(ValueError):
                chain.law(n, k, p)


class RefutedGeneralisation(unittest.TestCase):
    def test_step_channel_breaks_the_chain(self):
        # The counterexample family of @artnoage (Left to Solve PR 31052), n=30, k=5 to 6.
        q = lambda s: 1.0 if s == 0 else (0.99 if s < 5 else 0.0)
        # True gap is -4.0e-7 nats: small, but about 1e7 times larger than rounding error.
        self.assertLess(chain.capacity(30, 6, q)[0], chain.capacity(30, 5, q)[0] - 3e-7)


class FixedP(unittest.TestCase):
    def test_chain_can_fail_at_a_fixed_p(self):
        # Without the maximum over p the inequality is false even for 1/(s+5).
        a, b = chain.information(20, 19, 0.01), chain.information(20, 20, 0.01)
        self.assertAlmostEqual(a, 0.00110178, places=8)
        self.assertAlmostEqual(b, 0.00109850, places=8)
        self.assertLess(b, a)


class Certificate(unittest.TestCase):
    def test_certificate_passes(self):
        self.assertTrue(cert.verify()["ok"])

    def test_checker_can_fail(self):
        # The same checker must reject the inequality when its right side is doubled.
        self.assertFalse(cert.verify(rhs=Fr(5, 4))["ok"])

    def test_lower_darboux_is_below_integral(self):
        z = Fr(2)
        zf = 2.0
        exact = ((1 + zf) / zf) ** 2 * (math.log(1 + zf) - zf / (1 + zf))
        low = float(cert.lower_integral(z))
        self.assertLess(low, exact)
        self.assertGreater(low, exact - 0.05)


class ProofSteps(unittest.TestCase):
    def test_every_step_at_the_optimum(self):
        for n in range(2, 26):
            for k in range(1, n):
                for name, slack in chain.proof_steps(n, k).items():
                    self.assertGreaterEqual(slack, -1e-9, (n, k, name))

    def test_heart_inequality_on_a_grid(self):
        for k in list(range(1, 30)) + [60, 150]:
            for i in range(200):
                t = 5 * 1.05 ** i
                self.assertGreater(chain.heart_ratio(k, t), 1.0, (k, t))


class Theorem(unittest.TestCase):
    def test_chain_other_offsets(self):
        for a in (5.5, 9.0, 40.0):
            for n in (4, 9, 15):
                c = [chain.capacity(n, k, lambda s: 1 / (s + a))[0] for k in range(1, n + 1)]
                for x, y in zip(c, c[1:]):
                    self.assertGreater(y, x)

    def test_chain_small_n(self):
        for n in range(2, 21):
            c = [chain.capacity(n, k)[0] for k in range(1, n + 1)]
            for a, b in zip(c, c[1:]):
                self.assertGreater(b, a)


if __name__ == "__main__":
    unittest.main()
