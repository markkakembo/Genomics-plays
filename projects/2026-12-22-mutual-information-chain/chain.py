"""Numerics for the mutual-information chain (independent of the proof). Standard library only.

S_{n,k} = k*X_1 + X_{k+1} + ... + X_n,  X_i iid Bernoulli(p),  P(Y=0 | S=s) = q(s) = 1/(s+5).
Run: python chain.py        prints capacities (bits) and checks the chain.
"""
import math


def q5(s):
    return 1.0 / (s + 5)


def binom(m, p):
    return [math.comb(m, j) * p ** j * (1 - p) ** (m - j) for j in range(m + 1)]


def law(n, k, p):
    """Probability mass function of S_{n,k} on 0..n."""
    if not (1 <= k <= n and 0 <= p <= 1):
        raise ValueError("need 1 <= k <= n and 0 <= p <= 1")
    out = [0.0] * (n + 1)
    for j, w in enumerate(binom(n - k, p)):
        out[j] += (1 - p) * w
        out[j + k] += p * w
    return out


def h(x):
    return 0.0 if x <= 0 or x >= 1 else -x * math.log(x) - (1 - x) * math.log1p(-x)


def information(n, k, p, q=q5):
    """I(S_{n,k}; Y) in nats."""
    f = law(n, k, p)
    return h(math.fsum(w * q(s) for s, w in enumerate(f))) - math.fsum(w * h(q(s)) for s, w in enumerate(f))


def capacity(n, k, q=q5, grid=60):
    """(max over p, maximiser): grid search, then golden section around the best grid point."""
    ps = [i / grid for i in range(grid + 1)]
    i = max(range(grid + 1), key=lambda i: information(n, k, ps[i], q))
    lo, hi = ps[max(i - 1, 0)], ps[min(i + 1, grid)]
    g = (math.sqrt(5) - 1) / 2
    for _ in range(45):
        a, b = hi - g * (hi - lo), lo + g * (hi - lo)
        if information(n, k, a, q) > information(n, k, b, q):
            hi = b
        else:
            lo = a
    p = (lo + hi) / 2
    return information(n, k, p, q), p


def weight(k):
    """P_k of the proof."""
    return 1 / max(0.2, (k / (k + 5) + 0.2) / 2)


def heart_ratio(k, t):
    """Left side / right side of inequality (H); the proof needs >= 1 for t >= 5."""
    f = lambda j: math.log1p(j / t) * (t / (t + j)) ** 2
    return (sum(map(f, range(1, k))) + weight(k) * f(k)) / (1.25 * (1 - (t / (t + k)) ** 2))


def proof_steps(n, k):
    """Slack (must be >= 0) of each step of PROOF.md at the optimal p of S_{n,k}, 1 <= k < n."""
    cap, p = capacity(n, k)
    g, m = 1 - p, n - k - 1
    z = binom(m, p)
    mean = lambda kk: math.fsum(w * q5(s) for s, w in enumerate(law(n, kk, p)))
    r, r2 = mean(k), mean(k + 1)
    G = lambda rho: (lambda s: q5(s) * math.log(q5(s) / rho) + (1 - q5(s)) * math.log((1 - q5(s)) / (1 - rho)))
    gam = lambda F, j: math.fsum(w * (F(s + j + 1) - F(s + j)) for s, w in enumerate(z))
    e0, ek = -gam(q5, 0), -gam(q5, k)

    def slope(F):  # d/dp E F(S_{n,k})
        low = binom(m + 1, p)
        return math.fsum(w * (F(s + k) - F(s)) for s, w in enumerate(low)) + (m + 1) * (g * gam(F, 0) + p * gam(F, k))

    F = G(r2)
    gs = [gam(F, j) for j in range(k + 1)]
    delta = math.log((1 - r) / r) - math.log((1 - r2) / r2)
    cost, P, Q, y = delta * -slope(q5), weight(k), (m + 2) * p, 1 / r2
    M = sum((y / (y + j)) ** 2 for j in range(1, k)) + P * (y / (y + k)) ** 2
    return {
        "2 mean identity": -abs((r2 - r) - p * g * (e0 - ek)),
        "2 r < r' <= 1/5": min(r2 - r, 0.2 - r2),
        "2 gain bound": information(n, k + 1, p) - cap - p * g * (gs[k] - gs[0]),
        "3 crossing": gs[k] - gs[0],
        "4 stationarity": 1e-6 - abs(slope(G(r))),
        "4 slope formula": -abs(slope(F) - (sum(gs[1:k]) + Q * (p * gs[k] + g * gs[0]) / p)),
        "5 cost bound": 1.25 * min(1, Q / P) * (e0 - ek) - cost,
        "6 averaged (H)": sum(gs[1:k]) + P * gs[k] - 1.25 * (e0 - ek) - M * gs[0],
        "4 gamma_0 <= 0": -gs[0],
        "conclusion": information(n, k + 1, p) - cap,
    }


if __name__ == "__main__":
    ok = True
    for n in (3, 5, 10, 30):
        c = [capacity(n, k)[0] / math.log(2) for k in range(1, n + 1)]
        ok &= all(a < b for a, b in zip(c, c[1:]))
        print(f"n={n:3d}  " + "  ".join(f"{x:.4f}" for x in (c if n <= 10 else c[:4] + c[-4:])))
    print("chain holds in every case above" if ok else "CHAIN VIOLATED")
