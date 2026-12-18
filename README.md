# Torque-based Aerial Contact Tracking: NMPC, reinforcement learning and learned correction for an aerial manipulator

A 1.52 kg quadrotor with a three-joint arm and a pen pad holds its base while the end effector tracks paths and writes letters on a wall in contact. Everything runs in MuJoCo with a full floating-base plant. The project compares a coupled nonlinear MPC with a separated baseline, then with pure reinforcement learning, classical estimators and a learned model correction.

Course project for RBE 595 Optimal Control and Reinforcement Learning, Worcester Polytechnic Institute, December 2026.

## Authors

| Author | GitHub | Work |
|---|---|---|
| Aryan Shah | [@Schrodingerrs-cat](https://github.com/Schrodingerrs-cat) | vehicle model, coupled NMPC, baseline B, wall-path gate |
| Sahil Gajera | [@sgajera12](https://github.com/sgajera12) | writing task, estimators, reinforcement learning, learned correction, hybrid controller, writing benchmark |

The final report is in [`docs/Optimal_Final/`](docs/Optimal_Final/) (source `full_report.tex`, PDF `OCRL_final.pdf`).

## Controllers

* **B**: baseline with a geometric flight controller and a separate arm controller that exchange nothing (200 Hz).
* **N**: coupled NMPC (CasADi model, acados SQP-RTI, 50 Hz) with the full 9x9 mass matrix, rotor lag and pad-wall contact in the prediction.
* **NDF, NDA, NDAW+F**: N plus a momentum observer and state filter, motor-lag identification, and wall-stiffness estimation with a force loop.
* **R21 to R33**: pure PPO policies without an NMPC.
* **L2, L9W, L9W22 and the hybrid**: a learned correction of the NMPC prediction, alone or on the NDA base.

## Results

**Part I, wall paths.** On 30 held-out scenarios with criteria frozen beforehand, N meets all acceptance criteria in 29, and the separated baseline B in none. B's base drifts 30 to 129 mm when the arm moves; N stays within 0.2 to 0.4 mm. The one N failure is a free-arm scenario whose reference is infeasible within the joint limits.

**Part II, writing benchmark.** Twenty model-error conditions, 300 runs per controller, contact force estimated and not measured.

| Controller | Runs completed (of 300) | Median trace error |
|---|---|---|
| N | 225 | 1.65 mm |
| NDA (classical) | 271 | 2.41 mm |
| R33 (pure RL) | 275 | 1.92 mm |
| Hybrid (learned correction on NDA) | 300 | 1.33 mm |

The hybrid's remaining weakness is touch-down force: it exceeds the 4 N limit in 20 % of runs. Everything is in simulation; propulsion, servo and contact parameters are declared assumptions. Details and caveats are in the report.

## Repository layout

* Root: the NMPC and baseline work (Part I) and the audit.
  * `Plan.md` plan of record, `TODO.md`, `Findings/` design notes, audits and the gate table (`Findings/STATUS.md`).
  * `Code/model/` MuJoCo model, `Code/ocrl/am3_*.py` library, `Code/scripts/am3_*.py` experiments, `Code/config/` configurations, `Code/results/` summaries.
  * `Model_candidate_2026-10-21/` supplied originals, `proposal.pdf`, `SOURCE_TECHNICAL_REFERENCE.*` literature reference.
* [`RL/`](RL/README.md): the reinforcement learning and learned-correction work (Part II), kept separate.
  * `RL/payload-swing/` latest snapshot: benchmark, estimators, RL, hybrid, report assets, presentations.
  * `RL/rl-endtoend-r6/` earlier end-to-end RL controllers.
* `docs/` final report, slides and write-up.

## Videos and results

Videos are `.mp4` files; open them from GitHub or download the repository. Raw per-step logs, solver code and trained checkpoints beyond those committed are not tracked.

* NMPC against baseline: `Media_results/AM3_BvsN_*` (line, circle, rounded triangle, arm loops where B loses control), `Media_results/B_vs_N/`, `Media_results/N_successes_compilation/`, `Media_results/N_failures_compilation/`, `Media_results/C_vs_N_heldout/`, `Media_results/BC_correction_vs_N/`.
* Evidence write-ups: `Media_results/TWO_TRACKS_EVIDENCE_2026-11-28.md`, `Findings/Audits/`, `Findings/Physics/`.
* Writing, RL and hybrid runs: `RL/payload-swing/Media_results/` (the `2026-12-*` folders hold the final deck clips, including `deck_HYB_*`, `deck_N_*` and `deck_R33_*`).
* Numbers behind the tables: `Code/results/` and `RL/payload-swing/Code/results/`.

## Branches

`main` holds everything above. The original branches stay as they were: `payload-swing` and `rl-endtoend-r6` (Sahil's RL work) and `audit/snapshot-2026-11-06`.

## Reproduce

MuJoCo 3.10, CasADi 3.8.1, acados (built from source into `Code/third_party/acados`, not in this repo), stable-baselines3 2.7.0, Python 3.10 (`Code/requirements-pinned.txt`).

```
cd Code
python3 scripts/am3_check_pred.py                         # predictor vs MuJoCo
python3 scripts/am3_run.py demo N line                    # one closed-loop run (N, B, Nd)
python3 scripts/am3_batch.py GATE_v2_N heldout2 N --workers 8 && python3 scripts/am3_gate.py GATE_v2_N config/am3_acceptance_v2.json
python3 scripts/am3_compare.py MY_TAG line                # matched B/N recording and metric figures
```

For the writing benchmark and the RL controllers, see `RL/payload-swing/README.md`.
