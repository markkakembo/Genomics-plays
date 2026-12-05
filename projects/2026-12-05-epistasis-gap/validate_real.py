"""Real-data check: does a phylogeny-aware null improve MI contact prediction?

The simulation study in ``epistasis_gap.py`` shows that a permutation null is
anticonservative under shared ancestry and that a parametric null simulated on
the same tree is calibrated. Both of those facts are properties of data this
project generated itself, which is exactly the weakness a reader should press
on.

This script runs the same idea against ground truth nobody here produced: a
real protein family alignment, scored against residue contacts measured from an
experimental crystal structure.

    alignment   1atzA, 3068 sequences x 75 columns
                github.com/soedinglab/CCMpred  example/1atzA.aln
    structure   1ATZ chain A, Top500 curated experimental set
                github.com/rlabduke/reference_data  Top500/top500H/1atzAH

Column i of the alignment corresponds to PDB residue 925+i; the script verifies
that correspondence from the sequence rather than assuming it.

Four scores are compared on the same subsampled alignment:

    MI            plug-in mutual information
    MI+APC        average product correction (Dunn, Wuchty & Laub 2008)
    reweighted    MI with 1/n_eff sequence weights at 80% identity, +APC,
                  the field's standard phylogeny correction
    null-z        (MI - mean_null) / sd_null, where the null is site-independent
                  evolution simulated on a neighbour-joining tree estimated
                  from the alignment itself

Scores are judged by precision among their top L/5 and L/2 predictions against
contacts defined as Cbeta-Cbeta < 8 A with sequence separation >= 5.

Requires numpy. Usage:

    python validate_real.py --alignment 1atzA.aln --structure 1atzAH.pdb
"""

from __future__ import annotations

import argparse
import math
import sys

import numpy as np

TARGET = "QPLDVILLLDGSSSFPASYFDEMKSFAKAFISKANIGPRLTQVSVLQYGSITTIDVPWNVVPEKAHLLSLVDVMQ"

THREE_TO_ONE = {
    "ALA": "A", "ARG": "R", "ASN": "N", "ASP": "D", "CYS": "C", "GLN": "Q",
    "GLU": "E", "GLY": "G", "HIS": "H", "ILE": "I", "LEU": "L", "LYS": "K",
    "MET": "M", "PHE": "F", "PRO": "P", "SER": "S", "THR": "T", "TRP": "W",
    "TYR": "Y", "VAL": "V",
}


# ----------------------------------------------------------------- loading


def load_alignment(path):
    rows = [line.strip() for line in open(path) if line.strip()]
    width = len(rows[0])
    if any(len(r) != width for r in rows):
        raise ValueError("alignment rows differ in length")
    alphabet = sorted({c for r in rows for c in r})
    index = {c: i for i, c in enumerate(alphabet)}
    data = np.array([[index[c] for c in r] for r in rows], dtype=np.int8)
    return data, alphabet


def load_structure(path, chain="A"):
    """Cbeta coordinates per residue number (Calpha for glycine)."""
    coords, names = {}, {}
    for line in open(path):
        if not line.startswith("ATOM"):
            continue
        if line[21] != chain:
            continue
        atom = line[12:16].strip()
        resname = line[17:20].strip()
        resnum = int(line[22:26])
        names[resnum] = THREE_TO_ONE.get(resname, "X")
        if atom == "CB" or (atom == "CA" and resname == "GLY"):
            coords[resnum] = (
                float(line[30:38]), float(line[38:46]), float(line[46:54])
            )
        elif atom == "CA":
            coords.setdefault(resnum, (
                float(line[30:38]), float(line[38:46]), float(line[46:54])
            ))
    return coords, names


def verify_mapping(names, offset, target):
    """Confirm PDB residues offset..offset+len(target)-1 spell the target."""
    seen = "".join(names.get(offset + i, "?") for i in range(len(target)))
    if seen != target:
        raise ValueError(
            "structure does not match the alignment target sequence\n"
            f"  expected {target}\n  found    {seen}"
        )


def true_contacts(coords, offset, length, cutoff, min_sep):
    contacts = set()
    missing = 0
    for i in range(length):
        for j in range(i + min_sep, length):
            a = coords.get(offset + i)
            b = coords.get(offset + j)
            if a is None or b is None:
                missing += 1
                continue
            d2 = sum((x - y) ** 2 for x, y in zip(a, b))
            if d2 < cutoff * cutoff:
                contacts.add((i, j))
    return contacts, missing


# ------------------------------------------------------------- statistics


def weighted_mi(data, pairs, k, weights=None):
    """Plug-in mutual information in nats for each requested column pair."""
    n = data.shape[0]
    w = np.ones(n) if weights is None else weights
    total = w.sum()
    out = np.empty(len(pairs))
    for idx, (i, j) in enumerate(pairs):
        ci = data[:, i].astype(np.int64)
        cj = data[:, j].astype(np.int64)
        joint = np.bincount(ci * k + cj, weights=w, minlength=k * k)
        joint = joint.reshape(k, k) / total
        pi = joint.sum(axis=1)
        pj = joint.sum(axis=0)
        nz = joint > 0
        outer = np.outer(pi, pj)
        out[idx] = float(np.sum(joint[nz] * np.log(joint[nz] / outer[nz])))
    return out


def apc(scores, pairs, columns):
    """Average product correction over the set of scored columns."""
    pos = {c: i for i, c in enumerate(columns)}
    m = len(columns)
    mat = np.zeros((m, m))
    for (i, j), s in zip(pairs, scores):
        mat[pos[i], pos[j]] = mat[pos[j], pos[i]] = s
    counts = m - 1
    row_means = mat.sum(axis=1) / counts
    overall = row_means.mean()
    if overall == 0:
        return scores.copy()
    return np.array([
        s - row_means[pos[i]] * row_means[pos[j]] / overall
        for (i, j), s in zip(pairs, scores)
    ])


def sequence_weights(data, identity=0.8):
    """1/n_eff weights: the field's standard correction for redundancy."""
    n, length = data.shape
    counts = np.ones(n)
    for a in range(n):
        same = (data[a + 1:] == data[a]).sum(axis=1) / length
        close = same >= identity
        counts[a] += close.sum()
        counts[a + 1:][close] += 1
    return 1.0 / counts


# ------------------------------------------------------- tree and simulation


def jc_distances(data, k):
    """Corrected pairwise distances in expected substitutions per site."""
    n, length = data.shape
    d = np.zeros((n, n))
    ceiling = (k - 1.0) / k
    for a in range(n):
        p = (data[a + 1:] != data[a]).sum(axis=1) / length
        p = np.minimum(p, ceiling - 1e-9)
        dist = -ceiling * np.log(1.0 - p / ceiling)
        d[a, a + 1:] = dist
        d[a + 1:, a] = dist
    return d


def neighbour_joining(d):
    """Standard neighbour joining. Returns (edges, root, n_nodes)."""
    n = d.shape[0]
    active = list(range(n))
    size = 2 * n - 1
    dist = np.full((size, size), np.nan)
    dist[:n, :n] = d
    edges = []
    next_node = n

    while len(active) > 2:
        idx = np.array(active)
        sub = dist[np.ix_(idx, idx)]
        m = len(idx)
        totals = sub.sum(axis=1)
        q = (m - 2) * sub - totals[:, None] - totals[None, :]
        np.fill_diagonal(q, np.inf)
        flat = int(np.argmin(q))
        a, b = divmod(flat, m)
        ia, ib = idx[a], idx[b]

        branch_a = 0.5 * sub[a, b] + (totals[a] - totals[b]) / (2 * (m - 2))
        branch_b = sub[a, b] - branch_a
        parent = next_node
        next_node += 1
        edges.append((parent, ia, max(branch_a, 1e-6)))
        edges.append((parent, ib, max(branch_b, 1e-6)))

        for ic in idx:
            if ic in (ia, ib):
                continue
            nd = 0.5 * (dist[ia, ic] + dist[ib, ic] - sub[a, b])
            dist[parent, ic] = dist[ic, parent] = max(nd, 0.0)
        dist[parent, parent] = 0.0
        active = [x for x in active if x not in (ia, ib)]
        active.append(parent)

    ia, ib = active
    root = next_node
    next_node += 1
    half = max(dist[ia, ib], 1e-6) / 2.0
    edges.append((root, ia, half))
    edges.append((root, ib, half))
    return edges, root, next_node


def order_edges(edges, root, n_nodes):
    """Sort edges so every parent precedes its children."""
    children = {}
    for p, c, length in edges:
        children.setdefault(p, []).append((c, length))
    ordered, stack = [], [root]
    while stack:
        node = stack.pop()
        for c, length in children.get(node, []):
            ordered.append((node, c, length))
            stack.append(c)
    return ordered


def column_rates(data, dist, columns, k, n_bins=60, n_grid=80, max_rate=50.0):
    """Per-column substitution rate, fitted by maximum likelihood.

    Equal-input model: two tips separated by path length t agree at a site with
    probability

        p(t) = exp(-r t) + (1 - exp(-r t)) * sum(pi^2)

    Note that matching the *mean* pairwise identity would be useless here: the
    mean identity of a column is already sum(pi^2) up to a finite-sample term,
    so it is the same statistic as the model's own asymptote and pins down
    nothing. The rate is identified instead by how agreement *decays with
    distance* - close relatives agree far more often than the composition alone
    would predict, and how much more is what fixes r.

    Pairs are binned by distance so the likelihood costs O(n_bins) per
    evaluation rather than O(n^2).
    """
    n = data.shape[0]
    iu0, iu1 = np.triu_indices(n, 1)
    t = dist[iu0, iu1]
    edges = np.linspace(t.min(), t.max() + 1e-9, n_bins + 1)
    bin_idx = np.clip(np.digitize(t, edges) - 1, 0, n_bins - 1)
    bin_n = np.bincount(bin_idx, minlength=n_bins).astype(float)
    bin_t = np.bincount(bin_idx, weights=t, minlength=n_bins)
    occupied = bin_n > 0
    bin_t[occupied] /= bin_n[occupied]

    grid = np.concatenate(([1e-4], np.geomspace(1e-3, max_rate, n_grid)))
    rates, freqs = {}, {}
    for c in columns:
        col = data[:, c].astype(np.int64)
        counts = np.bincount(col, minlength=k).astype(float)
        pi = counts / counts.sum()
        freqs[c] = pi
        purity = float((pi ** 2).sum())

        agree = (col[iu0] == col[iu1]).astype(float)
        bin_a = np.bincount(bin_idx, weights=agree, minlength=n_bins)

        nb = bin_n[occupied]
        ab = bin_a[occupied]
        tb = bin_t[occupied]
        best_r, best_ll = grid[0], -np.inf
        for r in grid:
            decay = np.exp(-r * tb)
            p = decay + (1.0 - decay) * purity
            p = np.clip(p, 1e-9, 1 - 1e-9)
            ll = float(np.sum(ab * np.log(p) + (nb - ab) * np.log1p(-p)))
            if ll > best_ll:
                best_ll, best_r = ll, r
        rates[c] = float(best_r)
    return rates, freqs


def simulate_null(ordered, n_nodes, leaves, columns, rates, freqs, k, rng):
    """One site-independent alignment on the estimated tree.

    Each column keeps its own amino acid composition and its own rate, so the
    null matches the data in everything except coupling between sites.
    """
    m = len(columns)
    rate = np.array([rates[c] for c in columns])
    pis = np.array([freqs[c] for c in columns])
    cdf = np.cumsum(pis, axis=1)

    def draw():
        u = rng.random(m)
        picks = (u[:, None] > cdf).sum(axis=1)
        return np.clip(picks, 0, k - 1)

    states = np.zeros((n_nodes, m), dtype=np.int64)
    states[ordered[0][0]] = draw()
    for parent, child, length in ordered:
        keep = np.exp(-rate * length)
        resample = rng.random(m) >= keep
        child_state = states[parent].copy()
        if resample.any():
            fresh = draw()
            child_state[resample] = fresh[resample]
        states[child] = child_state
    return states[leaves]


def permute_columns(data, rng):
    """Shuffle each column independently: the null that ignores the tree."""
    out = data.copy()
    for c in range(out.shape[1]):
        rng.shuffle(out[:, c])
    return out


# ------------------------------------------------------------- evaluation


def precision_at(scores, pairs, contacts, cut):
    order = np.argsort(-scores)[:cut]
    hits = sum(1 for o in order if tuple(pairs[o]) in contacts)
    return hits / cut


def auc(scores, pairs, contacts):
    labels = np.array([1 if tuple(p) in contacts else 0 for p in pairs])
    order = np.argsort(scores)
    ranks = np.empty(len(scores), dtype=float)
    ranks[order] = np.arange(1, len(scores) + 1)
    pos, neg = labels.sum(), (1 - labels).sum()
    if pos == 0 or neg == 0:
        return float("nan")
    return float((ranks[labels == 1].sum() - pos * (pos + 1) / 2) / (pos * neg))


# ------------------------------------------------------------------- main


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--alignment", required=True)
    ap.add_argument("--structure", required=True)
    ap.add_argument("--chain", default="A")
    ap.add_argument("--offset", type=int, default=925)
    ap.add_argument("--subsample", type=int, default=1000)
    ap.add_argument("--nulls", type=int, default=100)
    ap.add_argument("--gap-max", type=float, default=0.5)
    ap.add_argument("--cutoff", type=float, default=8.0)
    ap.add_argument("--min-sep", type=int, default=5)
    ap.add_argument("--seed", type=int, default=2026)
    args = ap.parse_args(argv)

    rng = np.random.default_rng(args.seed)

    data, alphabet = load_alignment(args.alignment)
    k = len(alphabet)
    n_seq, length = data.shape
    print(f"alignment  {n_seq} sequences x {length} columns, {k} states")

    coords, names = load_structure(args.structure, args.chain)
    verify_mapping(names, args.offset, TARGET)
    print(f"structure  chain {args.chain}, target verified at residue "
          f"{args.offset}..{args.offset + length - 1}")

    contacts, missing = true_contacts(
        coords, args.offset, length, args.cutoff, args.min_sep
    )
    print(f"contacts   {len(contacts)} pairs at Cbeta < {args.cutoff} A, "
          f"separation >= {args.min_sep} ({missing} pairs lacked coordinates)")

    gap_index = alphabet.index("-") if "-" in alphabet else -1
    gap_frac = (data == gap_index).mean(axis=0) if gap_index >= 0 else np.zeros(length)
    columns = [c for c in range(length) if gap_frac[c] <= args.gap_max]
    print(f"columns    {len(columns)} of {length} kept at <= "
          f"{args.gap_max:.0%} gaps")

    pairs = [
        (i, j) for a, i in enumerate(columns) for j in columns[a + 1:]
        if j - i >= args.min_sep
    ]
    kept = {tuple(p) for p in pairs}
    evaluable = contacts & kept
    print(f"pairs      {len(pairs)} scored, {len(evaluable)} of them contacts "
          f"({len(evaluable) / len(pairs):.1%} base rate)")

    if args.subsample and args.subsample < n_seq:
        pick = rng.choice(n_seq, size=args.subsample, replace=False)
        data = data[np.sort(pick)]
        print(f"subsample  {args.subsample} sequences, seed {args.seed}")

    print("\nbuilding tree ...", flush=True)
    dist = jc_distances(data, k)
    edges, root, n_nodes = neighbour_joining(dist)
    ordered = order_edges(edges, root, n_nodes)
    leaves = np.arange(data.shape[0])
    print(f"tree       {len(ordered)} branches, mean length "
          f"{np.mean([e[2] for e in ordered]):.4f}")

    rates, freqs = column_rates(data, dist, columns, k)
    print(f"rates      per-column, median {np.median(list(rates.values())):.3f}")

    observed = weighted_mi(data, pairs, k)
    weights = sequence_weights(data)
    print(f"weights    effective sequences {weights.sum():.1f} of "
          f"{data.shape[0]}")
    reweighted = weighted_mi(data, pairs, k, weights)

    print(f"\nsimulating {args.nulls} null alignments ...", flush=True)
    null = np.empty((args.nulls, len(pairs)))
    local = {c: i for i, c in enumerate(columns)}
    local_pairs = [(local[i], local[j]) for i, j in pairs]
    for rep in range(args.nulls):
        sim = simulate_null(ordered, n_nodes, leaves, columns, rates, freqs, k, rng)
        null[rep] = weighted_mi(sim, local_pairs, k)
    null_mean = null.mean(axis=0)
    null_sd = null.std(axis=0, ddof=1)
    null_sd[null_sd < 1e-12] = 1e-12

    print(f"simulating {args.nulls} permutation nulls ...", flush=True)
    perm = np.empty((args.nulls, len(pairs)))
    sub = data[:, columns]
    for rep in range(args.nulls):
        perm[rep] = weighted_mi(permute_columns(sub, rng), local_pairs, k)
    perm_cut = np.quantile(perm, 0.95, axis=0)
    para_cut = np.quantile(null, 0.95, axis=0)

    non_contact = np.array([tuple(p) not in evaluable for p in pairs])
    print(f"\nnull calibration on the {int(non_contact.sum())} non-contact pairs"
          f" (nominal 5%)")
    print(f"    permutation null flags "
          f"{float((observed[non_contact] > perm_cut[non_contact]).mean()):.3f}")
    print(f"    parametric  null flags "
          f"{float((observed[non_contact] > para_cut[non_contact]).mean()):.3f}")

    scores = {
        "MI": observed,
        "MI+APC": apc(observed, pairs, columns),
        "reweighted+APC": apc(reweighted, pairs, columns),
        "null-z": (observed - null_mean) / null_sd,
    }

    L = length
    cuts = [("L/10", max(L // 10, 1)), ("L/5", max(L // 5, 1)),
            ("L/2", max(L // 2, 1))]
    print(f"\nprecision against {len(evaluable)} true contacts "
          f"(L = {L}, base rate {len(evaluable) / len(pairs):.3f})\n")
    header = f"{'score':>16}" + "".join(f"{name:>9}" for name, _ in cuts) + f"{'AUC':>9}"
    print(header)
    print("-" * len(header))
    for name, s in scores.items():
        row = f"{name:>16}"
        for _, cut in cuts:
            row += f"{precision_at(s, pairs, evaluable, cut):>9.3f}"
        row += f"{auc(s, pairs, evaluable):>9.3f}"
        print(row)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
