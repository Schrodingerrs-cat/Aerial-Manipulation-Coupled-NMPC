# How the NMPC (N) and the decoupled baseline (B) work, how coupling enters the code, what the results are, and where N fails

Written 9 Dec 2026 for someone who has not seen this project. Every number below is taken from a file in this repo or from the teammate's raw result files on `origin/payload-swing`; the source is named next to it. Claims are labelled **observed** (measured), **hypothesis** (plausible, not isolated by an experiment) or **verified check** (an explicit test passed).

Contents
1. The robot and the task in plain words
2. What "coupling" means physically
3. How coupling is written in the code (the formulas)
4. The "decoupled" version of the model (the ablation Nd)
5. The NMPC N, step by step
6. The baseline B, step by step
7. N and B side by side
8. Results
9. Where N failed, and why
10. What this document does not prove

---

## 1. The robot and the task in plain words

* **Robot.** A normal quadrotor (4 rotors, 1.05 kg) with a 3-joint arm (0.47 kg: link1 0.12, link2 0.15, link3 0.10, hand 0.10) hanging below it. Total 1.52 kg, so the arm is about a third of the mass. At the end of the arm is a rubber pad (a sphere of radius 12 mm) used as the "pen".
* **Wall.** A flat wall at x = 0.8 m. The pad presses on it with a spring-like contact (stiffness 600 N/m, damping 8 N s/m, friction coefficient 0.15). Pressing 6 mm deep gives about 3.6 N, so the push limit is 4 N.
* **Task.** The drone must stay at a fixed hover point (0.508, 0, 1.2 m) while the arm moves the pad along a path on the wall (a line, a circle, a rounded triangle) with the pad staying in contact. Phases, in order: `hover` → `position` (arm moves to a point 4 cm from the wall) → `approach` (slow, 2 cm/s) → `settle` (contact confirmed) → `trace` (follow the path) → `endhold` → `release` → `retreat` → `done`, with a bounded `recover` phase if contact is lost. Source: `Code/ocrl/am3_task.py`, `Code/config/am3_task_v1.json`.
* **What the controller can measure.** Drone position, attitude, velocities, joint angles and speeds, rotor speeds, all with sensor noise (0.1 mm, 0.01 deg, 1 mm/s in my gate runs; a 10 mN wall-force reading is used only by the task logic to decide "touching / not touching"). There is no force sensor at the pad in the teammate's final deck.
* **What the controller commands.** Seven numbers: four rotor speeds (rad/s) and three joint torques (N m).
* **The plant.** The "real" robot is a MuJoCo simulation (`Code/ocrl/am3_plant.py`, model `Code/model/aerial_manipulator_v3.xml`). The controllers never see MuJoCo's internals; the NMPC has its own separate model (section 3).
* **Why it is hard.** The pen has to be accurate to millimetres while the arm moves and the wall pushes back, and the robot is under-actuated: a quadrotor can only push along its own "up" axis, so to push sideways it has to tilt.

## 2. What "coupling" means physically

Three things act on each other:

1. **Arm → drone.** When a joint accelerates, the arm pushes back on the drone body with an equal and opposite internal force. The drone twists and shifts even though no rotor changed. Also, when the arm swings, the combined centre of mass shifts, so the drone's balance changes.
2. **Drone → pen.** If the drone drifts or tilts, the pen at the end of the arm moves with it.
3. **Wall → everything.** When the pad touches the wall, the wall force acts on the pad and passes through the arm into the drone body.

A controller that ignores (1) sees the drone move "for no reason" and only reacts after the error has built up. A controller that models it can cancel the push in advance. That is the whole idea of the coupled NMPC.

I measured this in MuJoCo, with no controller involved (`Findings/Physics/physics_isolation_2026-10-30.md`): a 0.05 N m joint pulse gives the base a pitch acceleration of −27.666 rad/s², and the coupling formula in section 3 predicts −27.658. The total centre of mass accelerates only 0.0007–0.003 m/s² for the same pulse, because arm–drone reaction forces are internal.

## 3. How coupling is written in the code

All of this is in `Code/ocrl/am3_pred.py` (class `AMPred3`), built from `Code/config/am3_design_v3.json` only.

### 3.1 The state and the commands

State x has 23 numbers:

| part | size | meaning |
|---|---|---|
| p | 3 | drone base position in the world |
| Q | 4 | base orientation as a quaternion (w, x, y, z) |
| v | 3 | base velocity in the world |
| ω | 3 | base angular velocity in the body frame |
| q | 3 | joint angles |
| q̇ | 3 | joint speeds |
| Ω | 4 | rotor speeds |

Commands u have 7 numbers: Ω_cmd (4 rotor speeds) and τ (3 joint torques). In the code this is `x = [p, Q, v, w, q, qd, Om]` and `u = [Om_cmd(4), tau(3)]`.

The model also has a 2-number "correction" d (a wall-normal force and a pitch moment). Plain N always has d = 0. It exists only for the observer and learned variants.

### 3.2 The generalised velocity

The code collects the motion into one vector of 9 numbers

    ν = (v, ω, q̇)         # base linear velocity (3), base angular velocity (3), joint speeds (3)

and writes the equation of motion in the standard robot form

    M(R, q) · ν̇  +  b(x)  +  G(x)  =  τ_rotors  +  S^T (τ − D q̇)  +  J_C^T f_C  [+ J_C^T n d₁ + E_pitch d₂]

Plain words, term by term:

* `M(R, q)` is the **9×9 mass matrix** of the whole robot. It depends on the arm posture q and the drone attitude R.
* `b(x)` is the **velocity bias** (Coriolis and centrifugal terms): forces that appear only because things are moving and rotating.
* `G(x)` is **gravity** pulling on every body.
* `τ_rotors` is what the four rotors do: a total thrust along the body z axis, and moments from unequal thrusts and from rotor reaction torque.
* `S^T (τ − D q̇)` puts the joint torques into the three joint rows (joint damping D = 0.01 N m s/rad).
* `J_C^T f_C` is the **wall force** mapped onto the nine coordinates through the contact Jacobian `J_C`.

The code solves this for the accelerations with one linear solve: `nud = ca.solve(M, rhs)` where `rhs = tau_rot + tau_j + tau_c_gen − bvel − Gv`.

### 3.3 Where the mass matrix comes from (this is where the coupling is)

The code loops over five rigid bodies: the airframe, link1, link2, link3, and the hand (plus an optional payload point mass). For each body i with mass mᵢ, centre of mass position, rotation and inertia Iᵢ, it computes two Jacobians (how the body's centre moves and rotates when each of the nine coordinates moves):

    Jv_i = [ I₃ ,  −R·hat(c_i) ,  R·Jr_i ]     # linear velocity of body i's centre
    Jw_i = [ 0  ,   R           ,  R·Jo_i ]     # angular velocity of body i

The three column blocks are: base translation, base rotation, joint motion. Then

    M  =  Σᵢ  mᵢ · Jv_iᵀ Jv_i  +  Jw_iᵀ I_i^W Jw_i

(in the code: `M += mi * Jv.T @ Jv + Jw.T @ IW @ Jw`). Because every body's Jacobian has both a "base" part and a "joint" part, the matrix `M` has **non-zero off-diagonal blocks**:

    M = [ M_bb   M_bq ]      M_bb : 6×6  base only
        [ M_qb   M_qq ]      M_qq : 3×3  joints only
                             M_bq = M_qbᵀ : 6×3  the COUPLING block

Solving for the base accelerations gives, schematically,

    ν̇_base = M_bb⁻¹ ( forces on the base  −  M_bq · q̈ − …)

so **an arm acceleration q̈ appears directly in the base acceleration** through `M_bq`. That is the "arm twists the drone" effect, and it is exactly the term I checked against MuJoCo (−27.666 vs −27.658 rad/s²).

The bias `b` is built by differentiating the Jacobians along the motion (`a0 = jacobian(Jv @ nu, kin) @ kind`), so it contains the "arm swings, drone feels centrifugal-type forces" effect.

### 3.4 Rotors and motor lag

* Thrust of rotor i: `f_i = k_f · Ω_i²`, with `k_f = f_max / Ω_max² = 10 N / 1800² `.
* Total force: `R · (0, 0, Σ f_i)`. Moment: for each rotor, `r_i × (0,0,f_i)` plus a reaction torque `s_i · k_m · f_i` about z (`spin_reaction_sign` = [1, −1, 1, −1], `km_over_kf` = 0.016 m).
* Rotor speed follows the command with a first-order lag whose time constant is 40 ms speeding up and 60 ms slowing down, blended smoothly by a sigmoid: `Ω̇ = (u − Ω) / τ_m`, `τ_m = τ_down + (τ_up − τ_down)·sigmoid((u − Ω)/10)`.
* Limits: thrust per rotor from 0.1 N to 10 N, i.e. rotor speed 180 to 1800 rad/s.

### 3.5 The wall contact in the model

The pad centre is at `pT = p + R·r_pad`. The gap to the wall is `g = x_wall − pT_x − r_pad`. The model uses a **smoothed** spring-damper:

* penetration `δ = ε_g · softplus(−g/ε_g)` (a smooth version of max(−g, 0), ε_g = 1e-5 m)
* normal force `a = k·δ + c·v_c` (spring plus damper), then a smooth cut-off so the force is never negative (ε_F = 1e-3 N)
* friction `f_t = −μ · F_n · v_t / sqrt(|v_t|² + v_eps²)` (a smooth Coulomb friction, v_eps = 2 mm/s)
* total contact force `f_C = n · F_n + f_t`, mapped to generalised forces with `J_C^T`.

The smoothing exists so the optimiser has usable derivatives.

### 3.6 How the model is turned into a time step

Inside the NMPC the continuous model `ẋ = f(x, u, d)` is integrated by 4th-order Runge–Kutta with 4 sub-steps over one 20 ms control period (so 5 ms sub-steps), and the quaternion is renormalised after each sub-step (`Formulation.__init__` in `am3_nmpc.py`).

### 3.7 What is *not* in the model, deliberately

The model does not read MuJoCo. It uses the declared design parameters (masses, inertias, link lengths, rotor map, nominal contact stiffness). So when the real simulation differs (extra load, slower motors, softer wall), the model is wrong and the controller does not know it. That is the root of every N failure in section 9.

## 4. The "decoupled" version of the model (ablation Nd)

Plan s7.1 asks: what happens if the NMPC uses a model that ignores the base–arm coupling? In the code that is `AMPred3(coupling="decoupled")` (`am3_pred.py`), selected by `NMPC(coupling="decoupled")` in `am3_ctrl_n.py`. It changes exactly two things:

1. **The mass matrix is cut into two blocks**, dropping `M_bq`:

       M_dec = [ M_bb   0   ]
               [ 0     M_qq ]

   (`M = vertcat(horzcat(M[0:6,0:6], zeros(6,3)), horzcat(zeros(3,6), M[6:9,6:9]))`)
2. **The bias term is computed per block** with the other block's velocities set to zero. The base part of the bias sees only base velocities, the joint part sees only joint velocities (`bf(xb0)[0:6]` and `bf(xj0)[6:9]`). Gravity is **kept** in full.

Everything else is identical: cost, constraints, solver settings, horizon. The plant (MuJoCo) is *never* changed; the real robot is always fully coupled. So Nd is "NMPC that believes the arm and the drone do not push on each other."

Result (**observed**, development runs `Code/results/am3_runs/dev_Nd_*`, `Findings/Codebase/controllers_v3.md`): Nd diverged about 0.4 s after the arm started to move, with an abort logged. Note this is a development observation, not a frozen-gate result; my 30 Oct STATUS table marks the Nd/D/L results as predating the audit and needing a rerun before being claimed.

The arm controller of B uses `AMPred3(coupling="decoupled")` too, but only for its own joint-space model (section 6).

## 5. The NMPC N, step by step

Files: `Code/ocrl/am3_nmpc.py` (problem), `Code/ocrl/am3_ctrl_n.py` (the loop around it).

### 5.1 One control cycle, every 20 ms (50 Hz)

1. **Measure** the noisy state `xm`.
2. **Compensate the delay.** Commands have one control period (20 ms) of latency, so the measured state is rolled forward one period with the command that is still pending: `xh = step(xm, u_pend)` (in `NMPC.compute`). The optimiser then starts from where the robot will be when the new command takes effect.
3. **Look up the references** for the next 11 time steps from the task (`task.horizon(N+1, h)`): where the pad should be, how fast, which phase.
4. **Solve** the optimisation problem below (acados SQP-RTI, one linearisation per cycle, warm-started from the previous solution shifted by one step).
5. **Apply only the first command** `U[:,0]` and discard the rest. Next cycle solve again. This is "receding horizon" control.
6. If the solver reports failure, reset it and retry once from a cold start; if that also fails, hold the previous command (this is logged as `fallback`).

### 5.2 The optimisation problem

Horizon: N = 10 steps of h = 20 ms, so the controller plans 0.2 s ahead. Unknowns: 11 states and 10 commands (7 numbers each). Minimise

    J = Σ_{k=0}^{9} [ ‖r_k‖² + ρ·‖s_k‖² + ρ·Σ s_k ]  +  ‖r_N‖² + ρ‖s_N‖² + ρ Σ s_N

subject to

    x₀ = measured (propagated) state
    x_{k+1} = F(x_k, u_k)                 (the RK4 step of the coupled model)
    Ω_min ≤ u_k[0:4] ≤ Ω_max             (hard: rotor speeds)
    −τ_c ≤ u_k[4:7] ≤ τ_c                (hard: joint torques, τ_c = 1 N m)
    h(x_k) ≤ s_k,  s_k ≥ 0               (soft: the constraints in 5.4)

with ρ = 1000 (a heavy penalty on any violation). Soft constraints mean the solver can always find an answer: it pays for a violation instead of becoming infeasible.

### 5.3 The cost residuals `r_k` (what N tries to keep small)

Each residual is a quantity divided by a "scale" (so that 1.0 means "about this much error is acceptable"), then multiplied by a weight. From `_residual`:

| residual | formula | scale σ | weight (trace phase / other) |
|---|---|---|---|
| pad position error | `(pad_pos − pad_ref)/σ` | 1 mm (wall-normal x), 2 mm (y, z) | 3.0 / 2.0 |
| pad velocity error | `(pad_vel − vel_ref)/σ` | 5 mm/s | 1.5 / 1.0 |
| **base position error** | `(base_pos − BASE)/σ` | 5 mm | 6.0 / 6.0 |
| base velocity | `v/σ` | 0.02 m/s | 2.0 |
| attitude (small angle, incl. yaw) | `rotation_vector/σ` | 0.05 rad | 0.3 |
| base angular rate | `ω/σ` | 0.2 rad/s | 1.0 |
| joint rates | `q̇/σ` | 0.5 rad/s | 0.2 |
| command change | `(u − u_prev)/scale` | 100 rad/s (rotors), 0.2 N m (joints) | 0.3 |

That is 21 state residuals per stage plus 7 command-change residuals; the final stage uses only the 21 state residuals (no terminal LQR, no separate terminal cost). The weights are "square-root weights" because the cost is a sum of squares. Important design choices (documented in `controllers_v3.md`):

* The **base reference is fixed** for the whole run. The drone is told "stay here", and the pad is told "follow the path". Both are objectives at once; the optimiser decides how the arm and rotors share the work. This is where the coupled model pays off: it knows arm motion will push the drone and pre-compensates.
* **No orientation reference**, **no force set-point**, no alignment term. The only contact variable is a gap reference of 1 mm of indentation (so the pad is asked to press about 1 mm into the wall, which at 600 N/m is roughly 0.6 N).
* Contact force is **never measured by the NMPC**. The model predicts it from its spring-damper law. The measured force only drives the task's phase logic.

### 5.4 The soft constraints (17 of them, each normalised by a scale)

1. tilt ≤ 15° (via `R33`, the z–z element of the rotation matrix)
2. each joint ≤ its operational upper limit and ≥ lower limit (6 constraints; operational ranges q1 ±35°, q2 [−80°, −5°], q3 [−125°, −30°])
3. each joint speed within ±3 rad/s (6 constraints)
4. predicted wall force + correction ≤ 4 N
5. closing speed toward the wall ≤ 0.04 m/s during approach/recover/position, ≤ 0.5 m/s otherwise
6. elbow and wrist height kept below the rotor plane (2 constraints, so the arm does not swing into the propellers)

### 5.5 The solver

* acados, Gauss–Newton Hessian, `PARTIAL_CONDENSING_HPIPM` QP solver, RTI (real-time iteration: a single quasi-Newton step per cycle rather than iterating to convergence). Typical solve ~10–15 ms.
* The same CasADi expressions feed both an IPOPT "reference" solver and the acados solver, so cost and constraints are identical by construction; parity at four task states was checked (cost agrees to 1e-9 relative, first command to 1e-4 rad/s; `results/am3_predictor/solver_parity.json`) — **verified check**.
* **Timing caveat (observed):** quiet-machine N median cycle is 15 ms, and about 1.5 % of cycles exceed the 20 ms budget. When late results are discarded (deadline enforced), N loses control. So N is not strictly real-time compliant; the accuracy numbers are functional, not timing, results.

### 5.6 Tuning honesty

The weights started from a first guess and were tuned on development scenarios (8 weight sets on fast paths). The wall-normal pad weight was doubled after one contact loss in a validation scenario, so that validation list is no longer untouched. The held-out lists were never used for tuning.

## 6. The baseline B, step by step

Files: `Code/ocrl/am3_ctrl_b.py` (v5, used for the comparison), gains in `Code/config/am3_b_gains_v5.json`, separation check `Code/scripts/am3_check_b_separation.py`.

B is **two independent controllers that exchange nothing** at run time. The physical robot is still fully coupled; only the information is cut. That is what makes it a fair "what happens if you design the drone and the arm separately" baseline.

### 6.1 DroneController (4 outputs: rotor speeds)

Inputs: drone position, attitude, velocity, angular velocity, rotor speeds. It knows no joint angle, no task phase, no wall force. Fixed design constants: total mass m = 1.52 kg, a declared locked-posture centre of mass `rc` and inertia `Jn` (0.0089 / 0.0167 / 0.0114 kg m²), and a moment trim read once from the rotor telemetry at t = 0.

Step by step (this is a standard geometric hover controller):

1. Predict the state over the command latency (1.5 control periods, 7.5 ms): `ep = p + 1.5·T0·v − BASE`.
2. Desired acceleration: `a_d = −kp·ep − kd·v − ki·∫ep` with kp = 4.79, kd = 5.15, ki = 1.23.
3. Desired force: `Fd = m·(a_d + g·ez)`. Desired body z axis `b3 = Fd/‖Fd‖`; desired rotation `Rd = [b2×b3, b2, b3]` with `b2 = (b3 × x̂)/‖·‖`.
4. Attitude error: `eR = ½·vee(Rdᵀ R − Rᵀ Rd)`.
5. Moment: `Mb = −J·(w_att²·eR + 2ζ·w_att·ω + ki_att·∫eR) + ω × Jω`, then add the thrust-offset moment `rc × (0,0,T)` and the trim `Mbias`; `w_att` = 11.58 rad/s, ζ = 1, `ki_att` = 454.
6. Thrust: `T = Fd · R[:,2]`.
7. Allocation: solve `[T, Mx, My, Mz] = A f` for the four rotor thrusts (`f = A⁻¹[T, Mb]`, clipped to [0.1, 10] N), then `Ω = sqrt(f / k_f)`.

The key point: the attitude loop uses the **fixed locked-posture inertia** `Jn`. It cannot know where the arm currently is.

### 6.2 ArmController (3 outputs: joint torques)

Inputs: joint angles and speeds, plus its own pad reference from the task. It knows nothing about the drone state.

1. **Assumed mounting:** it pretends the drone sits exactly at BASE with a pitch `θ = atan(F_ref/(m g))` derived only from the wall force `F_ref = k·max(−gap, 0)` it intends to apply (0 pitch in free flight).
2. **Inverse kinematics:** 8 Newton iterations `q_ref ← q_ref + J⁻¹ (target − fk(q_ref))` to find joint angles that put the pad at the target in that assumed base frame. Joint velocity and acceleration references follow from `J⁻¹` and its finite-difference derivative.
3. **Computed-torque law** using the *decoupled* model of the arm alone:

       τ = M_qq(q_ref)·q̈_ref + h(q_ref) + D·q̇_ref − J_Cᵀ F_c + kp_joint·(q_ref − q) + kd_joint·(q̇_ref − q̇)

   with `kp_joint` = 0.995 and `kd_joint` = 0.0185, clipped to ±1 N m. `h` is bias plus gravity of the arm block only.

No feedback of the measured pad position (that would need the drone pose). No term for the arm's reaction on the drone.

### 6.3 Information removed relative to the earlier B v4 (and verified)

(1) wall-force feedforward into the drone thrust, (2) task phase and pad reference into the drone controller, (3) measured pad position (hence drone pose) into the arm, (4) the drone-derived gap into the shared task logic, (5) the drone state into the arm's IK base pose. `am3_check_b_separation.py` confirms bit-exact invariance of rotor commands to arm states and of joint torques to drone states — **verified check**.

### 6.4 Rate and tuning differences you must remember

B runs at **200 Hz with 5 ms latency**; N runs at **50 Hz with 20 ms latency and a 0.2 s preview**. B's gains came from a larger search (and its v3 was unstable until it was retuned for stationary hover); N's weights came from a small search. So B-vs-N is a *practical* comparison (architecture, model, rate, tuning together), **not** a clean isolation of the coupling term. That is also why I called Nd (same NMPC, only the coupling cut) the cleaner ablation.

## 7. N and B side by side

| | N (coupled NMPC) | B (separate controllers) |
|---|---|---|
| Structure | one optimiser, 7 outputs | drone geometric controller (4) + arm computed-torque (3) |
| Knows arm→drone push | yes, through `M_bq` and the bias | no |
| Knows drone→pen motion | yes, pad position is `p + R·r_pad` in the model | no (arm assumes fixed base) |
| Plans ahead | 0.2 s, 10 steps | no (short kinematic prediction of 7.5 ms) |
| Constraints | tilt, joints, force, closing speed as soft constraints; rotor and torque hard | only clipping of rotors and joint torque |
| Rate / latency | 50 Hz / 20 ms | 200 Hz / 5 ms |
| Inertia used for attitude | full posture-dependent matrix | fixed locked-posture 0.0167 kg m² |

## 8. Results

### 8.1 Physics checks (no controller can fool these)
Source: `Findings/Physics/physics_isolation_2026-10-30.md`.

* A 0.05 N m joint pulse accelerates the base pitch at −27.666 rad/s² (MuJoCo) against −27.658 predicted by the coupling term; roll/yaw likewise (q3: 10.568 vs 10.561; yaw from q1: −14.08 vs −14.09).
* With the free arm, the effective pitch inertia about the COM is **0.0027 kg m²**, six times smaller than the 0.0167 that B's attitude loop assumes.
* Freeze the rotors at hover trim and replay N's joint-torque schedule: the base deviates 0.38 mm at 0.5 s, 4.3 mm at 1.0 s, 12.8 mm at 1.25 s, 77 mm at 1.5 s (tilt 25°). Freeze the joint torques too and it stays below 0.002 mm. So the arm motion alone destabilises an uncontrolled drone.

### 8.2 Free-flight arm loops, no wall (B v5 vs N)
Source: `Findings/Physics/arm_motion_vs_hover_2026-10-30.md`, one seed, nominal plant.

| arm loop (scale / s per leg) | B base displacement | N base displacement | B tilt | N tilt |
|---|---|---|---|---|
| 0.5 / 3.0 | 30 mm | 0.3 mm | 0.30° | 0.26° |
| 1.0 / 1.5 | 76 mm | 0.3 mm | 2.6° | 0.32° |
| 1.0 / 0.8 | 77 mm | 0.3 mm | 7.3° | 0.9° |
| 1.5 / 0.8 | 129 mm | 0.4 mm | 12.3° | 1.28° |

B hovers at 0.81 mm before the command, so the displacement is caused by the arm motion. B recovers afterwards (no collapse in these loops). The displacement depends more on how far the joints move than on how fast, which points to a posture-dependent COM shift that B's fixed model cannot follow (**hypothesis**, not isolated).

Hard cases: a clean 6 cm, 2 Hz circle with the arm makes **B lose control in all four seeds** (failsafe at tilt 40°, about 1.9 s after the motion starts) while **N completes** with base 6 mm, tilt 9.9°, pad error 1.2 mm RMS (**observed, reproducible**). N is near its own limit there: rotor speeds change 80 %. The earlier "oscillation" case is contaminated by a wall collision at 3.784 s and should not be cited as a clean free-flight failure.

### 8.3 Held-out gate, 30 scenarios (27 wall tasks, 3 free-arm motions)
Source: `Findings/Codebase/nominal_gate_v2.md`, acceptance v2 (base ≤ 20 mm, tilt ≤ 15°, pad RMS ≤ 3 mm, coverage ≥ 0.95, endpoint ≤ 5 mm, peak force ≤ 4 N, ≤ 2 contact losses, rotor reserve ≥ 0.3 N, final gap ≥ 50 mm).

| | completed | meets all criteria | base error max (median / worst) | trace RMS (median / worst) |
|---|---|---|---|---|
| N | 30/30 | **29/30** | 0.58 mm / 113.8 mm | 0.42 / 0.91 mm |
| B (v4) | 30/30 | **0/30** | 33.3 / 74.4 mm | 18.3 / 25.7 mm |
| B (v5, separated) | — | **0/30** | 29.8 mm median | — |

N's one miss (`heldout2_07`) is a free-arm scenario that starts at a joint limit and needs a waypoint outside the allowed joint range (7 mm residual in inverse kinematics). It is an infeasible scenario, not a controller failure; no feasibility screen existed.

Recorded circle trace (B v5 vs N, `Media_results/AM3_BvsN_circle_2026-10-30_sepB/circle_metrics.json`): trace RMS 14.9 mm vs 0.43 mm, base max 22.9 mm vs 0.50 mm (these are the numbers on slide 9 of the teammate's deck).

### 8.4 The final 20-condition benchmark (teammate, no force sensor)
Source: raw JSONs on `origin/payload-swing` (`Code/results/am3_write/bench/…nofs_*`), recomputed by me on 9 Dec. Task: write text on the wall with a 5 cm letter height at 5 cm/s, lab-level sensor noise, 20 model-error conditions × 15 runs = 300 runs per controller. "Completed" = every stroke written without a failsafe (tilt > 40° or base > 25 cm off).

| controller | completed | typical pen error | runs that also meet RMS ≤ 3 mm, base ≤ 20 mm, tilt ≤ 15° |
|---|---|---|---|
| plain NMPC | 225 / 300 | 1.65 mm | 150 |
| + disturbance observer | 212 / 300 | 2.51 mm | 169 |
| + motor-lag identification | 271 / 300 | 2.41 mm | 219 |
| + wall-stiffness adaptation | 300 / 300 | 2.55 mm | 196 |
| RL only (R33) | 275 / 300 | 1.92 mm | 225 |
| hybrid (NMPC + learned correction) | 300 / 300 | 1.33 mm | 298 (239 also with peak force ≤ 4 N) |

Nominal robot, plain NMPC: 15/15 runs at 1.127 mm. Per-condition counts for plain N are in section 9.

The deck's headline counts all reproduce from the raw files. Two things the deck does not say: "completed" is a weaker bar than the accuracy bar above, and the hybrid exceeds 4 N in 60 of 300 runs (20 %; worst 13.6 N on `wall_k6`).

## 9. Where N failed, and why

Plain N, 15 runs per condition (raw files above):

| condition | N result | label |
|---|---|---|
| nominal robot | 15/15, 1.13 mm | — |
| payload 100 g and 200 g added (unknown to N) | 0/15 and 0/15 | experimentally observed |
| motors 1.5× slower | 15/15 | — |
| motors 2× slower | 0/15 | experimentally observed |
| motors 3× slower | 0/15 | experimentally observed |
| thrust 10 % weaker (`kf90`) | 15/15, 1.96 mm | — |
| thrust 15 % weaker (`kf85`) | 15/15 but 3.54 mm, peak 4.96 N | accuracy and force limit degraded |
| `combo` (several errors together) | 0/15 | experimentally observed |
| wall 2× softer (`wall_soft`) | 15/15 but 13.6 mm | completes, inaccurate |
| wall 5× softer (`wall_k02`) | 15/15 but 29.8 mm | completes, inaccurate |
| wall grippy (more friction) | 15/15 but 5.8 mm | degraded |
| wind, gust, 3× damping, fast approach, stiff walls | 15/15, 1.1–1.7 mm | — |

**Why each one fails.** Every case has the same root: N trusts its model completely, and each failing condition makes some part of the model wrong.

1. **Payload (0/15).** The extra mass hangs on the hand. The model's `M`, `b` and `G` no longer match the robot, so the predicted drone motion and the thrust needed to hold the hover are wrong. My own audit (`Findings/Audits/2026-11-06_AUDIT.md`, **observed**) found that N loses control in hover at 75–100 g after joint 2 reaches its upper operational limit; it is not a rotor or joint-torque saturation, and it is not a bug in the mismatch code. The two correction channels I had (a wall-normal force and a pitch moment) could only cover about 5–8 % of the payload's generalised-force error. A positive control confirms it is the model: giving N the **true** payload model passes the payload panel 22/22, while nominal N fails 11/11 (runaway only with the 7.9° joint-2 margin). Classical fix by the teammate: a disturbance observer that estimates 6 body forces/moments and 3 joint torques (9 channels) and adds them to the model; it fixed the load cases (15/15 for 100 g and 200 g).
2. **Slower motors (0/15 at 2× and 3×).** **Hypothesis**: the model assumes a 40/60 ms rotor lag; with a much slower real lag the thrust the optimiser expects in 20 ms does not arrive, so each command is too weak or late and the loop becomes oscillatory, because the 0.2 s horizon is short compared with the real lag. I have not isolated this with an experiment. The teammate's observer makes it **worse** (it mistakes the slow response for an external push: NMPC 225 → 212 runs), and a separate lag identification (fitting `Ω(k) − u = (Ω(k−1) − u)·e^(−h/τ)` over 59 candidate τ values in 2 s) fixes it (212 → 271).
3. **Soft or odd walls (completes but 13.6–29.8 mm).** **Hypothesis**: the model's wall stiffness is 600 N/m and its indentation target is 1 mm; if the real wall is softer, the same pad position gives a much smaller push, the pad keeps pushing deeper than planned, and the error builds up. Teammate's fix: estimate stiffness = felt push / expected push and adjust the depth (the 300/300 row).
4. **Thrust weaker (`kf85`).** N still completes but the rotors saturate more and the push exceeds 4 N.
5. **N is not real-time safe (observed).** About 1.5 % of cycles exceed 20 ms; when late results are discarded N loses control. This was measured on v1 code and not repeated.
6. **One scenario failure in the gate** was infeasible by construction (section 8.3), so I do not count it as an N deficiency.
7. **Learned fixes have their own failures.** End-to-end RL fails on motors 3× slower (0/15) and partly on `combo` (10/15) and payload 200 g (10/15); the hybrid has contact force spikes (20 % of runs above 4 N). Under CLAUDE.md these are labelled experimentally observed, not validated limitations.

### What is *not* a valid failure of N

Not counted as controller failures: the infeasible free-arm scenario; the contaminated "oscillation" case where B hit the wall; the earlier mm_027 thrust case where B failed before the arm moved.

## 10. What this document does not prove

* The coupling matters for B's drift (the measured displacement is real) but I did **not** run the experiment that adds coupling terms to B alone, so I cannot say the missing coupling is the only reason B drifts. B's fixed inertia (6× too big), its slower-to-see feedback structure, its 200 Hz/5 ms design and its tuning all differ from N.
* The Nd divergence is from development runs and should be rerun on the frozen code before it is cited as a gate result.
* My explanations for slow-motor and soft-wall failures are hypotheses.
* The 20-condition benchmark and its fixes are the teammate's work. I checked that the headline counts reproduce from the raw files, but I have **not** checked that the test conditions are held out from the RL/hybrid training ranges, and I have not watched the recorded clips. Per CLAUDE.md, a controller is not "done" until the simulation visibly shows it.
* Everything is simulation. The servo model has no real friction, and the propulsion and contact numbers are declared assumptions.

## Where to look in the repo

| topic | file |
|---|---|
| full robot model (mass matrix, rotors, contact) | `Code/ocrl/am3_pred.py` |
| NMPC problem and solver | `Code/ocrl/am3_nmpc.py`, `Code/ocrl/am3_ctrl_n.py` |
| baseline B | `Code/ocrl/am3_ctrl_b.py` |
| task phases, references | `Code/ocrl/am3_task.py`, `Code/config/am3_task_v1.json` |
| MuJoCo plant | `Code/ocrl/am3_plant.py`, `Code/model/aerial_manipulator_v3.xml` |
| design numbers | `Code/config/am3_design_v3.json` |
| acceptance criteria | `Code/config/am3_acceptance_v2.json` |
| physics checks | `Findings/Physics/` |
| gate and B vs N | `Findings/Codebase/nominal_gate_v2.md`, `controllers_v3.md` |
| payload audit | `Findings/Audits/2026-11-06_AUDIT.md`, `2026-11-06_PAYLOAD_CAUSALITY.md` |
| teammate's final results | branch `origin/payload-swing`, `Code/results/am3_write/bench/` |
