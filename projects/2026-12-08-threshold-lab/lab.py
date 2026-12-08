"""Synthetic ensemble impact audit; Python 3.10+, standard library only."""
from math import isfinite
from statistics import mean

def audit(members, threshold=10, window=2):
    """Equal-weight trajectories; strict threshold, consecutive-window mean.

    Return member-wise event fractions versus event on the mean trajectory.
    A compound event requires both drivers to exceed threshold at the same step.
    """
    if not isinstance(window, int) or isinstance(window, bool) or window < 1 or not isfinite(threshold):
        raise ValueError('invalid window or threshold')
    rows = [list(m) for m in members]
    if not rows or not rows[0] or window > len(rows[0]):
        raise ValueError('empty ensemble or window too long')
    n = len(rows[0])
    if any(len(r) != n or any(len(p) != 2 or not all(isfinite(v) for v in p) for p in r) for r in rows):
        raise ValueError('expected rectangular finite pairs')
    def events(r):
        return (any(a > threshold for a,b in r),
                any(mean(a for a,b in r[i:i+window]) > threshold for i in range(n-window+1)),
                any(a > threshold and b > threshold for a,b in r))
    avg = [tuple(mean(r[i][j] for r in rows) for j in range(2)) for i in range(n)]
    e = [events(r) for r in rows]
    return {k: {'ensemble_fraction': mean(x[i] for x in e), 'mean_path_event': int(events(avg)[i])}
            for i,k in enumerate(('threshold','window','compound'))}

DEMO = [[(14,14),(14,14),(2,2)], [(2,2),(2,2),(14,14)], [(8,8),(8,8),(8,8)], [(8,8),(8,8),(8,8)]]
if __name__ == '__main__':
    import json
    print(json.dumps(audit(DEMO), indent=2))
