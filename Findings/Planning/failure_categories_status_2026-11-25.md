# Status of every N failure category (decision 25 Nov 2026)

User decision (25 Nov 2026): the only failure category pursued is **sensor bias and drift (IMU / estimator attitude error)**. Every other category is closed for this project: it is not used as evidence that N or any architecture fails, and it is not a target for learned methods. Only N works so far; D (tuned classical correction) and L (learned) have not yet shown a benefit on any case.

Labels follow CLAUDE.md: hypothesized mechanism / experimentally observed failure / validated controller limitation / physically infeasible / implementation or simulation failure. "Closed" means not pursued; it does not mean proven impossible. Where evidence is thin, it says so.

| Category | Closed as | What was observed | Why not a credible N failure |
|---|---|---|---|
| Payload mismatch (unknown 30-100 g at the arm tip) | Moot: model mismatch fixed by supplying the true model | N 0/60 on the payload family; N with the payload in its predictor passes 22/22 (audit addendum 2). Early excursion about 20-22 mm, mass independent | The failure goes away with the correct model, so it measures an unmodelled parameter, not a decision or optimisation limit. Two-channel oracle found no constant correction (0/12). No credible case where a correction exists |
| Contact mismatch (wall stiffness / position) | False alarm | Fail rate 22/60 train, 0.41 test; user viewed the recordings and judged them not to show a controller failure | No video-confirmed failure; the true-model control for contact is not yet written (`AMPred3` takes only payload, kf, tau), so the cause was never separated from the evaluator |
| Propulsion mismatch (thrust / torque scale) | Moot | N 30/60 fail; D fixes 12 of them | Overlaps with model mismatch; the true-model control (`kf_scale`, `tau_scale`) explains the failures. Not pursued |
| Tolerance-only failures (path RMS, coverage, endpoint) with no safety limit reached | False alarm | Dominant class in the shapes, speeds and curved-wall sweeps | Tracking quality outside tolerance is not a safety failure; the user rejected these as not sensible |
| Arm hits the wall / geometry collisions in shape sweeps | Infeasible or unsound task | Classified COLLISION in `am3_e18_credible_sweep.py` | Task geometry, not control; user rejected "rammed the arm into the wall" |
| Curved wall | Moot | Sweep rerun after a broad-phase bug fix; geometry check 12/12 OK | No credible N failure was established; not pursued |
| Wind gusts | Not run | Job cancelled before results | No evidence either way |
| Real-time (N takes about 32 ms per cycle against the 20 ms period) | Implementation limit, reported, not a control failure | Deadline-enforced N loses control at 4.6 s | Compute budget on this CPU; all results are offline simulation. Must be stated in every report; not a learned-method target |
| Basic flight (hover, start-up) | Not a failure case by definition | Mismatch-free N passes 180/180 (train) and 300/300 (test) | CLAUDE.md excludes basic flight failures |

## The target category

**Sensor bias and drift: attitude, gyro and velocity measurement error.** Status: experimentally observed failure (hard failures on three paths, one noise seed), not yet a validated limitation. Open items: video (job 2594908), 3 noise seeds, oracle recoverability (job 2594877), the bias-aware EKF baseline, and tracing the attitude-drift and gyro-bias cases. Definition and mechanism: `learned_correction_strategy_2026-11-25.md`, section 11 and section 1.

## Caveats

- "Closed" categories rest on audit evidence from 6-7 Nov and on viewing videos; the audit documents list these as unresolved at the time and later addenda explain them with true-model controls. I have not re-run them for this record.
- D and L have no demonstrated benefit anywhere yet. The tuned D fixes 39 of 141 hard IMU failures and breaks 9.
