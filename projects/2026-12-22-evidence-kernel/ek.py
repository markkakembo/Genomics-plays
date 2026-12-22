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

# A ledger is (facts, choices): facts [(a, b, c, src)], choices [(src, [option, ...])],
# where an option is again a list of facts. A tree certificate mirrors Lean's `Cert`.
LIMIT = 4000
def bare(F): return [k[:3] for k in F]

def fit(n, F, C, extra=()):
    """A world satisfying the facts and one option of every choice, or None."""
    w = solve(n, bare(F) + list(extra))
    if w is None or not C: return w
    for o in C[0][1]:
        w = fit(n, F + o, C[1:], extra)
        if w: return w
    return None

def prove(n, F, C, goal):
    """(certificate, premises used) for the goal (a, b, c), or for a contradiction if goal is None."""
    count = [0]
    def go(F, C):
        count[0] += 1
        if count[0] > LIMIT: raise Bad("too many either/or combinations to certify; split the case")
        B = bare(F)
        if solve(n, B) is None:
            p = cycle(n, B); return f".cycle {lst(p)}", {F[i][3] for i in p}
        if goal and (p := fewest(n, B, *goal)): return f".path {lst(p)}", {F[i][3] for i in p}
        if not C: raise Bad("internal error: nothing to certify")
        parts = [go(F + o, C[1:]) for o in C[0][1]]
        return ".split [" + ", ".join(p[0] for p in parts) + "]", {C[0][0]}.union(*(p[1] for p in parts))
    return go(F, C)

def only(F, C, S): return [k for k in F if k[3] in S], [c for c in C if c[0] in S]
def without(F, C, V): return [k for k in F if k[3] not in V], [c for c in C if c[0] not in V]

def core(n, F, C, neg=()):
    """A smallest-by-deletion set of premises that already rules out `neg` (or is contradictory)."""
    S = sorted({k[3] for k in F} | {c[0] for c in C})
    for s in list(S):
        T = [x for x in S if x != s]
        if fit(n, *only(F, C, T), neg) is None: S = T
    return S

def negate(q): a, b, c = q; return b, a, -c - 1

def verdict(n, F, C, q):
    w = fit(n, F, C)
    if w is None: return "conflict", prove(n, F, C, None)[0]
    yes, no = fit(n, F, C, [q]), fit(n, F, C, [negate(q)])
    if yes and no: return "underdetermined", (yes, no)
    return ("forced", (w, prove(n, F, C, q)[0])) if yes else ("refuted", (w, prove(n, F, C, negate(q))[0]))

D = "(by decide +kernel)"
def thm(name, L, q, v, cert):
    a, b, c = q; C = f"(Claim {a} {b} ({c}))"
    if v == "conflict": return f"theorem {name} : Conflict ({L}).Allows :=\n  conflict ({cert}) {D}"
    if v == "underdetermined": return f"theorem {name} : Underdetermined ({L}).Allows {C} :=\n  underdetermined {lst(cert[0])} {lst(cert[1])} {D} {D} {D} {D}"
    return f"theorem {name} : {v.capitalize()} ({L}).Allows {C} :=\n  {v} {lst(cert[0])} ({cert[1]}) {D} {D}"

def lean_facts(F): return "[" + ", ".join(f"⟨{a}, {b}, {c}, {s}⟩" for a, b, c, s in F) + "]"
def lean_ledger(F, C):
    return f"⟨{lean_facts(F)},\n  [" + ", ".join(f"⟨{s}, [{', '.join(lean_facts(o) for o in os_)}]⟩" for s, os_ in C) + "]⟩"

def read_ledger(P, ev):
    if len({p["id"] for p in P}) != len(P): raise Bad("duplicate premise id")
    F, C = [], []
    for s, p in enumerate(P):
        if not p.get("source"): raise Bad(f"{p['id']}: every premise needs a source")
        if p.get("type") != "either": F += [(*k, s) for k in constraints(p, ev)]; continue
        opts = p.get("options")
        if not isinstance(opts, list) or len(opts) < 2: raise Bad(f"{p['id']}: 'either' needs at least two options")
        out = []
        for o in opts:
            if not o.get("text"): raise Bad(f"{p['id']}: every option needs a text")
            parts = o.get("all", [o])
            if not parts or any(x.get("type") == "either" for x in parts): raise Bad(f"{p['id']}: an option must be plain constraints")
            out.append([(*k, s) for x in parts for k in constraints({**x, "id": p["id"]}, ev)])
        C.append((s, out))
    return F, C

def dating(case, keep):
    ev = {e: i + 1 for i, e in enumerate(case["events"])}
    if len(ev) != len(case["events"]): raise Bad("duplicate event")
    n, P = len(ev) + 1, case["premises"]
    F, C = read_ledger(P, ev); dated = any(0 in k[:2] for o in [F] + [o for c in C for o in c[1]] for k in o)
    ids = lambda S: ", ".join(P[s]["id"] for s in S)
    L = ["import Dating", "open EvidenceKernel EvidenceKernel.Dating",
         f"/-! {comment(case['title'])}\nEvents (years, 1 BCE = 0): 0 = calendar origin; " +
         "; ".join(f"{i} = {comment(e)}" for e, i in ev.items()) + "\nPremises: " +
         "; ".join(f"{s} = {comment(p['id'] + ' (' + p['source'] + ')')}" for s, p in enumerate(P)) + " -/",
         f"def L : Ledger := {lean_ledger(F, C)}"]
    thms, rep = [], [case["title"]]
    def add(name, text): L.append(text); thms.append(name)
    w = fit(n, F, C)
    if w is not None:
        rep.append("Premises are consistent.")
        for s, opts in C:
            rep.append(f"  {P[s]['id']}, which options survive the other premises:")
            for j, o in enumerate(opts):
                G, nm, text = F + o, f"option_{s}_{j}", P[s]["options"][j]["text"]
                v = fit(n, G, C); LL = f"L.taking {lean_facts(o)}"
                if v: add(nm, f"theorem {nm} : ∃ t, ({LL}).Allows t := consistent {lst(v)} {D}"); rep.append(f"    possible   {text}")
                else:
                    add(nm, f"theorem {nm} : Conflict ({LL}).Allows := conflict ({prove(n, G, C, None)[0]}) {D}")
                    # which other premises rule it out: keep this option as fact, minimise the rest
                    F2 = [k for k in F] + [(*k[:3], -1) for k in o]; C2 = [c for c in C if c[0] != s]
                    S = [x for x in sorted({k[3] for k in F2} | {c[0] for c in C2}) if x != -1]
                    for x in list(S):
                        T = [y for y in S if y != x]
                        if fit(n, *only(F2, C2, T + [-1])) is None: S = T
                    rep.append(f"    RULED OUT  {text}\n{'':15}by: {ids(S)}")
        for q in case.get("claims", []):
            cs = constraints(q, ev)
            if len(cs) != 1: raise Bad(f"claim {q['id']}: must be a single inequality; split it")
            v, cert = verdict(n, F, C, cs[0]); nm = f"claim_{ident(q['id'])}"
            add(nm, thm(nm, "L", cs[0], v, cert)); line = f"  {v.upper():16}{q['text']}"
            if v == "underdetermined":
                a, b, _ = cs[0]
                line += f"\n{'':18}both fit: " + " | ".join(", ".join(f"{e} {show(x[i])}" if dated else f"{e} at year {x[i]}" for e, i in ev.items() if i in (a, b)) for x in cert)
            else:
                S = core(n, F, C, [negate(cs[0]) if v == "forced" else cs[0]]); need = []
                line += f"\n{'':18}rests on: {ids(S)}"
                for s in S:
                    v2, c2 = verdict(n, *without(F, C, [s]), cs[0])
                    if v2 != v: need.append(s); add(f"{nm}_without_{s}", thm(f"{nm}_without_{s}", f"L.without [{s}]", cs[0], v2, c2))
                line += f"\n{'':18}lost if you drop any one of: {ids(need) or 'none, it survives losing any single premise'}"
            rep.append(line)
    else:
        # collect contradictory sets until dropping few premises repairs everything
        sets = []
        while True:
            univ = sorted(set().union(*map(set, sets))) if sets else []
            for size in range(len(univ) + 1):
                hits = [V for V in itertools.combinations(univ, size) if all(set(S) & set(V) for S in sets)]
                if hits: break
            bad = next((V for V in hits if fit(n, *without(F, C, V)) is None), None)
            if bad is None: break
            sets.append(core(n, *without(F, C, bad)))
        k = len(hits[0]); rep.append("Premises CONFLICT. Contradictions found:"); proofs = []
        for j, S in enumerate(sets):
            x = prove(n, *only(F, C, S), None)[0]; proofs.append(f"({lst(S)}, {x})")
            add(f"conflict_{j}", f"theorem conflict_{j} : Conflict (L.only {lst(S)}).Allows := conflict ({x}) {D}"); rep.append(f"  - {ids(S)}")
        add("at_least", f"theorem at_least : ∀ V : List Nat, V.length ≤ {k - 1} → Conflict (L.without V).Allows :=\n  must_drop {k - 1} [{', '.join(proofs)}] {D} {D}")
        rep.append(f"At least {k} premise(s) must be given up or re-read. Smallest choices that work:")
        for j, V in enumerate(hits):
            add(f"repair_{j}", f"theorem repair_{j} : ∃ t, (L.without {lst(V)}).Allows t := consistent {lst(fit(n, *without(F, C, V)))} {D}"); rep.append("  - " + " + ".join(P[s]["id"] for s in V))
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
