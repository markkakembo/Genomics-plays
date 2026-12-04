import unittest
from fractions import Fraction as F
from trialgap import audit,mismatch
class Tests(unittest.TestCase):
    def test_alignment(self): self.assertEqual(mismatch([('A',2,4),('B',3,6)]),0)
    def test_gap(self): self.assertEqual(mismatch([('A',80,20),('B',20,80)]),F(3,5))
    def test_ratios(self): self.assertEqual([r[3] for r in audit([('A',80,20),('B',20,80)])],[4,F(1,4)])
    def test_scale(self): self.assertEqual(mismatch([('A',800,20),('B',200,80)]),F(3,5))
    def test_invalid(self):
        for rows in [[],[('A',0,1)],[('A',1,0)],[('A',-1,2)],[('A',1,2),('A',2,3)]]:
            with self.assertRaises(ValueError): audit(rows)
