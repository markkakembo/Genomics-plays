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

# 1. random dating cases: search result = brute force over a box, and Lean accepts the certificate
seen, src = {}, ["import Dating", "open EvidenceKernel EvidenceKernel.Dating"]; good = []
for i in range(400):
    n = 4; K = []
    for _ in range(R.randint(2, 6)):
        a, b = R.sample(range(n), 2); K.append((a, b, R.randint(-3, 3)))
    a, b = R.sample(range(n), 2); cl = (a, b, R.randint(-4, 4)); v, cert = ek.verdict(n, K, cl)
    # bounds are at most 4 over at most 4 links, so a box of +-16 round the origin decides every case
    vals = set()
    for w in ((0, *x) for x in itertools.product(range(-16, 17), repeat=3)) if i < 40 else ():
        if all(w[x] - w[y] <= c for x, y, c in K):
            vals.add(w[a] - w[b] <= cl[2])
            if len(vals) == 2: break
    if i < 40: assert v == {(): "conflict", (True,): "forced", (False,): "refuted", (False, True): "underdetermined"}[tuple(sorted(vals))], (K, cl, v, vals)
    seen[v] = seen.get(v, 0) + 1
    if seen[v] <= 25:
        src.append(f"def K{i} : List Con := [" + ", ".join(f"⟨{x}, {y}, {c}, {j}⟩" for j, (x, y, c) in enumerate(K)) + "]")
        src.append(ek.thm(f"t{i}", f"K{i}", cl, v, cert)); good.append((K, cl, v, cert))
rc, out = check("\n".join(src)); assert rc == 0, out[:2000]
assert len(seen) == 4, seen
print("dating: 40 verdicts match brute force;", len(good), "random certificates accepted;", seen)

# 2. every wrong verdict on those cases must be rejected, using the best certificate available
src, bad = ["import Dating", "open EvidenceKernel EvidenceKernel.Dating"], 0
for i, (K, cl, v, cert) in enumerate(good):
    w = ek.solve(4, K) or [0] * 4; path = cert if v == "conflict" else cert[1] if v != "underdetermined" else list(range(len(K)))
    src.append(f"def K{i} : List Con := [" + ", ".join(f"⟨{x}, {y}, {c}, {j}⟩" for j, (x, y, c) in enumerate(K)) + "]")
    for u in ("forced", "refuted", "conflict", "underdetermined"):
        if u != v:
            src.append(ek.thm(f"b{i}{u}", f"K{i}", cl, u, path if u == "conflict" else (w, w) if u == "underdetermined" else (w, path))); bad += 1
rc, out = check("\n".join(src))
names = {m for m in re.findall(r"C\.lean:(\d+):\d+: error", out)}
lines = "\n".join(src).split("\n"); starts = [k + 1 for k, l in enumerate(lines) if l.startswith("theorem")]
hit = {max(s for s in starts if s <= int(x)) for x in names}
assert len(hit) == bad, (len(hit), bad)
print(f"dating: {bad} of {bad} wrong verdicts rejected")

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
             [{"id": "a", "type": "range", "event": "x", "latest": "5 CE"}], [{"id": "a", "type": "gap", "from": "x", "to": "x", "max": 1.5, "source": "s"}]):
    try: ek.dating({**ev, "premises": prem}, None)
    except ek.Bad: continue
    raise AssertionError(prem)
for ref in ("ATGN", "ATGTAAATG", "CCCTAA"):
    try: ek.dna({"title": "t", "reference": ref}, None)
    except ek.Bad: continue
    raise AssertionError(ref)
assert ek.show(ek.year("1 BCE")) == "1 BCE" and ek.year("1 CE") - ek.year("1 BCE") == 1
print("input: 9 malformed cases refused\nALL TESTS PASS")
