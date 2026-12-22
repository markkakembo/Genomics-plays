#!/usr/bin/env bash
# Usage: LEAN=/path/to/lean bash check.sh   (tested with Lean 4.27.0, no Mathlib)
set -euo pipefail
cd "$(dirname "$0")"
LEAN=${LEAN:-lean}; OUT=$(mktemp -d); trap 'rm -rf "$OUT"' EXIT
"$LEAN" -o "$OUT/EvidenceKernel.olean" EvidenceKernel.lean | tee "$OUT/log"
want=$(grep -c '^#print axioms' EvidenceKernel.lean)
got=$(grep -c -E "depends on axioms|does not depend on any axioms" "$OUT/log")
[ "$want" = "$got" ] || { echo "FAIL: $got of $want axiom reports"; exit 1; }
grep 'depends on axioms' "$OUT/log" | sed 's/.*\[//; s/\]//' | tr ',' '\n' | tr -d ' ' | sort -u |
  { ! grep -vxE 'propext|Classical.choice|Quot.sound'; } || { echo "FAIL: forbidden axiom"; exit 1; }
n=$(LEAN_PATH="$OUT" "$LEAN" NegativeControls.lean 2>&1 | grep -c 'NegativeControls.lean:.*error' || true)
[ "$n" = 3 ] || { echo "FAIL: $n of 3 false claims rejected"; exit 1; }
echo "PASS: $want theorems, standard axioms only, 3 of 3 false claims rejected"
export LEAN
python3 selftest.py
for c in thera thera_2006 kings kings_reread; do python3 ek.py dating examples/$c.json | tail -1 | sed "s/^/$c: /"; done
python3 ek.py dna examples/hbb.json | tail -1 | sed "s/^/hbb: /"
