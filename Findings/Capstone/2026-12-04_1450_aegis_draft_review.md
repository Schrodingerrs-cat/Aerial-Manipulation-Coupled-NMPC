# AEGIS capstone draft review (2026-12-04 14:50 EST)

Draft: "AEGIS: Payload-Aware Flight Control for Robust Aerial Transportation in Gusty Environments" (Ashish Sukumar, Sahil Gajera), IEEE conference LaTeX, pasted by Sahil.

## Verdict per section (rewrite only at or below ~70 %)
| section | state | action |
|---|---|---|
| Abstract | good | leave as is (optionally add one line on the mass estimate's accuracy) |
| Introduction | ~75 % | leave as is; add a contributions list if space allows |
| Methodology (dynamics, geometric control, observer, arm, accel limit, heading) | good | leave as is, with small fixes below |
| Payload mass estimation | ~65 % | add: no accuracy result anywhere, prior needs justifying |
| Experimental conditions / criteria / procedure | good | leave as is, small fixes below |
| Results | good | leave as is; add an AEGIS component ablation if it exists |
| Discussion, Limitations, Conclusion | missing (commented out) | must be written |

## Checked numbers (all consistent)
- 1201/1600 = 75.06 %; 75.1 - 55.4 = 19.7 pp; 75.1 - 62.4 = 12.7 pp.
- Line 86.3 % and zigzag 63.9 % average to 75.1 % (equal mission counts).
- N = 5 x 4 x 40 x 2 = 1600.

## Problems to fix
1. Discussion, Limitations, Conclusion missing.
2. The mass estimator is the paper's main payload idea but has no accuracy result (error, settling time, noise).
3. The prior (0.3 kg at exactly t = 5 to 5.6 s) uses the known pickup time and the middle of the tested mass range. Say so as an assumption (the grasp event is known to the system), or report AEGIS without it.
4. No ablation of AEGIS's own parts (heading governor, accel limit, adaptive bandwidth, arm reach limit). The with/without mass handling test is for the baselines only; a reader cannot tell which part gives the 12.7 pp.
5. Tuned constants with 4-5 digits (k_o = 2.8827, omega_g = 8.8835, zeta_q = 0.8007): say they came from the 40-candidate tuning search, or round them.
6. Tilt <= 100 deg as a success criterion is very lenient (a 100 deg tilt is upside-down flight). Justify or tighten (e.g. 45 deg) and report whether results change.
7. Accel limit 0.4 g on the command versus 0.5 g payload criterion: one sentence linking the two (the limit is set below the criterion so feedback cannot by itself violate it).
8. Payload is rigidly attached: no swing, no slip. Belongs in Limitations.
9. Uncited bibliography entries (about 16, e.g. mellinger2011, lee2015payload, mahony2012, tomic2017, hovakimyan2010, hanover2022, brescianini2020): cite them in the Introduction/related work or delete them.
10. Fig. 1 is two images at 0.49 linewidth inside one column: check the labels are readable at print size.
11. Wind 2.07-4.14 m/s RMS on a 1.5 kg vehicle: one line on how the wind force is computed (drag model, area, coefficient).

## Our payload work not in the draft
Sahil's results live in `Findings/Capstone/01_analytical_kinematics_mass.md`, `02_arm_as_tail.md`, `Findings/Payload/01_swing_exploit_AB.md`.
Important: they come from our wall aerial manipulator (3 active joints, coupled NMPC with momentum observer), not the AEGIS 4-joint robot. State the platform if they go in.

| our result | where it fits | why it helps the paper |
|---|---|---|
| Same joint-torque mass formula, measured: 100 g -> 99.4 g, 200 g -> 199.6 g, settles in ~0.2 s, ~5 g noise | Payload mass estimation | fills problem 2 |
| A 10 % thrust loss: joint-torque estimate -0.0002 kg; base-force estimate 0.1705 kg (wrong) | Payload mass estimation | the reason to use arm torques instead of thrust; strongest single argument for the method |
| Closed-form PoE kinematics, IK 18x faster than numerical, FK error 4e-16 | Methodology (J_c, r_c come from the arm model) | supports the fast model terms |
| Load-unaware control about 10x worse | Results / Discussion | an ablation of payload awareness |
| Arm as a tail: moving the arm with a 250 g block matches rigid flight with no block at equal rotor energy; the cost is servo torque at its limit; RL learns it but is 3-10x less accurate | Discussion / Future work | a use of the arm the draft does not consider |
| Slung-load swing exploit: planning with the swing settles 2 m moves in 1.62 s vs 4.35 s for a normal move, 23 vs 54 N s thrust | Limitations / Future work | answers the rigid-payload limitation |
| Servo torque limit: our shoulder limit caps the load at 242 g | Limitations | 0.4 kg payloads need a stated actuator-torque check on the AEGIS arm |

Ashish's earlier analytical-method summary (`~/Downloads/temp/Analytical_Method_Results.pdf`: 96 % mass accuracy, tracking 38.7 -> 19.8 cm) does not match the draft's 16.1 cm median RMSE; check which setup each comes from and use one set of numbers.

## Correction after reading Ashish's repo (2026-12-04 15:20 EST)
Repo cloned to `~/arm_optimal/Capstone_Ashish_Sahil` (git@github.com:Yami1106/Capstone_Ashish_Sahil, head d44e26f). Updated draft: `2026-12-04_1501_AEGIS_draft_v2/main.tex`.
- Every draft number checked against `Plots/AEGIS/data/k_descriptive.json`: all correct.
- Dropped from my list: the arm-as-tail item (on the AEGIS robot the tail was tested and rejected, no heading gain) and the servo-limit item (AEGIS servos: 3 N m stall, no issue at 0.4 kg).
- Points 3-7, 9, 11 above are fixed in v2 from the repo's own evidence (mass accuracy 96.4 %, prior 1963 vs 1576 of 2240, AEGIS vs no-governor +6.1 pp, drag model, tuning budget).
