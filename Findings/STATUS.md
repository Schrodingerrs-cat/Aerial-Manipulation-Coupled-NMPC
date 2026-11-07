# STATUS (updated 6 November 2026)

This file has two parts: the **correction study (N vs D vs L), 5-6 Nov 2026** (below) and the earlier design v3 / B-vs-N track from 30 Oct (further down, unchanged). Everything in the first part was run on Turing (WPI cluster, account fyuan3) or is a local code edit; run logs: `Findings/Planning/turing_log.md`, plan and impact notes: `Findings/Planning/Next_phase_2026-11-05.md`, `Findings/Planning/failure_definition_impact_2026-11-05.md`. Nothing from this study is committed to git yet.

## 1. Question and standard
Question (Plan.md, Next_phase handoff): when does a learned prediction correction L (SAC/PPO on top of the NMPC) improve over nominal NMPC N and over a classical EKF correction D? CLAUDE.md now carries a mandatory failure-case standard (controller-specific, realistic, task-relevant, reproducible over seeds, feasible; no 10x scaling; hypotheses labelled as such). Pass/fail is always the common evaluator `passes(metrics(ep), CRIT)["all"]` with `config/am3_acceptance_v2.json` (acceptance v4/v5 files are byte-identical copies). Plan.md is unchanged.

## 2. What was built (code)
- **Correction interface.** All three controllers are the same coupled NMPC with a correction d = (F_hat_n, tau_hat_pitch), held constant over the horizon, clipped to D_MAX = [0.5 N, 0.10 Nm], rate-limited to [0.25 N, 0.05 Nm] per cycle (`ocrl/am3_nmpc.py`; `OCRL_D_SCALE` multiplies both, default 1). N = zero correction, D = `ClassicalCorrector` (24-dim error-state EKF, `ocrl/am3_ekf.py`), L = `PolicyCorrector` (trained policy). Command timeline is one control period of latency (command computed at cycle k acts in interval k+1 to k+2).
- **Audit fixes before any training.** The EKF used the wrong applied command around injected misses (42 of 42 probe cases wrong); fixed by tracking the list of applied commands in `CorrectedNMPC` and propagating the EKF once per elapsed interval. Parity checks (`scripts/am3_check_*`): zero-action L equals N command for command; training-environment observations equal the evaluation-time `PolicyCorrector` observations exactly over 500 cycles with a random policy.
- **RL environment** (`ocrl/am3_rl.py`): one NMPC control cycle (20 ms) per step, action a in [-1,1]^2, d = a * D_MAX. Observation (65 dims, measured or nominal-model quantities only, no hidden plant parameters): phase one-hot, contact flag and progress, measured force and predicted force and their difference, gap and closing speed, pad error and velocity error, base error and velocity, attitude, rates, joint rates, joint positions, last-applied and next-to-act command, previous correction, solver slack/status/fallback, force-residual history. Episode ends with success/failure/abort or the 40 s deadline (deadline counts as failure); 2100 steps is a truncation only.
- **Rewards.** *Sparse*: 0 each step, terminal +1 if the common evaluator passes, -1 on any other termination (failure, abort, deadline). *Shaped*: the same terminal +-1 plus, each step, -(0.02/20) * sum of w_i c_i with weights base, pad, loss, force, tilt = 1 and effort, slew = 0.1; c_base and c_pad are `soft(z) = z/(1+z/20)` of base error/5 mm and pad error/3 mm (an earlier clip at 10 had zero gradient beyond ~30 mm), c_loss = 1 in contact-required phases when force < 0.08 N, c_force = excess of peak force over half the limit (capped 2), c_tilt = 1 above the tilt limit, c_effort = |a|^2, c_slew = |a - a_prev|^2. No alignment term, no force-target term, no survival bonus. Discount gamma = exp(-0.02/T_discount), T_discount = 30 s (gamma = 0.99933).
- **Algorithms.** Stable-Baselines3 SAC and PPO, 2x128 MLP, 5 parallel environments, 2M steps per run, CPU simulation with GPU for the networks. 24-run design = {SAC, PPO} x {sparse, shaped} x {curriculum off, on} x 3 seeds. Curriculum (`ocrl/am3_curriculum.py`): stages 0-3 with mismatch scale 0, 0.4, 0.7, 1.0 (stage 0-1 line only, stage 2 all paths, stage 3 the training pool), 20% retention of earlier stages, promotion when the last 50 stage episodes reach 80% success at two consecutive checks (every 25 episodes). **This promotion rule differs from the handoff's fixed 50-episode development panel and has not been approved or rejected by the user.**
- **Training scripts**: `scripts/am3_train.py` (resumable, `--pool`), `scripts/turing/*.sbatch`. Code hashes: `config/am3_freeze_v3.json`, `_v4`, `_v5` (v2 untouched).
- **Diagnostic scripts added**: `am3_failure_validate.py` (failure validation, also used to evaluate D and L), `am3_build_pool.py`, `am3_payload_diag.py`, `am3_oracle_span.py`, `am3_reward_grid.py`, `am3_policy_diag.py`, `am3_report.py` (N/D/L table with paired bootstrap), `am3_pool_pass.py`.

## 3. Mismatch families (unknown to every controller)
payload at the hand (30-100 g, hand offset), contact (stiffness x0.6-1.6, damping x0.5-2, friction x0.5-2), propulsion (thrust coefficient +-10%, motor lag x0.7-1.4), slow sinusoidal and sudden step base disturbances (0.1-0.5 N). One family per scenario. These are modest ranges, no 10x scaling. Training list `config/am3_domain_mm_train.json` (300 scenarios, 60 per family, seed 44). Fresh test list `config/am3_domain_mm_test.json` (300, seed 66, never trained on).

## 4. Results (observed)
### 4.1 Nominal N fails reproducibly in three of five families
Failure validation (job 2473285, 180 non-disturbance training scenarios, 3 noise seeds each plus one mismatch-free run, `results/am3_rl/failure_validation.json`):

| family | N passes all 3 seeds | candidate (fails >= 2 of 3, no actuator limit) | limit (fails and a rotor/joint limit was reached) | marginal |
|---|---|---|---|---|
| payload | 0 | 21 | 39 | 0 |
| contact | 22 | 26 | 12 | 0 |
| propulsion | 30 | 15 | 14 | 1 |

No mismatch-free run failed (no scenario is an implementation/basic-flight failure). Disturbance families: N passed 4/4 per path in the sampled cells, 120 of 300 pool scenarios, nothing for a corrector to fix there. Fresh test list (jobs `test_N`, `test_D`): payload 0/60 pass, contact 0.41 pass rate, propulsion 0.68, disturbance 1.00; all families 100% pass without mismatch. The pattern reproduces on the fresh list.
Criteria that fail: contact mostly path-tracking RMS above 3 mm (some also coverage, endpoint, 0.3 N rotor reserve); propulsion mostly lost contact beyond the allowed recoveries or base/tilt limits (circle worst); payload: no contact acquired, recovery timeout, failsafe (tilt 40-41 deg, base error 73-98 mm), or base/tilt limit violations.

### 4.2 Payload failures: what is known
Job 2474559 (`payload_diag.json`, 60 payload scenarios, N): 40 diverge (base error > 20 mm or tilt > 15 deg); 38 of them in the hover/position phase, before wall contact; 0 had a saturated rotor (outside 0.4-9.6 N) or joint torque (>= 98 %) before the divergence. Therefore the "limit" label in 4.1 is not evidence of an actuator limit causing the failure. Job 2474593 (`oracle_span_payload.json`): for 12 payload scenarios, none of 49 constant two-channel corrections over +-D_MAX makes N pass. Time-varying corrections were not tried. **The cause of the payload failure is not determined.**

### 4.3 D (EKF) against N
Training list, authority sweep (`sweep_D_x1/x2/x4.json`): x1, x2 and x4 give identical results, so the authority cap is not what limits D. D passes more propulsion scenarios (6 -> 10 of 12 in the sampled cells) and no payload scenarios. Failure scenarios resolved by D in the full validation (job 2473429): propulsion 12, contact 8, payload 0 of 60 (20 of 127). Fresh test list (300 scenarios): pass rate N / D: contact 0.41 / 0.40, propulsion 0.68 / 0.79, payload 0.00 / 0.00, disturbance 1.00 / 1.00. Over the 117 scenarios where N fails (class candidate/limit) D minus N = +0.125 pass rate (95% bootstrap interval +0.068 to +0.188); over the 183 scenarios N passes D minus N = -0.044 (interval -0.077 to -0.016), i.e. D slightly degrades cases that already pass. EKF innovation statistic NIS averaged about 3 against an expected value of about 23, so the filter noise settings are conservative; the EKF has not been tuned yet.

### 4.4 L (learned): what has been run and what happened
Throughput: about 42-45 environment steps/s per run (CPU simulation and solver bound), 2M steps = about 12.5-13 h.
- **First training set (old 300-scenario pool, SAC/PPO, original SAC settings: entropy coefficient auto 0.1, uniform random warm-up 5000 steps, default policy initialisation).** SAC sparse c0 s0-s2 and c1 s0, s2 were cancelled by me at about 0.8M steps with last-100 success of 0-3%. PPO shaped c1 s2 completed 2M steps; its last-100 success read between 0.06 and 0.25 across my status readouts (stage reported 0/1). 18 other tasks of that array never trained (see 5).
- **Second set (`_p2`, pool v2: 107 targets + 107 N-passing scenarios, same SAC settings), cancelled by me after 0.8-2M steps.** All SAC runs, sparse and shaped, with and without curriculum, ended at 0-3% training success, including curriculum stage 0 (nominal line, no mismatch, where N passes). Early success was 7-43% around 100k steps, then fell to about 0 after about 300-500k steps. Policy diagnostic (job 2474560, `sac_shaped_c1_a1_p2_s0` and `sac_sparse_c1_a1_p2_s0`, 6 nominal-line episodes each): zero action passes 6/6 in about 772 steps; the trained policy, deterministic or stochastic, passes 0/6 and runs to the 40 s deadline with mean |a| about 0.4-0.5 on both channels (a steady non-zero correction). PPO runs of this array had barely started when cancelled; there is no `_p2` PPO result.
- **Reward grid** (job 2474586, `reward_grid.json`; fixed policies on nominal line, 6 target and 6 retention scenarios): on nominal and retention scenarios zero action has the best sparse and shaped return and passes; constant +-0.3 on either channel mostly passes; constant +-1 fails; Gaussian action noise sigma 0.1 and 0.3 passes every episode, sigma 1.0 passes none. On target scenarios no fixed policy in the grid succeeded; there the shaped return is dominated by the pad-error cost (5-13 per episode, about the same for all fixed policies), so the only action-dependent signal is the flat terminal -1.
- **Third attempt (`_p3`) was started on a pool filtered by an oracle representability gate (target only if some constant two-channel correction makes N pass).** The gate left 1 target out of 128 failures, so the pool was unusable; I cancelled the runs and removed the gate (run folders kept in `results/am3_rl/_aborted_gated_pool_p3/`).
- **Current set (`_p4`, pool v4 = pool v2 contents, 214 scenarios, job array 2480224):** SAC starts at action 0 (output layer scaled by 0.01, log-std bias -3), entropy coefficient auto 0.01 with target entropy -4, warm-up 500 steps; PPO initial log-std -2; curriculum stages sample only mismatch families present in the pool. 12 of 24 runs are running, 12 queued (GPU cap per user). At about 50-70k steps training success is 22-37% (no curriculum) and 35-63% (curriculum). The earlier runs also looked acceptable early and collapsed later, so this is **not** evidence that the problem is fixed.
- **Held-out evaluation of L: no numbers yet.** The 39 earlier runs (old pool and `_p2`) are being evaluated on the fresh test list (array 2480223), and the `_p4` runs will be after training (arrays 2480225-2480226; report `results/am3_rl/comparison_N_D_L.md`).

## 5. Infrastructure findings
- The acados/BLASFEO build used here runs on the Intel Xeon nodes (gpu-3-01, gpu-5-*, gpu-6-01, compute-4-*) and crashes with "Fatal Python error: Illegal instruction" in solver construction on the AMD EPYC nodes (probe 2473403 on gpu-4-14). That is why 18 of the first array's tasks died at the first reset and why two CPU jobs hung on compute-2-*. All jobs now use `--constraint=Intel` or exclude the AMD nodes. The Blackwell nodes gpu-6-[01-20] are excluded for GPU jobs (torch 2.5.1+cu121 has no kernels for them).
- Ssh to the Turing login node often drops connections; scripts retry. Nothing runs on the local machine except code edits and tiny file reads.

## 6. What is not known
- Why N fails on payload (4.2). Why N fails on contact path tracking and propulsion lost contact has only been characterised by which criterion fails, not explained.
- Whether the 39 payload and 12 contact scenarios classed "limit" involve an actuator limit as cause or consequence (for payload the divergence happens first, 4.2; for the rest this was not checked).
- Whether any trained L beats N or D: no held-out result exists yet.
- Whether the `_p4` runs avoid the late collapse seen in `_p2`; the exact mechanism that made the `_p2` policies settle on a steady non-zero correction was not isolated, only that the policy does this (policy diagnostic) and that zero action is the best fixed policy on the nominal and retention scenarios (reward grid).
- D tuning: the EKF has not been tuned (NIS 3 vs 23), so D's numbers are a lower bound on what a tuned observer gives.
- Whether more authority helps L (D's x1/x2/x4 sweep identical says nothing about L).
- Effect of the curriculum promotion rule deviation (needs user decision).

## 7. Running now (6 Nov 2026)
Turing: array 2480224 (`_p4` training, 12 running, 12 queued), array 2480223 (evaluation of 39 earlier runs on the fresh test list), arrays 2480225 and 2480226 (evaluation and report after training). Next: read the evaluation table, check the `_p4` curves past 300-500k steps, then decide what to change. Held-out comparison N vs D vs L is the deliverable; if L does not beat N and D it will be reported as such.

---
(Part from 30 Oct 2026 follows.)

# STATUS (updated 30 October 2026)

Historical v2 (33 cm probe) gates, code and results were deleted in the 26 Oct cleanup (backup outside the repo). A B/N audit on 30 Oct found defects; the response and what changed are in `Findings/Audits/AM3_B_N_AUDIT_RESPONSE_2026-10-30.md`. Results obtained with B v3 or the pre-audit task (gate v1, 25 Oct recordings) are superseded.

## Design v3 track
| Stage | Status | Evidence | Caveat |
|---|---|---|---|
| 1 Assembly (continuous mount, direct pad contact, no rod) | DONE | `Findings/Codebase/aerial_manipulator_design_v3.md`, `Code/results/am3_design/` | propulsion/servo/contact values are declared assumptions |
| 2 Workspace / path feasibility | DONE for the three nominal paths (sampled, quasi-static) | `Code/results/am3_task/` | no reachability screen for free-arm scenarios (one held-out free-arm scenario was infeasible) |
| 3 Physics isolation (arm reaction, wall load, sliding, fixed-command) | DONE (explanatory, MuJoCo momentum balance) | `Findings/Physics/physics_isolation_2026-10-30.md`, `Code/results/am3_physics/` | does not prove why B drifts; parameters are assumptions |
| 3b Predictor vs MuJoCo | instantaneous dynamics PASS; production-step, parity at contact, sliding validation OPEN | `Code/results/am3_predictor/` | audit B07/B08/B15 |
| 4 Baseline B | B v4: stable stationary hover (4 postures, noise, kicks); completes all gate scenarios; 0/30 criteria | `Findings/Codebase/controllers_v3.md` | B v3 was unstable in hover (superseded); rate/latency/preview differ from N |
| 5 NMPC N | 29/30 in the fresh held-out gate; one failure on an infeasible free-arm scenario | `Findings/Codebase/nominal_gate_v2.md` | not real-time compliant; enforced deadlines lose control |
| 6 B/N recordings and metric figures | DONE (line, circle, rounded polyline), 2560x1440, with 8-panel time series, summary page and metric table | `Media_results/AM3_BvsN_*_2026-10-30/` | renders of the live run, not viewer screen captures |
| 7 Freeze v2 + fresh held-out gate | DONE for B and N | `Code/config/am3_freeze_v2.json`, `Code/results/am3_runs/GATE_v2_*` | quiet-machine timing from the v1 code; not repeated |
| 8 NMPC decoupled-model ablation, D (EKF), L (SAC) | NOT part of this round; Nd/D/L results predate the audit and must be rerun on freeze v2 before any claim; SAC training paused at about 100k steps | `Code/results/am3_runs/GATE_v1_Nd`, `mmdev_*` (old code) | |


**30 Oct 2026, B v5 (strict drone/arm separation):** see `Findings/Codebase/b_separation_2026-10-30.md`. Separation check passes; hover stable; held-out gate GATE_v3_B 0/30 (base max median 29.8 mm); N unchanged. Recordings: `Media_results/AM3_BvsN_*_2026-10-30_sepB/` (the earlier v4 recordings are kept).
- B-failure search, 30 Oct: `Findings/Codebase/b_failure_search_2026-10-30.md` (documented only; its mm_027 video was discarded because the failure is a pre-existing hover offset, not arm-induced).
- Arm-motion study, 30 Oct: `Findings/Physics/arm_motion_vs_hover_2026-10-30.md`. Free-flight arm loops displace B 30-129 mm (N 0.3 mm); B loses control under a 2 Hz +-6 cm pad oscillation while N completes it, but that run includes a wall collision (8.13 N at 3.784 s); the clean case is the 6 cm, 2 Hz circle.
- Arm-motion failure recordings, 30 Oct: oscillation (+-6 cm, ~2 Hz) and circle (r 6 cm, 2 Hz) in `Media_results/AM3_BvsN_arm_{oscillation,circle_2Hz}_B_loses_control_2026-10-30/`; B aborts in all seeds, N completes (circle: rotor change 80 %, near its limit). Mechanism not isolated.
- Index of all 30 Oct work: `Findings/session_2026-10-30_index.md`. Scripts changed since freeze v2 (`am3_compare.py`, `am3_run.py`, `am3_arm_motion*.py`, `ocrl/am3_free_motion.py`, `am3_ctrl_b.py`, `am3_episode.py`); no freeze v3 yet; nothing committed.


## 2026-11-06 audit and decision (see Findings/Audits/2026-11-06_AUDIT.md, 2026-11-06_PAYLOAD_CAUSALITY.md)
- Task contract confirmed: Plan.md 25 Oct. RL stopped (array 2480224 cancelled, checkpoints archived); no new RL until the gates in the audit pass.
- Payload: N loses control in hover at 75-100 g (and in some 43-53 g start configurations) after joint 2 reaches its upper operational limit; not a mismatch-code artefact, not a rotor/torque limit; the two correction channels span only ~5-8% of the payload's generalized-force error (quasi-static). Next gates: true-model positive control, evaluator tests (E4), feasibility/fidelity tables (E3).

- 2026-11-07: true-model positive control passes the payload panel 22/22 (both poses); nominal N fails 11/11 in both poses (runaway only with the 7.9 deg joint-2 margin). Bounded time-varying two-channel witnesses: contact 2/2, propulsion 2/2, payload stabilised but no task pass. See `Findings/Audits/2026-11-06_AUDIT.md` addendum 2. RL still blocked.
