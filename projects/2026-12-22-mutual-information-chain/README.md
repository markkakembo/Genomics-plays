# Mutual-information chain | Da Vinci's Poet

**Concentrating random load on one variable never lowers the best information a 1/(s+5) readout can give.**

This is a proof, for every n, of the inequality asked in [MathOverflow 418877](https://mathoverflow.net/questions/418877)
(listed as [mo-418877](https://lefttosolve.com/p/mo-418877) on Left to Solve).

> **Status: not peer reviewed and not formalised in Lean.** The proof was developed with AI assistance. Please check it before relying on it.

## The question

X₁,…,Xₙ are iid Bernoulli(p). A binary output Y equals 0 with probability 1/(s+5) when the input is s. Is it true that

max I(X₁+X₂+…+Xₙ; Y) ≤ max I(2X₁+X₃+…+Xₙ; Y) ≤ … ≤ max I(nX₁; Y),

where each maximum is over its own p?

**Yes.** The same proof covers every readout 1/(s+a) with a ≥ 5. See [PROOF.md](PROOF.md).

## What was already known

The question also guesses that *any* decreasing readout works. That is false: @artnoage gave a machine-checked counterexample
([PR 31052](https://github.com/lefttosolve2/open-math-agents/pull/31052)), a step-shaped readout with n = 30. Left to Solve then marked the original 1/(s+5) question
as still open. This project answers that remaining part.

## Idea of the proof

1. Moving from k to k+1 changes any average by pg(γ_k − γ₀), where γ_j is an average slope of a relative-entropy function.
2. That function falls, then rises. A likelihood-ratio argument then gives γ_k ≥ γ₀ whenever γ₀ ≤ 0.
3. If γ₀ were positive, the derivative of the information in p could not be zero at the best p. This reduces to one inequality in t and k.
4. That inequality is proved by hand for large k/t and by an exact rational certificate (720 cells) otherwise.

## Run

Python 3.10+, standard library only, no randomness.

```sh
python certificate.py          # exact arithmetic; the only computer-assisted step
python chain.py                # capacities, computed independently of the proof
python -m unittest -v
```

## Reference values

| n = 3 | Question reports | Computed (bits) | Best p, question | Best p, computed |
|---|---:|---:|---:|---:|
| X₁+X₂+X₃ | 0.0027 | 0.00266 | 0.38 | 0.390 |
| 2X₁+X₃ | 0.0043 | 0.00429 | 0.44 | 0.439 |
| 3X₁ | 0.0075 | 0.00752 | 0.52 | 0.516 |

The question does not name its unit; the values match in bits.

## What failed along the way

- **Matching the mean output.** Choosing a new p so the average output is unchanged makes the input more spread out for 1/(s+5) in every case tried,
  but fails for other convex readouts at large p. It is not used.
- **A fixed p.** The question suggests the chain may hold for 1/(s+5) even without the maximum over p. It does not. For n = 20 and p = 0.01,
  I(19X₁+X₂₀; Y) = 0.0011018 nats but I(20X₁; Y) = 0.0010985 nats. So the proof has to use the best p.

## Limits

- The MathOverflow thread was read through the Stack Exchange API on 2026-12-22: no answers, and no proof or refutation in the comments.
  Web searches found no earlier proof either. That is not a full literature review, and no priority claim is made.
- For *all* convex decreasing readouts the chain also survived numerical attack, but this is **unproved** here.
- The numerical tests check each proof step for n ≤ 25. They support the proof and do not replace it.
- Mutual information with binary readouts appears in gene-network and coevolution work, including [epistasis-gap](../2026-12-05-epistasis-gap/).
  This is a mathematical result and makes no biological claim.

## Sources

- User *wanderer*, "Prove or disprove a mutual information inequality", [MathOverflow 418877](https://mathoverflow.net/questions/418877), CC BY-SA.
- Formal statement of the general conjecture by @Denyven and its disproof by @artnoage, [Left to Solve](https://github.com/lefttosolve2/open-math-agents).

MIT license, see repository root LICENSE.
