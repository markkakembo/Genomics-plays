"""Exact rational certificate for inequality (P) of PROOF.md. Standard library only; no floating point.

(P)  P_k + S_k(z) >= (5/8)(2+z)^2,   S_k(z) = sum_{j<k} f(j/k),   f(u) = u ((1+z)/(1+uz))^2,
     for 1 <= k <= 11, 0 <= z <= k/5   and for every k >= 12, 0 <= z <= 12/5.

Both sides increase in z, so on a cell [a,b] it is enough that left(a) >= right(b).
For k >= 12, S_k(z) >= k J(z) - max f >= 12 J(z) - max f with J = integral of f over [0,1]
(f is unimodal), and J is bounded below by a lower Darboux sum.
Run: python certificate.py
"""
from fractions import Fraction as Fr


def f(u, z):
    return u * ((1 + z) / (1 + u * z)) ** 2


def weight(k):
    return 1 / max(Fr(1, 5), (Fr(k, k + 5) + Fr(1, 5)) / 2)


def lower_integral(z, cells=60):
    """Lower Darboux sum of f on [0,1]: a unimodal f has its minimum on a cell at an endpoint."""
    v = [f(Fr(i, cells), z) for i in range(cells + 1)]
    return sum(min(a, b) for a, b in zip(v, v[1:])) / cells


def max_f(z):
    return (1 + z) ** 2 / (4 * z) if z > 1 else Fr(1)


def left_small(k, a, b):
    return weight(k) + sum(f(Fr(j, k), a) for j in range(1, k))


def left_large(a, b):
    return Fr(5, 3) + 12 * lower_integral(a) - max_f(b)


def verify(cells=60, rhs=Fr(5, 8)):
    worst, ok = None, True
    jobs = [(str(k), Fr(k, 5), lambda a, b, k=k: left_small(k, a, b)) for k in range(1, 12)]
    jobs.append((">=12", Fr(12, 5), left_large))
    for name, top, left in jobs:
        for i in range(cells):
            a, b = top * i / cells, top * (i + 1) / cells
            slack = left(a, b) - rhs * (2 + b) ** 2
            ok &= slack >= 0
            if worst is None or slack < worst[0]:
                worst = (slack, name, a, b)
    return {"ok": ok, "cells": cells * len(jobs), "worst": worst}


if __name__ == "__main__":
    r = verify()
    s, name, a, b = r["worst"]
    print(f"{'PASS' if r['ok'] else 'FAIL'}: {r['cells']} cells, smallest slack {float(s):.4f} at k={name}, z in [{float(a):.3f}, {float(b):.3f}]")
    raise SystemExit(0 if r["ok"] else 1)
