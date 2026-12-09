# TACT: detailed notes per slide (story order, 2026-12-09)

Background for whoever presents a slide: what is on it, why, how it was done, and the questions it is likely to draw. The short script to speak is in `2026-12-09_0854_TACT_speaking_notes.md` and in each slide's notes pane.

Numbers on the slides are read from the result files when the deck is built. Deck: `2026-12-09_0854_TACT_RBE595_Final.pptx` (story order, 21 slides). Numbers quoted here are as of 2026-12-09 09:40, all rows complete. No force sensor anywhere; an ideal sensor appears only as one reference line on slide 19. RL row: R33. Hybrid: fine-tuned on the joint estimate. If a number here differs from the slide, the slide is right.

Words used throughout:

| Word | Meaning |
|---|---|
| Pen, pad | The 12 mm rubber ball at the end of the arm that touches the wall |
| Pen error | Distance between the pen and the letter it should be on, in the wall plane, root-mean-square over the time the pen is drawing |
| Run completed | Every stroke finished with no loss of control (tilt over 45° or the drone far off its path stops the run) |
| Condition | One way the real robot differs from the controller's model |
| Nominal | The robot is exactly what the model says |
| Lab noise | Position 0.3 mm, attitude 0.1°, velocity 5 mm/s, all correlated over 50 ms, plus encoder and rotor-speed noise |

---

## 1. Title

**Point of the slide.** One sentence of what the project is.

**The name.** TACT = Torque-based Aerial Contact Tracking. "Torque-based" because contact is felt from joint torques, not from a force sensor. "Tracking" because the task is to follow a reference path while touching.

**Likely questions.**
- *Is this hardware?* No. All results are simulation in MuJoCo. The robot model is our own, from lab work.
- *What did the proposal promise?* Precise contact control for a flying arm under model error, comparing NMPC, RL and NMPC with a learned correction. That is what this talk reports. Writing is the test task, not the goal.

**Tone.** Casual and friendly: "Hello everyone! I'm Sahil, and this is Aryan...". One sentence of what we did (an arm on a drone that writes on a wall, precisely, while flying), then into the story.

## 2. Drones own the sky. Next: drones that work

**Point.** The story opener. Drones already own the air for transport and looking; the next step is drones that do work by touching things.

**Today (left column).** Delivery, filming and mapping, visual inspection: all fly-and-look jobs.

**Next (right column).** Pick and place, contact inspection (a probe pressed on a surface), writing and marking at height. These need a tool that touches.

**Examples to have ready.** Ultrasonic thickness measurement on tanks and bridges (the probe must stay pressed), marking drill or weld positions, cleaning sensors or insulators, applying sealant or paint to a small patch.

**The research question (from the proposal).** Which model errors can classical estimation fix, and which need learning? Expectation: parameter errors (mass, thrust, motor lag) are handled classically; learning helps where an observer, which only reacts after the error appears, is too late, such as at touch-down. What we found: mostly as expected for parameters; learning was needed for wall changes; but the expected benefit at impact did not appear, the touch-down spikes remain (slide 20).

**Why it is hard.** A drone has no fixed base. Any push on the tool pushes the whole vehicle, and the vehicle can only push back by tilting. So accuracy in contact depends on the whole system, not just the arm.

**Likely questions.**
- *Why not a ground robot or a long pole?* Reach and access: façades, undersides of bridges, tanks.
- *What accuracy do those jobs need?* Millimetres for marking and probe placement. We aim for that level.

## 3. Aerial manipulation: a drone with an arm

**Point.** Aerial manipulation = an arm on a drone. Why precision is hard: drone, arm and wall cannot be controlled separately.

**The three couplings.**
1. Arm → drone. The arm is 0.47 kg on a 1.05 kg drone. Moving it shifts the centre of mass and applies reaction torques.
2. Drone → pen. The pen is at the end of an arm about 35 cm long (links 5, 16, 14 cm). One degree of tilt moves the pen by several millimetres.
3. Wall → both. The wall force acts at the pen, so it produces a force and a torque on the drone, and it exists only during contact.

**The evidence.** In the coupling study, a controller that ignores coupling (separate flight controller and arm controller) let the drone move 30 to 129 mm while the arm moved; the coupled NMPC kept it within 0.3 mm. On 30 held-out scenarios the separate controller passed none and the coupled one passed 29. Removing the coupling terms from the mass matrix inside NMPC made it diverge 0.4 s after the arm started to move.

**Likely questions.**
- *Is the "about 1 mm" the same test as the 3–13 cm?* No. 3–13 cm is drone drift in the coupling study; about 1 mm is pen error while writing. Both show the same thing, but say which is which if asked.

## 4. Our project scope

**Point.** The roadmap of the project and of the talk.

**The six steps.** (1) Model the whole system: drone, arm, wall. (2) Control it with coupled NMPC. (3) Stress-test it: 20 conditions where the real robot differs from the model. (4) Try the learning route: reinforcement learning, same tests. (5) Combine them: the hybrid. (6) Compare all on one benchmark.

**The question.** Which model errors can classical estimation fix, and which need learning? (From the proposal.)

**Two constraints said up front.** No force sensor at the pen (the robot feels the wall through its arm joints, slide 11). Everything is simulation (MuJoCo, realistic sensor noise).

**Likely questions.**
- *Why NMPC as the "state of the art"?* It is the standard model-based method for systems with nonlinear dynamics and hard limits, and it is used for aerial manipulators (Lunni et al. 2017).

## 5. Our robot model

**Point.** The robot and the assumptions. State the model, the measurements, and what is hidden. This is where the "no cheating" rules are set.

**The model.** Quadrotor with a yaw–shoulder–elbow arm. The wrist is locked at 20° because the task does not need it. Total 1.52 kg.
- State x, 23 numbers: position (3), attitude quaternion (4), velocity (3), body rate (3), joint angles (3), joint speeds (3), rotor speeds (4).
- Command u, 7 numbers: 4 rotor-speed commands, 3 joint torques (limit 1 N·m each).
- Dynamics: M(x)·ν̇ = S·u-terms + Jᵀ·F_wall − gravity − velocity terms, with ν the 9 generalized velocities (6 for the body, 3 for the joints). Rotors follow their commands through a first-order lag.
- Wall: a spring-damper along the normal (600 N/m, 8 N·s/m) with friction 0.15.

**Sign convention.** The drone faces +x toward the wall. The wall normal points back at the drone (−x). A positive force means the wall pushes on the pen. The true force is never negative: a wall cannot pull.

**What is measured.** What a lab with motion capture would give: pose and velocity (mocap + IMU), joint angles and speeds (encoders), rotor speeds (motor telemetry). All with lab noise, and delayed by one 20 ms control period.

**What is not available.** No force sensor at the pen. No knowledge of the condition (added load, slow motors, wind, wall properties).

**Simulation assumptions we accept.** Pose from mocap, rotor telemetry, wall location known, simulation only. These are stated, not hidden.

**Likely questions.**
- *Why no force sensor?* A pen or a probe tip does not have one; adding one changes the tool. The practical robot must feel contact from what it already measures.
- *Is rotor speed really available?* Yes, most motor controllers report it.
- *Is knowing the wall location realistic?* For a mapped structure, to a few millimetres. What happens when it is wrong is on slide 20.

**Assumptions to say out loud (on the slide).** Simulation in MuJoCo; drone 1.05 kg, arm 0.47 kg; three active joints, wrist locked; flat wall at a known location; motors with a first-order lag; no aerodynamic wall effect. The model is our own (Sahil, from earlier lab work), not course-supplied.

## 6. What others have done

**Point.** What exists, and what is different here.

**1. Rigid probe on a fully actuated drone.** Bodie et al. 2021 (T-RO, contact inspection) and Tognon et al. 2019 (RA-L, push-and-slide inspection): drones with tilted rotors that can push sideways without tilting; the "arm" is a fixed rod or probe; a force sensor at the tip. Alharbat et al. 2025 (RA-L) is an NMPC with admittance on such a drone, also with a force-torque sensor.

**2. Contact-aware MPC on a normal quadrotor.** Liu, Keviczky and Sun 2026 (arXiv preprint, not peer-reviewed; we read the abstract only): an underactuated quadrotor with a rigid one-joint arm, MPC on end-effector position and contact force, plus an INDI disturbance compensator, no force sensor. The closest to us.

**3. Learning.** Torrente et al. 2021: learn the model error of a quadrotor and use it inside MPC. Johannink et al. 2019: residual RL, a learned correction added to a classical controller's command. Our hybrid is between the two: the network corrects the model inside the optimiser, not the command.

**What is different here.** A normal quadrotor with a three-joint arm; no force sensor (momentum observer on the arm joints); a side-by-side comparison of NMPC, RL and a hybrid under the same 20 model errors.

**Likely questions.**
- *Why not a fully actuated drone?* Most drones are quadrotors; the harder case is the underactuated one, where pushing means tilting.

## 7. Our test: writing letters on a wall

**Point.** Why writing is a fair benchmark for precise contact.

**The clips.** Each slide shows a different text so the audience sees varied shapes: HI (this slide), ABCD (slide 10), MPC (slide 11), ROBOTICS (slide 18), RBE (slide 20). None of the texts has a W: the benchmark reference rounds corners with a 4 mm radius, and a W drawn that way reads like a U. That is the reference, not a tracking error, but it looks like one on screen. This one: hybrid controller (fine-tuned on the joint estimate) writing "HI" at 1.11 mm, peak 1.4 N, nominal robot, lab noise, no force sensor, real speed, no edits. The trace on the wall is where the pen touched.

**How a letter becomes a reference.**
1. Each capital letter is stored as a few straight strokes and arcs (a single-stroke font we wrote), in a unit box.
2. Strokes are scaled to the letter height (5 cm) and placed left to right on the wall.
3. Corners are rounded with a small radius (0.08 × letter height = 4 mm) so the pen does not have to stop at every corner; at sharp peaks such as in W the pen does stop, because rounding there removed too much of the letter.
4. Each piece is timed with a minimum-jerk profile, s(σ) = 10σ³ − 15σ⁴ + 6σ⁵, at a mean pen speed of 5 cm/s. This gives zero speed and acceleration at the ends, which the drone can follow.
5. Between strokes the pen lifts to 12 mm from the wall, travels, and approaches again.
6. The drone's own path is the pen path smoothed over 10 cm, kept within the arm's reach (3.5 cm sideways, 3 cm up and down). The drone goes where the writing goes; the arm draws the detail.

**Phases of one stroke.** Position (pen up) → approach → settle → trace → release → lift → travel. The switch from approach to trace needs to know the pen has touched; that comes from the contact estimate (slide 11).

**How the push is set.** While tracing, the pen reference sits 1 mm inside the wall surface. The model wall has a stiffness of 600 N/m, so 1 mm gives 0.6 N. There is no force term in the cost.

**The metric.** Pen error (see table above). Force is recorded but is a limit, not a goal.

**Benchmark sentences.** "HELLO WPI", "AERIAL ROBOT", "THE QUICK BROWN", "FOX JUMPS OVER", "THE LAZY DOG". Together they use all 26 letters.

**Likely questions.**
- *Why 5 cm and 5 cm/s?* Small enough that millimetre errors are visible, fast enough that the drone has to move while in contact.
- *Could it draw something else?* Yes, any path made of strokes. Letters are a convenient set of varied shapes.

## 8. Starting point: fly it with a geometric controller

**Point.** Where we started, and why we moved to a coupled controller.

**The geometric controller.** The standard quadrotor controller (Lee-type geometric control on SE(3)): position error → desired thrust vector → attitude error on the rotation group → body torques → rotor speeds. Here it is the drone half of the "separate controllers" baseline (`Code/ocrl/am3_ctrl_b.py`, 200 Hz). The arm has its own joint controller. They share nothing: the drone controller does not know what the arm does.

**What worked.** Hovering with the arm still: fine. (Sahil also flew an SE(3) controller earlier in the lab ROS2/MuJoCo stack; that was practice, not part of this repo.)

**The clips (27 Oct 2026).** Free flight, drone told to hover, arm moving in a loop. Left: geometric + separate arm controller. The arm's reaction keeps pushing the drone, the wobble grows (tilt oscillations growing from about 8 s), and at 13.5 s it tips past 40° and the safety stop ends the run. Right: the coupled NMPC with the same arm motion: drone within 0.3 mm, tilt under 0.4°, runs the full 33 s. The clips show the first 13.6 s of each; the text overlay of the original recordings is cropped off. Files: `Media_results/AM3_LOOP_BvsN_hover_armonly_2026-10-27/`.

**Likely questions.**
- *Was the geometric controller badly tuned?* It was tuned, and it hovers well. It fails because it is blind to the arm, not because of gains. A feedforward of the arm's reaction would be a partly coupled controller; we went straight to the fully coupled one.

## 9. First test on the wall: tracing a circle

**Point.** The evidence for slide 3, from the first stage of the project, and the reason every later controller is coupled.

**What the task was.** Before writing, the task was tracing simple shapes in contact: a circle of radius 2.5 cm and an open corner path, each over 10 s, with the drone holding a fixed hover position and the arm drawing. No model error, no noise study: the robot is exactly the model. Recorded 30 October.

**The two controllers.**
- *Separate (left):* a flight controller for the drone and a controller for the arm, each well tuned, running at 200 Hz, with no shared model. This is how most drone-plus-arm systems are first built.
- *Coupled NMPC (right):* the controller of slide 10, 50 Hz.

**Numbers on the slide (circle).** Pen error 14.9 mm against 0.43 mm. Largest drone drift 22.9 mm against 0.50 mm. Contact lost 9 times (2.1 s in total) against never. Both runs finish; the separate controllers do not crash here, they are just imprecise.

**The corner path (not shown).** 13.0 mm against 0.41 mm, contact lost 9 times against never.

**Why the separate controllers fail.** When the arm moves, its reaction pushes and twists the drone. The flight controller only sees this as an error after it has happened, and corrects late. The coupled NMPC knows the reaction in advance and adds the rotor correction at the same instant.

**When it does crash.** With the arm moving fast in free air (a 6 cm circle at 2 Hz), the separate controllers lose control after 4.8 s (tilt 41 degrees); the coupled NMPC completes.

**Clips.** Raw recordings with the text band cropped off; red ball is the pad, blue line its path, red line where it touched. The separate-controller clip is 26 s, the NMPC one 21 s.

**Likely questions.**
- *Is the separate controller a fair baseline?* It was tuned (two versions, one sharing information, one not; this is the one that shares nothing). It runs four times faster than the NMPC. We did not try a feedforward of the arm reaction, which would be a partly coupled controller.
- *Did these runs use a force sensor?* They are from the early stage, before the sensorless work, and use the simulator's contact signal for the phase logic. They are about coupling, not about sensing.
- *How does this relate to "3–13 cm" on slide 3?* That is the drone drift of the separate controllers over the whole coupling study with larger arm motions (30–129 mm). This slide is one of its runs.

## 10. The coupled controller: NMPC

**Point.** The model-based controller, and that it works when the model is right.

**What NMPC does every 20 ms.**
1. Take the measured state. Because the measurement is one period old, predict one step forward with the last command.
2. Solve: choose commands for the next 10 steps (0.2 s) that minimise the weighted squared error of pen position and velocity, drone position and velocity, attitude, body rate and joint rates, plus changes in command.
3. Subject to the model as an equality constraint and to limits: rotor range, 1 N·m joint torque, 15° tilt, joint ranges, 3 rad/s joint rates, 4 N wall force, 5 cm/s closing speed, elbow below the rotor plane. The state limits are soft (penalised, weight 1000) so the problem always has a solution.
4. Send the first command; repeat.

**Why these choices.**
- *Horizon 0.2 s:* long enough to see the arm's reaction on the drone, short enough to solve in time.
- *Pen error weighted most while tracing:* the pen is the task; the drone error is scaled at 5 mm, the pen at 1–2 mm.
- *No force term in the cost:* force follows from how deep the pen reference sits in the model wall.

**Tools.** The model is written symbolically in CasADi, which gives exact derivatives. acados turns it into C code and solves it with one Gauss-Newton SQP iteration per step (real-time iteration): the previous solution is shifted and improved once, not solved from scratch. Prediction uses RK4 with four substeps per 20 ms.

**Timing.** Median cycle about 10 ms; 99th percentile 28–34 ms; about 3.5% of cycles run over 20 ms. In simulation the clock waits; on hardware those cycles would need the previous plan to be reused.

**The clip.** NMPC writing "ABCD" on the nominal robot without a force sensor (0.95 mm, all 6 strokes), with the force, contact and pen-error chart beside it; the 36 s run is played at 2× speed.

**Result on the slide.** Nominal robot, no force sensor, lab noise: 15 of 15 runs, 1.13 mm.

**Likely questions.**
- *Why NMPC and not LQR or PID?* The dynamics are nonlinear, contact switches on and off, and the limits matter. NMPC handles all three in one problem.
- *Is one SQP iteration enough?* At 50 Hz the problem changes little between steps, so one iteration tracks the solution. It is standard for fast NMPC.
- *How do you "train" an NMPC?* You do not. You write the model and the cost; the solver computes commands. The only tuning is weights and limits.

## 11. Feeling the wall without a force sensor

**Point.** How the robot knows it is touching, and how hard.

**The idea in one line.** Known torques + model → expected motion. Measured motion − expected motion → outside push.

**How it is computed.**
1. Generalized momentum p = M(x)·ν, from measured velocities and the model's mass matrix.
2. The model without a wall says how p should change: τ_model = rotor forces + joint torques − gravity − velocity terms.
3. Residual r = K·(p − ∫(τ_model + r) dt). This behaves as r' = K·(τ_outside − r): a first-order low-pass filter of the outside torque. No acceleration measurement is needed, which is why momentum is used.
4. A wall force F along the normal n appears in the joints as j·F, with j = Jᵀn (J is the pen Jacobian). So F̂ = jᵀW·r / (jᵀW·j).
5. W selects only the three arm joints. The body channels contain thrust and wind errors that look like wall force; the arm joints are much cleaner.
6. Baseline: while the pen is more than 5 mm from the wall, whatever r reads cannot be the wall (it is added load, friction, model error). Its average over 0.3 s is stored and subtracted.
7. Filter gain K = 10 per second (time constant 0.1 s). K = 30 was faster but too noisy for the learned controllers.

**Touch detection.** On when F̂ > 0.15 N for 0.06 s. Off when F̂ < 0.08 N for 0.10 s. Two thresholds stop chattering.

**How good it is.** Nominal robot, lab noise, 15 runs: root-mean-square error 0.13 N for NMPC (0.05–0.16 N across controllers), on a 0.6 N push. No bias. Away from the wall the estimate scatters by about 0.06 N around zero.

**The chart.** Top: push force, true (dark) and estimated (blue), with the touch threshold. Middle: contact, true and detected. Bottom: pen error. The estimate goes below zero at times because it is a noisy estimate; the true force never does.

**What else uses the estimate.** Everything that needs a force: phase switching, the wall adaptation, the learned policies' input. The true force is only logged for plots.

**Likely questions.**
- *Is this new?* No. The momentum observer is standard for robot arms (De Luca; Haddadin, De Luca and Albu-Schäffer 2017). Our part is applying it on the flying arm, reading it from the arm joints only, and using the free-flight baseline.
- *How does it tell the wall from an added load?* The load is there before touching and goes into the baseline. The wall appears only near the wall, along the wall normal.
- *What about joint friction on real servos?* That is the main risk on hardware and one of the next steps. In simulation, joint damping is modelled and tested at 3× (one of the conditions).
- *Why not threshold on position?* Because the wall position and stiffness are not exactly known; force is the direct evidence.

## 12. Where NMPC breaks: a wrong model

**Point.** The honest failure of the model-based controller.

**The clip.** NMPC, 200 g added at the hand, not in the model. The clip is only about 2 s long (set it to loop): the run ends almost at once: tilt 45°, drone 94 mm off its path, no stroke finished.

**Why it fails so completely.** NMPC is exact about a wrong robot. With extra mass, the planned thrust is too low and the planned joint torques do not hold the arm; the error is fed back, but every new plan uses the same wrong model. With slow motors, the plan assumes thrust arrives faster than it does, and the corrections arrive late and overshoot.

**Counts (15 runs each).** Nominal 15, added load 0 (both 100 g and 200 g), motors 2× slower 0, motors 3× slower 0, motors 1.5× slower 15 (1.88 mm), thrust 10% weaker 15 (1.96 mm), thrust 15% weaker completes at 3.54 mm, the combination 0. In total 225 of 300 runs, 15 of 20 conditions.

**Wording.** Say "an added load" or "varying conditions such as an added load, slower motors, wind, a softer wall". Carrying payloads is not this project's topic.

**Likely questions.**
- *Would an integrator fix it?* That is the next slide (13): the observer is a principled integrator on the model.
- *Is 100 g a lot?* It is 7% of the robot's mass, at the end of the arm.

## 13. NMPC fix 1: a disturbance observer

**Point.** The first classical fix, and its cost. Shown honestly as a trade-off.

**What it is.** The same momentum comparison as slide 11, but against the full model including the wall, on all 9 velocity channels: 3 forces and 3 moments on the drone, 1 torque per arm joint. Its output d̂ is added to the model inside NMPC, so NMPC plans with the missing force included. Works for anything that looks like a slowly changing force: added load, steady wind, weak thrust.

**Numbers (no force sensor, 15 runs each; NMPC → + observer).**
- Added load 100 g: 0 → 15. 200 g: 0 → 15 (4.4 mm).
- Thrust 15% weaker: 15 → 15, 3.5 → 2.6 mm.
- Nominal: 15 → 15, but 1.13 → 2.36 mm. The estimate is noisy, and it adds that noise to a model that was already right.
- Motors 1.5× slower: 15 → 0. A slow motor is not a force; the observer reads the lag as a push and fights it, and the loop goes unstable.
- Soft walls: 15 → 2 (2× softer), 15 → 0 (5× softer). (Plain NMPC "completes" them only at 14 and 30 mm.)
- All 20 conditions: 225 → 212 runs.

**Message.** It fixes the errors it can represent and creates others. That is why fix 2 (motor lag) follows.

**Likely questions.**
- *Why did it get worse at nominal?* The observer gain trades speed for noise; with lab noise the correction is never exactly zero.
- *Couldn't you tune it?* The joint-channel gain was tuned (K = 10 per second on the joints). The motor-lag problem is structural: no force can represent a delayed thrust.

## 14. NMPC fixes 2 and 3: motor lag and wall stiffness

**Point.** Fixes 2 and 3, on top of the observer. The four boxes on the slide are the progression: NMPC 225, + observer 212, + lag 271, + wall 300 runs.

**Motor lag identification.** A slow motor is not a force; it is a wrong time constant, and an observer cannot represent it. Rotor speed is measured and the command is known, so Ω(k) − u = (Ω(k−1) − u)·e^(−h/τ). We test 59 candidate lag scales (0.6× to 3.5× in steps of 0.05), keep a running squared error for each with a 2 s memory, and use the best one in the model.

**Wall adaptation.** Stiffness ratio = estimated push / model push, by least squares with forgetting, over steps in contact. A slow force loop moves the pen depth: depth' = K_F·(F̂ − 0.6 N), K_F = 3 mm/s per newton, so the pen holds 0.6 N whatever the stiffness.

**Result, two versions (no force sensor, 20 conditions × 15 runs).**
- 1+2 (observer + lag identification, called NDA): 271 of 300 runs, 18 of 20 conditions complete, typical error 2.4 mm.
- 1+2+3 (adds wall adaptation and the force loop, called NDAW+F): 300 of 300 runs, all 20 conditions, 2.2–5.2 mm, typical 2.5 mm (median over conditions). Finished 2026-12-09 00:10.

**Where 1+2 fails, and why 3 fixes it.** Soft walls: 1 of 15 on a wall 2× softer, 0 of 15 on a wall 5× softer. This is not caused by removing the sensor: with the force sensor it finished the 2× softer wall but at 17.9 mm, and plain NMPC is at 13 mm both ways. The reason is observability: the observer integrates the model with the measured (here estimated) wall force, so a wrong wall stiffness never shows up in d̂. The pen goes about 9 mm deep instead of 1 mm. The stiffness estimate makes the error visible, and the force loop holds 0.6 N instead of a depth; with both, the 2× softer wall is 2.8 mm and the 5× softer 5.2 mm.

**So what does learning add?** A purely classical stack finishes every condition. The hybrid also finishes every condition, at a typical 1.3 mm, about half the error. Learning buys accuracy, not completion. Say this plainly if asked.

**Likely questions.**
- *Why is the classical controller less accurate than plain NMPC at nominal?* The observer adds a noisy correction to a model that was already right.
- *Why 59 candidates and not a gradient method?* A grid is simple, cannot diverge, and costs nothing at this size.

## 15. Route 2: reinforcement learning

**Point.** The learning route: what the policy sees, does and is trained on.

**The policy.** A neural network trained with PPO (Stable-Baselines3), 100 Hz.
- *Input:* four steps of history of the measured state, pen and drone references and errors, phase, the joint-torque contact estimate, and a disturbance estimate. The version shown (R33) also gets the motor-lag scale identified by the classical estimator.
- *Output:* 10 numbers: desired body acceleration (±5 m/s²), body rate (±1.5 rad/s), yaw, and joint offsets (±0.25 rad) around the inverse kinematics of the pen target.
- *Inner loops:* a geometric attitude controller and a joint PD loop turn these into rotor speeds and joint torques.

**Why not output motor commands directly.** We tried simpler interfaces first; learning to hover and to hold contact at the same time from raw commands did not converge. With the inner loop, the policy starts from a robot that can already fly.

**Reward.** Pen error (capped at 20 mm), a bonus for sub-millimetre accuracy while tracing, +1 or −1 for being in contact when it should be, a penalty for force above 2 N, a penalty near the joint torque limit (added after the shoulder saturated with an added load), a bonus for finishing and a penalty for failing.

**Randomised per episode.** Added load 0–250 g, thrust gain 0.88–1.08, motor lag 1–2× (R33: 1–3.5×), joint damping 0.5–4×, wind. SAC from scratch never learned to touch the wall.

**Result on the slide (R33, no force sensor).** 275 of 300 runs, 17 of 20 conditions complete, 1.6–3.0 mm, typical 1.9 mm; exceeds 4 N in 1.5 % of runs.

**The clip.** R33, nominal robot, no force sensor, writing "RL": 2 of 2 strokes, 2.16 mm, peak 0.6 N, real speed (16 s). `Media_results/2026-12-09_0924_deck_R33_rl/`.

**Likely questions.**
- *Why PPO?* Stable for continuous control, many parallel simulations.
- *Is it a fair comparison with NMPC?* It gets the same measurements, the same force estimate and the same noise.

## 16. RL: what we tried, and where it fails

**Point.** The RL journey, step by step, and the honest answer to "it learns, so why does it fail?".

**The four steps (all evaluated without a force sensor, 20 conditions × 15 runs).**
1. *R21, trained with an ideal force signal* (20–30 M steps). The base policy.
2. *Same weights, force from the joints, pen position from the measured state* (R21m, no retraining): 262 of 300 runs, 2.03 mm. Nominal 1.95 mm. So removing the sensor was not the problem: with the sensor it failed the same conditions (motors 3× slower 0/15, 200 g 7/15, combination 8/15).
3. *R32, fine-tuned 8 M more steps on the joint estimate*: 255 of 300, 2.95 mm, motors 2× slower 0/15. Worse. A crossover test shows why: R21 given the measured pen position writes at 1.95 mm (1.83 with the exact one); R32 given the exact pen position writes at 2.88 mm. The fine-tuning cost the millimetre, not the noisier input. Lesson: more training is not automatically better.
4. *R33 = R32 + the classical motor-lag estimate as an input, motors randomised up to 3.5×* (8 M steps): 275 of 300, 1.92 mm, motors 2× slower 15/15. The best RL.

**Where it still fails.** Motors 3× slower: 0 of 15, even though 3× is now inside the training range. 200 g and the combination: 10 of 15 each.

**Why a learning-based controller fails (the question you will get).**
1. *Training range.* R21/R32 saw motors up to 2× slower; they fail at 2× (the edge) and 3× (outside). A learned controller interpolates; it has no model to extrapolate with.
2. *Average-case objective.* PPO maximises the expected return over random robots, so rare hard robots carry little weight. For R33 the training return fell from 21.2 to 18.2 per step and episodes got shorter over the last 3.5 M steps: the hard robots it was given were not mastered.
3. *Observability.* 4 steps of history = 40 ms, about one motor time constant: not enough to tell a slow motor from a gust. The classical estimator uses 2 s. Giving R33 that estimate fixed motors 2× slower.
Two changes were made at once in R33 (input and range), so it does not separate 1 from 3. The classical controller (NDA) completes motors 3× slower, so the case is not unsolvable.

**The clip.** R33 with motors 3× slower, no force sensor: it loses control 1.9 s into the run (tilt 41°, drone 74 mm off), before the first stroke. `Media_results/2026-12-09_0924_deck_R33_lag3/`.

**Likely questions.**
- *Did you pick the best RL after seeing the test?* All four versions are on the slide with their numbers; R33 is the last one trained, and also the best.
- *Would more training fix 3×?* Possibly with a curriculum or by over-sampling slow motors; not tried.

## 17. NMPC or RL? Both have pros and cons

**Point.** Each route's strengths and weaknesses lead straight to the hybrid.

**NMPC.** + Most precise with a correct model (1.13 mm nominal). + Keeps every limit (tilt, torque, push) by construction. + Explainable: the plan can be inspected. − Trusts the model completely; a wrong model means loss of control (225/300 runs).

**RL.** + Survives more model errors (275/300) because it trained on many robots. − Less precise (about 1.9 mm). − Still fails some hard robots (motors 3× slower). − No guarantee on limits; they are only penalised in training.

**The idea.** Keep the planner, with its precision and limits, and use learning only for what its model gets wrong.

## 18. The hybrid: NMPC + a learned model fix

**Point.** Keep the planner; let learning correct the model the planner uses.

**Structure.** Measurements → observer (d̂) → network adds S·a → NMPC plans with d = d̂ + S·a → robot. Motor lag still comes from the classical identification.

**The network.** Sees recent errors, the observer output and the gap between commanded and actual rotor speed. Outputs 9 numbers in [−1, 1], scaled by S: 1.5 N on forces, 0.15 N·m on moments, 0.3 N·m on joint torques.

**What the proposal planned, and what changed.** The proposal's correction had two numbers: force along the wall normal (0.5 N) and pitch moment (0.1 N·m). In the earlier with-sensor table it did no better than the observer alone: 2.16 mm against 1.91 mm at nominal, 17 mm on the soft wall for both, 0 of 15 with motors 2× slower for both. Making it wall-aware in training fixed the soft wall (2.1 mm). Extending it to all nine channels brought the nominal error to 1.33 mm. None of the learned corrections alone handled slow motors; that needed the classical lag identification. These comparisons are from the ideal-sensor reference runs. With the joint estimate, the nine-channel version on the observer alone (L9W22) completes 279 of 300 at a typical 1.4 mm: it fails motors 3× slower (0 of 15) and loses 6 of 15 with motors 2× slower; the hybrid is the same network on the lag-identifying base and completes everything. The two-channel versions were not rerun without the sensor.

**Why this is safe.** The network never produces a motor command. All limits are still enforced by NMPC. With a = 0 the controller is exactly the classical one. The correction is bounded.

**Why it helps.** The observer is a low-pass filter, so it is always late. The network can anticipate: it learns what the correction should be given the phase and the recent errors, including at touch-down and on walls the classical logic handles badly.

**Reward.** Pen error and drone error, with small penalties on the size and change of the correction.

**Training.** PPO on the same randomised robots, in two stages: first with an ideal force signal, then fine-tuned for 8 million steps on the joint-torque estimate it uses at test time. The fine-tuning made it more accurate (median 1.42 → 1.33 mm, better in 19 of 20 conditions, 5× softer wall 2.59 → 1.50 mm) but it lands harder (runs above 4 N: 12 % → 20 %). Only if asked: the version without fine-tuning is in the detailed results.

**The clip.** Same added load as slide 12, writing "ROBOTICS": all 10 strokes, 1.67 mm, peak force 4.3 N at first touch (just over the 4 N limit; this is the touch-down spike of slide 20, shown honestly). The run takes 57 s; the slide plays it at 3× speed (19 s), with the force and contact chart beside it. The speed is written under the clip.

**Likely questions.**
- *Why not learn the whole dynamics model?* That needs far more data and loses the guarantee that zero output means the known controller.
- *Is this residual RL?* Related, but the residual is on the model inside the optimiser, not on the action. The optimiser still enforces the limits.
- *What does the network actually learn?* Mostly corrections around contact changes and on the joint channels; we have not done a full analysis.

## 19. Results: 20 conditions × 15 runs, no sensor

**Point.** The complete comparison, without a force sensor.

**The 20 conditions.** Nominal; added load 100 g and 200 g; motors 1.5×, 2×, 3× slower; thrust 10% and 15% weaker; joint damping 3×; a side gust; sinusoidal wind; wall softer (2× and 5×), stiffer (3×, 6× and 10×), more slippery, grippier; faster approach; a combination.

**The 15 runs.** 5 sentences × 3 noise seeds.

**Left chart.** Runs completed out of 300. Hybrid 300, classical with wall adaptation 300 (but 2.5 mm typical against the hybrid's 1.3), RL only 275, observer + lag 271, plain NMPC 225, observer only 212.

**Right chart.** Pen error, averaged only over conditions a controller completes fully. This flatters a controller that fails the hard conditions: plain NMPC shows 1.7 mm on the 15 conditions it survives, and "completed" does not mean "wrote well": it finishes the 5× softer wall at 30 mm, the 2× softer wall at 14 mm and the grippy wall at 6 mm. Always read it with the left chart. The line under the charts says how many conditions each controller completes.

**Hybrid.** 20 of 20 conditions, 1.07 to 1.65 mm, typical 1.33 mm, nominal 1.21 mm.

**Audit note (if asked about the runs).** Six conditions of the hybrid's evaluation were first run on the Turing cluster while its shared nodes were overloaded by other users (load 88–141). Those runs were cut by the episode's 400 s real-time guard (always the two longest sentences, robot still flying normally), not by the controller. They were moved to `Code/results/am3_write/bench/2026-12-09_0545_turing_wallclock_cut/` and rerun on the PC; only the reruns are reported. None of the other failures in the table are real-time cuts (checked).

**Likely questions.**
- *Why not average error over all runs?* A failed run has no meaningful error; mixing them hides both numbers.
- *Are three seeds enough?* The seed changes only the noise. The spread across sentences is larger than across seeds. More seeds would tighten the numbers but not change the ranking.
- *Did the learned controllers see these conditions in training?* The types, yes, within ranges. The wall changes are outside the training ranges; R33 saw motors up to 3.5× slower.

**Ideal-sensor reference (the band at the bottom; only if asked for detail).** Hybrid: 255 of 255 both ways, 1.39 mm with the ideal sensor against 1.25 mm with the estimate (the hybrid here is fine-tuned on the estimate; the reference one was trained on the ideal signal). Observer + lag: 255 against 241 runs, about 2.0 against 2.4 mm. Classical with wall adaptation: 255 of 255 both ways, 2.0 against 2.4 mm. Plain NMPC: 180 of 255 both ways, about the same error. The slide carries the exact values. The hybrid as good with the joint estimate as with an ideal sensor is the reason the talk does not dwell on sensors.

## 20. Limitations: where it still fails

**Point.** The limits, shown, not hidden. Five boxes: touch-down spikes, soft walls, RL with slow motors, known wall location, simulation only.

**1. Touch-down force.** Typical peak about 1.6 N, but 20% of hybrid runs briefly exceed the 4 N limit; worst 13.6 N on a wall 6× stiffer than modelled. It is an impact at first touch: the pen arrives at up to 5 cm/s and the wall is stiffer than expected. The limit inside NMPC is soft and uses the model wall.

**2. Soft walls need wall adaptation.** Observer + lag 1 of 15; plain NMPC finishes but at about 13.6 mm. Wall adaptation fixes it (2.8 mm), the hybrid too (1.2 mm). See slide 14.

**3. RL only with slow motors.** Best RL (R33): 15 of 15 at 2×, 0 of 15 at 3×, though trained up to 3.5×. See slide 16.

**4. Wall location is assumed known.** We tested removing that as a separate experiment. The pen stops 3 mm short of where it believes the wall is, then moves the believed wall forward at 5 mm/s until the estimate reports a touch, and shifts its frame by the measured gap plus F̂/k. Tested on "HELLO WPI", one seed, wall offsets 0, ±10, ±20 and +40 mm.
- NMPC: 6 of 6, 1.4–1.8 mm, wall found within 0.7 mm.
- Hybrid: 6 of 6, 1.4–1.7 mm, but force peaks up to 7 N.
- Classical: 6 of 6, 2.3–3.0 mm, with 5–17 contact recoveries.
- Learning only: 2 of 6.
Without the search, a moved wall gives either no contact at all or 4–7 N and centimetres of error. This is one sentence and one seed, so it is an indication, not a result. It is outside the project scope and is listed as future work.

**The clip.** NMPC, no force sensor, starting at rest on a launch stand (arm folded, rotors idle): it spins up, climbs, unfolds the arm, flies to a wall that is 2 cm farther than it was told, stops short, creeps forward until the joints feel the push (about 17 s in, visible as the first bump in the force chart), and writes "FIND": 5 of 5 strokes, 1.59 mm, peak 1.6 N (48 s run at 3× speed). The hybrid did the same at 1.34 mm. One run each. The stand top is 0.33 m because the frozen episode code treats a base below 0.3 m as a crash. Files: `Media_results/2026-12-09_0620_takeoff_blind_FIND/`.

**Likely questions.**
- *Why does a stand-off matter?* If NMPC's model wall is in front of the real one, NMPC expects a push that does not come and lunges forward. Stopping short avoids planning inside a wall that is not there.
- *Why are spikes not fixed?* Not enough time; the fixes are listed on the next slide.

## 21. What we learned, and what comes next

**Lessons.**
1. A coupled planner is the most accurate controller with a correct model (1.13 mm) and fails outright with a wrong one.
2. Contact can be felt from the joints; here the estimate was as good as an ideal sensor.
3. The best result keeps the planner and learns a correction to its model.

**Smaller lessons worth saying if there is time.**
- Which estimator works depends on what kind of error it is: a force (observer), a parameter (identification), or something neither can express (learning).
- A privileged input can hide in an RL observation; check every input against what the robot can measure (R21 read the exact pen position; it turned out to matter little, 1.83 vs 1.95 mm).
- Fine-tuning can make a policy worse (R32); evaluate every step.
- Success rate and accuracy must be reported together.

**Next experiments.**
- Touch-down: slow the last millimetres of approach and add an impact penalty to the hybrid's reward.
- Train the hybrid with the wall location randomised, so the search by touch is part of what it learns.
- Run the contact estimate on real servos, where friction and backlash are the main unknowns.

**Built by us.** Robot model, coupled NMPC formulation and solver setup, contact estimate, observer and identification, RL environments and rewards, hybrid, benchmark and all evaluation code.

**Borrowed.** MuJoCo (simulator), CasADi (symbolic model), acados (solver), Stable-Baselines3 (PPO).

**Who did what (from the report; confirm before presenting).** A. Shah: coupled NMPC and acados solver, coupling study. S. Gajera: robot model (from earlier lab work), writing task, contact estimate, observer and identification, RL controllers, learned correction, hybrid, benchmark.

**Likely questions.**
- *What would you do first on hardware?* The contact estimate on the arm alone, on a bench, against a force plate.
- *Does the hybrid still need the classical parts?* Yes. The lag identification handles slow motors; the network was not able to on its own in earlier versions.

**Closing line.** "Thanks a lot for listening, and we're happy to take questions!"
