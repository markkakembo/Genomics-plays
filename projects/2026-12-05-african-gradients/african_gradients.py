"""Locus-specific differentiation at six African selection loci, from 1000 Genomes phase 3 frequencies.

This is an F_ST outlier analysis against a published genome-wide baseline. It is not a
population-distance estimate, not a demographic inference, and not a clinical risk model.
"""
from __future__ import annotations
import json, math, os

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "panel_frequencies.json")

# Sampled autosomal chromosome counts for the 1000 Genomes phase 3 African panels.
# Each value is 2 x the published panel size; every autosomal frequency in
# panel_frequencies.json is an exact integer multiple of 1/n for the n below,
# which test_african_gradients.py checks directly.
PANEL_CHROMOSOMES = {"YRI": 216, "LWK": 198, "GWD": 226, "MSL": 170,
                     "ESN": 198, "ACB": 192, "ASW": 122}


def load(path: str = DATA) -> dict:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def observed_denominator(p: float, max_n: int = 400, tol: float = 1e-9):
    """Smallest chromosome count consistent with an observed frequency, or None.

    A frequency reported from genotype counts is always k/n. Recovering n is a
    data-integrity check: it must match the published panel size on autosomes,
    and it legitimately differs on the X, where males contribute one copy.
    Monomorphic frequencies (0 or 1) carry no information about n.
    """
    if p <= 0.0 or p >= 1.0:
        return None
    for n in range(2, max_n + 1):
        if abs(p * n - round(p * n)) < tol:
            return n
    return None


def heterozygosity(p: float) -> float:
    """Expected heterozygosity at a biallelic locus under Hardy-Weinberg."""
    return 2.0 * p * (1.0 - p)


def hudson_terms(p1: float, n1: int, p2: float, n2: int):
    """Numerator and denominator of Hudson's F_ST estimator for one locus.

    Hudson, Slatkin and Maddison (1992), in the form recommended by
    Bhatia, Patterson, Sankararaman and Price (2013) for unequal sample sizes.
    """
    if n1 < 2 or n2 < 2:
        raise ValueError("Hudson's estimator needs at least 2 chromosomes per population")
    num = (p1 - p2) ** 2 - p1 * (1 - p1) / (n1 - 1) - p2 * (1 - p2) / (n2 - 1)
    den = p1 * (1 - p2) + p2 * (1 - p1)
    return num, den


def locus_fst(p1: float, n1: int, p2: float, n2: int):
    """F_ST at a single locus. None where both panels are monomorphic for the same allele."""
    num, den = hudson_terms(p1, n1, p2, n2)
    if den == 0:
        return None
    return num / den


def panel_fst(loci, pop1: str, pop2: str, autosomal_only: bool = True):
    """Ratio-of-averages F_ST across the panel.

    Averaging ratios per locus is biased; Bhatia et al. (2013) show the ratio of
    averages is the estimator to use. Because every locus here was chosen for
    being under selection, this is differentiation AT THESE LOCI and is not a
    genome-wide or neutral estimate of distance between the two populations.
    """
    nums = dens = 0.0
    used = 0
    for lo in loci:
        if autosomal_only and lo["x_linked"]:
            continue
        p1, p2 = lo["freq"][pop1], lo["freq"][pop2]
        n1, n2 = PANEL_CHROMOSOMES[pop1], PANEL_CHROMOSOMES[pop2]
        num, den = hudson_terms(p1, n1, p2, n2)
        if den == 0:
            continue
        nums += num
        dens += den
        used += 1
    if used == 0 or dens == 0:
        return None, 0
    return nums / dens, used


def concentration(lo, panels):
    """How unevenly one locus is distributed across the African panels.

    Returns the highest and lowest panel frequency with their panels, and the
    absolute spread. A locus under uniform continent-wide selection has a small
    spread; a locus tracking a local selective agent has a large one.
    """
    pairs = sorted(((lo["freq"][p], p) for p in panels), reverse=True)
    hi, lo_ = pairs[0], pairs[-1]
    return {"highest": hi[1], "highest_freq": hi[0],
            "lowest": lo_[1], "lowest_freq": lo_[0],
            "spread": hi[0] - lo_[0]}


def analyse(path: str = DATA) -> dict:
    """Full analysis: per-locus African F_ST range, panel F_ST, and baseline comparison."""
    d = load(path)
    loci, meta = d["loci"], d["meta"]
    afr = meta["african_panels"]
    base = meta["baselines"]["genome_wide_fst_YRI_LWK"]["value"]

    per_locus = []
    for lo in loci:
        n_of = (lambda p: observed_denominator(lo["freq"][p]) or PANEL_CHROMOSOMES[p]) \
            if lo["x_linked"] else (lambda p: PANEL_CHROMOSOMES[p])
        vals = []
        for i, a in enumerate(afr):
            for b in afr[i + 1:]:
                f = locus_fst(lo["freq"][a], n_of(a), lo["freq"][b], n_of(b))
                if f is not None:
                    vals.append((f, a, b))
        rec = {"rsid": lo["rsid"], "gene": lo["gene"], "label": lo["label"],
               "x_linked": lo["x_linked"], "selective_agent": lo["selective_agent"],
               "concentration": concentration(lo, afr)}
        if vals:
            vals.sort(reverse=True)
            rec["max_african_fst"] = vals[0][0]
            rec["max_african_pair"] = [vals[0][1], vals[0][2]]
            rec["fold_over_baseline"] = vals[0][0] / base if base else None
        else:
            rec["max_african_fst"] = None
            rec["max_african_pair"] = None
            rec["fold_over_baseline"] = None
        per_locus.append(rec)

    pairs = {}
    for i, a in enumerate(afr):
        for b in afr[i + 1:]:
            f, used = panel_fst(loci, a, b)
            pairs[f"{a}-{b}"] = {"panel_fst": f, "loci_used": used}

    return {"baseline_within_africa": base,
            "baseline_source": meta["baselines"]["genome_wide_fst_YRI_LWK"]["source"],
            "baseline_continental": meta["baselines"]["genome_wide_fst_CEU_YRI"]["value"],
            "african_panels": afr, "per_locus": per_locus, "pairwise_panel_fst": pairs,
            "retrieved": meta["retrieved"], "frequency_set": meta["frequency_set"]}


def fetch(rsid: str, timeout: float = 30.0) -> dict:
    """Re-pull one locus from Ensembl REST, for anyone reproducing the snapshot."""
    import urllib.request
    url = f"https://rest.ensembl.org/variation/human/{rsid}?content-type=application/json;pops=1"
    with urllib.request.urlopen(url, timeout=timeout) as r:
        payload = json.load(r)
    out = {}
    for pop in payload.get("populations", []):
        name = pop.get("population", "")
        if name.startswith("1000GENOMES:phase_3:"):
            out.setdefault(name.split(":")[-1], {})[pop.get("allele")] = pop.get("frequency")
    return out


def _fmt(v, nd=4):
    return "—" if v is None else f"{v:.{nd}f}"


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("command", choices=["report", "json", "fetch"], nargs="?", default="report")
    ap.add_argument("--rsid", help="variant to re-pull with the fetch command")
    a = ap.parse_args(argv)

    if a.command == "fetch":
        if not a.rsid:
            ap.error("fetch needs --rsid")
        print(json.dumps(fetch(a.rsid), indent=1, sort_keys=True))
        return 0

    res = analyse()
    if a.command == "json":
        print(json.dumps(res, indent=1))
        return 0

    print(f"Six selection loci, 1000 Genomes {res['frequency_set']}, retrieved {res['retrieved']}")
    print(f"Genome-wide within-Africa baseline F_ST = {res['baseline_within_africa']}"
          f"  (continental CEU-YRI = {res['baseline_continental']})\n")
    print(f"{'locus':<14}{'gene':<11}{'maxF_ST':>9}{'xbase':>8}  {'pair':<11}{'spread':>8}  highest")
    print("-" * 88)
    for r in res["per_locus"]:
        pair = "-".join(r["max_african_pair"]) if r["max_african_pair"] else "—"
        fv = r["fold_over_baseline"]
        fold = "—" if fv is None else (f"{fv:.0f}x" if fv >= 10 else f"{fv:.1f}x")
        c = r["concentration"]
        print(f"{r['rsid']:<14}{r['gene']:<11}{_fmt(r['max_african_fst']):>9}{fold:>8}  "
              f"{pair:<11}{c['spread']:>8.3f}  {c['highest']} {c['highest_freq']:.3f}"
              + ("  [X]" if r["x_linked"] else ""))
    print("\nRatio-of-averages F_ST across the 5 autosomal loci (NOT a genome-wide distance):")
    for k, v in sorted(res["pairwise_panel_fst"].items(), key=lambda kv: -(kv[1]["panel_fst"] or 0)):
        print(f"  {k:<11}{_fmt(v['panel_fst'])}  ({v['loci_used']} loci)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
