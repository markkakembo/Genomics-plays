"""Derive the Ubuntu Atlas genomics layer from the committed frequency snapshot.

Keeps the atlas honest: every frequency it displays is traceable to
panel_frequencies.json, and no value is typed twice.
"""
import json, os
import african_gradients as ag

HERE = os.path.dirname(os.path.abspath(__file__))

# Which 1000 Genomes panel sits in which country. This is the weakest link in the
# chain and is stated as such in the atlas: a panel is one population sampled in
# one place, never a country average.
PANEL_COUNTRY = {
    "NGA": [("YRI", "Yoruba, Ibadan"), ("ESN", "Esan")],
    "GMB": [("GWD", "Mandinka, Western Division")],
    "SLE": [("MSL", "Mende")],
    "KEN": [("LWK", "Luhya, Webuye")],
}

LAYERS = {
    "hbs":   ("rs334",       "HbS sickle allele"),
    "duffy": ("rs2814778",   "Duffy-null FY*O"),
    "g6pd":  ("rs1050828",   "G6PD A- deficiency"),
    "lct":   ("rs145946881", "Lactase persistence -14010"),
}


def build():
    d = ag.load()
    loci = {l["rsid"]: l for l in d["loci"]}
    res = ag.analyse()
    out = {"countries": {}, "panels": {}, "loci": [], "fst": res["per_locus"],
           "baseline": res["baseline_within_africa"],
           "baseline_source": res["baseline_source"],
           "baseline_continental": res["baseline_continental"],
           "retrieved": d["meta"]["retrieved"],
           "frequency_set": d["meta"]["frequency_set"]}

    for lo in d["loci"]:
        out["loci"].append({k: lo[k] for k in
                            ("rsid", "gene", "label", "chrom", "pos", "consequence",
                             "allele", "x_linked", "selective_agent")})

    for panel, place in [(p, pl) for v in PANEL_COUNTRY.values() for p, pl in v]:
        out["panels"][panel] = {"place": place,
                                "chromosomes": ag.PANEL_CHROMOSOMES[panel],
                                "freq": {r: loci[r]["freq"][panel] for r in loci}}

    for iso, panels in PANEL_COUNTRY.items():
        rec = {"panels": [p for p, _ in panels], "layers": {}}
        tot = sum(ag.PANEL_CHROMOSOMES[p] for p, _ in panels)
        for key, (rsid, _) in LAYERS.items():
            rec["layers"][key] = sum(
                loci[rsid]["freq"][p] * ag.PANEL_CHROMOSOMES[p] for p, _ in panels) / tot
        # G1 and G2 never share a chromosome, so the risk-allele frequency is their sum.
        g1, g2 = loci["rs73885319"]["freq"], loci["rs71785313"]["freq"]
        rec["layers"]["apol1"] = sum(
            (g1[p] + g2[p]) * ag.PANEL_CHROMOSOMES[p] for p, _ in panels) / tot
        rec["layers"]["apol1_g1"] = sum(
            g1[p] * ag.PANEL_CHROMOSOMES[p] for p, _ in panels) / tot
        rec["layers"]["apol1_g2"] = sum(
            g2[p] * ag.PANEL_CHROMOSOMES[p] for p, _ in panels) / tot
        # Expected share of the population carrying two risk copies, under
        # Hardy-Weinberg. An expectation from an allele frequency, not a measurement.
        q = rec["layers"]["apol1"]
        rec["layers"]["apol1_hr_pct"] = 100.0 * q * q
        rec["out_of"] = tot
        out["countries"][iso] = rec
    return out


if __name__ == "__main__":
    data = build()
    path = os.path.join(HERE, "atlas_genomics.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=1)
    for iso, r in data["countries"].items():
        L = r["layers"]
        print(f"{iso}: APOL1 risk {L['apol1']:.3f} (G1 {L['apol1_g1']:.3f} + G2 {L['apol1_g2']:.3f})"
              f"  two-copy {L['apol1_hr_pct']:.1f}%  HbS {L['hbs']:.3f}"
              f"  Duffy {L['duffy']:.3f}  LCT {L['lct']:.4f}  n={r['out_of']}")
