"""Linear four-mass spring network; not a robot gait simulator."""
import numpy as np

def modes(mass=1., anchor=4., lateral=2., longitudinal=3.):
    vals=np.array([mass,anchor,lateral,longitudinal],float)
    if not np.all(np.isfinite(vals)) or np.any(vals<=0):
        raise ValueError('Parameters must be finite and positive')
    K=anchor*np.eye(4)
    for i,j,k in [(0,1,lateral),(2,3,lateral),(0,2,longitudinal),(1,3,longitudinal)]:
        v=np.eye(4)[i]-np.eye(4)[j]; K+=k*np.outer(v,v)
    w,V=np.linalg.eigh(K/mass)
    return np.sqrt(w)/(2*np.pi),V

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    for name,default in [('mass',1.),('anchor',4.),('lateral',2.),('longitudinal',3.)]:
        p.add_argument('--'+name,type=float,default=default)
    f,V=modes(**vars(p.parse_args()))
    for hz,v in zip(f,V.T): print(f'{hz:.4f} Hz: '+ ' '.join(f'{x:+.3f}' for x in v))
