# Turing activity log

Rule (user, 2026-11-05): all processing on Turing compute nodes (account fyuan3), nothing heavy locally or on the login node; stay inside `~/project_OCRL`, never touch other repos/envs there. Code is edited locally and synced with `rsync` of `Code/{ocrl,scripts,config}`.

## Everything created on Turing (the only things touched)
- `~/project_OCRL/` (copy of this repo; synced from local), conda env `ocrl` (new, Python 3.10), `~/mkenv.sh`, `~/ocrl_env_build.log`, `~/torch_cuda.log`, `/tmp/req_ajshah1.txt`.
- Not touched: `p1_splatgym`, `p1-splatgym` env, `Action_Space`, `isaac`, `glu_env`, every other home directory and conda env.
- Early on I ran two ~10 s smoke checks on the login node (before this rule); nothing heavy.

## Jobs
| Job | What | Result |
|---|---|---|
| 2470069 | throughput benchmark (SAC/PPO 25k steps, `--device cuda`) | cancelled: log showed torch `2.5.1+cpu`, CUDA absent (pip had skipped the cu121 install) |
| 2470113 | `fix_torch.sbatch` with `--no-deps` | failed: nvidia runtime wheels missing (libcudart). torch in env is now broken until the next job |
| 2470131 | `fix_torch.sbatch` without `--no-deps` | OK: torch 2.5.1+cu121, CUDA available, V100 matmul ok |
| 2470154 | `bench.sbatch` (SAC and PPO, 25k steps each, cuda, 5 workers, V100 on gpu-3-01) | COMPLETED 19 min: SAC 585 s, PPO 553 s per 25,000 steps (about 43-45 steps/s); log `Code/ocrl_bench_2470154.log` on Turing |
| 2470155 | `pool_pass.sbatch` (N pass rate on 60 pool scenarios, CPU node gpu-5-26, no GPU requested) | COMPLETED 4 min: N passes 35/60; payload 0/12, contact 5/12, propulsion 6/12, disturbance_slow 12/12, disturbance_sudden 12/12; result `Code/results/am3_rl/pool_pass.json` on Turing |
| 2471537 | `authority_sweep.sbatch`: D at 1x/2x/4x authority on payload+contact+propulsion (36 scenarios each), CPU node | submitted |
| 2471538 | `train_array.sbatch` 24 tasks (SAC/PPO x sparse/shaped x curriculum 0/1 x seeds 0-2), OCRL_D_SCALE=1, 2M steps, 1 GPU + 6 cores each, `short` 1 day, freeze v3 (`Code/config/am3_freeze_v3.json`) | submitted; run dirs `Code/results/am3_rl/<algo>_<reward>_c<curr>_a1_s<seed>/`; resume = resubmit the same command |

Notes: user asked (2026-11-05) to run multiple jobs in parallel and not worry about time. Array starts with the original limits (authority x1, the handoff's baseline); a second array at a wider scale is launched if the sweep shows benefit.
| 2471537 result | authority sweep COMPLETED: D at 1x, 2x and 4x authority gives identical pass counts on the 36 scenarios (payload 0/12, contact 4/12, propulsion 10/12; N: 0/12, 5/12, 6/12). Raising the limits changed nothing for D, so the cap is not what limits the EKF. This does not show that L cannot use wider authority. | no second array launched |

Status without polling: `ssh ... 'bash ~/project_OCRL/Code/scripts/turing/status.sh'`. Runs started after 2026-11-05 write `DONE` in their run dir; the 24 tasks of 2471538 were started before this change and have no DONE flag (their completion shows in squeue/sacct).

## 2026-11-05 evening: array failure and resubmit
- Job 2471538: tasks 4-22 (19 of 24) FAILED within 5-56 s with `CUDA error: no kernel image is available`. Cause: they landed on `gpu-6-*` nodes (Blackwell RTX PRO 6000, sm_120); torch 2.5.1+cu121 has no kernels for them. Tasks 0-3 (V100, gpu-3-01) and 23 (L40S, gpu-5-24) run normally. My mistake: I did not constrain the GPU type.
- Fix: `#SBATCH --exclude=gpu-6-[01-20]` in `train_array.sbatch`. Job 2471773 (resubmit without the fix, because a sync had silently failed) was cancelled before running. Job 2471779 = `--array=4-22` with the fix, verified present on Turing before submitting.
- Live pace from run logs: SAC about 42 steps/s (68-70k steps in about 1,640 s), as in the benchmark.
- `status.sh` fixed (sources the module system, ignores non-run directories).

## 2026-11-05 evening: new failure definition
- Status: array 2471538 tasks 0-3 (SAC) and 2471779_5 cancelled by me; 2471538_23 (PPO shaped c1 s2) kept. 2471779 tasks 4,6-22 had failed at first reset (worker EOFError, nodes gpu-4-12/14, gpu-6-*); cause not found.
- Submitted 2473285 (`scripts/turing/failure_validate.sbatch`, CPU, 16 cores): N failure validation on 180 non-disturbance scenarios. Output `Code/results/am3_rl/failure_validation.json`.
- Added `--pool` to `am3_train.py`. Plan: Findings/Planning/failure_definition_impact_2026-11-05.md.

## 2026-11-06: validated pool, retrain, evaluation chain
- Probe 2473403 (gpu-4-14): `Fatal Python error: Illegal instruction` inside acados solver construction. The acados/BLASFEO build on Turing runs on the Intel Xeon nodes (gpu-3-01, gpu-5-*, gpu-6-01) and dies on AMD EPYC gpu-4-11..15; A30 nodes gpu-4-2x unverified. `train_array.sbatch` excludes gpu-4-[11-15,21-29] and gpu-6-[01-20] (Blackwell, CUDA).
- Failure validation of N (job 2473285, 180 non-disturbance training scenarios x 3 noise seeds + mismatch-free): payload candidate 21 / limit 39 / pass 0; contact 26 / 12 / 22; propulsion 15 / 14 / 30 (+1 marginal). No implementation class (mismatch-free runs all pass). 'limit' = rotor reserve or joint torque >= 0.98 during failing runs; cause vs consequence undecided, kept.
- Pipeline 2473429: D on N's candidate+limit scenarios -> 20 resolved by D (excluded), pool v2 `config/am3_domain_mm_train_v2.json`: targets payload 60 / contact 30 / propulsion 17, retention 107 (disturbance 79, propulsion 15, contact 13).
- Training array 2473551 (24 runs, `_p2` tags, 2M steps, pool v2, freeze v3 code + `--pool`). Earlier cancelled: 2471538_0-3, 2471779_5 (old pool, ~0.8M steps, <=3% success). 2471538_23 (PPO shaped c1 s2, old pool) left running, provisional.
- Evaluation chain (all on Turing, auto-dependent): eval_n_d 2473587 (N and D on fresh list `am3_domain_mm_test.json`, seed 66, 300 scenarios) -> eval_L array 2473588 (after training array finishes; one run per task) -> report 2473589 -> `Code/results/am3_rl/comparison_N_D_L.md`.
- freeze v4 (`config/am3_freeze_v4.json`): hashes of all code incl. new scripts; acceptance_v4 is byte-identical to v2.

## 2026-11-06 (later): what broke the p2 runs, and the p3 relaunch
Evidence (all on Turing, results in Code/results/am3_rl/):
- Policy diagnostic (2474560): on the zero-mismatch line task, zero action passes 6/6 (~772 steps); the trained SAC policies (sparse and shaped, deterministic) pass 0/6 and run to the 40 s deadline with a steady |a| ~ 0.4-0.5 on both channels. Success curves: 30-40% at ~100k steps, ~0 after ~300-500k.
- Reward grid (`reward_grid.json`, job 2474586): on nominal and retention scenarios zero action has the best shaped and sparse returns; constant +-0.3 mostly passes, +-1 fails, Gaussian noise sigma 0.1/0.3 passes 100% and sigma 1.0 passes 0% (an untrained SAC policy emits ~sigma 1). On target scenarios no fixed policy in the grid succeeds; shaped returns are dominated by the pad cost (5-13 per episode) which barely depends on the action, so the only signal is flat -1.
- Payload ordering (`payload_diag.json`, job 2474559): 40/60 diverge (base > 20 mm or tilt > 15 deg), 38 of them in hover/position before any contact, 0 with a saturated rotor/joint before divergence. So the 'limit' label of the earlier validation does not mean an actuator limit caused the failure (saturation followed loss of control).
- Oracle span (`oracle_span_payload.json`, job 2474593): 12 payload scenarios x 49 constant (F_hat_n, tau_pitch) corrections over +-D_MAX: 0 passes anywhere. Observed: no constant two-channel correction makes N pass the payload scenarios (time-varying d untested). Hypothesis (not tested): the hand weight acts vertically and is outside the span of the two channels.
Consequences: pool v2 (60 payload of 107 targets) contained scenarios no learner with these channels is expected to fix, and the SAC init/exploration (sigma ~1, entropy 0.1) failed every task -> p2 runs cancelled (array 2473551, checkpoints kept; p2 results are not evidence).
Changes (freeze v5): oracle-span representability gate in pool building (`am3_build_pool.py`, `am3_oracle_span.py --grid 5`), SAC starts at action 0 with log-std -3, ent_coef auto 0.01, target entropy -4, learning_starts 500; PPO log_std_init -2; curriculum stages sample only families present in the pool. Tags `_p3`. Pipeline job 2475083 (oracle on all N failures -> pool v3 -> training array -> eval array -> report).
Decision needed from nobody: if payload is outside the span, a vertical-force channel is a Plan s8 secondary extension (same authority for D and L, reported separately) - not added.

## 2026-11-06 (night): gate dropped, earlier runs evaluated on the fresh test list
- Oracle gate left 1 target of 128 failures (constant corrections cannot fix path-tracking error): dropped (`am3_build_pool.py ... -`). Aborted gated-pool runs kept in `Code/results/am3_rl/_aborted_gated_pool_p3/`. Pool v4: 214 scenarios (targets = N failures not resolved by D, plus retention). Pipeline 2480221: training array 2480224 (`_p4`), evL 2480225, report 2480226; evaluation of all 39 earlier run directories 2480223.
- Test list (seed 66, 300 scenarios, 3 noise seeds + mismatch-free): N pass rate payload 0.00, contact 0.41, propulsion 0.68, disturbance 1.00; D: 0.00 / 0.40 / 0.79 / 1.00; mismatch-free all 1.00. Failure set 117: D - N = +0.125 [0.07, 0.19]; retention 183: D - N = -0.044 [-0.077, -0.016].
- Earlier L runs (old pool and p2, 21 evaluated; `results/am3_rl/comparison_interim.md`): none beat N. Retention-set pass 0.00-0.27 (diff to N -0.73 to -1.00), mismatch-free pass 0.00-0.27. Best single entry ppo_shaped_c1_a1_s2: propulsion failures +0.19 [0.03, 0.38] vs N but retention -0.73: not an improvement. Payload 0 for every controller. Observed conclusion: the first generation of L (large initial noise / biased policy) is worse than N everywhere; diagnosis in the 'what broke' section above.
