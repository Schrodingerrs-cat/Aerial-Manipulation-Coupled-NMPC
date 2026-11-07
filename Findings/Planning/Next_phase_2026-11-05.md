# Next phase: observer and learned model correction

Planning handoff, 5 November 2026. Read with [Plan.md](../../Plan.md); this supplements its stage 8 and records the requested parallel SAC/PPO experiments. Implementation and training have not been performed by this planning change. Turing is available according to the user; its scheduler, allocations and environment still need inspection before job submission.

## Objective and scope

Determine when learned prediction correction improves on nominal NMPC and a competent disturbance observer. Keep the direct hand-contact trajectory task: fixed base-position reference, moving arm, sustained contact, safe acquisition/release. No probe-orientation target or precision force setpoint. Report the change from the original proposal explicitly.

Primary controllers are N, D (augmented error-state EKF correction), L-SAC and L-PPO. B/N establishes the nominal foundation; Nd remains the separate coupling-model ablation. Learning controls the prediction correction, while NMPC generates actuator commands.

The user wants meaningful freedom to learn, not artificially weak residuals. Treat correction amplitude, slew limits, network size, history and training domain as tunable design choices. Preserve actual physical limits and matched comparisons. Do not assume the current numerical correction limits are justified. Extensions beyond the proposal are allowed as separately named experiments when diagnostics identify a bottleneck; retain the original two-channel comparison alongside them.

## Starting evidence and immediate issues

The 30 October status reports nominal N at 29/30, with an infeasible free-arm case, unresolved production-step/contact validation, and missed-deadline failures. Later edits are not covered by freeze v2. Existing D/L results predate the audit. Preserve these historical results; do not call them current validation.

Code to extend rather than rebuild:

| File under Code/ | Role / audit target |
|---|---|
| ocrl/am3_pred.py, am3_nmpc.py | Coupled predictor, correction map, bounds and solver |
| ocrl/am3_ctrl_n.py, am3_ctrl_corr.py | N and common correction wrapper; actual applied-command history |
| ocrl/am3_ekf.py | Existing 24-dimensional error covariance EKF |
| ocrl/am3_episode.py, am3_rl.py | Shared execution, sensors, training/evaluation parity |
| ocrl/am3_mismatch.py | Scenario families and sampling |
| scripts/am3_ekf_tune.py, am3_train_sac.py | Observer tuning and existing SAC training |

Static inspection identifies issues to resolve before large training runs:

- Training uses a separate StepEpisode loop, with different deadline and stopping behavior from Episode. Unify execution or demonstrate parity, including reset, recovery, done, truncation and missed commands. Both currently need explicit review of extra actions at done.
- Audit the command timeline through CorrectedNMPC.u_old, EKF.u_prev, controller pending commands and actual application. Propagate using the input that acted during the measurement interval, including dropped/deferred commands; do not infer it from the last requested command.
- EKF covariance uses a first-order transition while the mean uses the integrated model. Validate discrete Jacobians, attitude tangent frames at prediction/update, force innovation and covariance reset against the actual discrete propagation.
- The EKF suppresses its force correction before contact, while L can output one. The predictor injects that channel without a contact gate. Audit and declare this asymmetry; do not attribute resulting differences automatically to learning.
- Current observations omit explicit joint positions and previous actuator commands despite the plan's intended contract. Add the shared measured state/history needed to distinguish configurations and latent mismatch; version the schema.
- Current reward has a positive per-step survival term and clips tracking penalties. Check for prolonged recovery/stalling and acceptance-violating policies. Success must use the common evaluator, not merely phase == done.
- Default 900 training steps at 20 ms cover only 18 seconds, versus a 40-second episode allowance. Establish complete-task durations before setting rollout limits.
- gamma=0.98 at 50 Hz gives roughly a one-second discount horizon. For sparse completion rewards, select gamma using task duration (candidate gamma=exp(-0.02/Tdiscount), Tdiscount around 20–40 s), then validate credit assignment. More compute does not fix a negligible terminal signal.
- Timing around controller.compute alone misses policy inference outside it and other cycle work. Measure the full sensing/estimation/reference/inference/solve/command path consistently.

## Work packages and dependencies

| Package | Implementation | Exit evidence |
|---|---|---|
| A: current nominal foundation | Resolve production-step/contact checks, free-arm feasibility and train/eval execution parity; record current model/config/source hashes; reconcile B/N media requirements | Frozen nominal candidate with fresh feasible gate, preserved previous gate, failure/timing disclosure |
| B: shared correction interface | Explicit correction map, timestamped measurements/applied inputs, common amplitude/slew handling, reset and diagnostics | Zero provider and zero-action environment reproduce N within declared numerical tolerance, including failures/delays |
| C: classical correction | Repair/tune existing EKF; discrete transition and measurement checks; no hidden plant parameters | Synthetic identifiable disturbance recovery, nominal no-harm results, covariance/innovation diagnostics and matched mismatch runs |
| D: RL environment and training | One observation/reward/termination contract; SAC and PPO; configurable curriculum and cluster launcher | Complete episodes, deterministic replay checks, short learning pilots and checkpoint resume |
| E: parallel experiments | Factorial training, authority diagnostics, seed replication, frozen validation selection | Learning curves and task metrics for all cells, including non-learning outcomes |
| F: final evaluation | Fresh held-out scenarios, matched N/D/L runs, timing/delayed actuation, recordings | Reproducible tables, uncertainty, raw logs and conclusions by mismatch family |

B–D software work can proceed while A closes, but production training must use a validated frozen environment. Functional simulation research may proceed with explicitly declared non-real-time execution; deadline compliance remains a separate gate for real-time claims. Do not use D/L to conceal unresolved nominal instability.

## Correction authority and observer

Keep the primary contract d=(Fhat_n, tauhat_pitch), tau_d=[J_C^T n, E_pitch]d. Corrections are signed model residuals, not necessarily positive physical contact forces. The nominal physical contact law remains unilateral. Inject once into the predictor; never add a hidden plant force or motor residual.

Current limits are +/-0.5 N and +/-0.10 Nm, with per-cycle changes of 0.25 N and 0.05 Nm. These are starting points, not a permanent restriction. Expose limits in configuration with physical units; express slew in units/second. Run a common authority sweep for D/L from existing limits through wider values selected from measured prediction residuals and feasible closed-loop trials. Log saturation fraction, requested/applied correction, correction slew, solver feasibility and actual physical violations. Avoid allowing an unrestricted misleading predictor solely to obtain high reward.

Estimate the representational limit before judging either corrector. On diagnostic trajectories, compute bounded best-fit corrections using a scaled acceleration or one-step state-error metric, not an unweighted mixture of force and torque. Report remaining residual by direction/state and saturation. This privileged oracle is diagnostic only, never an input to a deployed policy or the EKF.

For D, use the 23 stored / 22 tangent physical states plus two correction states, consistent multiplicative attitude error, timestamp-aligned applied commands, process noise and declared sensor covariance. Tune disturbance process noise and initial covariance on development/validation data with a recorded budget. Test constant, slowly changing, sudden and contact-dependent disturbances. Include noisy zero-mismatch trials to detect observer overreaction. Do not demand recovery of a unique physical disturbance where the channels are unobservable or ambiguous.

Resolve whether Fhat_n is an effective generalized residual or a literal force-sensor residual. The existing force observation F_model+Fhat_n assumes the latter; payload/propulsion errors do not necessarily appear in that sensor. Validate this measurement model, with a dynamics-only measurement-update ablation if needed. Share state input quality with N/L: an EKF state estimate must not silently improve D's NMPC input alone.

## Learning experiments on Turing

PPO is the on-policy branch; SAC is the off-policy branch with replay. Parallel policies are independent training experiments, not an ensemble commanding the same robot. Both receive the same observations, action interpretation, task and physical limits.

Run the complete 2 x 2 x 2 design:

| Factor | Values |
|---|---|
| Algorithm | SAC, PPO |
| Reward | Shaped task reward, sparse terminal task reward |
| Sampling | Full training distribution from start, staged curriculum |

Start with three independent training seeds per cell (24 jobs), then expand every cell to five seeds for the main comparison (40 jobs total). Use equal environment-transition budgets across cells; report wall time, CPU/GPU hours and tuning cost separately. Pilot throughput before fixing the final budget: candidate 100k-step smoke runs followed by 1–3M steps/run, extended uniformly where learning curves justify it. These are planning estimates, not evidence of sufficient training. No final claim based on one seed or the best checkpoint selected using test performance.

Use the same policy input and initial comparable MLP capacity (e.g. two 128-unit layers), but allow a balanced validation search over larger networks, history length, optimizer settings and exploration. SAC replay/update ratios and PPO rollout/minibatch lengths are algorithm-specific; equalize search resources, not irrelevant hyperparameters. PPO uses fresh rollout data; never train it from SAC's stale replay. Keep SAC replay curriculum stage labels and document retention/sampling to prevent old easy data dominating later stages.

Reward design:

- Sparse: zero ordinary-step task reward; terminal +1 for complete evaluator-valid task and -1 for task failure or task deadline expiry. A training infrastructure cutoff is truncation with correct bootstrapping, not success or automatically a physical failure. No dense penalties in the strict sparse cell. Shared abort/physical constraints still apply. SAC's entropy objective is separate from the environment reward and must be logged.
- Shaped: terminal outcome plus time-integrated normalized costs for base error, timed tangential tracking, contact loss during required-contact phases, excessive force/impact, physical limit violations, and modest correction effort/slew. Use configured scales and log each component. No unconditional survival bonus, orientation target or force-target error. Do not let residual regularization dominate task improvement. This reward intentionally expresses additional performance preferences; do not claim identical optimal policies to sparse reward.
- Test reward counterexamples: hover forever, trace while detached, stall in recovery, skip part of the path, reach done with excessive drift, and exploit early termination. Evaluate using independent task metrics, never raw return across reward variants.

Curriculum stages: nominal hover/arm motion and short gentle acquisition; short straight contact paths with mild single-family mismatch; longer paths/curves/reversals and wider single-family mismatch; full episodes with mixed mismatch, sensor noise and delay variation. Include approaches/releases in final-stage training, not only resets already in contact. Physically settle any intermediate-state resets.

Use increasing scenario support, retaining about 20% earlier-stage tasks. Keep reward definitions fixed within a reward branch so replay semantics remain consistent. Candidate progression rule: at least 80% complete success over a fixed 50-episode development panel at two consecutive checks. Freeze this rule after pilots. Reserve validation and held-out sets from curriculum promotion. If sparse learning stalls, report it and inspect signal/authority; do not silently give that cell dense rewards. Final evaluation always uses the same full task distribution.

Cluster implementation: inspect Turing's actual scheduler/module/container requirements, then create job arrays keyed by algorithm/reward/curriculum/seed/config hash. Benchmark CPU simulation/solver throughput before requesting GPUs; the small policy may not be the bottleneck. Allocate cores per MuJoCo/acados worker, cap BLAS/Torch threads, and avoid oversubscription. Give each worker isolated generated solver/build directories or prebuild immutable artifacts to avoid concurrent acados generation races. Do not share mutable solver objects between workers.

Save model, optimizer, normalization, RNG states, curriculum state, step counters and SAC replay for resumable training. Log all sampled scenario IDs, seed streams, versions and hashes. Checkpoint to persistent storage before scheduler limits; temporary node storage is not the only copy. Verify a short interrupted/resumed run before launching the array. Cluster partition/account/resource quantities remain deployment configuration, not invented defaults.

## Experiments answering the proposal

Separate mismatch structure from speed. The current family labels do not establish a clean 2 x 2 scientific taxonomy. Contact with fixed unknown stiffness is parametric uncertainty producing a fast transient; it is not automatically non-parametric.

Use nominal controls; static/slow payload or inertia mismatch; sudden parameter changes with physically consistent event handling; smooth unmodeled state-dependent contact/friction; and rapid impact/breakaway/reversal. Add an unpredictable external impulse/step control case: no controller can reliably anticipate an event with no predictive information. Avoid spawning a mass in motion without accounting for momentum and calling it a physical payload pickup.

Assess anticipation with varied approach speeds/gaps, randomized contact time and measured geometric cues. Plot correction, input, force, base/path error and solver behavior around contact onset. Include a policy cue/history ablation and a simple preview-aware classical contact-model correction where feasible. Nominal NMPC already predicts contact; comparing against an EKF does not establish that all classical methods are reactive or inadequate.

The primary correction is constant over the horizon. That limits event-timed prediction and can create fictitious precontact force. First characterize it under matched D/L semantics. If this limits performance, add a named extension using a shared predicted-contact gate or state-conditioned correction across horizon stages. Give D a corresponding model/gate and retain the original comparison. This changes the predictor contract and needs fresh parity/solver/timing validation.

If oracle diagnostics show the two-channel span is inadequate, allow a secondary expanded physically mapped correction (for example tangential force channels). Run D and L with the same expanded authority and report it separately. Do not expand only L and attribute the improvement solely to learning. An optional D-plus-learned-residual hybrid is also secondary, with the same total correction budget; it must not replace the required standalone D and L results.

Freeze development, validation, in-distribution held-out and out-of-distribution lists before final selection. The previously viewed nominal held-out set is now a regression set, not fresh evidence for newly tuned methods. Match initial conditions, trajectories, disturbance realizations and time-indexed sensor noise across controllers. Include mixed mismatch only after single-family diagnosis.

Report completion/joint success first, then base/path RMS and maxima, contact duration/loss, force peak/impulse, actuator reserve, solver failures/slacks and full-cycle timing. Include failed runs and failure time/cause; successful-only errors are secondary. Report paired controller differences with uncertainty across independent scenario and training seeds, rather than treating time samples as independent replicates. Assess whether gains are practically meaningful under tolerances, not just statistically nonzero.

## Admittance decision

Do not add admittance to the primary N/D/L experiment initially. It maps measured force into a changed motion reference, whereas this study compares prediction corrections. It could help if common acquisition/recovery is too stiff or contact forces are excessive, but that needs measured evidence.

If those diagnostics justify it, add a shared bounded normal-reference compliance layer, retaining the fixed base reference and tangential path objective. Document its dynamics, displacement/velocity limits, force sensing and interaction with NMPC; validate stiff-contact/noise/delay stability. Apply it to N/D/L and run with/without comparisons. No new precision force-setpoint task. It is an engineering upgrade only if contact outcomes improve without unacceptable tracking loss or masking model-correction differences.

## Completion and implementation-agent first assignment

First deliver A–C plus the common environment smoke checks: current-code inventory, a new freeze manifest, correction/command timeline, parity tests, justified authority sweep, and a small N/D comparison by mismatch family. Build the PPO/SAC experiment launcher and curriculum configuration against that same environment; launch the 24-job pilot only after these checks pass. Then freeze final budgets and expand to the full seeded experiment.

Final deliverables: executable configs/launch commands, checkpoints and training curves for all eight cells, EKF tuning evidence, fresh held-out N/D/SAC/PPO tables, diagnostic ablations, timing results, synchronized recordings including failures, and a report stating where classical correction suffices, where learning helps, and where neither can compensate the available channels. Negative results are valid. Do not promise RL superiority.

Method references: [SAC paper](https://arxiv.org/abs/1801.01290), [SAC algorithm documentation](https://spinningup.openai.com/en/latest/algorithms/sac.html), [PPO algorithm documentation](https://spinningup.openai.com/en/latest/algorithms/ppo.html), and [admittance dynamics and stability study](https://journals.sagepub.com/doi/10.1177/0278364918768950). These support method distinctions; the experimental choices above are project-specific proposals.
