# The proposal's 2×2 answered [optimal]

2026-11-27. The proposal asked: *which kinds of model error actually need RL, and which are already handled by classical methods?* It guessed the answer with a 2×2 table (error type × speed). This page fills that table in from the final lab-noise benchmark.

## How the evidence was collected

- **Task:** wall writing. Five sentences × 3 seeds = 15 runs per controller and condition, lab sensor noise.
- **Source:** `Code/results/am3_write/2026-11-27_1300_final_table_lab.json`, built from the `bench_turing_1126/` folder.
- **Controllers:**
  - **N** nominal NMPC;
  - **NDF** NMPC + disturbance observer (the classical fix);
  - **L2** NMPC + learned correction with the proposal's 2 channels (normal force, pitch torque);
  - **L2W** L2 trained with wall randomisation;
  - **L9W** 9-channel learned correction;
  - **L9W22** L9W fine-tuned to 2.2× motor lag;
  - **R21** pure RL (outside the proposal's design; shown for reference).
- **Cells:** each condition is placed in the 2×2. "Fast" means the error acts on the fast dynamics or appears suddenly.
- **Cell values:** runs completed (out of 15 per condition) and trace RMS error in mm over the completed runs.

## The answer

| | Parametric (mass, thrust, damping, motor lag) | Non-parametric (contact, friction, airflow) |
|---|---|---|
| **Slow** | Proposal: classical should be enough. **Mostly true.** NDF rescues every payload run that N loses (75/75 vs 45/75). Learning still improves accuracy 2–3× (200 g: L9W 1.2 vs NDF 4.0 mm). | Proposal: classical probably enough. **False for contact.** On a soft wall the observer makes things worse (N 13.4, NDF 17.8 mm); only the corrections trained with wall randomisation fix it (L2W 2.1, L9W 1.4 mm). |
| **Fast / sudden** | Proposal: classical mostly OK. **True, once the lag is identified (revised 2026-11-28).** The observer alone fails (NDF 0/45). But motor lag is a parameter visible in the measured rotor speeds: NDF plus an online estimate of the motor time constant (NDA) completes 45/45, including 3× lag, which defeats every learned controller (L9W22 11/15 and 15/15 at 2× and 1.5×, 0/15 at 3×; R21 14/15, 15/15, 0/15). | Proposal: RL should help. **Only for the combination.** A sudden gust and a fast approach are handled best by plain N (1.2 / 1.1 mm); no learning needed. The combined case (payload + lag + gust) is completed only by L9W/L9W22 (15/15; N and NDF 0/15). |

## Detail

| Cell | Condition | N | NDF | L2 | L2W | L9W | L9W22 | R21 |
|---|---|---|---|---|---|---|---|---|
| param, slow | payload 100 g | 0 | 15, 2.8 | 15, 3.1 | 15, 2.4 | 15, 1.2 | 15, 1.3 | 15, 2.3 |
| | payload 200 g | 0 | 15, 4.0 | 15, 4.5 | 15, 3.8 | 15, 1.2 | 15, 1.9 | 7, 2.8 |
| | thrust 90 % | 15, 1.9 | 15, 2.0 | 15, 2.3 | 15, 1.8 | 15, 1.3 | 15, 1.2 | 15, 2.0 |
| | thrust 85 % | 15, 3.5 | 15, 2.0 | 15, 2.5 | 15, 1.8 | 15, 1.2 | 15, 1.2 | 15, 2.1 |
| | joint damping 3× | 15, 1.6 | 15, 2.0 | 15, 2.3 | 15, 2.0 | 15, 1.3 | 15, 1.2 | 15, 1.9 |
| param, fast | motor lag 2× (motor_slow) | 0 | 0 | 0 | 0 | 0 | 11, 1.3 | 14, 2.5 |
| | motor lag 1.5× | 15, 1.9 | 0 | 0 | 0 | 15, 1.3 | 15, 1.1 | 15, 2.0 |
| | motor lag 3× | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| non-param, slow | slow wind | 15, 1.5 | 15, 2.0 | 15, 2.4 | 15, 1.8 | 15, 1.4 | 15, 1.4 | 15, 2.7 |
| | wall k × 0.5 | 15, 13.4 | 15, 17.8 | 15, 17.1 | 15, 2.1 | 15, 1.4 | 15, 1.4 | 15, 1.7 |
| | wall k × 3 | 15, 1.5 | 15, 2.2 | 15, 4.1 | 15, 2.5 | 15, 1.4 | 15, 1.4 | 15, 2.0 |
| | wall μ × 0.5 | 15, 3.3 | 15, 2.1 | 15, 3.4 | 15, 1.9 | 15, 1.6 | 15, 1.7 | 15, 1.6 |
| | wall μ × 2 | 15, 5.9 | 15, 3.6 | 15, 6.2 | 15, 3.2 | 15, 1.6 | 15, 1.4 | 15, 2.6 |
| non-param, fast | gust (1 N, 3 s) | 15, 1.2 | 15, 1.9 | 15, 2.2 | 15, 1.8 | 15, 1.3 | 15, 1.4 | 15, 1.9 |
| | fast approach (3× touch-down) | 15, 1.1 | 15, 1.9 | 15, 2.2 | 15, 1.8 | 15, 1.3 | 15, 1.3 | 15, 2.6 |
| | combo (100 g + lag 1.5× + gust) | 0 | 0 | 0 | 0 | 15, 1.3 | 15, 1.3 | 8, 2.6 |

## What this means

1. **The axis that matters is not slow vs fast; it is whether the error lives where the observer can see it.**
   - The observer estimates a slowly varying force or torque. It handles a constant mass error.
   - It fails when the error is in the actuator dynamics (motor lag) or in how contact force depends on state (a soft wall). In those cases it adds error (N beats NDF at 1.5× lag and on the soft wall).
2. **The proposal's 2-channel learned correction (L2) is no better than the observer.** It fails exactly where NDF fails. The learned correction only beats the observer after two changes:
   - nine channels instead of two (so it can correct the joints and all forces, not just normal force and pitch);
   - training with wall and motor-lag randomisation.

   This is a design result, not a tuning detail.
3. **Plain NMPC is the best controller for sudden external disturbances** (gust, fast approach). Adding an observer or a learned correction costs it 0.2–1 mm there.
4. **Where learning wins:** accuracy under parametric error (2–3× better) and the soft wall. Survival under actuator lag and combined errors was first listed here; the online lag estimate (NDA, below) now does that classically and also survives 3× lag.
5. **Limits:**
   - 3× motor lag defeats every learned controller; only the classical lag estimate (NDA) survives it.
   - Pure RL (R21) survives slow motors best but is the least accurate.
   - Its take-off fine-tune (R29) lost that robustness (see CONTEXT 2026-11-27 12:53).

## Revision: classical identification of the motor lag (2026-11-28)

The table above first said that motor lag needs learning, because the observer (NDF) fails on it. That was one classical design, not classical control (CLAUDE.md rule 3).

**What was tried.** NDA (`Code/ocrl/am3_nmpc_adapt.py`) is NDF with the motor time constant as a solver parameter: the prediction uses Ω' = r (u − Ω)/τ_m. The scale r is estimated online from the measured rotor speeds. Over one control period the plant gives Ω_k − u = (Ω_{k−1} − u) e^(−h r/τ). r is the value on a grid (lag 0.6–3.5×) with the smallest squared residual, with 2 s exponential forgetting. Nothing else changes: same costs, weights, observer gains and filter as NDF.

**Checks:**
- **Parity:** NDA with the nominal lag reproduces NDF run by run.
- **Estimate:** it converges to the true lag within about 1 s (1.0 / 1.5 / 2.0 / 3.0; `Code/results/am3_write/nda/2026-11-28_1430_lagcheck.txt`).
- **Oracle:** an NDA told the true lag performs identically (motor_slow 1.91 mm, lag 3× 1.93 mm, combo 2.75 mm), so estimation costs nothing.

**Result** (lab noise, 15 runs per condition; `Code/results/am3_write/bench/2026-11-28_1430_nda_*`, final table `Code/results/am3_write/2026-11-28_1529_final_table_lab.md`):
- **NDA completes 15/15 in all 17 conditions.** No other controller in the study does.
  - Motor lag 2×, 1.5× and 3×: 1.92 / 1.92 / 1.93 mm.
  - Combo: 2.75 mm.
  - Force error is 0.18 N in every condition except the walls (soft 2.14 N, stiff 0.29, slippery 0.17, grippy 0.22).
- **Where it is not enough:**
  - **Soft wall:** it completes but does not write (17.9 mm, force error 2.1 N, as NDF). That error is in the contact model, not the motor.
  - **Accuracy:** about 1.9 mm against L9W22's 1.1–1.4 mm, and 4.05 mm at 200 g against L9W22's 1.9.

**Video:** `Media_results/2026-11-28_1529_Write_HELLO_WPI_motor_lag3_lab_NDF_vs_L9W22_vs_NDA/` (3× motor lag, lab noise, seed 0). NDF and L9W22 tip past 30° within the first second of hover and never reach the wall. NDA writes all 11 strokes (1.94 mm, force error 0.19 N, tilt below 4°).

**What this changes:**
1. **Revised conclusion.** "Parametric-fast needs learning" was wrong for this simulator. The lag is one parameter with a clear signature in a measured signal, and identifying it is simpler, more robust and more transparent than learning a correction around it.
2. **Where learning still earns its place:**
   - accuracy (2–3× better under payload and thrust error);
   - the contact model (below).
3. **Caveat:** the simulated motor is exactly the first-order model the estimator assumes. On hardware (ESC nonlinearity, battery sag, rotor-speed telemetry quality) identification would be harder. The learned controllers had the same rotor-speed measurement available.

### Wall stiffness, the classical route (local, 5 runs each; full bench on Turing)

The same idea applied to the wall (NDAW): estimate the stiffness online as the least-squares ratio of measured to model normal force, then scale the predicted normal force.
- **The estimate is roughly right:** 0.52 on the 0.5× wall, 2.5 on the 3× wall, 0.88 on the nominal wall (slightly low because the depth measurement is noisy).
- **On the depth task it only half works.** The soft-wall trace is fixed (1.8 mm, against NDF's 17.8), but the stiff wall gets worse (4.7 mm). An oracle told the true stiffness is worse still (6.0 mm, mean force 1.5 N against the 0.6 N target). The task references a pen depth, so an accurate model on a stiff wall presses 2.5× too hard. NDF's good stiff-wall result partly comes from its model under-predicting the contact.
- **With the force loop added** (the existing force-controlled writing):
  - nominal 2.0 mm / 0.18 N;
  - soft 2.7 mm / 0.24 N;
  - stiff 2.9 mm / 0.25 N;
  - 0.2× wall 5.1 mm / 0.33 N.

  That is about L2W's level with no learning, still behind L9W22 (soft wall 1.4 mm, 0.17 N). The force loop alone had not been enough (2026-11-21: soft wall N 6.3, NDF 9.8 mm), because the contact-model error inside the NMPC made the pen sink about 8.5 mm whatever the reference.

## Final standing (2026-12-01): full benches of the classical fixes and the hybrid

Lab noise, 15 runs per condition, 20 conditions (the 17 of the table plus wall stiffness 0.2×, 6× and 10×). Files: `Code/results/am3_write/bench/2026-11-28_1446_ndaw*`, `2026-11-28_1540_l9w22_on_nda*`. Final table: `Code/results/am3_write/2026-12-01_1943_final_table_lab.md`. Cells give trace RMS (mm) / force RMS error (N); every cell is 15/15 unless marked.

| Condition | NDA | NDAW | NDAW + force loop | **L9W22 on NDA** | L9W22 | R21 |
|---|---|---|---|---|---|---|
| nominal | 1.89 / 0.18 | 1.81 / 0.24 | 1.93 / 0.17 | **1.32 / 0.19** | 1.32 / 0.19 | 1.86 / 0.30 |
| payload 200 g | 4.05 / 0.19 | 4.04 / 0.23 | 4.22 / 0.19 | **1.90 / 0.20** | 1.91 / 0.20 | 7/15, 2.79 |
| motor lag 2× | 1.92 / 0.18 | 1.82 / 0.23 | 1.95 / 0.17 | **1.42 / 0.21** | 11/15, 1.30 | 14/15, 2.49 |
| motor lag 3× | 1.93 / 0.18 | 1.84 / 0.23 | 1.95 / 0.17 | **1.54 / 0.24** | 0/15 | 0/15 |
| combo | 2.75 / 0.18 | 2.72 / 0.23 | 2.84 / 0.18 | **1.43 / 0.18** | 1.26 / 0.20 | 8/15, 2.59 |
| wall k × 0.2 | - | 2.36 / 0.48 | 5.11 / 0.33 | **2.23 / 0.22** | 2.25 / 0.22 | 1.64 / 0.39 |
| wall k × 0.5 | **17.87 / 2.14** | 1.84 / 0.40 | 2.62 / 0.23 | **1.42 / 0.17** | 1.41 / 0.17 | 1.75 / 0.33 |
| wall k × 3 | 2.19 / 0.29 | **4.77 / 0.71** | 2.82 / 0.26 | 1.41 / 0.34 | 1.38 / 0.34 | 1.95 / 0.28 |
| wall k × 10 | - | **9.14 / 1.44** | 3.36 / 0.37 | 1.49 / 0.55 | 1.48 / 0.55 | 1.99 / 0.28 |

(L9W22 and R21 at k × 0.2 and × 10 are from `2026-11-27_1322_stress_*`.)

**The best controller is the hybrid.** The existing L9W22 policy on the NDA base, without retraining, completes all 20 conditions (300/300 runs). It matches L9W22's accuracy wherever L9W22 survives: within 0.02 mm in 12 of the 16 shared conditions, and 0.03 mm on the stiff wall. In the lag cases it is 0.12–0.20 mm worse (motor lag 2×, 1.5×, combo), probably because the policy's learned lag compensation now overlaps with the base's. It also survives the motor lag L9W22 could not: 2× goes from 11 to 15 of 15, 3× from 0 to 15 of 15.

**The resulting division of labour:**
- **Classical identification** handles the parametric, identifiable error (motor lag) and gives robustness.
- **The learned correction** handles what the model cannot express (contact behaviour, payload coupling) and gives the accuracy.

This is the proposal's NMPC + RL design, with the classical part strengthened.

**Video:** `Media_results/2026-12-01_1943_Write_HELLO_WPI_wall_soft_lab_NDF_vs_NDA_vs_L9W22onNDA/` (soft wall, seed 0). NDF and NDA complete but scrawl (18–19 mm, mean force 2.7 N, ink on 25 % of the letters). L9W22 on NDA writes cleanly (1.44 mm, ink on 97 %).

**Classical-only, best version:** NDAW + force loop completes 300/300 runs with the lowest force error of any controller (0.17 N in most conditions). Its trace error is 1.9–4.2 mm, 1.5–3× the hybrid's. The stiffness estimate without the force loop is harmful on stiff walls (8–9 mm at 6× and 10×), as explained in the wall-stiffness section above.

**Remaining failures and limits:**
- The hybrid's force error on stiff walls is 0.34–0.55 N: it presses too lightly, as L9W22 does. The classical force loop is better there (0.26–0.37 N).
- The hybrid was not retrained on the NDA base. Retraining might remove the 0.1–0.2 mm overlap cost under lag, or might not.
- The simulated motor matches the estimator's model structure (see the revision section).

## Contact stiffness outside the training range (2026-11-28)

The wall-randomised corrections (L2W, L9W) were trained on stiffness 0.4–3.5× nominal; R21 and N/NDF never saw stiffness changes.
Benchmark at lab noise, 15 runs each, run on Turing (`Code/results/am3_write/bench/2026-11-27_1322_stress_<ctrl>_lab_wall_k{02,6,10}.json`).
Each cell gives runs completed, trace RMS (mm), share of the letters inked (coverage), and normal-force RMS error against the 0.6 N design force.

| Controller | wall k × 0.2 | wall k × 6 | wall k × 10 |
|---|---|---|---|
| N | 15, **28.6**, 0.14, 0.83 N (pen sinks and drags: not writing) | 15, 1.52, 0.88, 0.40 N | 15, 1.53, 0.87, 0.42 N |
| NDF | **0** (loss of control) | 15, 2.27, 0.73, 0.31 N | 15, 2.25, 0.75, 0.32 N |
| R21 (pure RL) | 15, **1.64**, 0.86, 0.39 N | 15, 2.00, 0.76, 0.27 N | 15, 1.99, 0.76, 0.28 N |
| L2W | **0** (loss of control) | 15, 2.81, 0.71, 0.20 N | 15, 2.90, 0.69, 0.21 N |
| L9W22 | 15, 2.25, 0.86, **0.22 N** | 15, **1.47, 0.91**, 0.51 N | 15, **1.48, 0.90**, 0.55 N |

- **Very soft wall (outside every range):** only the two controllers that react to the measured force keep writing, R21 and L9W22. The observer (NDF) and the 2-channel correction (L2W) lose control; plain N stays up but does not write.
- **Stiff walls:** every controller completes, so stiffness above the training range is harmless here. L9W22 traces best but presses lightly with the largest force error (0.5 N, mean 0.8 N); L2W holds force best (0.2 N) but traces worst.
- **Contact losses** (pressing-to-not-pressing transitions) are in the files but on stiff walls they count micro-bounces around the 0.08 N threshold (hundreds per run for N and L9W22), so they are not reported as a headline number.
- **The proposal's guess** that contact error needs learning is right only for a soft wall, and only for controllers with enough channels or pure RL.

## Force error for every condition (2026-11-28)

The proposal's main metric is the normal-force error. The 17-condition bench was rerun on Turing with force metrics for N, NDF, L2, L2W, L9W22 and R21 (`Code/results/am3_write/bench/2026-11-28_0952_force_*`). The completed counts match the first run in every cell (deterministic per seed). Table: `Code/results/am3_write/2026-11-28_1427_final_table_lab.md` (second table). Cells: RMS error (N) against the 0.6 N design force, mean over completed runs; 0 = no run finished.

| Condition | N | NDF | L2 | L2W | L9W22 | R21 |
|---|---|---|---|---|---|---|
| nominal | 0.27 | 0.18 | 0.62 | 0.21 | 0.19 | 0.30 |
| payload 200 g | 0 | 0.19 | 0.45 | 0.17 | 0.20 | 0.36 (7/15) |
| thrust 85 % | 0.83 | 0.18 | 0.76 | 0.22 | 0.20 | 0.41 |
| motor lag 2× | 0 | 0 | 0 | 0 | 0.21 (11/15) | 0.33 (14/15) |
| wall k × 0.5 | **2.41** | **2.14** | **2.09** | 0.24 | **0.17** | 0.33 |
| wall k × 3 | 0.38 | 0.29 | 0.41 | 0.19 | 0.34 | 0.28 |
| gust | 0.27 | 0.18 | 0.62 | 0.21 | 0.19 | 0.31 |
| combo | 0 | 0 | 0 | 0 | 0.20 | 0.33 (8/15) |

- **Trace accuracy and force accuracy are different rankings.** Plain N traces best under sudden disturbances (gust 1.2 mm) but its force error is 50 % higher than NDF's (0.27 vs 0.18 N). The observer holds force well wherever it completes.
- **The soft wall breaks force control for N, NDF and L2** (above 2 N error, more than three times the target). Only the wall-randomised corrections (L2W 0.24, L9W22 0.17 N) and R21 (0.33 N) hold it.
- **L2 has about three times NDF's force error everywhere** (about 0.6 N). This adds to point 2 of "What this means": the 2-channel correction is worse than the observer, not just no better.
- **L9W22 is at or near the best on both metrics in almost every cell** (about 0.2 N, 1.1–1.9 mm), with motor lag 3× the only condition it fails. Pure RL (R21) never breaks on force but is never the best (0.3–0.4 N).
