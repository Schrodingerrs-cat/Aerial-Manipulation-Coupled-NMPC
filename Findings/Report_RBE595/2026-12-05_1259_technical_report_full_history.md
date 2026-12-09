# RBE 595 project: the full technical record (proposal → 5 Dec 2026)

Written 2026-12-05 12:59 EST, for Sahil. It is not a paper and not an outside overview. The goal is that you can explain every decision in this project, the reason for it and the evidence for it, without opening the code. Every number comes from a file in the repo; the source is named next to it.

How to read it:

- §1–2: the question and the timeline.
- §3: the model.
- §4–10: each phase, in order: what we did, how it works, why, what broke, and what we learned.
- §11: the final results.
- §12: the mechanisms, collected in one place.
- §13: every bug and wrong conclusion.
- §14: likely Q&A questions.
- §15: the file map.

Terms used throughout:

- **"15 runs"** means 5 sentences × 3 noise seeds.
- **"mm"** means the trace RMS error: the RMS distance between the pad and its reference while writing, over completed runs.

---

## 1. The question, and how the task changed

### 1.1 The proposal (late September)

`proposal.pdf`, "Learned Model Correction for NMPC-Based Aerial Contact Inspection" (Sahil Gajera, Aryan Shah). Its timeline: simulation and NMPC from late September to mid-October; observer and RL by the 5 Nov progress report; experiments in November; final report on 14 Dec.

**Research question:** *Which kinds of model error actually need RL, and which are already handled by classical methods?*

The proposal guessed the answer:

|               | Parametric (mass, inertia) | Non-parametric (contact, friction, airflow) |
| ------------- | -------------------------- | ------------------------------------------- |
| Slow          | classical should be enough | classical probably enough                   |
| Fast / sudden | classical mostly OK        | RL should help                              |

The reasoning behind the guess: a disturbance observer only reacts after the error appears, while a policy can anticipate it, for example an impact.

**Proposed design:**

- RL does **not** command the motors. It outputs a 2-number correction to the NMPC *prediction model*: $\hat d = (\hat F_n, \hat\tau_\text{pitch})$, a normal-force term and a pitch-torque term.
- NMPC still computes every command, so it keeps its cons traint handling.
- Three controllers to compare: nominal NMPC, NMPC + disturbance observer, NMPC + learned correction.
- Metrics: force error, probe tilt, contact losses, peak impact force.

### 1.2 Scope changes (all approved, all kept visible)

1. **25 Oct, `Plan.md`.** The spot inspection (probe, perpendicular pointing, force setpoint, 3 s dwell) was replaced by **path tracing in contact**. The drone holds a fixed hover point, and the arm's own end effector (a 12 mm pad, no probe rod) traces paths on the wall. The pointing objective and the force setpoint were dropped.
   - *Why:* the earlier v2 design used a 33 cm lateral rod with a mounting gap, which was not mechanically plausible (§3.1). The direct-pad task is physically honest.
2. **10 Nov, writing.** Your goal became one general contact-writing capability: whole sentences on the wall, with a **moving base** (approved, outside the frozen fixed-hover plan).
   - *Why:* the fixed-hover contact patch is only about 10 × 8 cm (yaw authority limits it, §3.1), so real words need the drone to move.
3. **21 Nov, force-controlled writing.** Added as an opt-in variant: the depth reference integrates the force error. The default task stays depth-referenced.

The research question never changed. What changed is the task it is tested on.

---

## 2. Timeline

Git history starts at 26 Oct (Aryan's squashed commit `bb2e957`). The September–October work before that is known from `Plan.md` and the notes.

| When          | Phase            | What happened                                                                                                                                                                                                                                      |
| ------------- | ---------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| late Aug–Sep | setup            | Course start, topic, proposal.                                                                                                                                                                                                                     |
| Sep–21 Oct   | Aryan, v1/v2     | First models. v2 had a 33 cm lateral probe rod with an arm-root gap; SAC results on v2. All of this was deleted in the 26 Oct cleanup (backup `~/project_OCRL_pre_cleanup_2026-10-26.tar.gz`).                                                   |
| 25 Oct        | Aryan, v3        | Design v3 (direct pad contact), `Plan.md`, coupled NMPC **N**, baseline **B**, predictor validation, first gate.                                                                                                                     |
| 27 Oct        | Sahil joins      | Built the environment and reproduced Aryan's results (B bit-exact, N within a few %). Found this PC is 1.7× faster. Added the moving-base capability; fixed the failsafe bug.                                                                     |
| 30 Oct        | Aryan + audit    | Audit of B/N → B v4, B v5 (strict separation), gate v2 (**N 29/30, B 0/30**), arm-motion study. Diagnosis for L (projection analysis); early D (EKF) 13/20 vs N 11/20 on the fixed-hover mismatch set.                                      |
| 30 Oct–9 Nov | Sahil, RL ladder | End-to-end PPO, R1–R9: hover → paths → paths with a moving arm. Bugs found along the way: reward, inner loop, seeds, yaw, actions.                                                                                                              |
| 9–10 Nov     | RL on the wall   | R10/R10b/R10c wall line; N 24/24 vs B 0/24.                                                                                                                                                                                                        |
| 10–11 Nov    | writing          | `am3_write.py`: font, coordinated drone + arm. R12, R13, R14; residual hybrid H1/H2 failed.                                                                                                                                                      |
| 11–18 Nov    | Phase 1–4       | Fixed benchmark (15 runs). Best RL on the known model (R15), then robustness (R17–R22). ND (observer NMPC), and the observer–pen-force bug.                                                                                                      |
| 19–21 Nov    | smoothness, L    | NF/NDF filters; learned correction **L2/L9** (the proposal's design); stress conditions. Three noise levels (**lab** becomes the main one); harness wall-clock bug; prediction-at-contact analysis; **L2W fixes the soft wall**. |
| 23–26 Nov    | L9W, take-off    | L9W → **L9W22** (lag fine-tune); final table v1. Take-off side quest (R25–R30, look-ahead observation bug).                                                                                                                                |
| 27–28 Nov    | answer           | Stiffness out of range; 2×2 answer; force metrics; **NDA** (motor-lag identification) completes all 17 conditions. NDAW, force loop, **hybrid L9W22 on NDA**.                                                                         |
| 1 Dec         | final            | Hybrid **300/300**; final table `2026-12-01_1943`; soft-wall diagnosis; letter-corner bug found.                                                                                                                                           |
| 4 Dec         | wrap-up          | Sharp-letter bench on Turing; report, slides.                                                                                                                                                                                                      |

---

## 3. The plant: what is simulated and why it looks the way it does

### 3.1 Design v3 (`Findings/Codebase/aerial_manipulator_design_v3.md`, `Code/config/am3_design_v3.json`)

**Masses:** quadrotor 1.05 kg + link1 0.12 + link2 0.15 + link3 0.10 + hand 0.10 = **1.52 kg**. These are the values of our own model (`Model_candidate_2026-10-21`), which Sahil built from his earlier lab environment; it was not given by the course. The repo's older notes call it "supplied", meaning supplied to the project by Sahil. The arm alone is 0.47 kg, almost a third of the vehicle, which is why coupling matters so much.

**Arm:**

- Joints: q1 yaw, q2 shoulder, q3 elbow. The wrist q4 is fixed at **β = 20°**.
- Links: 5 / 16 / 14 cm.
- Pad: 12 mm radius between the finger tips, centred on the model's `ee` site.

**Why each design choice:**

- **Original centred mount, no bracket.** v2 had moved the arm root, leaving a 45 mm gap. Moving the mount forward costs thrust spread; moving it back costs reach (max pad reach 0.364 m).
- **β = 20°.** Maximises the smallest clearance between any non-pad geometry and the wall over the patch (≥ 3.9 mm at 2 mm indentation).
- **Preload 0.6 N, |y| ≤ 5 cm, μ = 0.15 (PTFE pad).** The key physical limit is **yaw authority**: the wall's normal and friction forces act at a 0.28 m lever, and the rotors can cancel yaw only through their drag arm (0.016 m). At F_n = 0.9 N and |y| = 10 cm a rotor would need negative thrust. This is why the fixed-hover patch is small, and later why writing needs a moving base.
- **Operational joint ranges:** q1 [−35, 35]°, q2 [−80, −5]°, q3 [−125, −30]°, from the IK over the patch plus margin.
- **Actuators:** rotors 180–1800 rad/s, 10 N max each; first-order lag τ_up = 40 ms, τ_down = 60 ms. Servos 1 N·m continuous (3 N·m stall).

**Declared assumptions (not identified hardware):** propulsion constants, servo torque, the contact stiffness standing in for pad compression, no downwash, no wall effect.

### 3.2 Equations of motion (`Code/ocrl/am3_pred.py`, mirrors the MuJoCo plant)

The state has 23 entries and the input 7:

$$
x=(p,\,Q,\,v,\,\omega,\,q,\,\dot q,\,\Omega)\in\mathbb R^{23},\qquad u=(\Omega_c,\,\tau)\in\mathbb R^7,
$$

where:

- $p$ is the base position (world) and $Q$ its quaternion;
- $v$ is the world velocity and $\omega$ the body rate;
- $q,\dot q$ are the joint angles and rates and $\Omega$ the rotor speeds;
- $\Omega_c$ are the rotor-speed commands and $\tau$ the joint torques ($|\tau_j|\le 1$ N·m).

With generalized velocity $\nu=(v,\omega,\dot q)\in\mathbb R^9$:

$$
M(x)\,\dot\nu=\tau_\text{rot}(x)+S^T(\tau-D\dot q)+J_C^T f_C-b(x,\nu)-g(x)+d.
$$

- $M=\sum_i m_iJ_{v,i}^TJ_{v,i}+J_{\omega,i}^TI_i^WJ_{\omega,i}$ is the full 9×9 mass matrix, summed over the 5 bodies. Its **off-diagonal base–joint block is the coupling**: arm acceleration produces base force and vice versa.
- $b$ holds the velocity (Coriolis/centrifugal) terms, from the time derivative of the Jacobians.
- $g$ is gravity.
- $\tau_\text{rot}$: thrust $f_i=k_f\Omega_i^2$ along body z, the moment arms of the rotors, and drag moments $\pm\kappa f_i$.
- $D$ is joint damping (0.01 N·m·s/rad).
- $d$ is an additive generalized force. It is zero in the plant; it is the slot the corrections use.

**Motor model.** The time constant depends on direction, blended smoothly:

$$
\dot\Omega_i=\frac{r\,(\Omega_{c,i}-\Omega_i)}{\tau_m},\quad \tau_m=\tau_\text{dn}+(\tau_\text{up}-\tau_\text{dn})\,\sigma\!\Big(\tfrac{\Omega_c-\Omega}{10}\Big),
$$

with $r=1$ nominally. A "motor lag ×2" condition means the plant's $\tau$ is doubled. NDA later estimates $r$.

**Contact model.** The wall is the plane $x=x_w$ with normal $n=(-1,0,0)$. The gap is $\gamma=x_w-p_{T,x}-r_\text{pad}$. A smooth penetration and a smooth max make the model differentiable for the NMPC:

$$
\delta=\epsilon\,\mathrm{softplus}(-\gamma/\epsilon),\quad a=k\delta+c\,v_c,\quad F_n=\chi\cdot\mathrm{smax}(a),\quad f_t=-\mu F_n\frac{v_t}{\sqrt{\|v_t\|^2+v_\epsilon^2}},
$$

with $k=600$ N/m, $c=8$ N·s/m, $\mu=0.15$, $\epsilon=10^{-5}$ m, $v_\epsilon=2$ mm/s and smax smoothed over 1 mN. The friction model is regularized Coulomb, not tanh.

**Design force.** A 1 mm depth on the nominal wall gives $600\times0.001=0.6$ N, about the weight of 60 g.

**Validation (27 Oct, my reproduction of Aryan's check, `scripts/am3_check_pred.py`):** the predictor matches MuJoCo to FK 3e-16, Jacobians 3e-16, M 1e-9, bias 1e-8, accelerations 5e-6. **Caveat to always state:** in nominal runs the NMPC's model equals the plant by construction, so N's nominal accuracy is an upper bound.

### 3.3 Sensors and delay

Every controller sees noisy measurements with a **one-period delay**: the command computed from the measurement at time k acts during period k+1 (`am3_episode.py`). The noise level changed over the project:

| level             | position | attitude | correlation               | use                                                                                                                |
| ----------------- | -------- | -------- | ------------------------- | ------------------------------------------------------------------------------------------------------------------ |
| nominal (harness) | 0.1 mm   | 0.01°   | white                     | early work                                                                                                         |
| real              | 1 mm     | 0.5°    | white                     | 12–20 Nov benches; now the stress level                                                                           |
| **lab**     | 0.3 mm   | 0.1°    | Gauss–Markov, τ = 50 ms | **main results from 20 Nov** (motion-capture/encoder spec; `LabSensors` in `scripts/am3_write_bench.py`) |

Why the change: the shaking and hard pressing in the 12–20 Nov videos came from the "real" white noise (§8.3).

---

## 4. Phase A (Oct): coupled NMPC N, and why coupling matters

### 4.1 The NMPC (`Code/ocrl/am3_nmpc.py`, `am3_ctrl_n.py`; frozen in `Code/config/am3_freeze_v2.json`)

Every $h=20$ ms (50 Hz) N solves:

$$
\min_{u,s}\sum_{k=0}^{N}\big\|r(x_k,u_k)\big\|^2+\rho\sum_k\big(\|s_k\|^2+\mathbf 1^Ts_k\big)
$$

$$
\text{s.t. } x_0=\Phi_h(x^\text{meas},u_\text{pend}),\; x_{k+1}=\Phi_h(x_k,u_k,d),\; h_c(x_k)\le s_k,\; s_k\ge0,\; u_\text{min}\le u_k\le u_\text{max}.
$$

- **The residual vector $r$** is a stack of normalized errors, each $\sqrt{w}\,(\text{error})/\sigma$:

  | term                                     | σ (normalization)        | √w trace / other phases |
  | ---------------------------------------- | ------------------------- | ------------------------ |
  | pad position                             | 1, 2, 2 mm (x, y, z)      | 3.0 / 2.0                |
  | pad velocity                             | 5 mm/s                    | 1.5 / 1.0                |
  | base position                            | 5 mm                      | 6.0                      |
  | base velocity (to $v_B^\text{ref}$)    | 20 mm/s                   | 2.0                      |
  | attitude (small-angle vector from level) | 0.05 rad                  | 0.3                      |
  | body rate                                | 0.2 rad/s                 | 1.0                      |
  | joint rates                              | 0.5 rad/s                 | 0.2                      |
  | input change $u_k-u_{k-1}$             | scaled by the hover input | 0.3                      |

  **Why normalized least squares:** each σ is "the size of error I care about", so the weights are dimensionless and comparable.
  **Why there is no force term:** the force follows from the pen depth through the contact model. The task specifies a depth of 1 mm, not a force.
- **Soft constraints** $h_c$, with slack penalty $\rho=10^3$ (quadratic + linear):

  - tilt ≤ 15°;
  - joint ranges;
  - |q̇| ≤ 3 rad/s;
  - normal force ≤ 4 N;
  - closing speed toward the wall ≤ 5 cm/s;
  - elbow and wrist below the rotor plane by 4.5 cm.

  **Why soft:** a hard state constraint can make the QP infeasible after a disturbance; a slack keeps the solver returning a command. Rotor speeds and torques are hard bounds, because they really are hard.
- **Delay compensation:** $x_0=\Phi_h(x^\text{meas},u_\text{pend})$ propagates the measurement over the period in which the already-sent command acts.
- **Numerics:**

  - $\Phi_h$ is RK4 with 4 substeps; N = 10 stages, so the horizon is 0.2 s.
  - CasADi model → acados, `NONLINEAR_LS` cost, Gauss–Newton Hessian, **SQP-RTI** (one QP per step), HPIPM.
  - Variables scaled (rotor speeds /1000).
  - If a solve fails: retry once from a reset, then hold the previous command.
- **Parity:** IPOPT and acados agree to 1e-9 in cost at four task states.

**Timing (this PC, Intel Ultra 9 275HX, single thread):** median cycle 9.3 ms (Aryan's machine: 16.1 ms); about 1.3–3.5 % of cycles exceed 20 ms; p99 25–34 ms. **N is not strictly real-time**, and enforced deadlines lost control in Aryan's v1 study. Never compare timings across machines without naming the machine.

### 4.2 Baseline B: what "ignoring coupling" means (`am3_ctrl_b.py`, `Findings/Codebase/controllers_v3.md`)

- **B v5** is two strictly separate controllers sharing no information:
  - a geometric drone controller (position PID + SO(3) attitude, fixed nominal locked-posture inertia), 200 Hz;
  - a joint-space arm controller (IK + PD + its own gravity feedforward).
  - Verified bit-exact by `am3_check_b_separation.py`.
- **B v4** shared some information. **B v3** was unstable in plain hover and was discarded after the audit.
- **Fairness rule:** never weaken B to flatter N. B was tuned (with a larger search budget than N's weights) and hovers stably at four postures.
- The B/N difference also includes rate (200 vs 50 Hz), latency and preview. It is a practical comparison, not a single-term isolation.

### 4.3 Results that motivate everything else

| test                                               | N               | B             | source                                |
| -------------------------------------------------- | --------------- | ------------- | ------------------------------------- |
| held-out gate, 30 scenarios (27 wall + 3 free-arm) | **29/30** | 0/30          | `nominal_gate_v2.md`                |
| base error, median of max                          | 0.58 mm         | 29.8 mm       |                                       |
| trace RMS, median                                  | 0.42 mm         | 18.3 mm       |                                       |
| arm loops in free flight: base displacement        | 0.3 mm          | 30–129 mm    | `arm_motion_vs_hover_2026-10-30.md` |
| 2 Hz, 6 cm arm circle                              | completes       | loses control |                                       |
| wall line, 24 held-out scenarios (later, 9 Nov)    | 24/24, 0.41 mm  | 0/24, 19 mm   | `RL/03`                             |

- **N's one gate failure** was an infeasible scenario: its start posture sits at the q2 limit and one waypoint is unreachable within the joint limits.
- **Nd ablation:** N with the off-diagonal blocks of M removed (same costs and solver) **diverged about 0.4 s after the arm started moving**.

**Lesson:** the coupled model is not optional. Every later controller uses it.

**A retracted finding.** B's 130 mm sag at thrust −9 % looked like a coupling failure. It is present at 2 s, before the arm moves: it comes from B's clipped position integrator (only 3.7 % of weight available), not from arm motion. It was dropped as evidence (`b_failure_search_2026-10-30.md`).

### 4.4 My additions in this phase (27 Oct)

- **Moving-base reference** (`vB` parameter, `pB` passed through), added without changing results: bit-exact parity re-runs on N and B. *Why:* driving base velocity to zero fights a moving reference (≈12 mm lag at 0.14 m/s).
- **Failsafe bug.** The loss-of-control monitor measured error from the *fixed* hover point, so a drone correctly flying a large figure tripped the 250 mm abort while on reference. Fixed to use the current reference. Without this fix, the writing task could not have worked.

### 4.5 The early D and L work, and the most important diagnosis (30 Oct, `RL/01_where_the_model_fails.md`)

On the fixed-hover task, using the 20-scenario mismatch development list:

| family       | N     | D (EKF) | B    |
| ------------ | ----- | ------- | ---- |
| payload      | 0/4   | 0/4     | 0/4  |
| contact      | 2/4   | 2/4     | 0/4  |
| propulsion   | 1/4   | 3/4     | 0/4  |
| disturbances | 8/8   | 8/8     | 0/8  |
| total        | 11/20 | 13/20   | 0/20 |

**Projection analysis.** For the prediction to match the plant, the model needs the generalized force $\Delta\tau=M(\dot\nu_\text{true}-\dot\nu_\text{nom})$, a 9-vector. The proposal's interface can only produce vectors in the 2-D span $[J_C^Tn,\;E_\text{pitch}]$. The unrepresentable fraction (in the $M^{-1}$ norm) is:

- **payload 98 %** (its error is a vertical force, a roll moment and joint torques; there is no joint channel);
- contact 27 % (the friction part);
- propulsion 76 %;
- disturbances 100 %.

**Why this matters.** Already on 30 Oct the math said the 2-channel correction *cannot* fix a payload. It took until 21 Nov for L2 to show it experimentally, and then nine channels fixed it (§8). When asked "why nine channels?", this is the answer: **the interface must span the error**.

The SAC training for this 2-channel L was paused at about 100k steps, and its checkpoints never reached this repo, so L was later rebuilt with PPO on the writing task.

---

## 5. Phase B (30 Oct–10 Nov): end-to-end RL, rung by rung

**Goal:** one PPO network that flies the drone + arm alone, with no NMPC. This gives the "pure RL" point of the comparison.
**Design source:** Singh et al. (arXiv 2606.16621); notes in `RL/03_endtoend_rl_design.md`.

### 5.1 Architecture (`Code/ocrl/am3_rl_direct.py`, `am3_rl_wall.py`)

The policy outputs **references, not motor commands**. *Why:* commanding four rotor speeds directly from a randomly initialized network crashes instantly and needs enormous sample budgets (the paper used 8192 environments). A classical inner loop makes the problem learnable on our CPU budget.

- **Policy, 100 Hz.** Action $a\in[-1,1]^{10}$, decoded linearly to:
  - body acceleration ±5 m/s²;
  - body rate ±1.5 rad/s;
  - yaw ±0.3 rad;
  - joint target = IK of the pad reference + 0.25 rad × residual.
- **Inner loop:** thrust-vector decomposition + SO(3) attitude PD + joint PD (kp 1.0, kd 0.05) + gravity feedforward → $\Omega_c,\tau$.
  - *Posture-aware* (the R6 fix): gains and COM transfer use the current arm posture. The R5 "PD 300 mm" baseline was an artifact of a fixed nominal COM.
  - From R15 on it has its own **momentum observer** (same equations as §8.1). The joint channel was turned on in R18.
  - *Velocity feedforward* (R10c): without $\dot q_\text{ref}$ feedforward, the D-term makes the pad lag by kd/kp = 0.05 s.
- **Observation:** state errors, references and look-ahead points, phase one-hot, measured force, observer estimate; a 4-frame history from R15.

### 5.2 The ladder (details in `RL/00_RL_story.md`, `RL/03`)

Success rule, fixed in advance: 100 % of held-out starts survive, then lowest error.

| run       | task                       | problem found                                                                        | fix / lesson                                                          |
| --------- | -------------------------- | ------------------------------------------------------------------------------------ | --------------------------------------------------------------------- |
| attempt 1 | hover                      | reward let the policy learn to crash early (alive reward < penalties)                | reward redesigned; guards added                                       |
| —        | —                         | the inner loop itself was marginal                                                   | fixed before training                                                 |
| R1        | hover, 3M                  | worked (40 held-out starts)                                                          | —                                                                    |
| R2        | small figure-8             | "replicate" seeds were identical (seed restored on load)                             | `set_random_seed`; also z bias ~10 mm                               |
| R3        | big 3D paths               | some starts crash; body-rate command saturated (over-steering)                       | many penalties tried, none worked                                     |
| R4        | same                       | **cap the action** (acc ±3.5, rate ±0.6)                                     | 2–3 mm, but longer training made survival *worse*                  |
| R5        | paths + moving arm         | baseline PD looked like 300 mm                                                       | cause: fixed-COM inner loop → posture-aware loop (R6)                |
| R6        | same                       | seed-dependent early crashes (3–5 of 300)                                           | yaw override removes them                                             |
| R7        | + yaw reference fixed at 0 | still loses 1–2 starts                                                              | —                                                                    |
| R8        | + acc limit ±1.75         | **passes survival** (300 + 300 fresh starts)                                   | accuracy 4.8–8.6 mm                                                  |
| R9        | acc limit ±2.5            | s0 survives every start, < 5 mm mean on all 4 paths (450 unseen + 500 held-out runs) | s1 lost one start: training-seed dependent                            |
| R10       | wall line from scratch     | never learned to hold the base                                                       | warm start from R9 with a widened input (zero weights for new inputs) |
| R10b/c    | wall line                  | 24/24 complete; 2.3–3.8 mm                                                          | velocity feedforward added; warm start worked on 1 of 2 seeds         |

**RL vs NMPC on the free-flight paths (R9):** N is about 25× more accurate when it survives, but lost 22–28 % of *randomly perturbed* starts (none with zero start error). The mechanism was never isolated.

**Lessons from this phase:**

- **Action limits are the biggest reliability lever for PPO here.** Over-steering on rarely seen states, not too little training, caused the crashes.
- **Check the baseline before trusting a gap:** the PD "300 mm" was our own inner-loop bug.
- **Report seed dependence;** one good seed is not a result.

---

## 6. Phase C (10–11 Nov): the writing task and the first hybrids

### 6.1 How a sentence becomes a reference (`Code/ocrl/am3_write.py`)

1. **Font:** single-stroke capitals; glyph units are width 0.6, height 1. Each letter is a list of polylines with rounded corners (fillet radius 0.08 × letter height).
2. **Stroke timing:** minimum-jerk profile $s(\sigma)=10\sigma^3-15\sigma^4+6\sigma^5$ along the arclength, chosen so the mean pen speed is 50 mm/s (the peak is 1.9× the mean).
3. **Phases per stroke:** position / travel (pen up, 12 mm gap) → approach → settle → trace → release → lift. Contact detection, recovery and limits are the same state machine as the fixed-hover task (`am3_task.py`).
4. **Depth:** while tracing, the pad reference is 1 mm inside the wall.
5. **Base path (the important design).** After your correction on 10 Nov, the drone and arm must write together. The base reference is the pen path **Gaussian-smoothed over 10 cm of arclength**, then pushed so that |pen − base| stays within the arm's reach (3.5 cm lateral, 3 cm vertical). The drone moves to where the writing is going; the arm draws the detail and keeps contact. The first version, where the base copied the pen exactly, was replaced.

**Benchmark** (`scripts/am3_write_bench.py`):

- Sentences "HELLO WPI", "AERIAL ROBOT", "THE QUICK BROWN", "FOX JUMPS OVER", "THE LAZY DOG" (all 26 letters), 5 cm letters, 3 noise seeds.
- **Completed** = every stroke written without the failsafe (tilt > 40°, base > 25 cm off) and without the task failing.

### 6.2 First results and the residual hybrid that failed

- **N writes "OM" at 10 cm:** 0.36–0.54 mm.
- **Mismatch, first look:** N fails payload 100 g (no contact), 200 g and motor lag ×2 (crash).
- **R12** (PPO, nominal, 30M): 1.1–2 mm, not robust.
- **R13** (R12 + domain randomization): survives payload 100 g and motor lag, but about 4 mm with 5–10 % pen drag.
- **R14** (R12 fine-tuned with randomization ramped in): ended where R13 is. Fine-tuning did not keep accuracy once randomization was on.

**H1/H2, a residual on the NMPC commands** (`am3_hybrid.py`): $u=u_\text{NMPC}+\Delta u$, with rotor residual ±60 rad/s and joint residual ±25 % of the torque limit. It failed. Plain NMPC under the training randomization lost control in 5 of 12 episodes within 1.5 s (every payload ≥ 0.15 kg), so PPO had almost no recoverable episodes to learn from. H2 at 5M steps completed 8/16 vs NMPC 7/16, failing in the same episodes.

**Lesson:** a residual cannot learn if the base controller crashes before the residual has any effect. **The base must survive the training distribution first.** This is exactly why the later learned correction sits on NDF/NDA, not on plain N.

---

## 7. Phase D (11–18 Nov): fixed benchmark, best pure RL, and the observer NMPC

### 7.1 Phase 1: best RL on the known model (`RL/04_phase1_static_rl.md`)

Pass rule, fixed before results: 15/15, ≤ 2 mm, no drag.

|                            | completed | mm (real noise)             |
| -------------------------- | --------- | --------------------------- |
| N                          | 15/15     | 2.07                        |
| R12                        | 15/15     | 2.32                        |
| **R15**              | 15/15     | **1.74** (first pass) |
| S15 (SAC from scratch, 6M) | 0/15      | —                          |

**R15** = R12 + 4-frame history + inner observer + real noise + a sharp reward term at 1 mm.

**Where R12's error came from:** zero mean and no lag; it **grows with pen speed** (0.86 mm below 10 mm/s, 2.9 mm above 70) and with about 2 mm of base wobble. Friction was ruled out (lowering μ made it worse).

### 7.2 The pure-RL reward (R21, `am3_rl_wall.WallEnv.step`), on top of the hover-tracking terms

$$
r=-\frac{\min(e_p,20\,\text{mm})}{2\,\text{mm}}+\mathbb 1_\text{trace}\,e^{-(e_p/1\,\text{mm})^2}\pm\mathbb 1_\text{contact}-0.5\max(F-2,0)-\frac{\max(\|\tau\|_\infty/\tau_c-0.8,\,0)}{0.2}+100\,\mathbb 1_\text{done}-P\,\mathbb 1_\text{fail}.
$$

What each term is for:

- the linear pad term gives a gradient far away;
- the Gaussian term rewards millimetre precision only while writing;
- the ±1 contact term rewards touching in contact phases and punishes it elsewhere;
- the force term punishes pressing above 2 N;
- the **torque-margin term** (added in R21) punishes using more than 80 % of the servo limit;
- the done bonus and failure penalty shape whole episodes.

**Randomization** (`sample_mismatch`):

- payload U(0, 0.25) kg with probability 0.6;
- thrust gain U(0.88, 1.08);
- lag scale U(1, 2);
- joint damping log-uniform 0.5–4×;
- sinusoidal wind ≤ 1 N with probability 0.6, steps ≤ 1.2 N with probability 0.4.

### 7.3 Robustness rounds, R17–R22 (real noise; `CONTEXT.md` §4)

| run           | change                                 | what it fixed                                             | what broke                          | cause                                                                                                         |
| ------------- | -------------------------------------- | --------------------------------------------------------- | ----------------------------------- | ------------------------------------------------------------------------------------------------------------- |
| R17           | randomization                          | lag ×2 15/15                                             | payloads                            | inner observer's **joint channel off**, so the arm sagged                                               |
| R18           | joint gain 2                           | payload 100 g 13/15, lag 14/15                            | late contact loss in long sentences | training texts were 1–2 letters (10–20 s); the test is about 100 s                                          |
| R19           | from R16, joint gain 2                 | 7/8 cases                                                 | 200 g 0/15 (flips in 2 s)           | static shoulder torque 0.47 + 2.19·m N·m, so 200 g uses **91 %** of the servo; any swing saturates it |
| R20           | up to 5 letters                        | long sentences                                            | lag 0/15                            | regression                                                                                                    |
| **R21** | + joint gain 4 + torque-margin penalty | **1.87 mm nominal**, first robust policy under 2 mm | 200 g 5/15, lag 11/15               | —                                                                                                            |
| R22           | wider randomization                    | 7/8 conditions incl. lag                                  | ~0.6 mm worse, 200 g 0/15           | robustness vs accuracy trade-off                                                                              |

**Pure RL's ceiling:** it never got both accuracy and robustness in one policy. R23/R24 (retrained at lab noise) did not help. **R21 stays the pure-RL reference.**

### 7.4 ND: the NMPC with a momentum observer (`am3_nmpc_dob.py`)

The observer works on the generalized momentum $p_\nu=M\nu$. From the equations of motion:

$$
\dot p_\nu=\phi(x,u)+\dot M\nu+d,
$$

where $\phi$ is the model's right-hand side without $d$. The observer

$$
\hat d=K\Big[p_\nu(t)-p_\nu(0)-\int_0^t\big(\phi+\dot M\nu+\hat d\big)d\tau\Big]
$$

gives $\dot{\hat d}=K(d-\hat d)$: **a first-order filter of the true error with bandwidth K**, and no acceleration measurement is needed.

- Implementation: trapezoidal integration; $\dot M\nu$ approximated by $(M_k-M_{k-1})\bar\nu$.
- $\hat d$ is held constant over the horizon, which makes the NMPC offset-free for constant errors (Pannocchia & Rawlings).
- Gains: K = 10 s⁻¹ on base force and moment. The joint channel was 0 in the first ND and **10 in NDF/NDA/L** (the benchmarked versions).

**The pen-force bug (12–17 Nov).** ND hit the 400 s wall-clock limit and looped trace/recover. Cause: with the model's own contact force inside $\phi$, the difference between the model and real contact went into $\hat d$. The observer "learned" the pen force and cancelled it in the prediction, so ND kept losing contact.

- **Fix:** evaluate $\phi$ with the **measured** normal force, $F^\text{meas}$ (predictor input $d_0=F^\text{meas}-F_n^\text{model}$).
- **Consequence (remember this, it is the soft-wall story):** *a contact-model error now never enters $\hat d$.*

**ND results (real noise):** payload 100/200 g 15/15 (2.65 / 3.05 mm), thrust −10 % fine; **lag ×2 fails**.

---

## 8. Phase E (19–21 Nov): smoothness, noise, the learned correction

### 8.1 Smoothness and the filters (`am3_nmpc_filt.py`)

With real noise, N and ND re-plan from raw measurements, and their rotor commands jumped a median **360 rad/s per step**. RL was 6–8× smoother.

**NF:** a fixed-gain predictor–corrector (steady-state Kalman form) with the model:

$$
\hat x_k^-=\Phi_h(\hat x_{k-1},u_{k-1},\hat d),\qquad \hat x_k=\hat x_k^-+\alpha(x_k^\text{meas}-\hat x_k^-).
$$

- NF ($\alpha=0.3$, nominal model) was the most accurate on the known model (1.43 mm) but **broke under model error**: it predicts with a wrong model, so the filtered state is biased.
- **NDF** (α = 0.5, predicting with $\hat d$, observer on the filtered state) restored robustness. It is the base of every later NMPC variant.

Rotor-command change (krad/s per s): N 21.1 → NDF 11.3, R21 3.5.

### 8.2 The learned correction L (the proposal's design; `am3_hybrid_l.py`)

NMPC still computes every command. Each period a PPO policy outputs $a\in[-1,1]^n$, and the prediction uses:

$$
d=\hat d+\mathrm{diag}(S)\,a.
$$

- **L2** (the proposal): $(\hat F_n,\hat\tau_\text{pitch})$, $S=(0.5\text{ N},\,0.1\text{ N·m})$.
- **L9** (a stated deviation): all nine generalized-force channels, $S=(1.5,1.5,1.5\text{ N};\;0.15\times3\text{ N·m};\;0.3\times3\text{ N·m})$, sized to about a 150 g payload.
- $a=0$ reproduces NDF **exactly** (checked). So any difference is the policy's doing.
- **Observation:** pad, base and velocity errors; attitude; rates; **lag signature** $\Omega^\text{meas}-\Omega_c$; applied commands; force, contact flag and gap reference; phase; $\hat d$; previous action. 4 frames.
- **Reward:**

$$
r=0.5-0.3\min(\tfrac{e_p}{3\,\text{mm}},3)-0.1\min(\tfrac{e_B}{1\,\text{cm}},3)-0.02\|a\|^2-0.1\|\Delta a\|^2-0.5\max(F-2,0)+\mathbb 1_\text{trace}\big(e^{-(e_p/1\,\text{mm})^2}\pm0.5\big)-5\,n_\text{recover}\pm100.
$$

  The action terms keep the correction small and smooth: a correction should be the *smallest* change to the model that fixes the task.

- **Training:** episodes of 1–3 random letters, 4–6 cm, 40–60 mm/s. Randomization as R21, plus a motor-lag curriculum 1.4 → 2.5× (it starts where NDF still works). **W** adds wall stiffness log-U(0.4–3.5×) and friction U(0.4–2.5×).

**What happened:**

| run                                          | result                                                                         | why                                                                                                                                                                                           |
| -------------------------------------------- | ------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| L2 (10M)                                     | **worse than NDF** (nominal 12/15)                                       | training completion fell 0.76 → 0.30 as the lag curriculum passed 1.5×: most episodes were at lags NDF cannot survive and a force correction cannot fix, so it learned a harmful correction |
| L9                                           | froze twice inside one step (22 h, then 19 h)                                  | an acados solve hung inside HPIPM → **step watchdog** (faulthandler, 120 s) + auto-resume in the slurm script                                                                          |
| L2W_lab (lag capped at 1.4)                  | **fixes the soft wall** (2.1 mm vs NDF 17.8); fails every motor-lag case | 2 channels cannot represent rotor lag                                                                                                                                                         |
| L9W_lab                                      | 15/17 at 1.2–1.6 mm                                                           | fails lag ×2 and ×3                                                                                                                                                                         |
| **L9W22** (L9W fine-tuned, lag to 2.2) | lag ×2 11/15 at 1.3 mm; 15/17                                                 | lag ×3 still 0/15                                                                                                                                                                            |

### 8.3 Three things found on 20–21 Nov that changed the numbers

1. **Noise level.** With the harness noise, NDF writes "HELLO WPI" at 0.81 mm instead of 2.21. The visible shaking came from 1 mm white noise. → Adopted **lab** noise as the main level (§3.3), keeping real noise as the stress level.
2. **Harness bug.** The Episode's 400 s wall-clock guard aborted NMPC sentences that were just *slow on Turing* (complete ones take 350–440 s). Many "12–14/15" counts were this guard, not control failures. → Guard raised to 1500 s and affected cases rerun (e.g. N lag ×1.5 went from "fail" to 15/15).
3. **Prediction at contact** (`am3_write_timing.py`), soft wall, 200 ms ahead:

   - N's model predicts the pad **6.9 mm shallower and 1.2 N less force** than reality;
   - NDF fixes the 20 ms error (0.19 N) but **not the horizon**, because a constant $\hat d$ cannot represent a stiffness error that grows with depth;
   - L2W: ≤ 0.35 mm, ≤ 0.13 N over the whole horizon.

   **This is the mechanism by which learning fixes the soft wall: it corrects the prediction along the horizon, not just now.**

### 8.4 The force loop (opt-in variant, `am3_write.py`)

$$
\dot\delta_\text{ref}=K_F\,(F^\text{meas}-0.6\,\text{N}),\quad K_F=3\times10^{-3}\ \text{m/(N·s)},\quad \delta_\text{ref}\in[-8,8]\ \text{mm}.
$$

On the nominal wall the time constant is $1/(kK_F)=0.55$ s.

**Alone, it could not fix N on the soft wall** (14.5 → 6.4 mm). N's real pad depth stayed about 8.5 mm *whatever the reference*: the arm drifted to another posture (shoulder at 76 % of its limit), and the base pitched 13°. *The error is inside the NMPC's model; a task-level loop cannot reach it.* Only with the stiffness estimate (§9.3) does it work.

---

## 9. Phase F–G (23 Nov–1 Dec): the answer

### 9.1 Out-of-range walls and force metrics (27–28 Nov)

- **Wall ×0.2** (outside every range): only R21 (1.64 mm) and L9W22 (2.25 mm, 0.22 N) write. NDF and L2W lose control; N completes but does not write (28.6 mm, 14 % of letters inked).
- **Wall ×6, ×10:** everyone completes. L9W22 traces best but presses lightly (0.5 N error).
- **Force RMS error vs 0.6 N** (the proposal's main metric, added 27 Nov; full rerun with identical completion counts): NDF about 0.18 N, L2 about 0.6 N (3× NDF), L9W22 about 0.2 N everywhere. Soft wall: N 2.41, NDF 2.14, L2 2.09 N.
- **Trace accuracy and force accuracy rank controllers differently.** N traces best in a gust but has 50 % more force error than NDF.

### 9.2 NDA: is motor lag really beyond classical control? (28 Nov, `am3_nmpc_adapt.py`)

Our 27 Nov 2×2 said "fast parametric error needs learning" because the observer fails on lag. CLAUDE.md rule 3 says a failure is not proof, so we asked: is it the observer that cannot see the lag, rather than classical control as a whole?

**Why the observer cannot see it:** a lag changes the *rotor response*, not the force balance. In $\hat d$ it appears only as a fast, time-varying error, and a first-order filter with K = 10 s⁻¹ lags behind it. Worse, the NMPC then plans with wrong rotor dynamics.

**What NDA does.** It makes $r$ in the motor model a solver parameter and estimates it from the **measured rotor speeds**. Over one period with a held command $u$, the motor model gives exactly:

$$
\Omega_k-u=(\Omega_{k-1}-u)\,e^{-hr/\tau_m}.
$$

So, per motor, with $e_k=\Omega_k-u$:

$$
\hat r=\arg\min_{r\in\mathcal G}J_k(r),\qquad J_k(r)=\lambda J_{k-1}(r)+\sum_{i=1}^4\big(e_{i,k}-e_{i,k-1}e^{-hr/\tau_{m,i}}\big)^2,
$$

- $\mathcal G$: lag scales 0.6–3.5× in 0.05 steps (59 values); $\lambda=e^{-h/2\,\text{s}}$ (2 s forgetting);
- $\tau_m$ is τ_up or τ_down depending on the direction of the command;
- the command is clipped as the plant clips it.

A grid search was chosen because it is one parameter: no gradient, no tuning, no divergence.

**Checks:**

- parity: NDA with r = 1 equals NDF run by run;
- the estimate converges within about **1 s** for lags 1, 1.5, 2 and 3;
- an oracle told the true lag performs **identically**, so estimation costs nothing.

**Result:** NDA completes **15/15 in all 17 conditions**, the first controller in the study to do so, including lag ×3 (1.93 mm), which defeats every learned controller.

**Caveat, always say it:** the simulated motor has *exactly* the first-order structure NDA assumes. Real ESCs, battery sag and rotor-speed telemetry would make this harder. The learned controllers had the same rotor-speed measurement available.

### 9.3 NDAW and the force loop: classical wall handling

Stiffness estimate, a forgotten least-squares ratio over steps in contact:

$$
\hat s=\frac{\sum_j\lambda^{j}\hat F_{n}F^\text{meas}}{\sum_j\lambda^j\hat F_{n}^2},\quad \text{used when } \hat F_n>0.1\text{ N, clipped to }[0.1,20].
$$

The predicted normal force is scaled by $\hat s$. The estimate is roughly right: 0.52 on the ×0.5 wall, 2.5 on ×3, 0.88 on nominal (slightly low because of the noisy depth).

- **NDAW, depth task:** the soft wall is fixed (1.8 mm), but **stiff walls get worse** (4.8 / 8.0 / 9.1 mm at ×3/6/10). An oracle with the true stiffness is worse still (6.0 mm, 1.5 N).
  - *Why:* the task references a **depth**. On a 3× wall an accurate model presses 1 mm deep and gets 1.8 N. NDF had looked good on stiff walls partly because its model *under*-predicted contact.
  - **Lesson:** a correct contact model is not enough; the force must be fed back.
- **NDAW + force loop (NDAWF):** 300/300 over 20 conditions, **lowest force error of all** (0.17–0.26 N), trace 1.9–4.2 mm. **This is the best classical-only controller.**

### 9.4 The hybrid: L9W22 on the NDA base (28 Nov–1 Dec)

`NMPCDAL`: the same L9 correction, on NDA instead of NDF. $a=0$ reproduces NDA (1.874 = 1.874 mm). **No retraining.**

**Result** (20 conditions × 15 runs): **300/300**, 1.2–2.2 mm, force about 0.2 N (0.34–0.55 N on stiff walls).

- It matches L9W22 within 0.02 mm in 12 of 16 shared conditions.
- It survives the lags L9W22 could not: ×2 at 1.42 mm, ×3 at 1.54 mm.
- Under lag it is 0.1–0.2 mm worse than L9W22, probably because the policy's own learned lag compensation now overlaps with $\hat r$ (untested; retraining would test it).

**Division of labour:**

- **classical identification** handles the identifiable parametric error (lag) → robustness;
- **the learned correction** handles what the model cannot express (contact behaviour, payload coupling) → accuracy.

### 9.5 Why the NMPCs scrawl on the soft wall (1 Dec, `scripts/am3_soft_wall_diag.py`)

This is the mechanism, so know it exactly:

- NDF/NDA run the pen at **9 mm depth** instead of 1 mm, at 2.8 N.
- At 9 mm their (2× too stiff) model predicts **5.6 N**, so the NMPC leans in against a reaction force that is not there.
- The observer integrates the model with $F^\text{meas}$, so the force error $(1-s)k\delta$ never enters $\hat d$. **The error is unobservable to D by construction.**
- The deep pen drags: shoulder at its limit 12–16 % of the time, tilt 12–14°. The letters end up 18–19 mm off.
- For comparison, the hybrid runs at 1.5 mm depth and 0.55 N, writing at 1.4 mm.

### 9.6 Letter-corner bug (1 Dec) and the sharp-letter bench

The corner fillets (radius 0.08 h) overlap at sharp corners, so **W, M, N, V, A miss their corners by 20–30 % of the letter height** (W's middle peak reached 10 of 60 mm, so it read as a small U).

- Every benchmark result traces these distorted letters, the same for every controller, so **the comparisons hold**, but the letters are not what the font intends.
- Fix (opt-in, `sharp=True`): split strokes at turns > 60°; the pen stops at the corner with a separate min-jerk segment per piece. All letters are now within 0.5 % of their corners.
- The default reproduces the old task exactly.
- The sharp bench (7 controllers × 17 conditions) was submitted 4 Dec on Turing (`2026-12-04_1440_sharp_*`). **Pull and check it before the talk.**

---

## 10. The take-off side quest (26–28 Nov)

Not part of the 2×2, but a good debugging story.

- The drone starts on a 4-post stand; rotors spin up open-loop to each rotor's weight share (the folded arm shifts the COM 4 cm forward); then a min-jerk climb to 1.2 m, unfold, and writing.
- **N, NDF, L9W22:** take-off changes nothing measurable.
- **R21 failed take-off.** R25–R28 (take-off training) never learned it.
  - First suspected cause: a finger hitting a propeller disc → the fold was changed to (0, −35, −110)°. Not the real cause.
  - **Real cause: an observation bug.** The look-ahead inputs (reference 0.25 s and 0.5 s ahead) came from the fixed hover reference, not the task. While writing that never mattered; on the stand it told the policy its target was 0.45 m ahead and 0.87 m up.
  - With the fix, **plain R21 takes off** without any take-off training.
- **R29/R30** (take-off fine-tunes) traded away thrust-deficit robustness (R29) or accuracy (R30). No take-off fine-tune dominates R21.

**Lesson:** when RL "cannot learn" something easy, audit the observation before the reward or the algorithm.

---

## 11. Final results (lab noise, 15 runs per cell)

Source: `Code/results/am3_write/2026-12-01_1943_final_table_lab.json`, generated by `scripts/am3_final_table.py`. Cells show trace RMS in mm; "k/15" means only k runs completed; **fail** means 0/15.

| condition                       | N              | NDF            | NDA  | NDAWF | R21            | L2             | L2W            | L9W            | L9W22          | **Hybrid** |
| ------------------------------- | -------------- | -------------- | ---- | ----- | -------------- | -------------- | -------------- | -------------- | -------------- | ---------------- |
| nominal                         | 1.2            | 1.9            | 1.9  | 1.9   | 1.9            | 2.2            | 1.8            | 1.3            | 1.3            | 1.3              |
| payload 100 g                   | **fail** | 2.8            | 2.7  | 2.8   | 2.3            | 3.1            | 2.4            | 1.2            | 1.3            | 1.3              |
| payload 200 g                   | **fail** | 4.0            | 4.0  | 4.2   | 7/15, 2.8      | 4.5            | 3.8            | 1.2            | 1.9            | 1.9              |
| motor lag ×1.5                 | 1.9            | **fail** | 1.9  | 2.0   | 2.0            | **fail** | **fail** | 1.3            | 1.1            | 1.3              |
| motor lag ×2                   | **fail** | **fail** | 1.9  | 1.9   | 14/15, 2.5     | **fail** | **fail** | **fail** | 11/15, 1.3     | 1.4              |
| motor lag ×3                   | **fail** | **fail** | 1.9  | 2.0   | **fail** | **fail** | **fail** | **fail** | **fail** | 1.5              |
| thrust 90 %                     | 1.9            | 2.0            | 2.0  | 2.0   | 2.0            | 2.3            | 1.8            | 1.3            | 1.2            | 1.2              |
| thrust 85 %                     | 3.5            | 2.0            | 2.0  | 2.0   | 2.1            | 2.5            | 1.8            | 1.2            | 1.2            | 1.2              |
| joint damping ×3               | 1.6            | 2.0            | 2.0  | 2.0   | 1.9            | 2.3            | 2.0            | 1.3            | 1.2            | 1.3              |
| gust 1 N                        | 1.2            | 1.9            | 1.9  | 1.9   | 1.9            | 2.2            | 1.8            | 1.3            | 1.4            | 1.3              |
| slow wind                       | 1.5            | 2.0            | 2.0  | 2.0   | 2.7            | 2.4            | 1.8            | 1.4            | 1.4            | 1.4              |
| fast approach                   | 1.1            | 1.9            | 2.0  | 2.0   | 1.9            | 2.2            | 1.8            | 1.3            | 1.3            | 1.3              |
| wall k ×0.5                    | 13.4           | 17.8           | 17.9 | 2.6   | 1.7            | 17.1           | 2.1            | 1.4            | 1.4            | 1.4              |
| wall k ×3                      | 1.5            | 2.2            | 2.2  | 2.8   | 2.0            | 4.1            | 2.5            | 1.4            | 1.4            | 1.4              |
| wall μ ×0.5                   | 3.3            | 2.1            | 2.1  | 2.4   | 1.6            | 3.4            | 1.9            | 1.6            | 1.7            | 1.6              |
| wall μ ×2                     | 5.9            | 3.6            | 3.6  | 3.9   | 2.6            | 6.2            | 3.2            | 1.6            | 1.4            | 1.4              |
| combo (100 g + lag 1.5 + gust)  | **fail** | **fail** | 2.7  | 2.8   | 8/15, 2.6      | **fail** | **fail** | 1.3            | 1.3            | 1.4              |
| **conditions with 15/15** | 12             | 13             | 17   | 17    | 13             | 13             | 13             | 15             | 15             | **17**     |

The hybrid also completes wall k ×0.2, ×6 and ×10, for 300/300 runs.

**Error bars:** the table stores only per-condition means. The per-run numbers are in the bench JSONs (`Code/results/am3_write/bench_turing_1126/`) if you want spread.

### The 2×2, answered

|      | Parametric                                                                                                                                    | Non-parametric                                                                                                                                                                   |
| ---- | --------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Slow | **Classical is enough** (the observer sees a constant force; payload 0 → 15/15). Learning adds 2–3× accuracy (200 g: 1.2 vs 4.0 mm). | **Classical is not enough for contact** (the observer cannot see it). The learned correction fixes it (1.4 mm); the classical stiffness estimate + force loop gets 2.6 mm. |
| Fast | **Classical, once identified** (NDA sees the lag in Ω). The observer alone fails.                                                      | **Plain N is best** (gust 1.2, fast approach 1.1 mm). Learning helps only for the combined error.                                                                          |

**The one-sentence answer:** what decides whether learning is needed is not slow vs fast, but **whether some estimator in the loop can observe the error**.

---

## 12. Mechanisms in one place (the "why" behind each result)

1. **N fails payload:** the arm sags under the load, so the predicted pad position is wrong and the plan drives the rotors to saturation. Nothing in N's model represents the mass.
2. **The observer fixes payload:** a payload is a constant generalized force, and $\dot{\hat d}=K(d-\hat d)$ converges to it. With $\hat d$ held over the horizon the NMPC is offset-free.
3. **The observer fails lag, even ×1.5 that N survives:** a lag is a change of dynamics, not a force. $\hat d$ chases a fast error, and its estimate injects wrong forces into the prediction.
4. **NDA fixes lag:** the rotor-speed signal reveals $r$ directly through an exact one-step relation, so a single parameter is identified in about 1 s.
5. **NMPC fails the soft wall:** the depth task + a too-stiff model leads the NMPC to push the pen 9 mm deep. The observer integrates with $F^\text{meas}$, so it is blind to the contact error, and a constant $\hat d$ could not represent a depth-dependent error anyway.
6. **L2 does not help:** its 2-D span cannot express joint or lateral errors (projection analysis: payload 98 % unrepresentable). Training at lags it cannot fix taught it harmful corrections.
7. **L9W helps:** nine channels span every generalized force, and wall randomization teaches a state-dependent correction across the horizon (≤ 0.35 mm, ≤ 0.13 N prediction bias at 200 ms).
8. **Pure RL is robust but less precise:** domain randomization makes it conservative. It has no model to plan with at mm precision, and its arm swing saturates the shoulder at 200 g (91 % static load).
9. **The stiffness estimate without force feedback hurts stiff walls:** an accurate model + a depth reference means pressing too hard. The force must be fed back.
10. **Plain N is best in gusts:** these are sudden, short and small relative to a 15 N vehicle. Feedback absorbs them; estimators only add noise and lag.

---

## 13. Bugs and wrong conclusions (all kept on record)

| when                 | what                                                                  | effect                                       | fix                                      |
| -------------------- | --------------------------------------------------------------------- | -------------------------------------------- | ---------------------------------------- |
| 27 Oct               | failsafe measured from the fixed hover point                          | false "loss of control" on moving references | use the current reference                |
| 27 Oct               | wrong acados loaded (`/home/pinaka/acados`); missing `t_renderer` | build failures                               | override env vars; download the renderer |
| 30 Oct               | RL reward allowed crashing                                            | invalid R1 attempt 1                         | reward redesign                          |
| 30 Oct               | "replicate" seeds were identical                                      | false replication                            | `set_random_seed`                      |
| 30 Oct               | B's thrust sag read as a coupling failure                             | wrong evidence                               | retracted                                |
| 8 Nov                | fixed-COM inner loop                                                  | fake 300 mm PD baseline                      | posture-aware loop                       |
| 17 Nov               | ND observer absorbed the pen force                                    | contact loss, timeouts                       | measured normal force in the observer    |
| 17 Nov               | RL inner observer's joint channel off                                 | payload failure                              | joint gain 2 → 4                        |
| 19–21 Nov           | L9 training froze in acados                                           | lost days                                    | step watchdog + auto-resume              |
| 21 Nov               | 400 s wall-clock guard on Turing                                      | fake failures in benches                     | guard 1500 s, reruns                     |
| 21 Nov               | `reset(seed)` rebuilt a plain sensor                                | wrong noise in RL training                   | keep the sensor class                    |
| 26 Nov               | look-ahead observation from the fixed hover point                     | RL "cannot take off"                         | follow the task path                     |
| 27 Nov               | laptop overload made R21 look like 3/15 at ×0.2                      | fake failure                                 | rerun on Turing: 15/15                   |
| 1 Dec                | overlapping corner fillets                                            | distorted W/M/N/V/A                          | `sharp=True` (opt-in)                  |
| **27→28 Nov** | **"fast parametric error needs learning"**                      | **wrong conclusion**                   | **NDA solved it classically**      |
| 21 Nov→28 Nov       | "the soft wall cannot be fixed classically"                           | partly wrong                                 | NDAW + force loop: 2.6 mm                |

---

## 14. Questions you will probably be asked

- **"Is the nominal NMPC result fair, given its model equals the plant?"**
  No, and we say so: N's nominal 1.2 mm is an upper bound. That is exactly why the 17 mismatch conditions exist.
- **"Why not put the force in the NMPC cost?"**
  The plan specifies a depth task, and the contact model maps depth to force. The force loop (§8.4) is the opt-in force variant. The stiff-wall result shows why force feedback matters.
- **"Why PPO, not SAC?"**
  SAC from scratch never learned to touch the wall (0/15 at 6M steps). PPO with warm starts climbed the ladder. Note that this is a statement about our budget and setup, not about SAC in general.
- **"Why nine channels instead of the proposed two?"**
  The projection analysis (§4.5) showed the 2-D span cannot express a payload (98 % unrepresentable), and L2 confirmed it experimentally. It is a stated deviation, and L2 is kept in every table.
- **"Isn't NDA cheating, since the sim motor matches its model?"**
  It is the main caveat. Mitigations: the learned controllers had the same rotor-speed signal; the oracle comparison shows estimation costs nothing; the proposed next experiment is a second-order or rate-limited motor to test it under the wrong structure.
- **"Why is the hybrid not retrained?"**
  To test transfer cleanly: the same policy on a stronger base. Retraining is the next experiment, and it would test whether the 0.1–0.2 mm lag cost is the overlap between the policy and $\hat r$.
- **"Real-time?"**
  Median about 10–12 ms against a 20 ms budget, but about 3.5 % of cycles go over. Not certified for real time; it would need bounded QP iterations, fewer stages, or a C/OpenMP build.
- **"How many seeds and runs?"**
  15 runs per cell (5 sentences × 3 sensor-noise seeds), 17–20 conditions. RL policies are one training seed each (seed dependence was seen in R6–R10).
- **"What exactly is the sign convention?"**
  The NMPC minimizes a cost; the RL policies maximize a reward.
- **"Who did what?"**
  Aryan: the design v3 model, coupled NMPC and solver, B and the coupling study. Sahil: the moving base, the writing task, the RL controllers, the observer/filter/identification, the learned correction, the hybrid and all benchmarks. *Please confirm this split with Aryan.*

---

## 15. File map and how to reproduce

**Code** (`Code/`; always `cd Code; unset MUJOCO_GL; export OMP_NUM_THREADS=1 PYTHONPATH=.:scripts`; import stable_baselines3 before acados):

| file                                                                                  | what                                                                  |
| ------------------------------------------------------------------------------------- | --------------------------------------------------------------------- |
| `ocrl/am3_pred.py`                                                                  | CasADi model (§3.2)                                                  |
| `ocrl/am3_nmpc.py`, `am3_ctrl_n.py`                                               | N (frozen)                                                            |
| `ocrl/am3_nmpc_dob.py`                                                              | ND (observer)                                                         |
| `ocrl/am3_nmpc_filt.py`                                                             | NF, NDF                                                               |
| `ocrl/am3_nmpc_adapt.py`                                                            | NDA, NDAW                                                             |
| `ocrl/am3_hybrid_l.py`                                                              | L2/L9 (`NMPCDFL`), hybrid (`NMPCDAL`), training env               |
| `ocrl/am3_rl_direct.py`, `am3_rl_wall.py`                                         | pure RL inner loop, env, reward, randomization                        |
| `ocrl/am3_write.py`                                                                 | font, strokes, base path, force loop, `sharp`                       |
| `ocrl/am3_ctrl_b.py`                                                                | baseline B v5                                                         |
| `scripts/am3_write_bench.py`                                                        | benchmark (`--case`, `--noise lab`, `--force 0.6`, `--sharp`) |
| `scripts/am3_write_eval.py`                                                         | controller factory `make()`, metrics                                |
| `scripts/am3_write_mismatch.py`                                                     | the 20 conditions                                                     |
| `scripts/am3_final_table.py`                                                        | final table                                                           |
| `scripts/am3_nda_lagcheck.py`, `am3_ndaw_wallcheck.py`, `am3_soft_wall_diag.py` | mechanism checks                                                      |

**Controller names in the bench:** `N`, `NDF:0.5,f`, `NDA`, `NDAW` (+ `--force 0.6` = NDAWF), `NDFL:<zip>` (L), `NDAL:<zip>` (hybrid), `<zip>` (pure RL).

**Findings to reread:**

- `Findings/RL/05_research_question_2x2.md` (the answer, with all tables);
- `RL/04` (RL rounds);
- `RL/01` (projection analysis);
- `Codebase/*` (Oct design, gate);
- `CONTEXT.md` §8b (Nov log).

**Videos worth showing** (`Media_results/`):

- `2026-11-28_1529_..._motor_lag3_..._NDF_vs_L9W22_vs_NDA`
- `2026-12-01_1943_..._wall_soft_..._NDF_vs_NDA_vs_L9W22onNDA`
- `2026-12-04_1420_..._10cm_sharp_..._NDA_vs_L9W22onNDA`
- `AM3_BvsN_arm_circle_2Hz_*` (coupling)

**Training:** WPI Turing, academic partition, 64-CPU cap: `slurm/am3_rl_turing.sh`, `am3_hybrid_turing.sh`, `am3_bench_turing.sh`. The Turing project directory is not a git clone; sync it with rsync.

**Still open:**

- pull and analyse the sharp-letter bench;
- retrain L9W22 on NDA;
- force loop + learned correction;
- a motor model with the wrong structure;
- deadline-enforced timing;
- final report due 14 Dec, talk on 10 Dec, 3:20–3:40.
