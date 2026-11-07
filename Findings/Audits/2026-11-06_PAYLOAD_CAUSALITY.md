# Payload causality report (2026-11-06), post-decision diagnostics E1, E2, E5, E6
Task contract: `Plan.md` 25 Oct 2026 (trajectory in contact, fixed base reference), acceptance `config/am3_acceptance_v2.json` unchanged. Code state: commit 313710f (branch `audit/snapshot-2026-11-06`) plus the new diagnostic scripts listed below. Intel nodes only (acados). Raw evidence: `Findings/Audits/evidence_2026-11-06/`. Labels: OBSERVED / DERIVED / HYPOTHESIS / NOT TESTED.

## Result in one paragraph
The payload failures of N are not an artefact of the mismatch code path, not a rotor/joint-torque limit and not a solver failure. OBSERVED order of events in hover (before any wall contact): payload torque is not in the controller model -> the third and second arm joints sag -> joint 2 reaches its upper operational limit (-5 deg, starting 7.9 deg below it at the hover pose) -> the soft joint-limit constraint carries slack -> base error and tilt grow -> tilt slack -> rotor forces leave their band -> failsafe. DERIVED: the two correction channels (wall-normal force, base pitch moment) can cancel only about 5-8% of the payload's generalized-force error. Root-cause class for payload: F-MODEL / F-CTRL with an F-PHYS contributor (hover pose close to a joint limit); F-REP is supported quantitatively (quasi-static) but not proven for time-varying corrections. UNRESOLVED: why the joint is allowed to sag that far (controller weights / no disturbance state) and which scenario-specific factors decide whether a 40-50 g payload triggers the transient.

## E1 no-op mismatch equivalence: PASS (for the negligible-mass path)
- Command: `scripts/am3_e12_payload.py` via `scripts/turing/e12_payload.sbatch`, job 2481381, node compute-4-05 (Xeon 6767P), mujoco 3.10.0, casadi 3.8.1, numpy 2.2.6, torch 2.5.1+cu121, sb3 2.7.0; script sha256 579b3f16...; plant/episode/nmpc/ctrl_n/task sha256 as in the job log.
- OBSERVED, 3 paths x 2 seeds, mismatch=None vs payload kg=1e-9 at the XML attachment position, 3 s: model arrays equal except `geom_solref` (1.4e-7, from `set_contact` after `mj_setConst`) and `body_inertia` (1.5e-13); max |x| difference 1.4e-9, |u_cmd|, |u_app| 3.9e-9; identical solver status in all 151 rows.
- OBSERVED the 60 payload scenarios' hand offsets with kg=1e-9, full episodes: 60/60 pass acceptance v2, base error <= 0.31 mm in the first 3 s.
- Rules out H3 (artefact of `apply_mismatch`/reset). Does not prove the code correct for real masses (E2/E5 exercise that).

## E2 hover mass / offset sweep (line task, first 5 s, 2 seeds): the loss of control is real
OBSERVED (`e2_sweep.json`; wall present but not touched in hover/position; plant mass 1.52 + payload, controller model mass 1.520 throughout; mean thrust equals plant weight within 0.1 N when the run is stable):
| payload | runs | base max (mm) | outcome |
|---|---|---|---|
| 0 g | 8 | 0.2-0.3 | fine |
| 30 g | 8 | 1.3-2.0 | steady offset 1.1-1.9 mm |
| 50 g | 8 | 2.0-3.1 | steady offset 1.9-3.0 mm |
| 75 g | 8 | 2.7-4.4 for 6 runs; 129.5 and 131.6 for hand z=-0.06 (seed 0 failsafe at 42 deg, seed 1 reaches 34 deg and does not trip) | threshold-like |
| 100 g | 8 | 121-231 | 7 failsafe trips, 1 survivor with 216 mm excursion; first 10 mm crossing 0.64-1.0 s |
- DERIVED: the transition is abrupt between 75 and 100 g (and at the lowest hand offset already at 75 g), not a smooth sag; the 20 mm threshold-edge explanation (H4) is rejected, the earlier "20.3 mm" cluster was the crossing time of a runaway.
- OBSERVED but unexplained: training-list scenarios with 43-53 g (E5 scenarios below) also show transients, while the E2 sweep at 30-50 g with nominal start offsets does not. The scenarios differ in start gap, y/z start offsets, path and noise seed.

## E5 first-event ordering (`e5_trace.json`, `e5_slack.json`; scripts `am3_e5_trace.py`, `am3_e5_slack.py`)
OBSERVED, 100 g hand (0,-0.02) seed 0 (typical of the unstable group):
1. t = 0.0-0.1 s: joint deviations start (joint 2 and 3 at 0.1 s: 0.019 / 0.069 rad; at 0.5 s 0.13 / 0.29 rad).
2. t = 0.3-0.9 s: base error 2.7 -> 6.5 mm while hover phase continues; no slack, solver status 0, no fallback, joint torque utilisation <= 0.51 of the continuous torque (TAU_C 1.0 Nm).
3. t = 1.08 s: first slack above 0.1; dominant constraint **q2_hi** (joint 2 upper limit), joint 2 at -5.0 deg (limit -5 deg; start -12.9 deg), base error 15.4 mm.
4. t = 1.14 s base > 20 mm; 1.22 s tilt > 5 deg; 1.28 s a rotor force leaves [0.4, 9.6] N; 1.40 s tilt > 15 deg; failsafe soon after (tilt 44 deg, base 137 mm). Tilt then becomes the dominant slack (1.41, then 2.07 normalised) with q2_hi still active.
Same chain at 75 g hand (0,-0.06) (q2_hi at 1.22 s, joint 2 at -5.0 deg) and for 100 g (0,-0.06) (first 10 mm at 0.64 s, rotor forces saturate at 10.0 N only after tilt > 7 deg). Cases that do not diverge (0 g; 75 g at (0,-0.02); 49 g at the E5 offset) show no slack.
- OBSERVED the payload-free run also deviates joint 2 by up to 8.0 deg from its start (sign not logged; the margin to the upper limit is 7.9 deg) during the position phase, so the nominal task pose may have essentially no margin to this limit (NOT TESTED: sign). HYPOTHESIS: the added sag from the payload (up to 23-44 deg joint-3 deviation in failing runs) is what converts a touching limit into a violated one.
- Saturation is a consequence: rotor force out of band appears 0.06-0.2 s after tilt > 5 deg in every traced run; joint torque utilisation stays <= 0.51 until after divergence (one later run reaches 0.98 at 2.4 s). This confirms the retraction of the earlier 'limit' label (39 payload scenarios).
Full training-list scenarios (`e5_scenarios.json`, all phases):
- mm_train_030 (49 g, line), 045 (43 g), 080 (53 g, circle), 105 (49 g, triangle): peak base error 112-124 mm and tilt 27-36 deg in hover/position (slack up to 22 normalised), then **recovery**: approach/settle/trace/endhold/release/retreat all have base error <= 3 mm (045/080/105: 16-57 mm in the approach phase) and abort None. They fail acceptance only through base_max/tilt (and consequent trace metrics).
- mm_train_000 (41 g), 010 (33 g): no transient (base <= 2.5 mm).
- mm_train_005 (94 g triangle), 020 (73 g line): failsafe in the position phase (tilt 40-41 deg, base 88-95 mm).
- NOT identified: the constraint behind the 43-53 g transients (the E5c replica used different start gap/offset/seed and did not reproduce them). NOT TESTED: whether those transients also start with q2_hi.

## E6 correction-map projection (DERIVED, quasi-static, `am3_e6_projection.py`, job 2481425, `e6_projection.json`)
At the hover pose, payload offsets y in {-5,0,5} cm, z in {-6,-4,-2} cm. g = J_payload^T (0,0,-m g). D = [J_pad^T n, E_pitch] with n the wall normal and E_pitch the unit moment about the base y axis. Kinetic-metric residual fraction after the best two-channel fit, M^-1-weighted (M includes the payload):
| payload | residual fraction (min / median / max) | median |d*|/D_MAX (force, moment) | joint torque error (joint 2 / 3, max over offsets) | base vertical force error |
|---|---|---|---|---|
| 30 g | 0.921 / 0.924 / 0.929 | 0.21, 0.01 | 0.064 / 0.053 Nm | -0.29 N |
| 50 g | 0.934 / 0.936 / 0.938 | 0.32, 0.02 | 0.106 / 0.088 Nm | -0.49 N |
| 75 g | 0.944 / 0.947 / 0.949 | 0.43, 0.02 | 0.159 / 0.133 Nm | -0.74 N |
| 100 g | 0.950 / 0.954 / 0.959 | 0.51, 0.03 | 0.212 / 0.177 Nm | -0.98 N |
- DERIVED: 92-96% of the payload's generalized-force error (in acceleration energy) lies outside span(D); the best-fit normal force would use 0.2-0.5 of D_MAX but removes only the small component that projects onto it; the pitch moment is almost not used. The dominant errors are the vertical force on the base (-0.3 to -1 N) and joint-2/3 torques (0.06-0.21 Nm, 6-21% of the continuous servo torque), neither of which is a column of D.
- Limits of this result: quasi-static at the start pose; kinetic metric; correction held constant; time-varying d and other poses not examined; the predictor's pre-contact treatment of F_hat (acts at the pad point as J_C^T n) taken from the Plan.md model text, not re-derived from `am3_pred.py`.
- The earlier constant-correction grids (0/12 payload, 1/127 failures) remain compatible with this projection, and still prove nothing about time-varying corrections.

## Competing explanations ruled out / still open
- Ruled out: apply_mismatch artefact (E1); threshold-edge only (E2: 120+ mm excursions); rotor/joint-torque saturation as cause (E5: after tilt); solver failure/fallback (status 0, no fallback in any traced run).
- Open: (a) controller weakness (no payload torque in the model, no integral/disturbance state, soft joint-limit weights); (b) task pose design (joint 2 start margin 7.9 deg, payload-free run touches -4.9 deg); (c) true-parameter positive control (NMPC predictor with the actual payload) NOT TESTED because the predictor takes no payload parameters without a code change; that run is the discriminator between 'controller cannot do it' and 'controller with correct model can'.

## Consequences and proposals (nothing implemented; changes need approval)
1. True-model positive control (predictor payload parameters) as a diagnostic; needs a versioned code change.
2. Review the hover/position pose and joint-2 operational limit against the task (design parameter; a change re-baselines N, D, L).
3. If payload remains a mismatch family, the two-channel correction has little authority over it (E6); any extended channels (joint torque, vertical force) are a Plan.md s8 secondary extension for D and L alike.
4. Payload scenarios should not be treated as learning targets for the two-channel L until a time-varying oracle shows recoverability.
