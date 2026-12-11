# Two-track simulation evidence (28 Nov 2026)

Each comparison video shows N (nominal NMPC) on the left and the learned controller on the right, same scenario, start, seed and noise. Each pane has the overview over the pad-wall side view. Frames cited below are single frames that were viewed; the full clips were not watched end to end.

## Track C: learned controller (no NMPC), `C_vs_N_heldout/`
- **Objective:** a learned policy that follows the arm/wall trajectories N follows, same acceptance criteria (held-out list N passes).
- **Implementation:** MLP, 7 actuator commands, trained by DAgger imitation of N (`scripts/am3_c1_dagger.py`, run `c1_v1`, model `Code/results/am3_ctrlC/c1_v1/model.npz`). Controller `ocrl/am3_ctrl_learned.py`.
- **Quantitative result:** held-out 30 scenarios (acceptance v2): N 29/30, C 30/30; validation 16: 16/16 both (`Code/results/am3_ctrlC/c1_v1_heldout2.json`, `c1_v1_val.json`). Fast circle (circle_T4) trace RMS C ~1.5 mm vs N ~0.5 mm (within 3 mm tolerance).
- **Videos:** `ALL_N_left_C_right.mp4` (line, circle, fast circle, rounded triangle, free-arm; 83 s) and `compare_<scenario>.mp4`; raw `N_*.mp4`, `C_*.mp4`.
- **Frames viewed:** line t=8 s (both pressing ~0.6 N, 0.4 mm pad error); circle C t=8 s; fast circle t=8 s (N 1.2 mm / 0.42 N, C 1.5 mm / 0.38 N); free-arm N at t=1.87 s (base error 113.2 mm, pad 33.5 mm, tilt 17.4 deg) versus C (0.2 mm, tilt 0.0 deg), the scenario N fails (`heldout2_07`).
- **Status:** gate passed in simulation on the development, validation and held-out lists; single noise seed per scenario; evaluation scenarios share the training distribution. No claim of general robustness over N.

## Track B: N + learned attitude-bias correction, `B_vs_N/`
- **Objective:** a learned correction to the attitude measurement so N handles attitude bias and drift it fails on.
- **Implementation:** estimator MLP on contact-force history, measured attitude and base error (`ocrl/am3_ctrl_bias.py`, run `b1_v4`, pitch-only, model `Code/results/am3_biasB/b1_v4/model.npz`); label = true bias (training only).
- **Quantitative result:** 120 independent random scenarios (pitch bias U(-3,3), drift, random path/start): N 23/120, oracle debias 120/120, learned 117/120; subset with bias >= 0.25 deg or drift (97): N 1/97, learned 94/97 (`Code/results/am3_biasB/b3_v4_eval.json`).
- **Videos:** `ALL_N_left_NB_right.mp4` (pitch -1.5, +1.5, -1 with drift; 46 s) and `compare_<case>.mp4`; raw `N_*.mp4`, `NB_*.mp4`. (A first -1.5 deg clip pair is also `N_pitch_m1.5.mp4` / `NB_pitch_m1.5.mp4`.)
- **Frames viewed:** -1.5 deg t=8 s: N 2.93 N, tilt 11.9 deg, base 8.5 mm, pad 10.8 mm; learned 0.63 N, 2.4 deg, 0.2 mm, 0.6 mm. +1.5 deg t=8 s: N base 6.5 mm, pad 11.9 mm, 0.19 N; learned 0.3 mm, 0.4 mm, 0.47 N. -1 deg + drift -0.08 deg/s t=10 s: N base 16.9 mm, tilt 17.0 deg, 4.28 N; learned 0.2 mm, 2.1 deg, 0.59 N.
- **Status:** works in simulation for pitch bias and pitch drift; roll bias only partly learnable and yaw not (b1_v3, 13/42); single noise seed per scenario; supervised with privileged labels; 3 of 120 failures (large bias with drift, one slow path).

## Reproduction
`scripts/am3_e17_montage.py TAG config/am3_montage_{c,b}_*.json` on a GPU node (`scripts/turing/montage_debug2.sbatch`); one clip per job (the multi-clip run crashes silently). Evaluation: `scripts/am3_c2_eval.py`, `scripts/am3_b3_eval.py`. Full change history: `Findings/Planning/change_log_two_tracks_2026-11-27.md`.

## Track C on the bias cases: learned controller trained from a privileged teacher, `B_vs_N/` (`CB_*`, `compare_CB_*`, `ALL_N_left_CBstudent_right.mp4`, 46 s)
- **Objective:** the learned controller (Track C) also handles the attitude-bias cases where N fails, while keeping N's clean performance.
- **Implementation:** student MLP sees raw measurements plus measured attitude and contact-force-residual history; trained by DAgger against a privileged teacher (N with the true bias removed), clean/biased 50/50 (`scripts/am3_c3_bias_student.py`, run `c3_v4`, model `Code/results/am3_ctrlC/c3_v4/model.npz`, controller option `CB:`).
- **Quantitative result:** clean held-out 30 + validation 16 (46, identical conditions): N 45, student 46 (`Code/results/am3_ctrlC/c3_v4_heldout2.json`). 120 independent random biased scenarios (pitch, roll, pitch drift, random path/start): N 9, teacher 119, student 109 (`c3_v4_biased.json`). The 11 student failures: large roll bias (2.5-3 deg), large negative pitch (2.4-2.9 deg), and drift combinations; mostly contact_fraction, path_tracking_rms and retreat/endpoint.
- **Frames viewed:** -1 deg + drift -0.08 deg/s at t=10 s: N base 16.9 mm, tilt 17.0 deg, 4.28 N; student 0.2 mm, 2.2 deg, 0.63 N. +1.5 deg at t=8 s: N base 6.5 mm, pad 11.9 mm, 0.19 N; student 0.2 mm, 0.3 mm, 0.53 N. Full clips not watched.
- **Status:** works in simulation on pitch/roll bias and pitch drift with a privileged-teacher supervised recipe (not RL); single noise seed per scenario; yaw bias not covered (unobservable); 109/120 is below the teacher's 119/120.

## Update 29 Nov: final bias student c3_v6 (selected round 14) and audit corrections
- Clean held-out 30 + validation 16 (46): N 45, student 46. 120 random biased (original stream): N 9, teacher 119, student 117 (`results/am3_ctrlC/c3_v6_oldset.json`; a different-stream set gave N 4, teacher 119, student 117). Videos `B_vs_N/ALL_N_left_v6student_right.mp4`, `C_vs_N_heldout/ALL_N_left_v6student_right.mp4` (`*CB6*`).
- Grids: arm (56 cells) N 54, C 46 -- C fails outside its training range; bias (110 cells) N 10, teacher 110, NB 89, CB 100 -- CB and NB fail at -4 deg (beyond trained +-3).
- Free-arm statement corrected: N's free-arm failures (heldout2_07 in the default frame; dev_07, dev_15, heldout2_07 in the scenario's own frame) are not diagnosed as a controller deficiency; see `Findings/Audits/AM3_two_track_audit_2026-11-29.md`.
