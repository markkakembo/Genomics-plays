#!/usr/bin/env python3
"""Adversarial tests: LEAN=/path/to/lean python3 selftest.py"""
import itertools, os, random, re, subprocess, tempfile
import ek
R = random.Random(7); LEAN = os.environ.get("LEAN", "lean")
tmp = tempfile.TemporaryDirectory(); T = tmp.name; ENV = dict(os.environ, LEAN_PATH=T)
def lean(args, cwd=ek.HERE): return subprocess.run([LEAN, *args], cwd=cwd, env=ENV, capture_output=True, text=True, timeout=300)
for m in ("EvidenceKernel", "Dating", "Dna"):
    p = lean(["-o", f"{T}/{m}.olean", f"{m}.lean"]); assert p.returncode == 0, p.stdout
# maxErrors: Lean stops reporting at 100 by default
def check(src):
    open(f"{T}/C.lean", "w").write(src); p = lean(["-DmaxErrors=100000", f"{T}/C.lean"]); return p.returncode, p.stdout + p.stderr

# 1. random ledgers with 0-2 either/or premises: verdict = brute force, and Lean accepts the certificate
def con(s): a, b = R.sample(range(4), 2); return (a, b, R.randint(-3, 3), s)
def holds(w, k): return w[k[0]] - w[k[1]] <= k[2]
HDR = ["import Dating", "open EvidenceKernel EvidenceKernel.Dating"]
seen, good, src, brute = {}, [], list(HDR), 0
for i in range(400):
    F = [con(s) for s in range(R.randint(1, 4))]
    C = [(10 + c, [[con(10 + c) for _ in range(R.randint(1, 2))] for _ in range(R.randint(2, 3))]) for c in range(i % 3)]
    q = (*R.sample(range(4), 2), R.randint(-4, 4)); v, cert = ek.verdict(4, F, C, q)
    if i < 90:   # bounds are at most 4 over at most 4 links, so a box of +-12 round the origin decides
        vals, brute = set(), brute + 1
        for w in ((0, *x) for x in itertools.product(range(-12, 13), repeat=3)):
            if all(holds(w, k) for k in F) and all(any(all(holds(w, k) for k in o) for o in c[1]) for c in C):
                vals.add(w[q[0]] - w[q[1]] <= q[2])
                if len(vals) == 2: break
        want = {(): "conflict", (True,): "forced", (False,): "refuted", (False, True): "underdetermined"}[tuple(sorted(vals))]
        assert v == want, (F, C, q, v, want)
    key = (v, len(C)); seen[key] = seen.get(key, 0) + 1
    if seen[key] <= 9:
        src += [f"def L{i} : Ledger := {ek.lean_ledger(F, C)}", ek.thm(f"t{i}", f"L{i}", q, v, cert)]; good.append((F, C, q, v, cert))
rc, out = check("\n".join(src)); assert rc == 0, out[:2000]
assert len(seen) == 12, seen
print(f"dating: {brute} verdicts match brute force; {len(good)} random certificates accepted, {sum(1 for g in good if g[1])} of them with either/or premises")

# 2. false verdicts must be rejected, also when the certificate skips the options that spoil it
def bluff(F, C, goal):
    """The most convincing certificate for a false goal: right wherever possible, a guess elsewhere."""
    B = ek.bare(F)
    if ek.solve(4, B) is None: return f".cycle {ek.lst(ek.cycle(4, B))}"
    p = goal and ek.fewest(4, B, *goal)
    if p: return f".path {ek.lst(p)}"
    if C: return ".split [" + ", ".join(bluff(F + o, C[1:], goal) for o in C[0][1]) + "]"
    return ".path []" if goal else f".cycle {ek.lst(range(len(B)))}"
def skip(F, C, goal):
    """Splits, but silently leaves out every option that does not support the goal."""
    if not C or ek.solve(4, ek.bare(F)) is None: return bluff(F, C, goal)
    keep = [o for o in C[0][1] if ek.fit(4, F + o, C[1:], [ek.negate(goal)] if goal else ()) is None]
    return ".split [" + ", ".join(skip(F + o, C[1:], goal) for o in keep) + "]"
src, bad = list(HDR), 0
for i, (F, C, q, v, cert) in enumerate(good):
    w = ek.fit(4, F, C) or [0] * 4; src.append(f"def L{i} : Ledger := {ek.lean_ledger(F, C)}")
    for u in {"forced", "refuted", "conflict", "underdetermined"} - {v}:
        goal = {"forced": q, "refuted": ek.negate(q)}.get(u)
        for m, f in enumerate((bluff, skip) if C and u != "underdetermined" else (bluff,)):
            x = (w, w) if u == "underdetermined" else f(F, C, goal) if u == "conflict" else (w, f(F, C, goal))
            src.append(ek.thm(f"b{i}{u}{m}", f"L{i}", q, u, x)); bad += 1
def rejected(src, out):
    """How many theorems contain an error (theorems are located by line number)."""
    starts = [k + 1 for k, l in enumerate("\n".join(src).split("\n")) if l.startswith("theorem")]
    return len({max(s for s in starts if s <= int(x)) for x in re.findall(r"C\.lean:(\d+):\d+: error", out)})
rc, out = check("\n".join(src)); hit = rejected(src, out); assert hit == bad, (hit, bad)
print(f"dating: {bad} of {bad} wrong verdicts rejected")

# 2b. "at least n must go" cannot be overstated
F = [(1, 2, -1, 0), (2, 1, -1, 1), (1, 3, -1, 2), (3, 1, -1, 3)]; sets = [([0, 1], ".cycle [0, 1]"), ([2, 3], ".cycle [0, 1]")]
claim = lambda n: HDR + [f"theorem m : ∀ V : List Nat, V.length ≤ {n} → Conflict ((⟨{ek.lean_facts(F)}, []⟩ : Ledger).without V).Allows :=",
    f"  must_drop {n} [" + ", ".join(f"({ek.lst(S)}, {x})" for S, x in sets) + f"] {ek.D} {ek.D}"]
assert check("\n".join(claim(1)))[0] == 0 and check("\n".join(claim(2)))[0] != 0
print("dating: true minimum of 2 accepted, false minimum of 3 rejected")

# 3. edit distance against an independent recursion; an understated distance is rejected
from functools import lru_cache
@lru_cache(None)
def d(s, t): return len(s) + len(t) if not s or not t else min(d(s[1:], t[1:]) + (s[0] != t[0]), d(s[1:], t) + 1, d(s, t[1:]) + 1)
pairs = [tuple("".join(R.choice("ACGT") for _ in range(R.randint(0, 14))) for _ in "ab") for _ in range(40)]
hdr = ["import Dna", "open EvidenceKernel.Dna"]
rc, out = check("\n".join(hdr + [f"example : distance {ek.bases(s)} {ek.bases(t)} = {d(s, t)} := by decide +kernel" for s, t in pairs])); assert rc == 0, out[:800]
rc, out = check("\n".join(hdr + [f"example : distance {ek.bases(s)} {ek.bases(t)} = {d(s, t) + 1} := by decide +kernel" for s, t in pairs])); assert out.count("error") >= 40
print("dna: 40 random distances agree, 40 of 40 wrong ones rejected")

# 4. malformed input must stop with an error, never a verdict
ev = {"title": "t", "events": ["x"], "claims": []}
for prem in ([{"id": "a", "type": "range", "event": "x", "latest": "5"  , "source": "s"}], [{"id": "a", "type": "range", "event": "x", "latest": "0 CE", "source": "s"}],
             [{"id": "a", "type": "range", "event": "y", "latest": "5 CE", "source": "s"}], [{"id": "a", "type": "range", "event": "x", "source": "s"}],
             [{"id": "a", "type": "range", "event": "x", "latest": "5 CE"}], [{"id": "a", "type": "gap", "from": "x", "to": "x", "max": 1.5, "source": "s"}],
             [{"id": "a", "type": "either", "source": "s", "options": [{"text": "only one", "type": "range", "event": "x", "latest": "5 CE"}]}],
             [{"id": "a", "type": "either", "source": "s", "options": [{"text": "p", "type": "range", "event": "x", "latest": "5 CE"}, {"text": "empty", "all": []}]}]):
    try: ek.dating({**ev, "premises": prem}, None)
    except ek.Bad: continue
    raise AssertionError(prem)
for ref in ("ATGN", "ATGTAAATG", "CCCTAA"):
    try: ek.dna({"title": "t", "reference": ref}, None)
    except ek.Bad: continue
    raise AssertionError(ref)
assert ek.show(ek.year("1 BCE")) == "1 BCE" and ek.year("1 CE") - ek.year("1 BCE") == 1
print("input: 11 malformed cases refused\nALL TESTS PASS")
