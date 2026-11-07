# Impact of the controller-failure definition (CLAUDE.md, 2026-11-05) on the learned-correction work

Plan.md is unchanged. What changes is what may be called an N failure and therefore what L is trained and judged on.

## What the old setup assumed
- The 300-scenario training pool (60 per mismatch family) was used as-is. N passed 35/60 of a sample; every N failure was treated as something L might fix.
- Not established for any of them: reproducibility over noise seeds, that the mismatch-free run passes (not an implementation/basic-flight problem), that no actuator limit is hit (feasibility), or the cause. Payload fails 0/12 with aborts (no contact, recovery timeout, failsafe tilt) and is the clearest unvalidated case.
- Disturbance families (40% of the pool) are already passed by N: nothing for L to fix there; they are retention data only.
- Mismatch ranges are modest (payload 30-100 g on 1.52 kg, k x0.6-1.6, c x0.5-2, mu x0.5-2, kf +-10%, motor lag x0.7-1.4, disturbances 0.1-0.5 N): no 10x scaling, so they pass the "realistic" test. The curriculum only scales them down.

## New pipeline (each step a gate)
1. Failure validation of N (`scripts/am3_failure_validate.py`, Turing job 2473285): per scenario 3 noise seeds + a mismatch-free run -> class pass / implementation / limit / marginal / candidate. Observed behaviour only.
2. Attribution for candidates: run D (EKF) on the same scenarios, same budget; check where a constant two-channel correction (oracle best fit, diagnostic only) could remove the residual. Candidates that D fixes are "conventional method resolves it", not an L justification.
3. Training pool v2 = candidates not fixed by D (+ N-pass scenarios as retention so L must not degrade N). Excluded classes are listed in the pool file with their reason.
4. Retrain L (SAC/PPO x sparse/shaped x curriculum) on pool v2 (`am3_train.py --pool`), then evaluate N vs D vs L on a held-out set built the same way. Report paired differences; if L gives no advantage over N/D, say so.
5. Any L gain must be explained (does the correction track a prediction error N cannot represent?), per CLAUDE.md section on learned NMPC.

## Jobs
- Cancelled (checkpoints kept, resumable): SAC sparse c0 s0-s2, c1 s0, c1 s2 (~0-3% success after ~0.8M steps, trained on the unvalidated pool, no sign of learning).
- Left running: PPO shaped c1 s2 (learning, 25% at stage 1). Provisional: not evidence of anything until evaluated on the validated held-out set.
- 18 array tasks (4-22) never trained: their workers crashed at the first reset on gpu-4-* / gpu-6-* nodes (cause not yet found; tasks that ran were on gpu-3-01, gpu-5-23/24). Will resubmit on pool v2 after restricting nodes or finding the cause.

## Status 2026-11-06
Steps 1-4 are implemented and submitted (see turing_log.md). Step 1 result: no scenario is an implementation failure; payload 0/60 N passes (21 candidate, 39 'limit'), contact 22/60 pass, propulsion 30/60 pass. Step 2: D resolves 20 of the 127 candidate/limit scenarios: propulsion 12, contact 8, payload 0 of 60. Step 4 test list is fresh (seed 66) and N/D/L are evaluated on it with N-defined failure and retention sets, paired differences with bootstrap intervals (`scripts/am3_report.py`).
Open: (a) why N fails on payload (not diagnosed; 'limit' cause vs consequence), (b) D tuning (EKF NIS ~3 vs ~23) means D's 20 resolutions are a lower bound on what a tuned observer fixes, (c) hypothesis-vs-observed labelling in the final report.

## Status 2026-11-06 evening
Payload: N fails by drifting in hover/position before contact, with no saturation before the drift; no constant two-channel correction passes it (0/12 x 49). Payload is therefore an observed N failure (reproducible, mismatch-free run passes) that is outside the correction span as defined; whether it is due to the vertical weight component is a hypothesis. It cannot count towards learned-correction benefit with the current channels. The pool is now filtered by an oracle representability gate (pool v3). If few targets survive, the honest result is that two-channel learned correction has little room beyond D on this task.
