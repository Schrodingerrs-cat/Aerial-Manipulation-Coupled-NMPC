# Learned correction for the IMU-bias failure of NMPC: literature, design options, reward, warm starts, experiment plan (2026-11-25)

Status: research + plan only. Nothing here has been run for training. Claims are labelled OBSERVED (our runs), LITERATURE (read in the cited paper), or HYPOTHESIS. Task contract (Plan.md 25 Oct), acceptance v2 and the two-channel correction interface are unchanged unless a section says "needs approval".

## 1. The failure we are targeting (OBSERVED, `results/am3_rl/e23_imu_{N,D_tuned}.json`)

- A biased attitude measurement breaks nominal N while the plant is unchanged. 399 runs per controller (133 settings x 3 paths, one noise seed). Clean runs pass for both.
- Pitch bias -0.5 deg fails on all 3 paths (rotor reserve 0.00 N, force 2.6-3.0 N, tilt 9.5-11 deg); -1 deg fails with force 4.3-4.4 N and tilt about 15.7 deg; +1 and +2 deg pass; +0.5 deg fails by contact loss. Roll fails from about +-2..3 deg, yaw from about 1..2 deg. Gyro bias and velocity bias give mostly tolerance-only failures.
- Tuned D (the EKF correction) fixes 39 of N's 141 hard failures and breaks 9: it fixes pitch +-0.5 deg and the decaying contact-triggered pitch error, not pitch -1 deg and beyond, not attitude drift, not a contact-triggered error that stays.
- Mechanism (OBSERVED in the trace `results/am3_rl/e24_bias_trace.json`, line path; the causal link is an interpretation, not yet proven by an intervention): in free flight N holds the drone level (true pitch about 0) while the measured pitch carries the bias; because N computes where the pad is from the measured attitude, its believed pad position is off by about (lever arm) x (bias). The true pad then sits about 1.9 mm short in x and 4.7 mm off in z per degree of pitch bias (-0.5 deg: 0.9 and 2.4 mm). When the pad meets the wall, N pushes until its believed pad reaches the 1 mm indentation, which needs about 1.9 mm more true indentation per degree; with the 600 N/m wall that is about 1.1 N per degree on top of the normal 0.6 N, and the thrust tilt needed to push 2-4 N (7-15 deg) saturates the rotors (force 1.7-2.3 N and tilt 6.8-8.8 deg at settle for -0.5 deg; 3.2-4.0 N and 13-15.5 deg for -1 deg). Opposite sign: the true pad is beyond the reference, N backs off, force stays 0.1-0.2 N, contact is intermittent (+0.5 deg fails by contact fraction; +1 and +2 deg miss the path by 8-15 mm).
- Consequence for the correction channel: my earlier estimate (force error m g theta = 0.26 N per degree, channel covers about 1.9 deg) was the wrong mechanism. If the contact-stiffness mechanism holds, the needed normal-force correction is about 1.1 N per degree, so the 0.5 N limit covers only about 0.45 deg of pitch bias, and the pad-position error is a geometric measurement error that a force correction can only offset indirectly (HYPOTHESIS; the oracle search P1 will show what the channels can actually do).
- Caveats: one noise seed; my own idealised IMU model (constant bias for the whole run); mechanism of the 0.5 deg -> 3 N escalation not yet traced.

## 2. Archive of the old learned models

All 49 unique checkpoints (63 listed; several run directories hold copies of the same file) are catalogued in `Findings/Planning/ARCHIVE_MANIFEST_2026-11-25.json` (path, steps, algorithm, reward, sha256, last-100 success, stall rate). Nothing was moved or deleted. Their interface (65-dim observation, 2-dim action, SB3 MlpPolicy 2x128) is identical to what the new work would use.

| Family | Reward | n | Steps | Success (last 100, median [range]) | Stall rate (episodes at 2000 cycles, median [range]) |
|---|---|---|---|---|---|
| old SAC, large initial noise, pool v1 | sparse | 5 | 750-800k | 0.01 [0.00, 0.03] | 0.77 [0.19, 0.87] |
| p2, large initial noise, pool v2 | shaped | 6 | 1.3-2.0M | 0.01 [0.00, 0.01] | 0.65 [0.39, 1.00] |
| p2 | sparse | 9 | 150k-1.65M | 0.00 [0.00, 0.09] | 0.71 [0.25, 0.99] |
| p4, near-zero start, pool v4 | shaped | 6 | 450k | 0.54 [0.32, 0.74] | 0.01 [0.00, 0.03] |
| p4 | sparse | 6 | 450-650k | 0.15 [0.00, 0.41] | 0.48 [0.02, 0.93] |
| p3, aborted, 1-target pool (mostly easy scenarios) | shaped / sparse | 6 / 6 | 300-550k | 0.86 / 0.29 | 0.00 / 0.03 |
| pilot 1 / pilot 2 (ordered reward) | ordered | 1 / 1 | 250k / 600k | 0.02 / 0.37 | 0.57 / 0.01 |

What the archive says (OBSERVED): the stall depends strongly on initial action noise (large noise: stall 0.65-0.77; near-zero start with shaped reward: about 0) and on reward form (near-zero start: shaped 0.01, sparse 0.48 with a 0.02-0.93 seed spread). It does not say the stall is solved: even the non-stalling p4 shaped runs stay at about N's level and never beat it, and pilot 2's held-out evaluation was 0%.

Reuse verdict (my judgement):
- Collapsed policies (p2, old, pilot 1): do not warm-start from them; a biased constant offset is exactly what they learned.
- Critics: trained on a different problem (contact-mismatch pool) with a different reward; not reusable as value estimates for the IMU task.
- p4 shaped actors (not stalled, N-level): usable as one labelled comparison arm ("old actor init") against a zero-initialised actor, nothing more.
- Replay buffers: off-distribution for the new scenarios; skip.

## 3. Literature (what each paper says and what we take)

Read depth: papers marked FULL had the relevant sections read from extracted text of the PDF (targeted sections, not every page); ABSTRACT/SNIPPET means only the abstract or a search summary was read and nothing below should be taken as verified detail.

| Paper | What it does | What we take | Depth |
|---|---|---|---|
| [Residual Policy Learning](https://arxiv.org/pdf/1812.06298) (Silver et al. 2018) | RL learns an additive residual on an initial controller (DDPG + HER). | Initialise the residual so f(s)=0 ("initializing the last layer of the network to be zero"). Because a poor critic degrades a good initial policy, "train the critic alone for a 'burn in' period while leaving the policy fixed", ending when critic loss falls below a threshold beta (beta = 1.0 there). Even so they report a performance dip early in training ("the critic is initialized poorly with respect to the actor"); lowering beta reduced it but did not change time to convergence. History stacks approximate recurrence for partial observability. | FULL |
| [Jump-Start RL](https://arxiv.org/pdf/2204.02372) (Uchendu et al., ICML 2023) | A guide policy acts for the first h steps, the learner for the rest; h is reduced as the learner improves (backward curriculum), threshold beta on evaluation. | Our NMPC (zero correction) is the guide: let the policy control only the late, critical part of the episode first, then extend backwards. Guide only needs to be better than random. Limitation: a guide that is static/poor can slow learning until the curriculum completes. | FULL |
| [Time Limits in RL](https://arxiv.org/pdf/1712.00378) (Pardo et al., ICML 2018) | Deadlines treated as terminal cause state aliasing and replay invalidation. | If the deadline is part of the task, give the agent the remaining time in its input (time-awareness); if it is only a training cap, bootstrap through it. Ours (40 s deadline = failure) is part of the task but the policy never sees the clock. Reported effect: a "photo finish" behaviour near the deadline. | FULL (abstract + method text) |
| [What Matters in Zero-Shot Sim-to-Real Quadrotor RL](https://arxiv.org/pdf/2412.11764) (RA-L 2025, SimpleFlight, PPO) | Five factors: rotation matrix and velocity in actor input; time vector in the critic input; action-difference smoothness reward; system identification with only selective randomisation; large batch sizes. | Smoothness reward on the difference of consecutive actions with normalised terms (they settle on weight 0.4); time into the critic only (asymmetric critic); randomisation around well-calibrated parameters did not help and +-30% made training less stable; large parallel batches. | FULL (abstract + method) |
| [Actor-Critic MPC](https://arxiv.org/pdf/2306.09852) (Romero et al.) | The actor outputs the quadratic cost matrices of a differentiable MPC, trained end to end with PPO; MPC handles the short horizon, the critic the long one. | A different interface (cost modulation). Reports better out-of-distribution behaviour and robustness to dynamics changes than a network-only actor (their claim). Our acados NMPC is not differentiable, but PPO does not need gradients through it, and NMPC already takes per-stage weight parameters. | FULL (introduction/related work; ablation numbers not read) |
| [RMA](https://arxiv.org/pdf/2107.04034) (Kumar et al. 2021) | Base policy conditioned on a latent of hidden parameters; an adaptation module estimates it from the state-action history, trained by supervised learning. | The structure for inferring a hidden slowly-varying quantity (our bias) from history. | ABSTRACT/SNIPPET only (PDF too large to fetch) |
| [Efficient Online RL Fine-Tuning with Offline Pre-trained Policy Only](https://arxiv.org/pdf/2505.16856) (2025) | Initialises the critic for a pretrained policy; a random critic collapses early performance. | Supports the critic-first warm-up; details not read. | ABSTRACT/SNIPPET only |
| [Robust RL against adversarial state perturbations](https://arxiv.org/pdf/2003.08938) (Zhang et al. 2020, SA-MDP) | Robustness to observation errors; naive adversarial training often fails; follow-up finds LSTM policies more robust. | Context: observation bias is a recognised setting; supports trying memory. No persistent-bias study found. | ABSTRACT/SNIPPET only |
| [Real-time Neural-MPC](https://arxiv.org/pdf/2203.07747), [GP residual MPC](https://arxiv.org/pdf/2102.05773) | Learned residual dynamics inside MPC (not RL). | Precedent for correcting the prediction model, with large tracking gains; relevant to the learned-model-vs-RL comparison. | ABSTRACT/SNIPPET only |
| [LoL-NMPC](https://arxiv.org/html/2506.02169v2), [Brunner et al. 2022](https://arxiv.org/abs/2207.01451v1) | Low-level loop modelling in NMPC; MPC + learned residual on an omnidirectional aerial robot in contact. | Real-flight precedents for the failure classes we study. | ABSTRACT/SNIPPET only |

Not found in these sources: any study of a learned residual on NMPC specifically for estimator bias; any stability guarantee for exploration noise on a learned residual on an aerial manipulator.

## 4. Design options

A. Residual on the NMPC prediction (current interface: force along the wall normal + pitch moment, bounded, rate-limited). Fits Plan.md and the proposal. Fit for attitude bias: uncertain. The trace suggests the needed force correction is about 1.1 N per degree, so the channel may cover only about 0.45 deg of pitch bias (HYPOTHESIS, to be tested by the oracle in section 8, step P1).
B. Cost / parameter modulation (AC-MPC-like): the policy scales stage weights or offsets references. Not in the Plan; needs approval.
C. Measurement-correction channel: the policy (or an estimator) outputs an attitude offset subtracted from the measured attitude, i.e. a learned bias estimate. It addresses the cause directly and covers roll and yaw, which the force/pitch channels do not. It is a change of the correction interface and needs approval; it also is what a classical estimator with bias states does (option E).
D. Standalone policy (rotor commands or body rates, no NMPC): no model guarantees, the literature needs large PPO batches even without contact, and our task adds arm, contact and wall. Not recommended now; would be considered only as a reference if A and C fail to beat classical baselines.
E. Classical baseline that must be beaten first: an EKF with attitude-bias states (roll/pitch, optionally yaw and gyro bias), "D_bias". Attitude bias is observable here because position and velocity are measured and the applied thrust is known (HYPOTHESIS). Our current D estimates only the force/moment channels, so it is not the strongest classical fix. Per the proposal's own table (slow parametric error: classical should suffice; fast/sudden: learning may help), the learned correction must be judged against D_bias, mainly on the contact-triggered, held error.

Recommendation: A first (nothing new to approve), with D_bias built as the fair classical comparison, and C proposed for approval if A saturates (bias beyond 1.9 deg, roll, yaw). D only as a late reference.

## 5. Reward design

What we have (OBSERVED): terminal +1/-1 on acceptance v2, per-step normalised costs on base error, pad error, contact loss, force excess, tilt over 15 deg, correction effort and slew (weights 1,1,1,1,1,0.1,0.1; T_NORM 20 s; soft saturation), plus on failure the "not-yet-flown" cost at rate 7.0 (ordered reward). Paired check: ordered reward scores early failure below stalling in 8 of 10 scenarios, success above every failure.

Proposed changes, each its own labelled experiment (one at a time):
1. Failure cost rate 7.0 -> 2.5 (agreed relaxation); re-run the reward-order check (success > stall >= early failure, in at least 9 of 10 scenarios).
2. Early-warning terms for the actual failure mode: a soft penalty when normal force exceeds 2 N and when tilt exceeds 8 deg, so the policy gets gradient before the hard limits (4 N, 15 deg). (Correction 25 Nov: the existing force cost already starts at 2 N, `(peak - 0.5 F_max)/F_max`; the tilt cost is a step at 15 deg; the rotor-reserve failure criterion has no cost term at all.)
3. Smoothness: keep the action-difference term (literature: weight about 0.4 of the task term in normalised units; ours is 0.1 and is not normalised the same way); test 0.1 vs 0.4 separately.
4. Remaining-time in the observation (and as an extra critic input), per Pardo et al. and SimpleFlight.
5. Zero-action guard: before any run, assert on every training scenario that return(oracle correction) > return(zero action) > return(stalling policy). If this fails the reward is wrong and no training starts.

Sparse versus shaped: the archive shows sparse reward stalls much more often even with a near-zero start (median 0.48 vs 0.01). Keep shaped/ordered as the default; sparse only as an ablation.

## 6. Observation and network

- Add: remaining time fraction; model-based innovation (measured velocity change minus the nominal model's prediction from the applied command) over the last k steps; short history of force residual, innovation and previous action (k = 8, 0.16 s) for the "transient" variant. The steady-state network sees only the current vector.
- Critic only (asymmetric): time vector. A critic input carrying the true bias is privileged information; the Plan forbids hidden mismatch parameters "for L alone" in the policy, and training-only use in the critic would need approval, so it is an optional ablation, not the default.
- Network: keep SB3 MlpPolicy 2x128 (steady-state); memory variants later (history stack, then GRU if needed).

## 7. Training recipe (Residual-Policy-Learning style, adapted to SAC)

1. Actor last layer exactly zero (ours is the default init scaled by 0.01 plus log-std -3: close to zero but not equal); fixed small exploration std first.
2. Critic burn-in: actor does not update until critic loss < beta on the new scenario (replace the fixed 100k-step freeze used in pilot 2); monitor Q(s, a) along each action channel to confirm it is not flat noise.
3. Unfreeze with low actor learning rate; log action mean/std every 1000 steps and stop a run if the mean action norm exceeds 0.3 on a scenario whose correct action is zero.
4. Curriculum by required correction, not by mismatch size: stage 1 already needs a clearly nonzero correction (needed correction per degree of bias to be taken from the oracle search P1; the stiffness argument gives about 1.1 N per degree, so stage 1 would be about 0.2-0.4 deg, up to the channel limit); stages overlap (60/20/20 mix); promotion on a fixed development panel with the relaxed gates; retention share 10% rising to 30%.
5. Jump-start variant (one arm): N-only until the critical phase, learner active only from the approach phase backwards.
6. Warm-start arms at the first trivial scenario only: zero-init (baseline); behaviour cloning of the oracle correction followed by critic burn-in; the old p4 shaped actor. Compare, then keep one.
7. Algorithms: SAC (current) and PPO with large batches (SimpleFlight style); RPL used DDPG with hindsight goals. Run SAC and PPO at the first rung and keep what works.
8. Fresh random bias per episode (sign, axis, size, noise seed) from the first multi-scenario rung so nothing can be memorised; seeds for evaluation never used for training.

## 8. Experiment plan (one change at a time, trivial first)

Prerequisites (no RL):
- P1. Oracle recoverability: bounded phase-constant correction search (full episodes, 3 noise seeds, existing `am3_e10_oracle2.py`) on pitch -1, -2 deg, roll +3, yaw +2, and the held contact-triggered pitch 2 deg. Gate: at least one 3-seed winner within the channel limits; otherwise option C needs approval before any learning on that case. Also gives the analytic sign and size of the needed force correction.
- P2. D_bias baseline (EKF with attitude-bias states) over the same 399 runs. Gate: if D_bias removes the constant-bias failures, constant bias is not a target for learning and the focus moves to the contact-triggered held error.
- P3. Mechanism trace: why a 0.5 deg bias drives thrust to saturation (time series of tilt, force, thrust, base error).
- P4. Reward checks of section 5 on the IMU scenarios.

Rungs (each needs the previous gate; 3 seeds at every gate, 1 seed for exploration; about 45 environment steps/s per run, 300k steps about 1.9 h):
- R0. Zero-init actor + critic burn-in, no policy learning, on one fixed scenario (line, pitch -1 deg, one noise seed). Gate: critic loss < beta; Q along the force channel peaks near the oracle correction.
- R1. Same scenario, actor unfrozen (SAC; then PPO). Gate: success at least 90% on 3 of 3 seeds; learned normal-force correction within 20% of the oracle value; stall rate 0%.
- R2. + noise-seed augmentation. R3. + magnitude {-0.5, -1, -2}. R4. + sign. R5. + axis (roll, then yaw if C approved). R6. + path (line, circle, triangle). Each rung changes one dimension only; gate: success at least 90%, mean |a| outside the needed range not above 0.05.
- R7. + retention scenarios (N already passes) at 10%, then 20%, 30%. Gate: pass-rate loss versus N no worse than 10 points (95% CI lower bound).
- R8. Contact-triggered held error (where D lags): compare steady-state network, N, tuned D, D_bias and the oracle on a held-out panel. Gate: beats D_bias on paired pass rate with a 95% interval above zero.
- T0-T3 (transient network, only after R8 shows what the steady-state network cannot do): history-stack input (k = 8, then 16), then GRU, each compared with the steady-state network on the same panel.

Evaluation rules: fixed held-out development panel for promotions, untouched final test; paired differences with bootstrap intervals; stall rate, mean |a| and action saturation fraction logged every 50 episodes; deterministic and stochastic policy evaluated on the same checkpoint (pilot 2 showed a 20-60% vs 0% disagreement that was never explained).

## 9. Risks and unknowns

- The IMU error is my own idealised model (constant offset applied for the whole run); real estimator errors vary in time. Contact-triggered cases are the more plausible target.
- The two correction channels may cover only about 0.45 deg of pitch bias (stiffness argument, section 1); beyond that, and for roll/yaw, they may not suffice (needs P1). The running R1 scenario (pitch -1 deg) may therefore be outside what the channels can fix; the oracle search P1 and the R1 evaluation will show.
- Stall cause is still unexplained; section 7 steps 1-3 and R0-R1 are designed to separate initialisation, critic quality and reward, but none has been run.
- N takes 32 ms per cycle against a 20 ms period; all results are offline simulation.
- Most papers above were read in part; RMA and the Q-initialisation paper only through abstracts.

## 10. Decisions needed

1. Approve building D_bias (conventional alternative) and the oracle search P1 first (no RL).
2. Approve, or decline, option C (measurement-correction channel) as a later extension.
3. Confirm the critic-only time input; decline or approve a privileged critic ablation.

## Sources

[Residual Policy Learning](https://arxiv.org/pdf/1812.06298) · [Jump-Start RL](https://arxiv.org/pdf/2204.02372) · [Time Limits in RL](https://arxiv.org/pdf/1712.00378) · [What Matters in Zero-Shot Sim-to-Real Quadrotor RL](https://arxiv.org/pdf/2412.11764) · [Actor-Critic MPC](https://arxiv.org/pdf/2306.09852) · [RMA](https://arxiv.org/pdf/2107.04034) · [Online RL fine-tuning, Q-function initialisation](https://arxiv.org/pdf/2505.16856) · [SA-MDP](https://arxiv.org/pdf/2003.08938) · [Real-time Neural-MPC](https://arxiv.org/pdf/2203.07747) · [GP residual MPC for quadrotors](https://arxiv.org/pdf/2102.05773) · [LoL-NMPC](https://arxiv.org/html/2506.02169v2) · [Brunner et al., MPC with learned residual dynamics](https://arxiv.org/abs/2207.01451v1)

Other failure categories are closed: see `failure_categories_status_2026-11-25.md`.

## 11. Failure definition for the IMU-bias / drift cases (added 25 Nov 2026)

Uses the unchanged common evaluator (`Code/config/am3_acceptance_v2.json`); no new thresholds.
- HARD failure (counts as a controller failure): any of normal force >= 4 N, tilt >= 15 deg, rotor reserve exhausted (a rotor at its limit), base excursion limit exceeded, or the run aborting. These are safety and actuator limits, not tracking quality.
- TOLERANCE failure (reported separately, not used to claim a controller deficiency): path RMS, coverage, endpoint, contact fraction outside tolerance while all safety limits hold.
- PASS: acceptance v2 satisfied.
- A case qualifies as a credible N failure only if: (a) the plant and task are feasible (clean N passes; the same bias is handled by a controller with the true attitude, to be shown by the oracle or an unbiased-measurement run); (b) the bias magnitude is in a realistic estimator-error range (0.5 to 2 deg attitude; larger values are reported but not used as evidence); (c) it repeats across paths and noise seeds (so far 1 seed; 3 paths) and (d) it is on video. Status today: (a) clean pass observed; unbiased-measurement-equals-clean is by construction of the sensor model, not yet a separate run; (b) yes; (c) 3 paths, 1 seed (insufficient); (d) video pending (job 2594908).
- Cause (OBSERVED in trace, interpretation not yet proven by intervention): N places the pad from the measured attitude, so a pitch bias shifts the believed pad position by about 1.9 mm (x) and 4.7 mm (z) per degree; the wall-contact controller then over-indents (negative bias) or loses contact (positive bias). Drift is the same effect growing over time; contact-triggered error is the same effect appearing at touch, which is why a filter that was converged before contact lags.
- Open: attitude-drift and gyro-bias cases were swept but their causes have not been traced; the intervention test (oracle correction, 3 seeds) is running as job 2594877.

## 12. Success criterion for L (user decision, 25 Nov 2026)

The comparison is N vs D vs L, all three reported. **L must at least beat N** on the target failure (sensor bias and drift) under identical conditions, with paired differences and intervals. **Beating D is not required now**; if L also beats D that is a stronger result and is reported, but it is not the pass criterion. D (NMPC + bias-aware EKF, built 25 Nov 2026) is always reported alongside, including where D beats L, and no claim may omit it.

## 13. Oracle recoverability result P1 (job 2594877, 25 Nov 2026)

OBSERVED: for all six cases (line pitch -1, line pitch -2, circle pitch -1, line roll +3, line yaw +2, line held contact-triggered pitch -2 deg) the best correction found by the phase-constant search (79 evaluations per case, two-channel limits 0.5 N / 0.10 Nm) passed 0 of 3 seeds; zero correction fails each. Not shown: whether a time-varying correction or a larger limit would pass; a failed search is not proof of impossibility. Consequence: these cases have no recoverability witness for the two channels, so training L on them (R1, pitch -1) cannot be judged a fair test; same rule as audit addendum 3. Follow-up P1b (job 2595031): pitch -0.25, -0.5, -0.75 (line), -0.5 (circle), +0.5 (line), where the stiffness estimate says the 0.5 N limit may suffice.

## 14. Results of 25 Nov 2026 (afternoon)

- Video (OBSERVED, `Media_results/N_IMU_bias_failure_evidence/`, job 2594908; frames of clip00 clean and clip02 pitch -1 viewed, the other three clips not viewed): clean N holds tilt 1.9-2.4 deg and Fn 0.46-0.57 N through the trace; with a -1 deg attitude bias the body visibly tilts at contact (t = 6.2 s: tilt 12.2 deg, Fn 3.10 N; 8.7 s: 13.7 deg, 3.58 N) while the pad stays on the wall, and recovers to 0.1 deg after retreat. The failure is visible in the simulation.
- P1b (job 2595031, pitch bias, 3 seeds): line -0.25 deg: a correction exists (3/3 seeds pass; zero correction fails on rotor reserve); line -0.5, line -0.75, circle -0.5 and line +0.5: no passing correction found (0/3). So the two channels recover about 0.25 deg of pitch bias, not 0.5 (the stiffness estimate of 0.45 deg was too optimistic). Same search limits as P1.
- D_bias sweep (job 2595014, same 399 settings): hard failures N 141, D_tuned 111, D_bias 221. D_bias fixes 8 of N's 141 and newly breaks 88 (including velocity-bias and velocity-drift cases it has no state for, and 7/6/5 settings of pitch/roll/yaw bias). As implemented and tuned it is worse than N. Cause not yet investigated (implementation bug, bias observability, process-noise tuning, or the bias being absorbed by other states are all open). Not usable as the classical baseline yet.
- R1 training (pitch -1 deg, no recoverability witness per P1): the 3 base runs (300k steps) and the shaped run (283k at the time of check) end with 0/30 success in the last 30 episodes and mean |a| about 0.5-0.65 on both channels (the same constant-offset pattern as pilot 1). Interpreted as expected, not as evidence about learning in general. The evaluation jobs failed on a bug in my output line (KeyError 'seed'), not on the evaluation itself; to be fixed.

## 15. Two separate learned tracks (user request, 25 Nov 2026)

Both are scored on the same acceptance v2, the same bias/drift scenario panels and the same seeds, and each is reported next to N and D (section 12: criterion is to beat N).

### Track A: learned correction on top of NMPC (residual)
- What it is: N unchanged; the policy outputs d = (F_n, tau_pitch) added to the NMPC prediction (existing interface, zero action == N exactly). Safety stays with the NMPC.
- Reach (OBSERVED, oracle P1/P1b): two channels recover about 0.25 deg of pitch bias; -0.5 deg and beyond have no passing correction in this search. So Track A can only fix small pitch biases unless the interface is widened (needs your approval: larger limits, or a measurement-correction / attitude-offset channel, which attacks the cause identified in section 16 directly).
- Training: curriculum by required correction, starting at pitch -0.25 deg (the one case with a witness), then magnitude, sign, axis only if the oracle shows a fix, path; zero-initialised actor, critic burn-in, shaped/ordered reward with early-warning force and tilt terms, remaining-time input, smoothness term, 3 seeds per rung. Details: sections 5-8.

### Track B: fully learned controller (no NMPC in the loop)
- What it is: a policy maps observations (measured state, force, task reference, short history) directly to rotor speed commands and arm joint torques (the plant's 7 command channels), trained by RL in the same simulator. This is a different controller, not a correction, so it needs its own reward and safety handling.
- Literature (SNIPPET level only; no full text read): [Differential Shoulder Aerial Manipulator, PPO whole-body control](https://arxiv.org/pdf/2512.21085v1) reports centimetre-level position accuracy and pushing tasks; [RL end-to-end pose control of an omnidirectional MAV](https://arxiv.org/html/2312.05125v1), policy at 100 Hz outputting 12 rotor/arm commands; [RL adaptive impedance gains for aerial sliding](https://arxiv.org/pdf/2206.14122v1) (teacher-student with privileged information); [What matters in zero-shot sim-to-real quadrotor RL](https://arxiv.org/pdf/2412.11764) (read: action-difference smoothness, large batch, time in the critic). No paper found that tests attitude-estimator bias for an RL manipulator-contact policy.
- Reward (proposed): tracking terms for base position and pad path from the same task reference; contact term that rewards holding the pad gap near the 1 mm indentation reference (no force setpoint, per Plan); penalties for normal force above 2 N, tilt above 8 deg, rotor saturation, and for action magnitude and action differences (smoothness); terminal success/failure from acceptance v2 as in the residual track; remaining-time input.
- Observation and bias handling: the same biased measurements as N and D (identical sensor model); history of the last 16 observations (0.32 s) so the policy can infer a constant offset (RMA/SA-MDP motivation, not tested here); no privileged bias in the actor.
- Training: PPO with large batch (SimpleFlight recipe), then SAC as a check. A standalone policy cannot start at "zero correction == N", so start by imitation of N (behaviour cloning on N's clean-run state/action pairs, then PPO fine-tune with an anchor penalty to N's action) to avoid learning to fly from scratch; compare against scratch training on one scenario. Curriculum: clean line tracking in contact first (must reach N's clean pass rate before any bias is introduced), then small bias, then the section 16 range.
- Honest scope: from-scratch RL of a contact-rich aerial manipulator is much harder than the residual (the 50 Hz, 1.52 kg, 3-joint arm and soft-wall task has no reference RL solution here); expect this track to be slow, and its first gate is "matches N on the clean task", not "beats N on bias".
- Safety limit that applies to both: the policy is evaluated with the same actuator limits and the same one-period latency as N; no changes to physics, thresholds or references.

## 16. Why N fails under attitude bias: the math and what it supports (e25, job 2595368, 25 Nov 2026)

Setup: line path, N, one noise seed, `Code/scripts/am3_e25_bias_math.py`, results `Code/results/am3_rl/e25_bias_math.json`. Lever from base to pad in the world frame r = (0.22, 0, -0.16) m; wall stiffness k = 600 N/m; indentation reference 1 mm.

VERIFIED numerically (agreement within 1-3%):
1. A body-axis attitude bias b moves the believed pad position by delta = b x r (first order). For pitch -1 deg: x-offset +2.5 mm (computed from the believed and true states 2.51 mm, first-order 2.54 mm); +1 deg: -2.69 mm. About 2.5-2.7 mm per degree of pitch (r_z = -0.16 m), 0.5-1.4 mm for -0.25 and -0.5 deg.
2. Wall force equals contact stiffness times the true indentation: F = k(-g_true) in every case (pitch -1: 3.45 N measured, 3.42 N from k and the true gap; clean 0.54 vs 0.52).
3. Contact-force model error: at the same state and input, the NMPC's predicted contact force at the believed state differs from the true one by exactly k*dx (pitch -1: 1.50 N; -0.5: 0.79 N; -0.25: 0.42 N; roll +3 deg: 2.28 N). The predicted net base x-force error is small (-0.27 N at -1 deg) because a thrust-direction term of opposite sign (+1.23 N) offsets most of it.
4. The sign matches the outcomes: negative pitch bias -> believed pad further forward than the true one -> true indentation 5.7 mm at -1 deg (force 3.45 N, tilt 13 deg); positive bias -> believed pad short -> true gap -0.2 mm, force 0.14 N, contact marginal.
5. The channel limit follows: the force channel must cancel a believed-force error k*dx = 0.42 N at -0.25 deg and 0.79 N at -0.5 deg against a 0.5 N limit, which is exactly where the oracle (P1/P1b) stopped finding a correction (-0.25 passes, -0.5 does not).

NOT explained (open): the closed-loop equilibrium. At -1 deg the believed gap sits at about -8 mm against a -1 mm reference, i.e. N is not regulating the believed gap; the net modelled base x-force error (-0.27 N) is too small to give the 2.9 N excess over clean. So the observed over-press (3-4 N, tilt 13-15 deg, rotor at its lower limit) is not yet derived from the cost structure. Candidates not yet tested: the NMPC's trade-off between base-position and pad-position costs, the vertical pad error (delta_z = -b*r_x = about -3.8 mm at -1 deg), and rotor saturation preventing recovery. A split experiment (true attitude used only for the pad kinematics, or only for the thrust direction, in the predictor) would separate these.

Slam or over-press (OBSERVED): at -1 deg the pad touches at about 5 cm/s against the 2 cm/s task approach; force jumps to about 1 N in the first 40 ms, ramps to 3.6 N within 0.4 s, and stays at 3-4 N until the retreat. A small impact component followed by a sustained over-press; not a violent slam (peak 4 N).

Drift and contact-triggered error are the same mechanism with a time-varying b: drift makes delta grow linearly (forces grow, up to the 4 N limit); a contact-triggered error switches delta on at touch (the controller has just settled with delta = 0, so the force step is k*delta at once, and a filter that has converged before contact has no time to learn it). Gyro/velocity bias act through other paths and were not analysed here.

Consequence for the learned approaches:
- Track A (correction): the useful signal is the believed-contact-force error k*b*r. It is bounded by the 0.5 N limit, so only |b| below about 0.3 deg pitch is recoverable. A measurement-side correction (estimating b or delta directly) is the structurally right target; needs your approval since it changes the interface.
- Track B (learned controller): has no model to carry the wrong delta, so it can in principle infer b from history, but it must first match N on the clean task.

## 17. D is excluded from the results (user decision, 25 Nov 2026)

The user does not want D in the results ("something is broken in it"). Supersedes the "N vs D vs L" reporting rule in section 12: results are N vs L. The criterion stays: L must at least beat N under identical conditions with paired differences and intervals. D_tuned and D_bias runs (e23 sweeps) stay in `Code/results/am3_rl/` as records, are not used as baselines, and are not reported. Open fact for the record: D_bias as built is worse than N (221 vs 141 hard failures); the cause was not investigated, so it is not known whether D (classical correction) is broken or only the bias extension.

## 18. Why the policies do not learn (e26, job 2595756, 25 Nov 2026)

Data: `Code/results/am3_rl/e26_grid.json` (constant-action return grid, 7x7 actions, 4 scenarios, ordered reward, whole episode held at the same action) and the critic check on r1_B_s0, r1_B_s1, r1_V1_shaped (`ocrl_e26_2595756.log`; the check crashed on the fixed-entropy checkpoint, a bug in my diagnostic, fixed afterwards, not rerun).

OBSERVED, reward grid:
- The return is a cliff, not a slope. Pass cells score about +0.3 to +0.9; failing cells score -10 to -19 (terminal -1 plus the ordered failure cost of about 7 x remaining time / 20 s). The per-step costs over a whole episode sum to 0.1-1.3. Inside the failing region the return varies by 1-2 over the whole action grid (pitch -1: best -11.1 at a = (-0.5, +0.25) vs zero -11.6); larger actions are worse (-13 to -19).
- Clean scenario: zero action is the best cell (+0.9); 20/49 cells pass. Pitch -0.25: zero fails (-10.2, rotor reserve exhausted); 13/49 cells pass, a narrow basin around a_F = -0.25 to -0.5 (correction -0.125 to -0.25 N); best +0.4 at (-0.25, 0). Pitch -0.5 and -1: 0/49 cells pass, flat plateau.
- At zero action in the pitch -0.25 scenario the summed cost components are small (base 0.17, pad 0.35, force 0.00, tilt 0.00): the failing criterion (rotor reserve) is not a cost term, so nothing in the dense reward points from the failing region toward the passing basin.
OBSERVED, critic check (pitch -1 policies): the critic's range over the whole 21x21 action grid at a state is 0.01-0.11 against state values of -1 to -9; the gradient dQ/da at zero is 1e-3 to 2e-2; the actors have saturated means (|mean| up to 0.99) with std 0.06-0.5; the entropy coefficient fell to 3e-5 to 8e-5.
INTERPRETATION (not yet tested by an intervention):
1. The critic does not see the effect of the action. Exploration noise is i.i.d. per step (std 0.2) while only a persistent offset changes the outcome (the correction is held over the horizon and rate-limited); averaged over 800 steps the noise has almost no effect on the result, so the data carry almost no signal about action -> return.
2. With a flat critic, the actor update is gradient noise; Adam rescales it to full-size steps, the mean random-walks to the tanh edge (|a| 0.5-0.9), and the vanished entropy coefficient removes exploration. This matches the constant saturated offset in every run, which is worse than zero action by the grid (-11.2 to -13 vs -10.6 at pitch -0.5, -1).
3. Even with a good critic, the reward has no slope toward the basin (cliff, no rotor-reserve term).
Not yet shown: that fixing these makes the policy learn; R1b (pitch -0.25, jobs 2595712/14/16) is running with the unchanged setup (seed 0 at 55k steps: last-40 success 0.5, |a| 0.45/0.57, too early to read).

Proposed single-change experiments on the pitch -0.25 scenario (to run after R1b reports, each against the base):
E1. Persistent exploration: episode-constant offset noise or gSDE (SB3 `use_sde`), so that the return correlates with the offset.
E2. Add a rotor-reserve margin cost (and a peak-force-vs-reference term), then re-run the grid and check that G rises from zero toward the basin before training; relax the failure cost rate to 2.5 and re-check reward order.
E3. Entropy: fixed coefficient or a floor, plus a lower actor learning rate.
Order: E2 (cheap, checked by grid before training) -> E1 -> E3.

## 19. Reward fix E2 and the first test of persistent exploration (25 Nov 2026)

E2 (reward mode `ordered2`: rotor-margin cost, soft below 0.8 N rising to 1 at the acceptance limit 0.3 N; failure cost rate 2.5; the old `ordered` mode is unchanged) was checked with the same constant-action grid (job 2595871, `e26_grid_ordered2.json`). OBSERVED: failing cells now score -5 to -6 instead of -10 to -12 (the failure cost no longer swamps the rest); pass sets unchanged (clean 20/49, pitch -0.25: 13/49, -0.5 and -1: 0/49); zero action is still the best clean cell (+0.9). The rotor-margin term itself sums to only 0.04 over a whole episode at zero action (pitch -0.25), 0.14 at -0.5, 0.24 at -1: it adds a weak slope (zero -4.6, a_F = +0.5: -5.5 on pitch -0.25) but no real gradient toward the basin, which sits one grid cell (a_F = -0.25, i.e. -0.125 N) from zero action. So the reward alone does not make the basin findable by small exploration; per section 18 this points to persistent exploration (E1).
E1 implemented in `scripts/am3_train.py` (`--persist-noise SIGMA`): an episode-constant offset is added to the action (SB3 stores the noisy action in the replay buffer, checked in the library source). Runs on the pitch -0.25 line scenario, reward `ordered2`, zero-initialised actor, critic burn-in, lr 1e-4: control without persistent noise (r1c_ctrl_s0/s1, jobs 2595982/84) and E1 with sigma 0.3 (r1c_E1_s0/s1/s2, jobs 2595986/88/90); the unchanged-setup baseline r1b_B_s0/s1/s2 (reward `ordered`, jobs 2595712/14/16) is still running or queued. No results yet.

## 20. First working learned correction: cloned actor (26 Nov 2026)

**Status: experimentally observed on one bias family; not yet a validated result.**

### 20.1 What was run
- R1b/R1c/R1d SAC runs (pitch −0.25° line; ordered/ordered2; persistent exploration E1; clean + biased 50/50 pool), 10-seed evaluation `ev10_*` (`scripts/turing/r1c_eval10.sbatch`, `OCRL_NSEEDS=10`). Two policies passed the biased task 10/10 (N: 0/10, rotor reserve) but **failed the clean task** (`r1c_ctrl_s1`, `r1c_E1_s2`). On the mixed pool all five runs failed the clean task (`r1d_*`); persistent noise (E1) gave no gain (1/3 vs control 2/2 partial).
- `scripts/am3_e27_action_check.py`: SAC policies apply nearly the same mean correction in clean and biased runs (`r1d_ctrl_s0`: (−0.085, 0.018) vs (−0.118, 0.010) in action units); the clean run then chatters off the wall (30 contact losses). The observation already contains measured − predicted force and its history, so the information is available; SAC did not find it.
- `scripts/am3_e28_imitate.py` (job 2598443): rollouts on the clean/biased pool, label = (0, 0) for clean and (−0.375, 0) for pitch −0.25° (a_F inside the passing basin of the constant-action grid), executed action = label + episode-constant noise N(0, 0.1), 48 rollouts, actor regression to MSE ≈ 1e-6 → `results/am3_rl/bc_s0/ckpt/model.zip`. The label uses the scenario identity at training time only (privileged teacher); the policy sees the normal 65-d observation.

### 20.2 Results
- 10 noise seeds + clean run (`ev10_bc_s0`): biased 10/10, clean pass. N: 0/10 biased (rotor reserve), clean pass.
- Generalisation (`gen_N`, `gen_bc`, 5 seeds + clean each; trained only on line, pitch −0.25°):

| Scenario | N | clone |
|---|---|---|
| pitch −0.10, −0.15, +0.10; circle −0.25 | 5/5 | 5/5 |
| pitch −0.25 line | 0/5 | 5/5 |
| pitch −0.35 line | 0/5 | 5/5 |
| pitch +0.25 line | 0/5 | 0/5 |
| clean (all 7) | pass | pass |

- Video: `Media_results/BC_correction_vs_N/{N_bias_pitch_m0.25,L_bias_pitch_m0.25,L_clean}.mp4` (+ `*_info.json`). Frames at t = 8 s viewed: N bias Fn 1.42 N, tilt 5.5°, pad error 3.5 mm; L bias 0.93 N, 3.5°, 1.6 mm; L clean 0.56 N, 2.1°, 0.4 mm. Only the t = 8 s frame of each clip was viewed; full clips not watched. The N rotor-reserve failure is a thrust-margin effect that a single frame does not show.

### 20.3 Limits and caveats (honest list)
- Not RL: supervised clone with privileged labels; SAC from zero init and a mixed pool did not reach the same policy. Label choice (−0.375) came from the constant-action grid on this scenario.
- One sign and one path in training; +0.25° unsolved by both controllers; −0.35° passing exceeds the oracle-reach estimate (~0.25°) and is unexplained.
- Paired evaluation uses 5–10 noise seeds, which barely vary results (outcomes are 0/n or n/n); no interval beyond that.
- Multi-clip montage crashed silently after the first clip (cause not found); clips recorded as separate jobs.

### 20.4 Next
- Train on a wider bias family (both signs, magnitudes, paths, roll/yaw, drift) with labels from the oracle correction per case; test held-out cases; then check whether SAC fine-tuning from the clone is stable.
- Watch full clips; add a failing-case clip (+0.25°) for the record.
