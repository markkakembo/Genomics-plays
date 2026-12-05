"""epistasis-gap: how much alignment depth do you need to prove sites are coupled?

Models of protein evolution have historically assumed that sites evolve
independently. Deep generative frameworks such as PEINT (Koehl, Prillo et al.,
Nature, 2026) motivate that assumption's replacement by showing that
independent-sites simulation produces unrealistic trajectories. Any such claim
rests on a measurement: a statistic that separates site-independent from
site-coupled evolution.

This module supplies the measurement and its null, and makes one specific
methodological point that is easy to get wrong:

    Sequences related by a phylogeny are not independent samples. Shared
    ancestry induces correlation between alignment columns even when every
    site evolves independently of every other. A null built by permuting
    columns destroys that correlation and therefore reports couplings that are
    not there. A null built by re-simulating site-independent evolution on the
    same tree keeps it.

Everything here is pure Python with a fixed seed. No dependencies, no network,
no model weights, no GPU.
"""

from __future__ import annotations

import argparse
import math
import random
from collections import Counter
from dataclasses import dataclass
from typing import Iterable, List, Sequence, Tuple

__all__ = [
    "p_same",
    "mutual_information",
    "mean_mi_independent",
    "apc_correct",
    "coalescent_tree",
    "star_tree",
    "Tree",
    "simulate_independent",
    "simulate_coupled",
    "calibration_experiment",
    "detection_power",
]


# --------------------------------------------------------------------------
# Substitution kernel
# --------------------------------------------------------------------------


def p_same(t: float, k: int, mu: float) -> float:
    """Probability a site is unchanged after time ``t`` under the equal-input
    (k-state Jukes-Cantor) model.

        P_same(t) = 1/k + (1 - 1/k) * exp(-k*mu*t/(k-1))

    Closed form, so no matrix exponential is needed. P_same(0) = 1 and
    P_same(inf) = 1/k, the stationary probability of any one state.
    """
    if t < 0:
        raise ValueError("time must be non-negative")
    if k < 2:
        raise ValueError("alphabet size must be at least 2")
    if mu < 0:
        raise ValueError("rate must be non-negative")
    decay = math.exp(-k * mu * t / (k - 1))
    return 1.0 / k + (1.0 - 1.0 / k) * decay


# --------------------------------------------------------------------------
# Information statistics
# --------------------------------------------------------------------------


def mutual_information(a: Sequence[int], b: Sequence[int]) -> float:
    """Plug-in (maximum-likelihood) mutual information of two columns, in nats.

    I(X;Y) = sum_xy p(x,y) * log( p(x,y) / (p(x)p(y)) )

    The plug-in estimator is biased upward for finite samples; the bias for
    independent columns is approximately (k_x - 1)(k_y - 1) / (2N) nats
    (Miller 1955). That bias is why the null distribution below is built
    empirically rather than assumed.
    """
    n = len(a)
    if n == 0:
        raise ValueError("columns must be non-empty")
    if len(b) != n:
        raise ValueError("columns must have equal length")

    joint = Counter(zip(a, b))
    marg_a = Counter(a)
    marg_b = Counter(b)

    total = float(n)
    info = 0.0
    for (x, y), count in joint.items():
        p_xy = count / total
        p_x = marg_a[x] / total
        p_y = marg_b[y] / total
        info += p_xy * math.log(p_xy / (p_x * p_y))
    return max(info, 0.0)


def mean_mi_independent(n: int, k: int, reps: int, seed: int) -> float:
    """Mean plug-in MI between two genuinely independent uniform columns.

    Used to confirm the estimator's finite-sample bias behaves as theory
    predicts rather than as the implementation happens to behave.
    """
    rng = random.Random(seed)
    total = 0.0
    for _ in range(reps):
        a = [rng.randrange(k) for _ in range(n)]
        b = [rng.randrange(k) for _ in range(n)]
        total += mutual_information(a, b)
    return total / reps


def mi_matrix(alignment: Sequence[Sequence[int]]) -> List[List[float]]:
    """Pairwise MI between every pair of alignment columns."""
    if not alignment:
        raise ValueError("alignment must be non-empty")
    n_sites = len(alignment[0])
    columns = [[row[i] for row in alignment] for i in range(n_sites)]
    m = [[0.0] * n_sites for _ in range(n_sites)]
    for i in range(n_sites):
        for j in range(i + 1, n_sites):
            value = mutual_information(columns[i], columns[j])
            m[i][j] = value
            m[j][i] = value
    return m


def apc_correct(matrix: Sequence[Sequence[float]]) -> List[List[float]]:
    """Average product correction (Dunn, Wuchty & Laub, Bioinformatics 2008).

        APC(i,j) = mean_i * mean_j / mean_all
        corrected(i,j) = MI(i,j) - APC(i,j)

    This removes the component of a pair's score explained by each site's own
    background level of variability. It does not remove phylogenetic
    correlation, which is the point of the nulls below.
    """
    n = len(matrix)
    if n == 0 or any(len(row) != n for row in matrix):
        raise ValueError("matrix must be square")
    if n < 2:
        return [[0.0] * n for _ in range(n)]

    row_means = []
    for i in range(n):
        off = [matrix[i][j] for j in range(n) if j != i]
        row_means.append(sum(off) / len(off))
    overall = sum(row_means) / n

    corrected = [[0.0] * n for _ in range(n)]
    if overall == 0.0:
        return corrected
    for i in range(n):
        for j in range(n):
            if i != j:
                corrected[i][j] = matrix[i][j] - (row_means[i] * row_means[j] / overall)
    return corrected


def _off_diagonal(matrix: Sequence[Sequence[float]]) -> List[float]:
    n = len(matrix)
    return [matrix[i][j] for i in range(n) for j in range(i + 1, n)]


# --------------------------------------------------------------------------
# Phylogeny
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Tree:
    """A rooted tree as a parent-ordered edge list.

    ``edges`` holds (parent, child, length) with parents always appearing
    before their children, so a single forward pass simulates down the tree.
    """

    n_nodes: int
    root: int
    edges: Tuple[Tuple[int, int, float], ...]
    leaves: Tuple[int, ...]


def coalescent_tree(n_leaves: int, seed: int) -> Tree:
    """Kingman coalescent tree on ``n_leaves`` tips.

    Waiting time while ``i`` lineages remain is Exponential with rate
    i*(i-1)/2, so shallow splits near the tips and deep splits near the root
    arise naturally. Branch lengths are in expected substitutions per site
    after scaling by ``mu`` at simulation time.
    """
    if n_leaves < 2:
        raise ValueError("need at least two leaves")
    rng = random.Random(seed)

    heights = [0.0] * n_leaves
    active = list(range(n_leaves))
    next_node = n_leaves
    edges: List[Tuple[int, int, float]] = []
    current_height = 0.0

    while len(active) > 1:
        i = len(active)
        current_height += rng.expovariate(i * (i - 1) / 2.0)
        a, b = rng.sample(range(len(active)), 2)
        if a > b:
            a, b = b, a
        child_a = active[a]
        child_b = active[b]
        parent = next_node
        next_node += 1
        heights.append(current_height)
        edges.append((parent, child_a, current_height - heights[child_a]))
        edges.append((parent, child_b, current_height - heights[child_b]))
        active = [n for idx, n in enumerate(active) if idx not in (a, b)]
        active.append(parent)

    root = active[0]
    edges.sort(key=lambda e: -heights[e[0]])
    return Tree(
        n_nodes=next_node,
        root=root,
        edges=tuple(edges),
        leaves=tuple(range(n_leaves)),
    )


def star_tree(n_leaves: int, height: float) -> Tree:
    """Star phylogeny: every leaf hangs directly off the root.

    Conditional on the root sequence the leaves are independent, so a star
    tree is the reference case of ``n_leaves`` genuinely independent samples.
    Comparing a coalescent tree with a star tree at the same leaf count is how
    this project measures what shared ancestry costs.
    """
    if n_leaves < 2:
        raise ValueError("need at least two leaves")
    if height <= 0:
        raise ValueError("height must be positive")
    return Tree(
        n_nodes=n_leaves + 1,
        root=n_leaves,
        edges=tuple((n_leaves, i, height) for i in range(n_leaves)),
        leaves=tuple(range(n_leaves)),
    )


# --------------------------------------------------------------------------
# Simulators
# --------------------------------------------------------------------------


def simulate_independent(
    tree: Tree, n_sites: int, k: int, mu: float, seed: int
) -> List[List[int]]:
    """Evolve ``n_sites`` strictly independent sites down ``tree``.

    This is the null model: no site influences any other at any point. Any
    correlation between the resulting columns comes from shared ancestry
    alone.
    """
    if n_sites < 1:
        raise ValueError("need at least one site")
    rng_sub = random.Random(seed)

    states = [[0] * n_sites for _ in range(tree.n_nodes)]
    states[tree.root] = [rng_sub.randrange(k) for _ in range(n_sites)]

    for parent, child, length in tree.edges:
        parent_state = states[parent]
        stay = p_same(length, k, mu)
        child_state = list(parent_state)
        for site in range(n_sites):
            if rng_sub.random() >= stay:
                offset = rng_sub.randrange(k - 1)
                child_state[site] = (parent_state[site] + 1 + offset) % k
        states[child] = child_state

    return [states[leaf] for leaf in tree.leaves]


def simulate_coupled(
    tree: Tree,
    n_sites: int,
    k: int,
    mu: float,
    pairs: Iterable[Tuple[int, int]],
    j: float,
    seed: int,
) -> List[List[int]]:
    """As ``simulate_independent``, but listed site pairs evolve compensatorily.

    When a substitution occurs at one site of a coupled pair, the partner site
    follows it to the compatible state with probability

        p = 1 - exp(-j)

    so ``j`` is a coupling strength in [0, inf) and ``p`` a compensation
    probability in [0, 1). Compatibility here is simply "same state", the
    smallest caricature of a contact that only tolerates matched residues.

    This is a model of compensatory substitution, not of a Potts energy at
    stationarity. It was chosen deliberately: an acceptance-rejection scheme on
    a pair potential leaves the pair frozen at whatever the root happened to
    hold, which generates conservation rather than covariation and so produces
    no detectable signal at all. Compensation keeps both columns variable and
    correlated, which is the signature that coevolution methods actually look
    for.

    With ``j == 0`` the compensation probability is exactly 0, no site is ever
    dragged, and the function reduces to ``simulate_independent`` state for
    state under the same seed. That identity is enforced by a test.
    """
    pairs = list(pairs)
    for a, b in pairs:
        if a == b:
            raise ValueError("a site cannot be coupled to itself")
        if not (0 <= a < n_sites and 0 <= b < n_sites):
            raise ValueError("coupled sites must lie inside the sequence")
    if n_sites < 1:
        raise ValueError("need at least one site")
    if j < 0:
        raise ValueError("coupling strength must be non-negative")

    compensate = 1.0 - math.exp(-j)
    rng_sub = random.Random(seed)
    rng_cmp = random.Random(seed + 10_000_019)

    states = [[0] * n_sites for _ in range(tree.n_nodes)]
    states[tree.root] = [rng_sub.randrange(k) for _ in range(n_sites)]

    for parent, child, length in tree.edges:
        parent_state = states[parent]
        stay = p_same(length, k, mu)
        child_state = list(parent_state)
        for site in range(n_sites):
            if rng_sub.random() >= stay:
                offset = rng_sub.randrange(k - 1)
                child_state[site] = (parent_state[site] + 1 + offset) % k

        for a, b in pairs:
            moved_a = child_state[a] != parent_state[a]
            moved_b = child_state[b] != parent_state[b]
            if not (moved_a or moved_b):
                continue
            if rng_cmp.random() < compensate:
                if moved_a:
                    child_state[b] = child_state[a]
                else:
                    child_state[a] = child_state[b]
        states[child] = child_state

    return [states[leaf] for leaf in tree.leaves]


# --------------------------------------------------------------------------
# Nulls and calibration
# --------------------------------------------------------------------------


def _permutation_null(
    alignment: Sequence[Sequence[int]], n_null: int, rng: random.Random
) -> List[float]:
    """Null scores from shuffling each column independently.

    This breaks every dependency between columns, including the dependency
    that shared ancestry creates. It is the null a reader reaches for first,
    and it is the wrong one here.
    """
    n_sites = len(alignment[0])
    columns = [[row[i] for row in alignment] for i in range(n_sites)]
    pooled: List[float] = []
    for _ in range(n_null):
        shuffled = []
        for col in columns:
            c = list(col)
            rng.shuffle(c)
            shuffled.append(c)
        rows = [[shuffled[i][r] for i in range(n_sites)] for r in range(len(alignment))]
        pooled.extend(_off_diagonal(mi_matrix(rows)))
    return pooled


def _parametric_null(
    tree: Tree, n_sites: int, k: int, mu: float, n_null: int, rng: random.Random
) -> List[float]:
    """Null scores from re-simulating site-independent evolution on the tree.

    The sites are independent by construction, so every score here is a false
    signal, and the distribution of those false signals is what an observed
    score must be judged against.
    """
    pooled: List[float] = []
    for _ in range(n_null):
        aln = simulate_independent(
            tree, n_sites=n_sites, k=k, mu=mu, seed=rng.randrange(2**31)
        )
        pooled.extend(_off_diagonal(mi_matrix(aln)))
    return pooled


def _threshold(null_scores: List[float], alpha: float) -> float:
    """Upper-tail critical value of a pooled null distribution."""
    if not null_scores:
        raise ValueError("empty null distribution")
    ordered = sorted(null_scores)
    index = min(len(ordered) - 1, int(math.ceil((1 - alpha) * len(ordered))) - 1)
    return ordered[max(index, 0)]


def calibration_experiment(
    n_leaves: int,
    n_sites: int,
    k: int,
    mu: float,
    alpha: float,
    n_null: int,
    reps: int,
    seed: int,
) -> dict:
    """Measure the false-positive rate of each null on site-independent data.

    Data are simulated with no coupling whatsoever, so every pair flagged as
    coupled is a false positive. A calibrated test flags a proportion ``alpha``
    of pairs. Returns the realised proportion for each null.
    """
    rng = random.Random(seed)
    perm_flagged = perm_total = 0
    para_flagged = para_total = 0

    for _ in range(reps):
        rep_seed = rng.randrange(2**31)
        tree = coalescent_tree(n_leaves=n_leaves, seed=rep_seed)
        aln = simulate_independent(
            tree, n_sites=n_sites, k=k, mu=mu, seed=rep_seed + 1
        )
        observed = _off_diagonal(mi_matrix(aln))

        perm_cut = _threshold(
            _permutation_null(aln, n_null, random.Random(rep_seed + 2)), alpha
        )
        para_cut = _threshold(
            _parametric_null(
                tree, n_sites, k, mu, n_null, random.Random(rep_seed + 3)
            ),
            alpha,
        )

        perm_flagged += sum(1 for s in observed if s > perm_cut)
        para_flagged += sum(1 for s in observed if s > para_cut)
        perm_total += len(observed)
        para_total += len(observed)

    return {
        "alpha": alpha,
        "n_leaves": n_leaves,
        "n_sites": n_sites,
        "pairs_tested": perm_total,
        "permutation_fpr": perm_flagged / perm_total,
        "parametric_fpr": para_flagged / para_total,
    }


def detection_power(
    n_leaves: int,
    n_sites: int,
    k: int,
    mu: float,
    j: float,
    alpha: float,
    n_null: int,
    reps: int,
    seed: int,
    topology: str = "coalescent",
    star_height: float = 1.0,
) -> float:
    """Proportion of runs in which a genuinely coupled pair is detected.

    Sites 0 and 1 are coupled at strength ``j``; every other site is free. The
    test uses the parametric null on the same tree. With ``j = 0`` the returned
    value is the test's false-positive rate for a single pair, which should sit
    near ``alpha``.

    ``topology`` selects ``"coalescent"`` (sequences share ancestry) or
    ``"star"`` (sequences are conditionally independent). The difference
    between the two at equal ``n_leaves`` is the power lost to shared ancestry.
    """
    if topology not in ("coalescent", "star"):
        raise ValueError("topology must be 'coalescent' or 'star'")
    rng = random.Random(seed)
    detected = 0
    for _ in range(reps):
        rep_seed = rng.randrange(2**31)
        if topology == "coalescent":
            tree = coalescent_tree(n_leaves=n_leaves, seed=rep_seed)
        else:
            tree = star_tree(n_leaves=n_leaves, height=star_height)
        aln = simulate_coupled(
            tree,
            n_sites=n_sites,
            k=k,
            mu=mu,
            pairs=[(0, 1)],
            j=j,
            seed=rep_seed + 1,
        )
        observed = mi_matrix(aln)[0][1]
        cut = _threshold(
            _parametric_null(
                tree, n_sites, k, mu, n_null, random.Random(rep_seed + 3)
            ),
            alpha,
        )
        if observed > cut:
            detected += 1
    return detected / reps


# --------------------------------------------------------------------------
# Command line
# --------------------------------------------------------------------------


def _run_demo(args: argparse.Namespace) -> None:
    common = dict(
        n_sites=args.sites,
        k=args.k,
        mu=args.mu,
        alpha=args.alpha,
        n_null=args.null,
        reps=args.reps,
        seed=args.seed,
    )
    print("epistasis-gap | detecting site coupling under shared ancestry")
    print(f"k={args.k}  sites={args.sites}  mu={args.mu}  alpha={args.alpha}  "
          f"null reps={args.null}  trials={args.reps}  seed={args.seed}")
    print()

    print("[1] Null calibration, on data simulated with NO coupling at all.")
    print("    Every flagged pair is a false positive.")
    print(f"    {'leaves':>8}  {'permutation':>12}  {'parametric':>11}")
    for n_leaves in args.depths:
        res = calibration_experiment(n_leaves=n_leaves, **common)
        print(
            f"    {n_leaves:>8}  {res['permutation_fpr']:>12.3f}"
            f"  {res['parametric_fpr']:>11.3f}"
        )
    print(f"    nominal rate {args.alpha:.3f}; a calibrated null matches it.")
    print()

    print("[2] Power versus coupling strength, coalescent tree, "
          f"{args.leaves} sequences.")
    print(f"    {'J':>6}  {'p(compensate)':>14}  {'power':>7}")
    for j in args.strengths:
        power = detection_power(n_leaves=args.leaves, j=j, **common)
        print(f"    {j:>6.1f}  {1 - math.exp(-j):>14.3f}  {power:>7.3f}")
    print()

    print("[3] What shared ancestry costs: coalescent versus star tree "
          f"at {args.leaves} sequences.")
    print(f"    {'J':>6}  {'coalescent':>11}  {'star':>7}")
    for j in args.strengths:
        coal = detection_power(
            n_leaves=args.leaves, j=j, topology="coalescent", **common
        )
        star = detection_power(n_leaves=args.leaves, j=j, topology="star", **common)
        print(f"    {j:>6.1f}  {coal:>11.3f}  {star:>7.3f}")
    print("    A star tree is the same number of sequences, independently drawn.")


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    demo = sub.add_parser("demo", help="run the calibration and power tables")
    demo.add_argument("--k", type=int, default=20, help="alphabet size")
    demo.add_argument("--sites", type=int, default=12)
    demo.add_argument("--mu", type=float, default=0.35)
    demo.add_argument("--alpha", type=float, default=0.05)
    demo.add_argument("--null", type=int, default=50, help="null replicates")
    demo.add_argument("--reps", type=int, default=14, help="trials per cell")
    demo.add_argument("--seed", type=int, default=2026)
    demo.add_argument("--leaves", type=int, default=120)
    demo.add_argument("--depths", type=int, nargs="+", default=[40, 120, 320])
    demo.add_argument(
        "--strengths", type=float, nargs="+", default=[0.0, 0.5, 1.5, 3.0, 6.0]
    )
    demo.set_defaults(func=_run_demo)

    args = parser.parse_args(argv)
    args.func(args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
