# Proof

**Theorem.** Let a ≥ 5 be real and q(s) = 1/(s+a). Let X₁,…,Xₙ be iid Bernoulli(p), let
S_k = kX₁ + X_{k+1} + … + Xₙ, and let Y be binary with P(Y=0 | S_k = s) = q(s). Put
I_k(p) = I(S_k; Y) and C_k = max over p of I_k(p). Then **C₁ ≤ C₂ ≤ … ≤ Cₙ** for every n.

The question is the case a = 5. In fact, if p̂ maximises I_k, then already I_{k+1}(p̂) ≥ I_k(p̂).

Logs are natural. Fix 1 ≤ k < n and set m = n−k−1 ≥ 0, g = 1−p.

## 1. Notation

- h is binary entropy. d(u‖ρ) = u log(u/ρ) + (1−u) log((1−u)/(1−ρ)).
- L(ρ) = log((1−ρ)/ρ), which is decreasing in ρ.
- Z ~ Bin(m, p), and N ~ Bin(m+1, p) is Z plus one more independent Bernoulli.
- Δf(s) = f(s+1) − f(s), and γ_j(f) = E Δf(Z+j).
- e_j = −γ_j(q) = E[1/((Z+j+a)(Z+j+a+1))] > 0, decreasing in j.
- G_ρ(s) = d(q(s)‖ρ) = −h(q(s)) + L(ρ) q(s) − log(1−ρ).

For every ρ in (0,1): E G_ρ(S_k) = I_k(p) + d(E q(S_k)‖ρ) ≥ I_k(p), with equality when ρ = E q(S_k).

## 2. One step of the chain at fixed p

Write S_{k+1} = Z + (k+1)B and S_k = Z + kB + B′, with B, B′ independent Bernoulli(p). Expanding over B, B′,

  E f(S_{k+1}) − E f(S_k) = pg (γ_k(f) − γ_0(f)).  (1)

Let r = E q(S_k) and r′ = E q(S_{k+1}). By (1) with f = q, r′ − r = pg(e₀ − e_k) > 0. Also r′ ≤ 1/a ≤ 1/5.
Applying Section 1 with ρ = r′ to both sums, and then (1),

  I_{k+1}(p) − I_k(p) ≥ pg (γ_k(G) − γ_0(G)), where G = G_{r′}.  (2)

So it is enough to show **γ_k(G) ≥ γ_0(G) at p = p̂**. This is false for some other p, so optimality must be used.

## 3. Single crossing

Let y = 1/r′ ≥ a ≥ 5 and G′(t) = log((t−1)/(y−1))/t². With x = s+a, differentiating d(1/x‖r′) gives
ΔG(s) = ∫ₓ^{x+1} G′(t) dt.

G′ is negative and increasing for t < y (its absolute value is a product of two decreasing positive factors), and it is ≥ 0 for t ≥ y.

**(a)** *For each c ≤ 0 the set {s : ΔG(s) ≥ c} is closed under s → s+1.* Suppose ΔG(s) ≥ c. If G′ ≥ c on [x+1, ∞),
then ΔG(s+1) ≥ c. Otherwise G′(t) < c ≤ 0 for some t ≥ x+1. Then t < y, so G′ < c on (1, x+1] and ΔG(s) < c, a contradiction.

**(b)** *If {ψ ≥ 0} is closed under s → s+1 and E ψ(Z) ≥ 0, then E ψ(Z+j) ≥ 0 for j ≥ 0.* Let s₀ be the least s with ψ(s) ≥ 0.
Since E ψ(Z) ≥ 0, s₀ ≤ m. The ratio P(Z=s−j)/P(Z=s) is nondecreasing on 0 ≤ s ≤ m; let κ be its value at s₀. Then
ψ(s)[P(Z=s−j) − κP(Z=s)] ≥ 0 for every s. Sum over s to get E ψ(Z+j) ≥ κ E ψ(Z) ≥ 0.

Two consequences, writing γ_j for γ_j(G):

- **(3)** If γ₀ ≤ 0 then γ_j ≥ γ₀ for all j ≥ 0. (Use ψ = ΔG − γ₀.)
- **(4)** If γ₀ ≥ 0 then γ_j ≥ 0 for all j ≥ 0. (Use ψ = ΔG.)

By (2) and (3), the theorem follows once **γ₀(G) ≤ 0 at p = p̂**. Suppose instead that γ₀ > 0 at p̂.

## 4. Stationarity

I_k vanishes at p = 0 and p = 1 and is positive between, so p̂ is interior and I_k′(p̂) = 0. Because h′(r) = L(r), this says
∂ₚ E G_r(S_k) = 0 at p̂, with r held fixed. Since G_r = G + δq + constant, where δ = L(r) − L(r′) > 0,

  ∂ₚ E G(S_k) = δ·|∂ₚ E q(S_k)|.  (5)

For any f, writing S_k = kB + N,

  ∂ₚ E f(S_k) = E[f(N+k) − f(N)] + (m+1)(gγ₀(f) + pγ_k(f)),  (6)

and E[f(N+k) − f(N)] = Σ_{0≤j<k} γ_j(f) + p(γ_k(f) − γ₀(f)). So the left side of (5) equals

  Σ_{1≤j<k} γ_j + (m+2)pγ_k + (m+2)gγ₀.  (7)

## 5. Upper bound for the right side of (5)

Since 1−r′ ≥ 4/5, δ = ∫_r^{r′} dt/(t(1−t)) ≤ (r′−r)/(r(1−r′)) ≤ (5/4)·pg(e₀−e_k)/r.

By (6), |∂ₚ E q(S_k)| = A + (m+1)E, with A = E[q(N) − q(N+k)] and E = ge₀ + pe_k. Note r = gE q(N) + pE q(N+k).

- **First bound.** From (m+1)p E f(Z+1) = E[N f(N)], we get (m+1)p e_j = E[N/((N+j+a−1)(N+j+a))] ≤ E q(N+j). So (m+1)pE ≤ r.
  Also gA ≤ gE q(N) ≤ r. Hence pg(A + (m+1)E) ≤ pr + gr = r, and the right side of (5) is at most (5/4)(e₀−e_k).
- **Second bound.** q(s) − q(s+k) = q(s)·k/(s+a+k) ≤ q(s)·k/(k+5), so gA ≤ r·k/(k+5).
  Next, e₀ ≤ E q(Z)/(a+1), while E q(N) ≥ (a/(a+1)) E q(Z); so e₀ ≤ E q(N)/a and gE ≤ ge₀ ≤ r/5.
  Hence g(A + (m+1)E) ≤ r[k/(k+5) + (m+1)/5] ≤ r(m+2)/P_k, where

  P_k = 1 / max(1/5, ½(k/(k+5) + 1/5)).

  (The bracket divided by m+2 is monotone in m, with value ½(k/(k+5)+1/5) at m = 0 and limit 1/5.)

With Q = (m+2)p, together:

  right side of (5) ≤ (5/4)·min(1, Q/P_k)·(e₀ − e_k).  (8)

## 6. The key inequality and the contradiction

**(H)** For all t ≥ 5 and k ≥ 1,

  Σ_{1≤j<k} log(1+j/t)·t²/(t+j)² + P_k log(1+k/t)·t²/(t+k)² ≥ (5/4)(1 − t²/(t+k)²).

Assume (H), proved in Section 7. Let c_j = 1 for j < k and c_k = P_k. Put ℓ(t) = log((t−1)/(y−1)), R(t) = Σ_{1≤j≤k} c_j t²/(t+j)², and M = R(y) > 0.
Because log((t+j−1)/(y−1)) = ℓ(t) + log(1+j/(t−1)) ≥ ℓ(t) + log(1+j/t),

  t²[Σ_j c_j G′(t+j) − M G′(t)] ≥ ℓ(t)(R(t) − R(y)) + (left side of (H)).

R is increasing and ℓ changes sign exactly at y, so the first term is ≥ 0. **This choice of M removes y from the problem.** Now use (H), divide by t²,
integrate over [x, x+1], put x = Z+a ≥ 5 and take expectations:

  Σ_{1≤j<k} γ_j + P_k γ_k ≥ (5/4)(e₀ − e_k) + Mγ₀.  (9)

By (4), all γ_j ≥ 0. So Σ_{j<k} γ_j + Qγ_k ≥ min(1, Q/P_k)(Σ_{j<k} γ_j + P_kγ_k). With (9) and γ₀ > 0, (7) is strictly larger than
(5/4)min(1, Q/P_k)(e₀−e_k). That contradicts (5) and (8). Hence γ₀ ≤ 0 at p̂, and the theorem follows. ∎

## 7. Proof of (H)

Let z = k/t, so 0 < z ≤ k/5. The j-th term of (H) is φ(j/t) with φ(v) = log(1+v)/(1+v)².

**Case z > 12/5.** φ rises to its maximum 1/(2e) at v = √e − 1 and then falls, so Σ_{j=1}^{k−1} φ(j/t) ≥ t∫₀^{(k−1)/t} φ − 1/(2e).
Here (k−1)/t ≥ 12/5 − 1/5 = 11/5 and ∫₀^v φ = 1 − (1+log(1+v))/(1+v). The sum is at least 5(0.3240) − 0.1840 > 1.43 > 5/4, which exceeds the right side.

**Case z ≤ 12/5.** Use log(1+uz) ≥ u log(1+z) for u in [0,1], and log(1+z) ≥ 2z/(2+z). Multiplying (H) by (1+z)², it is enough that

  **(P)** P_k + Σ_{1≤j<k} f(j/k) ≥ (5/8)(2+z)², where f(u) = u((1+z)/(1+uz))²,

because then the left side is at least (2z/(2+z))·(5/8)(2+z)² = (5/4)z(2+z), which is the right side.

Both sides of (P) are nondecreasing in z, so on a cell [α, β] it suffices that left(α) ≥ right(β).

- *k ≤ 11:* `certificate.py` checks this on 60 cells of [0, k/5] for each k, in exact rational arithmetic.
- *k ≥ 12:* f is unimodal with f(0) = 0, so the sum is at least kJ − max f ≥ 12J − max f, where J = ∫₀¹ f. Here max f = 1 for z ≤ 1 and (1+z)²/(4z) for z ≥ 1,
  and P_k ≥ 5/3. The program bounds J below by a lower Darboux sum and checks 60 cells of [0, 12/5], covering all k ≥ 12 at once.

All 720 cells pass; the smallest slack is 0.51. ∎
