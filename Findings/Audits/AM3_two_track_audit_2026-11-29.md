# Audit of the two-track implementation (29 Nov 2026)

Scope read line by line: `ocrl/am3_ctrl_learned.py`, `am3_ctrl_bias.py`, `am3_eval.py` (`passes`), `am3_task.py`, `am3_plant.apply_mismatch`, `scripts/am3_{c1_dagger,c2_eval,c3_bias_student,c4_eval,b1_bias,b3_eval,g1_grid,run}.py`, acceptance v2. Plus grids (arm 56 cells x N,C; bias 110 cells x N,teacher,NB,CB) and targeted checks (e32 frame, e33 N diagnostic).
NOT audited line by line: acados formulation/weights (`am3_nmpc.py`), EKF/D code, older RL env/reward (`am3_rl.CorrectionEnv`), MuJoCo model/physics config.

## Findings (confirmed unless stated)
| # | Severity | Finding | Evidence | Action |
|---|---|---|---|---|
| 1 | High | Learned controllers do not generalise outside the training distribution. Arm grid: C 46/56 vs N 54/56; every cell where C fails and N passes is outside C's training range (osc amplitude 0.08 > 0.07, half-period 0.3 < 0.4 s, loop scale 2.0 > 1.5); failures are catastrophic (28-148 mm base error). Bias grid: bias student fails at -4 deg (beyond trained +-3), 100/110; estimator NB 89/110 | g1_arm.json, g1_bias.json | Claim "follows any arm trajectory" withdrawn. Widen training ranges if required |
| 2 | High | Free-arm waypoint frame: `free_waypoints(kind, gap0=0.06)` is called without the scenario gap0 in every harness (am3_run.run, c1, c2, c3, g1, check_eval). Hypothesis that this explains N's free-arm failure was tested and REJECTED: in the scenario's own frame N fails 3 of 6 free-arm scenarios at larger start gaps (dev_07, dev_15, heldout2_07: 135-139 mm, 36-40 deg); default frame: N fails 1 of 6 (heldout2_07). C passes all 12 runs. N diagnostic (dev_07, own frame): 0 solver failures/fallbacks; base error is 0.1-0.2 mm until t=5.6 s then diverges to 135 mm at 6.2 s with soft-constraint slack up to 7.2 | e32/e33 logs | N's gate pass rate on free-arm depends on the frame; cause (which soft constraint) not identified; feasibility of the motion for the constraint set not established. "N failure" there is NOT claimed as a controller deficiency |
| 3 | High | Test set changed silently between bias-student evaluations: adding the `--boost` loop consumed random numbers even when boost=0, so the 120-scenario set differed (N 4 vs 9). Caught by the N baseline | c4_eval6 vs c4_eval5 | Fixed (no draw when boost 0). c3_v6 re-evaluated on the original stream: 117/120 (N 9, teacher 119) |
| 4 | Medium | Evaluator `solver` criterion is `failures == 0 or fallback == 0` (fails only if both nonzero) and is vacuous for learned controllers (no solver) | `am3_eval.passes` | Documented; not changed (frozen evaluator) |
| 5 | Medium | Learned controllers are not checked against N's soft constraints (operational joint ranges, elbow clearance z_clear, qd_max); `passes` has no such criterion. Whether C violates them is NOT verified | `am3_nmpc.LIM`, `am3_eval.passes` | Open: add a constraint-violation audit |
| 6 | Medium | Track B "estimation error" in logs is in-contact only (`c.err` appended when task.contact); pre-contact errors of 1-3.4 deg were hidden until the per-phase diagnostic | `ocrl/am3_ctrl_bias.py` | Per-phase trace added; reporting rule: quote pass rates, not the in-contact error |
| 7 | Medium | "Held-out" means unseen draws from the training generator (same gap0/dyz ranges, path families, noise model), not distribution shift | scen() in c1/c3/b1 | Grids added; remaining shifts (mismatch, noise level, latency) untested |
| 8 | Medium | DAgger reuses ~190 teacher-passing scenario geometries every round with new noise seeds only | c1/c3 trainers | Limits diversity; open |
| 9 | Medium | Every working learned policy is supervised (imitation / privileged labels). RL fine-tuning from the clone was unstable (8/10, 10/10, 4/10); no RL result exists | R1-R1d, ft_* | Stated in all summaries |
| 10 | Low | Older scripts (b1_bias, b3_eval) use `Pool.map` without timeouts; one hang cost 38 min in c3_v1 | c3_v1 | Timeout/pool rebuild only in c3 and g1 |
| 11 | Low | Checkpoint selection for c3_v6 uses the dev list; final evaluation uses heldout2+val and fresh random biased scenarios | c5_select | Acceptable; noted |
| 12 | Low | Effective sample size is the number of scenarios, not noise seeds (noise barely changes outcomes: 0/10 or 10/10) | ev10_* | Quote scenario counts |
| 13 | Low | Comparison budget: N takes ~32 ms/cycle (not real time) vs microseconds for C; all results are offline simulation with identical one-period latency | timing study | Stated |

## Bugs found in my own code during the work (fixed)
1. Feature normalisation could blow up on features that never varied in training (std floor 1e-6): floor 1e-3 + clip +-10.
2. Labels taken from failed expert solves (fallback command): dropped.
3. Learner output not clipped to actuator bounds: clipped.
4. Free-arm setup patches module state (`TASK['hover_s']`, `E.Task`): one process per episode.
5. Bias-student scenarios converted every free-arm scenario to a line (clean free-arm lost): only biased ones converted (c3_v3 -> c3_v4).
6. Worker hang with no timeout: per-episode timeout, pool rebuilt per call.
7. Random-stream change (finding 3).
8. Weight decay 1e-4 carried from the estimator into the controller (underfit): 0.

## Claims withdrawn or corrected
- "Roll/yaw unobservable from the force sensor": drawn from an estimator without attitude features. With attitude features roll is partly learnable (0.43 vs 0.80 deg); yaw not (no heading reference).
- "Remaining Track B failures are pre-contact bias": the pre-contact errors were real, but adding the measured attitude fixed them (42/42).
- "C passes where N fails (free arm)": true for the recorded scenario and frames, but N's failure there is a frame/constraint-dependent N fragility, not shown to be a deficiency.
- "C follows any arm trajectory": false outside the training range.
