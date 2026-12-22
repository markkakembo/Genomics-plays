#!/usr/bin/env python3
"""Evidence Kernel front end (untrusted): reads a JSON case, searches for certificates,
writes a Lean file and asks Lean to check it. A verdict is printed only if Lean accepts.

  LEAN=/path/to/lean python3 ek.py dating examples/thera.json
  LEAN=/path/to/lean python3 ek.py dna    examples/hbb.json      [--keep DIR]
"""
import argparse, itertools, json, os, re, subprocess, sys, tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parent
OK_AXIOMS = {"propext", "Classical.choice", "Quot.sound"}

class Bad(Exception): pass

# ---------- Lean ----------
def run_lean(name, body, theorems, keep):
    lean = os.environ.get("LEAN", "lean")
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, LEAN_PATH=tmp)
        def lean_run(args, cwd):
            return subprocess.run([lean, *args], cwd=cwd, env=env, capture_output=True, text=True, timeout=600)
        lib = "Dating" if name == "dating" else "Dna"
        for m in ("EvidenceKernel", lib):
            p = lean_run(["-o", f"{tmp}/{m}.olean", f"{m}.lean"], HERE)
            if p.returncode: raise Bad(f"{m}.lean does not compile:\n{p.stdout}{p.stderr}")
        src = body + "\n" + "\n".join(f"#print axioms {t}" for t in theorems) + "\n"
        out = Path(keep or tmp); out.mkdir(parents=True, exist_ok=True)
        (out / "Case.lean").write_text(src)
        p = lean_run([str((out / "Case.lean").resolve())], HERE)
        log = p.stdout + p.stderr
        if p.returncode: raise Bad("Lean REJECTED the certificates:\n" + log[:3000])
        for t in theorems:
            m = re.search(rf"'{re.escape(t)}' (does not depend on any axioms|depends on axioms: \[([^\]]*)\])", log)
            if not m: raise Bad(f"no axiom report for {t}")
            used = {a.strip() for a in (m.group(2) or "").split(",") if a.strip()}
            if used - OK_AXIOMS: raise Bad(f"{t} uses {used - OK_AXIOMS}")

def lst(xs): return "[" + ", ".join(f"({x})" if isinstance(x, int) and x < 0 else str(x) for x in xs) + "]"
def bases(s): return "[" + ", ".join("." + x for x in s) + "]"  # not string literals: the kernel decodes those slowly
def ident(s): return re.sub(r"\W", "_", s)
def comment(s): return re.sub(r"\s+", " ", s).replace("-/", "- /").replace("/-", "/ -")

# ---------- dating ----------
def year(v):
    """'1538 BCE' -> -1537, '66 CE' -> 66 (astronomical years: 1 BCE is 0)."""
    if isinstance(v, bool): raise Bad(f"bad year {v!r}")
    if isinstance(v, int): raise Bad(f"write the era: '{v} BCE' or '{v} CE'")
    m = re.fullmatch(r"\s*(\d+)\s*(BCE|BC|CE|AD)\s*", v)
    if not m or int(m[1]) == 0: raise Bad(f"bad year {v!r}")
    return 1 - int(m[1]) if m[2] in ("BCE", "BC") else int(m[1])
def show(y): return f"{y} CE" if y > 0 else f"{1 - y} BCE"

def constraints(p, ev):
    """[(a, b, c)] meaning t_a - t_b <= c. Event 0 is the calendar origin."""
    def e(k):
        if p.get(k) not in ev: raise Bad(f"{p.get('id')}: unknown event {p.get(k)!r}")
        return ev[p[k]]
    t, out = p.get("type"), []
    if t == "range":
        if "latest" in p: out.append((e("event"), 0, year(p["latest"])))
        if "earliest" in p: out.append((0, e("event"), -year(p["earliest"])))
    elif t == "before":
        out.append((e("first"), e("second"), -1))
    elif t == "gap":   # time from `from` to `to`, in years
        for k in ("min", "max"):
            if k in p and (isinstance(p[k], bool) or not isinstance(p[k], int)): raise Bad(f"{p['id']}: {k} must be a whole number")
        if "max" in p: out.append((e("to"), e("from"), p["max"]))
        if "min" in p: out.append((e("from"), e("to"), -p["min"]))
    else: raise Bad(f"{p.get('id')}: unknown type {t!r}")
    if not out: raise Bad(f"{p.get('id')}: premise says nothing")
    return out

def solve(n, K):
    """A world satisfying K ([(a,b,c)]), origin fixed at 0, or None."""
    d = [0] * n
    for _ in range(n + 1):
        ch = False
        for a, b, c in K:
            if d[b] + c < d[a]: d[a] = d[b] + c; ch = True
        if not ch: return [x - d[0] for x in d]
    return None

def fewest(n, K, a, b, bound):
    """Indices of a chain with the fewest links proving t_a - t_b <= bound, else None."""
    best = {b: (0, ())}
    for _ in range(len(K) + 1):
        new = {}
        for i, (x, y, c) in enumerate(K):
            if y in best and (x not in new or best[y][0] + c < new[x][0]):
                new[x] = (best[y][0] + c, (i,) + best[y][1])
        best = new
        if a in best and best[a][0] <= bound: return list(best[a][1])
        if len(next(iter(best.values()), (0, ()))[1]) > n: return None
    return None

def cycle(n, K):
    found = [p for v in range(n) if (p := fewest(n, K, v, v, -1))]
    return min(found, key=len) if found else None

def verdict(n, K, claim):
    a, b, c = claim
    w = solve(n, K)
    if w is None: return "conflict", cycle(n, K)
    yes, no = solve(n, K + [(a, b, c)]), solve(n, K + [(b, a, -c - 1)])
    if yes and no: return "underdetermined", (yes, no)
    if yes: return "forced", (w, fewest(n, K, a, b, c))
    return "refuted", (w, fewest(n, K, b, a, -c - 1))

def thm(name, Kname, claim, v, cert):
    a, b, c = claim; C = f"(Claim {a} {b} ({c}))"
    if v == "conflict": return f"theorem {name} : Conflict (Allowed {Kname}) :=\n  conflict {lst(cert)} (by decide +kernel)"
    if v == "underdetermined":
        return (f"theorem {name} : Underdetermined (Allowed {Kname}) {C} :=\n  underdetermined {lst(cert[0])} {lst(cert[1])}"
                " (by decide +kernel) (by decide +kernel) (by decide +kernel) (by decide +kernel)")
    return (f"theorem {name} : {v.capitalize()} (Allowed {Kname}) {C} :=\n  {v} {lst(cert[0])} {lst(cert[1])}"
            " (by decide +kernel) (by decide +kernel)")

def dating(case, keep):
    ev = {e: i + 1 for i, e in enumerate(case["events"])}
    if len(ev) != len(case["events"]): raise Bad("duplicate event")
    n, P = len(ev) + 1, case["premises"]
    if len({p["id"] for p in P}) != len(P): raise Bad("duplicate premise id")
    for p in P:
        if not p.get("source"): raise Bad(f"{p['id']}: every premise needs a source")
    K = [(a, b, c, s) for s, p in enumerate(P) for a, b, c in constraints(p, ev)]
    raw = [k[:3] for k in K]
    L = ["import Dating", "open EvidenceKernel EvidenceKernel.Dating",
         f"/-! {comment(case['title'])}\nEvents (years, 1 BCE = 0): 0 = calendar origin; " +
         "; ".join(f"{i} = {comment(e)}" for e, i in ev.items()) + " -/", "def K : List Con := ["]
    for i, (a, b, c, s) in enumerate(K):
        L.append(f"  ⟨{a}, {b}, {c}, {s}⟩{',' if i + 1 < len(K) else ''}  -- {comment(P[s]['id'] + ': ' + P[s]['source'])}")
    L.append("]")
    thms, rep = [], [case["title"]]
    names = lambda ix: ", ".join(dict.fromkeys(P[K[i][3]]["id"] for i in ix))
    def claims_section(Kidx, Kname, tag):
        """verdict of each claim over the constraints Kidx, plus which premises it needs"""
        sub = [raw[i] for i in Kidx]
        for q in case.get("claims", []):
            cs = constraints(q, ev)
            if len(cs) != 1: raise Bad(f"claim {q['id']}: must be a single inequality; split it")
            v, cert = verdict(n, sub, cs[0]); nm = f"{tag}{ident(q['id'])}"
            L.append(thm(nm, Kname, cs[0], v, cert)); thms.append(nm)
            line = f"  {v.upper():16}{q['text']}"
            if v in ("forced", "refuted"):
                line += f"\n{'':18}rests on: {', '.join(dict.fromkeys(P[K[Kidx[i]][3]]['id'] for i in cert[1]))}"
                need = []
                for s in dict.fromkeys(K[Kidx[i]][3] for i in cert[1]):
                    keepi = [i for i in Kidx if K[i][3] != s]
                    v2, c2 = verdict(n, [raw[i] for i in keepi], cs[0])
                    if v2 != v:
                        nm2 = f"{nm}_without_{s}"; need.append(P[s]["id"])
                        L.append(thm(nm2, f"(without {Kname} [{s}])", cs[0], v2, c2)); thms.append(nm2)
                line += f"\n{'':18}lost if you drop any one of: {', '.join(need) or 'none, it survives losing any single premise'}"
            elif v == "underdetermined":
                a, b, _ = cs[0]
                line += "\n" + " " * 18 + "both fit: " + " | ".join(
                    ", ".join(f"{e} {show(w[i])}" if any(0 in k[:2] for k in raw) else f"{e} at year {w[i]}"
                              for e, i in ev.items() if i in (a, b)) for w in cert)
            rep.append(line)
    if solve(n, raw) is not None:
        rep.append("Premises are consistent."); claims_section(list(range(len(K))), "K", "claim_")
    else:
        # implicit hitting set: collect conflicts until dropping few premises repairs everything
        cyc = []
        while True:
            sets = [{K[i][3] for i in c} for c in cyc]; univ = sorted(set().union(*sets)) if sets else []
            for size in range(len(univ) + 1):
                hits = [V for V in itertools.combinations(univ, size) if all(s & set(V) for s in sets)]
                if hits: break
            bad = None
            repairs = []
            for V in hits:
                left = [i for i in range(len(K)) if K[i][3] not in V]
                if solve(n, [raw[i] for i in left]) is None:
                    bad = [left[i] for i in cycle(n, [raw[i] for i in left])]; break
                repairs.append(V)
            if bad is None: break
            cyc.append(bad)
        k = len(repairs[0])
        rep.append("Premises CONFLICT. Contradictions found:")
        for j, c in enumerate(cyc):
            L.append(f"/-- {comment(names(c))} -/\ntheorem conflict_{j} : ¬ ∃ t, ∀ k ∈ pick K {lst(c)}, k.Holds t :=\n"
                     f"  fun ⟨t, h⟩ => okCycle_sound (by decide +kernel) t h"); thms.append(f"conflict_{j}")
            rep.append(f"  - {names(c)}")
        L.append(f"theorem at_least : ∀ V : List Nat, V.length ≤ {k - 1} → Conflict (Allowed (without K V)) :=\n"
                 f"  must_drop {k - 1} [{', '.join(lst(c) for c in cyc)}] (by decide +kernel) (by decide +kernel)"); thms.append("at_least")
        rep.append(f"At least {k} premise(s) must be given up or re-read. Smallest choices that work:")
        for j, V in enumerate(repairs):
            w = solve(n, [raw[i] for i in range(len(K)) if K[i][3] not in V])
            L.append(f"theorem repair_{j} : ∃ t, Allowed (without K {lst(V)}) t :=\n  enough {lst(V)} {lst(w)} (by decide +kernel)")
            thms.append(f"repair_{j}"); rep.append("  - " + " + ".join(P[s]["id"] for s in V))
        if case.get("claims"): rep.append("Claims are not judged while the premises conflict (anything would follow).")
    run_lean("dating", "\n".join(L), thms, keep)
    rep.append(f"Lean accepted all {len(thms)} theorems.")
    return rep

# ---------- DNA ----------
AA3 = dict(zip("Ala Arg Asn Asp Cys Gln Glu Gly His Ile Leu Lys Met Phe Pro Ser Thr Trp Tyr Val Ter".split(), "ARNDCQEGHILKMFPSTWYV*"))
class Unsupported(Exception): pass

def parse_c(h, ref):
    m = re.fullmatch(r"c\.(\d+)([ACGT])>([ACGT])", h)
    if m: return int(m[1]), m[2], m[3]
    m = re.fullmatch(r"c\.(\d+)(?:_(\d+))?(delins|del|dup|ins)([ACGT]*)", h)
    if not m: raise Unsupported(f"DNA notation {h!r} (only coding positions: >, del, dup, ins, delins)")
    a, b, op, s = int(m[1]), int(m[2] or m[1]), m[3], m[4]
    if not 1 <= a <= b <= len(ref): raise Unsupported(f"{h}: position outside the reference")
    seg = ref[a - 1:b]
    if op == "ins":
        if b != a + 1 or not s: raise Unsupported(f"{h}: malformed insertion")
        return b, "", s
    if op == "delins":
        if not s: raise Unsupported(f"{h}: malformed delins")
        return a, seg, s
    if s and s != seg: return (a, s, "") if op == "del" else (a, s, s + s)  # misquoted reference: Lean will refuse it
    return (a, seg, "") if op == "del" else (a, seg, seg + seg)

def parse_p(h):
    h2 = h.replace("p.(", "p.").rstrip(")") if h.startswith("p.(") else h
    three = "|".join(AA3)
    m = re.fullmatch(rf"p\.({three})(\d+)({three}|=|\*)", h2)
    if m:
        r, p = AA3[m[1]], int(m[2])
        if r == "*" or p < 1: raise Unsupported(f"{h}: changes to the stop codon")
        if p == 1 and m[3] != "=": raise Unsupported(f"{h}: loss of the start codon")
        if m[3] == "=": return f"(.silent {p} '{r}')", p
        a = "*" if m[3] == "*" else AA3[m[3]]
        return (f"(.nonsense {p} '{r}')" if a == "*" else f"(.missense {p} '{r}' '{a}')"), p
    m = re.fullmatch(rf"p\.({three})(\d+)({three})fs(?:Ter|\*)(\d+)", h2)
    if m and "*" not in (AA3[m[1]], AA3[m[3]]): return f"(.frameshift {m[2]} '{AA3[m[1]]}' '{AA3[m[3]]}' {m[4]})", int(m[2])
    raise Unsupported(f"protein notation {h!r}")

CODE = {a + b + c: x for (a, b, c), x in zip(itertools.product("TCAG", repeat=3),
        "FFLLSSSSYY**CC*WLLLLPPPPHHQQRRRRIIIMTTTTNNKKSSRRVVVVAAAADDEEGGGG")}
def protein(s):
    out = ""
    for i in range(0, len(s) - 2, 3):
        x = CODE[s[i:i + 3]]
        if x == "*": return out
        out += x
    return None
def holds(ref, e, eff):
    """Python's guess at Report; Lean decides."""
    pos, d, i = e
    if ref[pos - 1:pos - 1 + len(d)] != d: return False, None
    P, Q = protein(ref), protein(ref[:pos - 1] + i + ref[pos - 1 + len(d):])
    if Q is None: raise Unsupported("the changed frame has no stop codon inside the supplied sequence")
    kind, *a = eff.strip("()").replace("'", "").split(); p = int(a[0]) - 1
    if p >= len(P) or P[p] != a[1]: return False, Q
    if kind == ".missense": return a[1] != a[2] and Q == P[:p] + a[2] + P[p + 1:], Q
    if kind == ".nonsense": return Q == P[:p], Q
    if kind == ".silent": return Q == P, Q
    return ((len(d) - len(i)) % 3 != 0 and int(a[3]) >= 2 and p < len(Q) and Q[p] == a[2] != P[p] and Q[:p] == P[:p] and len(Q) + 1 == p + int(a[3])), Q

def describe(ref, e, Q):
    """What the DNA change does, in words, to explain a refutation."""
    pos, d, i = e; P = protein(ref); inv = {v: k for k, v in AA3.items()}
    if ref[pos - 1:pos - 1 + len(d)] != d: return f"the reference has {ref[pos-1:pos-1+len(d)] or 'nothing'} at c.{pos}, not {d}"
    if P == Q: return "computed: no protein change"
    j = next(k for k in range(max(len(P), len(Q)) + 1) if P[k:k + 1] != Q[k:k + 1])
    if j == len(Q): return f"computed: p.{inv[P[j]]}{j+1}Ter"
    if j == len(P): return "computed: extension past the normal stop"
    if (len(d) - len(i)) % 3: return f"computed: p.{inv[P[j]]}{j+1}{inv[Q[j]]}fsTer{len(Q)+1-j}"
    return f"computed: p.{inv[P[j]]}{j+1}{inv[Q[j]]}" if Q == P[:j] + Q[j] + P[j + 1:] else "computed: a larger in-frame change"

def dna(case, keep):
    ref = re.sub(r"\s", "", case.get("reference", "")).upper()
    L = ["import Dna", "open EvidenceKernel EvidenceKernel.Dna", f"/-! {comment(case['title'])} -/"]
    thms, rep, skipped = [], [case["title"]], 0
    def add(name, stmt, proof="by decide +kernel"):
        L.append(f"theorem {name} : {stmt} := {proof}"); thms.append(name)
    if ref:
        if set(ref) - set("ACGT"): raise Bad("reference may only contain A, C, G, T")
        P = protein(ref)
        if P is None or len(ref) != 3 * len(P) + 3 or P[:1] != "M": raise Bad("reference must be one coding sequence, ATG to a single final stop")
        L.append(f'def ref : Seq := {bases(ref)}'); add("ref_ok", f"(protein ref).map List.length = some {len(P)} ∧ ref.length = {len(ref)}")
        rep.append(f"Reference: {len(ref)} bases, {len(P)} residues ({case.get('reference_source', 'source not given')})")
    for j, r in enumerate(case.get("reports", [])):
        try:
            if not ref: raise Unsupported("no reference sequence")
            eff, p = parse_p(r["protein"])
            if "dna" in r:
                e = parse_c(r["dna"], ref); ok, Q = holds(ref, e, eff)
                E = f'⟨{e[0]}, {bases(e[1])}, {bases(e[2])}⟩'
                L.append(f"-- {comment(r['dna'] + ' / ' + r['protein'])}")
                add(f"report_{j}", f"{'' if ok else '¬ '}Report ref {E} {eff}")
                rep.append(f"  {'CONSISTENT' if ok else 'REFUTED':16}{r['dna']} = {r['protein']}" + ("" if ok else f"\n{'':18}{describe(ref, e, Q)}"))
            else:
                if "frameshift" in eff: raise Unsupported("a frameshift needs its DNA change")
                if 3 * p > len(ref) - 3: raise Unsupported(f"{r['protein']}: position beyond the protein")
                hits = []
                for q in (3 * p - 2, 3 * p - 1, 3 * p):
                    for x in "TCAG":
                        if x != ref[q - 1] and holds(ref, (q, ref[q - 1], x), eff)[0]: hits.append((q, ref[q - 1], x))
                L.append(f"-- {comment(r['protein'])}")
                add(f"report_{j}", f"explains ref {p} {eff} = [" + ", ".join(f"⟨{q}, [.{a}], [.{b}]⟩" for q, a, b in hits) + "]")
                v = ["REFUTED", "FORCED"][len(hits)] if len(hits) < 2 else "UNDERDETERMINED"
                rep.append(f"  {v:16}{r['protein']}, single-base causes in codon {p}: " + (", ".join(f"c.{q}{a}>{b}" for q, a, b in hits) or "none"))
        except Unsupported as x:
            skipped += 1; rep.append(f"  NOT JUDGED      {r.get('dna', '')} {r['protein']}: {x}")
    for j, q in enumerate(case.get("alignments", [])):
        s, t = q["a"].upper(), q["b"].upper()
        if set(s + t) - set("ACGT"): raise Bad("alignment sequences may only contain A, C, G, T")
        row = list(range(len(t) + 1))
        for i, x in enumerate(s):
            new = [i + 1]
            for k, y in enumerate(t): new.append(min(row[k] + (x != y), row[k + 1] + 1, new[k] + 1))
            row = new
        A, B, d = bases(s), bases(t), row[-1]
        L.append(f"theorem align_{j} : Edits {A} {B} {d} ∧ ∀ n, Edits {A} {B} n → {d} ≤ n := by\n"
                 f"  have h : distance {A} {B} = {d} := by decide +kernel\n"
                 f"  have := distance_optimal {A} {B}\n  rwa [h] at this"); thms.append(f"align_{j}")
        rep.append(f"  {'OPTIMAL':16}{q['name']}: exactly {row[-1]} edits, and no fewer is possible")
    run_lean("dna", "\n".join(L), thms, keep)
    rep.append(f"Lean accepted all {len(thms)} theorems." + (f" {skipped} report(s) not judged." if skipped else ""))
    return rep

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kind", choices=["dating", "dna"]); ap.add_argument("case"); ap.add_argument("--keep", help="write the generated Case.lean here")
    a = ap.parse_args()
    try: print("\n".join({"dating": dating, "dna": dna}[a.kind](json.load(open(a.case)), a.keep)))
    except (Bad, KeyError) as x: sys.exit(f"error: {x!r}" if isinstance(x, KeyError) else f"error: {x}")
