import unittest
import numpy as np
from modes import modes
class Tests(unittest.TestCase):
    def test_analytic(self):
        f,V=modes(); np.testing.assert_allclose((2*np.pi*f)**2,[4,8,10,14])
    def test_orthogonal(self):
        f,V=modes(); np.testing.assert_allclose(V.T@V,np.eye(4),atol=1e-12)
    def test_mass(self):
        np.testing.assert_allclose(modes(mass=4)[0],modes()[0]/2)
    def test_invalid(self):
        for x in [0,-1,float('nan'),float('inf')]:
            with self.assertRaises(ValueError): modes(mass=x)
if __name__=='__main__': unittest.main()
