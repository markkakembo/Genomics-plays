# Resonance Lab: mechanics can organize motion

Da Vinci's Poet | 2026-11-30 | MIT (repository root LICENSE)

## Why now?
Schmidt et al., [Exploring nonlinear body oscillations for natural quadruped gaits](https://doi.org/10.1038/s42256-026-01320-x), Nature Machine Intelligence, published 27 November 2026, studied a compliant quadruped called eBert. Six nonlinear modes were demonstrated in hardware and simulation; four developed into sustained predicted gaits in hardware, while two encountered transmission slippage. The work is a proof of concept, not a demonstration of superior energy efficiency versus conventional robots. Authors' data and analysis: https://doi.org/10.6084/m9.figshare.29514518.

## Try it
Python 3.11+; from this directory:
```sh
python -m pip install -r requirements.txt
python modes.py
python modes.py --mass 4
python -m unittest -v
```

## Model
Four identical masses in a rectangle (front-left, front-right, rear-left, rear-right) each have one scalar displacement and a spring to ground. Lateral and longitudinal springs couple neighboring masses. All parameters are synthetic, with mass in kg and spring stiffness in N/m. The equation is M q'' + K q = 0. Each spring contributes k(e_i-e_j)(e_i-e_j)^T to K; anchor springs add k_anchor I. Solve K v = m omega^2 v. Frequencies are omega/(2 pi). Eigenvector signs are arbitrary; repeated frequencies can yield arbitrary orthonormal bases of their eigenspaces.

With default parameters the four squared angular frequencies are 4, 8, 10, 14 s^-2, corresponding to 0.3183, 0.4502, 0.5033, 0.5955 Hz. The patterns are synchronous, left-right opposition, front-rear opposition, and diagonal pairing. Quadrupling mass halves every frequency. This demonstrates how mechanical coupling selects coordinated motion without prescribing each displacement separately.

## Boundaries
This is an independently written linear educational model, not a reproduction of eBert, a nonlinear normal-mode solver, a locomotion controller, or a robot performance benchmark. No ground contacts, gravity, friction, actuator dynamics or real robot data are modeled. Pairing patterns are not actual gaits. No claims about energy savings or hardware performance follow from this model.

## Validation
Four local unit tests passed using NumPy 2.3.5: analytical eigenvalues, orthogonality, mass scaling, and invalid mass rejection. The CLI also ran and produced the frequencies above. No hardware tests were performed.
