import unittest
from lab import audit, DEMO
class Tests(unittest.TestCase):
    def test_demo(self):
        self.assertEqual(audit(DEMO), {'threshold':{'ensemble_fraction':.5,'mean_path_event':0},'window':{'ensemble_fraction':.25,'mean_path_event':0},'compound':{'ensemble_fraction':.5,'mean_path_event':0}})
    def test_identical(self):
        for v in audit([[(12,12)]*2]*3).values():
            self.assertEqual(v, {'ensemble_fraction':1,'mean_path_event':1})
    def test_strict(self):
        self.assertEqual(audit([[(10,10)]*2])['threshold']['ensemble_fraction'],0)
    def test_coincidence(self):
        self.assertEqual(audit([[(12,0),(0,12)]])['compound']['ensemble_fraction'],0)
    def test_invalid(self):
        for x in ([], [[(1,2)],[(1,2),(2,3)]], [[(float('nan'),2)]*2]):
            with self.assertRaises(ValueError): audit(x)
    def test_mean_can_overstate(self):
        self.assertEqual(audit([[(30,30)]*2,[(0,0)]*2])['threshold'], {'ensemble_fraction':.5,'mean_path_event':1})
if __name__ == '__main__': unittest.main()
