# **Coupled Nonlinear Model Predictive Control (NMPC) — Complete Explanation**

I am going to explain the **NMPC controller used in your aerial manipulation project**, starting from the physical robot and building toward the complete mathematical optimization problem. I will assume no prior understanding of MPC, rigid-body dynamics, numerical optimization, CasADi, acados, or contact modeling.

Everything below concerns the classical NMPC controller. We will exclude reinforcement learning, imitation learning and learned model corrections.

# **1. What problem are we actually trying to solve?**

Your system consists of a quadrotor carrying a robotic arm with three actuated joints. The robot must fly close to a wall, establish contact with the wall using its end effector, and trace a desired trajectory while remaining stable.

Conceptual side view of the aerial manipulator. The four rotors and three-dimensional joint axes are simplified for illustration.

The controller must simultaneously accomplish several things:

- Maintain the drone at its desired position.
- Prevent excessive roll and pitch.
- Move the arm so the end effector follows the reference trajectory.
- Establish and maintain wall contact.
- Avoid excessive contact force.
- Respect motor and joint actuator limits.
- Account for the reaction of the moving arm on the drone.

The last requirement is particularly important. The drone and arm are **not two physically independent systems**.

## **1.1 Why moving the arm disturbs the drone**

Consider a conventional industrial robotic arm attached to the floor.

When its motors generate torque, the reaction forces are transmitted into the floor. The floor effectively prevents the base from moving.

Your robotic arm, however, is attached to a flying vehicle. There is no fixed support.

When a joint accelerates:

- The arm experiences a torque.
- The drone experiences a corresponding reaction.
- The system's center of mass changes as the arm moves.
- The distribution of inertia changes.
- The drone can rotate or translate even if the rotor commands have not changed.

Wall contact creates another external force and moment acting on the combined system.

Your nominal robot has the following mass distribution:

# **1.52 kg**

Total system mass

Drone: 1.05 kg

Arm and hand: 0.47 kg

Approximately 31% of the robot's mass belongs to the arm and hand. Its motion is therefore not a negligible disturbance.

Your project independently verified this coupling. A joint torque pulse of just 0.05 Nm produced a drone pitch acceleration of approximately −27.666 rad/s² in MuJoCo. The independently derived mathematical model predicted −27.658 rad/s².&#x20;

Pasted text(20261210-005412).txt

Pasted text(20261210-005412).txt



This physical interaction is the primary motivation for developing a **coupled NMPC controller**.

# **2. What exactly is MPC?**

Before understanding nonlinear MPC, we need to understand ordinary Model Predictive Control.

Imagine controlling the position of a vehicle.

Its current position is 0 meters, and you want it to reach 1 meter.

A simple proportional controller might calculate:

\\[ u=K_p(x\_{\mathrm{desired}}-x) \\]

where:

| Symbol                      | Meaning           |
| --------------------------- | ----------------- |
| \\(x\\)                     | Current position  |
| \\(x\_{\mathrm{desired}}\\) | Desired position  |
| \\(K_p\\)                   | Proportional gain |
| \\(u\\)                     | Control command   |

If the position error is large, the controller commands a large correction. If the error becomes small, it commands a smaller correction.

But this particular control law does not explicitly ask:

- How fast will the vehicle be moving in 100 milliseconds?
- When should it begin braking?
- Will applying this command violate an actuator limit?
- Will the vehicle overshoot the target?
- Is another sequence of commands better?

MPC explicitly predicts future behavior and uses optimization to answer these questions.

## **2.1 The fundamental idea**

MPC requires three essential ingredients.

| Ingredient         | What it provides                          |
| ------------------ | ----------------------------------------- |
| Mathematical model | Predicts what the robot will do           |
| Objective function | Defines desirable behavior                |
| Constraints        | Describe acceptable or allowable behavior |

The optimizer searches for a sequence of control commands that produces the best predicted future behavior while respecting the specified constraints.

Suppose we predict five steps into the future.

Aggressive commands — overshoot

Weak commands — slow response

Preferred predicted trajectory

MPC chooses the trajectory that best satisfies its mathematical objective. It does not necessarily explicitly enumerate every possible trajectory; numerical optimization algorithms search for an improved solution.

## **2.2 Does MPC execute the entire planned trajectory?**

No. This is one of the most important properties of MPC.

Suppose the optimizer calculates five commands:

\\[ U^\*=[u_0^\*,u_1^\*,u_2^\*,u_3^\*,u_4^\*] \\]

It applies only the first command for the next available control interval.

At the following control instant:

1. Measure the robot again.
2. Update the current state.
3. Predict a new future trajectory.
4. Solve the optimization problem again.
5. Apply the first command of the new solution.

This is called **receding horizon control**.

Executed command

Planned commands

The future commands are valuable because they influence the choice of the first command, even though they are not committed to execution.

## **2.3 Why is this called feedback control?**

Because the optimization is repeatedly updated using measurements of the actual robot.

If the model predicts that the drone will remain perfectly stable, but a disturbance moves the drone 2 mm, the next optimization starts from that new measured condition.

However, feedback does not magically eliminate all model errors. If the mathematical model is severely incorrect, the optimizer may repeatedly choose inappropriate commands.

# **3. Why do we need nonlinear MPC?**

In linear MPC, system dynamics are usually represented as:

\\[ x\_{k+1}=Ax_k+Bu_k \\]

Here, \\(A\\) describes how the state evolves, and \\(B\\) describes how control commands affect it.

This works when the relationship between state and input is approximately linear over the operating region.

Your aerial manipulator is not a linear system.

For example, rotor thrust is:

\\[ T=k_f\Omega^2 \\]

Doubling the rotor speed quadruples the thrust, rather than doubling it.

Other nonlinearities include:

| Component        | Reason for nonlinearity                                     |
| ---------------- | ----------------------------------------------------------- |
| Drone attitude   | Three-dimensional rotations involve nonlinear relationships |
| Arm kinematics   | Joint positions enter sine and cosine functions             |
| Mass matrix      | Changes with arm configuration                              |
| Coriolis effects | Depend on products of velocities                            |
| Wall contact     | Force appears when contact occurs                           |
| Friction         | Depends on normal force and tangential velocity             |
| Motor dynamics   | Different rising and falling time constants                 |

Consequently, your controller uses a nonlinear state-transition model:

\\[ x\_{k+1}=F_h(x_k,u_k) \\]

Rather than assuming fixed matrices \\(A\\) and \\(B\\), it predicts the motion using the nonlinear equations of the combined drone-arm system.

This is **Nonlinear Model Predictive Control (NMPC)**.

# **4. Overall architecture of your NMPC system**

Your project has several separate components. Understanding their responsibilities makes the implementation much easier to follow.

There is an important distinction between the **plant** and the **prediction model**.

### **Plant — MuJoCo**

The plant is the system that the controller is trying to control.

In a hardware deployment, the plant would be the physical drone and robotic arm.

In your experiments, the plant is the MuJoCo simulation. It computes what actually happens when motor and joint commands are applied.

### **Prediction model — CasADi**

The prediction model is the independent mathematical representation used by NMPC to estimate future behavior.

Your NMPC does not repeatedly call MuJoCo during optimization to test commands. It uses its own symbolic dynamics model.

That separation is important because it allows the predictor to differ from the simulated plant, making model-mismatch experiments possible.

### **Optimizer — acados**

The optimizer uses the prediction model, desired trajectory, objective and constraints to calculate the control commands.

### **Task generator**

The task generator determines what the robot should do: hover, approach the wall, establish contact, trace the path or retreat.

These responsibilities correspond to the project components `AMPlant3`, `AMPred3`, `Formulation`, `AcadosNMPC` and `NMPC.compute`.&#x20;

Pasted text(20261210-005412).txt

Pasted text(20261210-005412).txt



# **5. Defining the state and control inputs**

Before predicting anything, the controller needs a mathematical description of the robot's current condition.

This description is called the **state vector**.

## **5.1 What is a state?**

Imagine someone tells you that a car is currently at position 10 meters.

Can you predict where it will be one second later?

No. You also need to know its velocity.

Similarly, knowing where your drone is positioned is not sufficient to predict its future motion. You need to know its orientation, velocities, arm configuration and actuator condition.

Your NMPC uses a 23-dimensional physical state vector:

\\[ x= \begin{bmatrix} p_W\\\ Q\_{WB}\\\ v_W\\\ \omega_B\\\ q\\\ \dot q\\\ \Omega \end{bmatrix} \in\mathbb R^{23} \\]

Let's understand every component.

## **5.2 Coordinate frames**

There are two important coordinate frames.

The **world frame (W)** is fixed relative to the environment. The wall remains stationary in this frame.

The **body frame (B)** is attached to the drone. When the drone rotates, the body frame rotates with it.

This distinction matters because the rotor forces act along the drone's body axes, while the desired path is specified in world coordinates.

## **5.3 Base position — 3 states**

\\[ p_W= \begin{bmatrix} p_x\\\p_y\\\p_z \end{bmatrix} \\]

This is the drone's position in the world frame, measured in meters.

For example, the nominal base reference for one of your tasks is:

\\[ p\_{\mathrm{ref}}= \begin{bmatrix} 0.508\\\0\\\1.2 \end{bmatrix}\text{ m} \\]

The controller tries to maintain the base near this position even while the arm moves.

## **5.4 Base orientation — 4 states**

Your controller represents orientation using a quaternion:

\\[ Q\_{WB}= \begin{bmatrix} Q_w\\\Q_x\\\Q_y\\\Q_z \end{bmatrix} \\]

You may already be familiar with roll, pitch and yaw.

These are three angles describing the drone's orientation, but they can introduce singularities in orientation calculations. Quaternions provide a convenient alternative for three-dimensional dynamics.

The quaternion must satisfy:

\\[ Q_w^2+Q_x^2+Q_y^2+Q_z^2=1 \\]

A level drone with no rotation relative to the world frame is represented by:

\\[ Q= \begin{bmatrix} 1\\\0\\\0\\\0 \end{bmatrix} \\]

The quaternion is converted into a rotation matrix:

\\[ R(Q)\in\mathbb R^{3\times3} \\]

This matrix transforms a vector from the body frame into the world frame:

\\[ a_W=R(Q)a_B \\]

For example, if the drone tilts forward, its body-frame upward thrust now has both a vertical and a horizontal component in the world frame.

## **5.5 Base linear velocity — 3 states**

\\[ v_W= \begin{bmatrix} v_x\\\v_y\\\v_z \end{bmatrix} \\]

This tells us how quickly the drone is translating in the world frame, measured in m/s.

Position and velocity are related through:

\\[ \dot p_W=v_W \\]

Velocity and acceleration are related through:

\\[ \dot v_W=a_W \\]

NMPC predicts acceleration, integrates it to obtain velocity, and integrates velocity to obtain future position.

## **5.6 Base angular velocity — 3 states**

\\[ \omega_B= \begin{bmatrix} \omega_x\\\\\omega_y\\\\\omega_z \end{bmatrix} \\]

This represents the drone's rotational velocity expressed in body coordinates, measured in rad/s.

A drone may currently be level but have a large angular velocity. If that rotation is not stopped, the drone will tilt significantly in the future.

That is why orientation alone is insufficient.

The quaternion evolves according to the standard quaternion kinematic relationship:

\\[ \dot Q=\frac12 Q\otimes \begin{bmatrix} 0\\\\\omega_B \end{bmatrix} \\]

Here, \\(\otimes\\) denotes quaternion multiplication.

## **5.7 Joint positions — 3 states**

\\[ q= \begin{bmatrix} q_1\\\q_2\\\q_3 \end{bmatrix} \\]

These are the arm's joint angles.

Your arm contains one yaw joint followed by two pitch joints.

Conceptual joint arrangement, not an exact rendering of the generated robot geometry.

Changing these angles moves the end effector and redistributes mass relative to the drone.

## **5.8 Joint velocities — 3 states**

\\[ \dot q= \begin{bmatrix} \dot q_1\\\\\dot q_2\\\\\dot q_3 \end{bmatrix} \\]

These describe how fast each joint is currently rotating.

They are required to calculate momentum, Coriolis effects, damping and future joint positions.

## **5.9 Actual rotor speeds — 4 states**

\\[ \Omega= \begin{bmatrix} \Omega_1\\\\\Omega_2\\\\\Omega_3\\\\\Omega_4 \end{bmatrix} \\]

These are the actual speeds of the four drone motors, measured in rad/s.

Why include actual rotor speed in the state?

Because motors cannot change speed instantaneously.

If a rotor is currently rotating at 900 rad/s and the controller requests 1800 rad/s, the rotor will take time to accelerate.

Its immediate thrust depends on its **actual speed**, not just the new command.

## **5.10 Complete state summary**

| State component       | Dimensions | Unit          |
| --------------------- | ---------- | ------------- |
| Base position         | 3          | m             |
| Base quaternion       | 4          | Dimensionless |
| Base linear velocity  | 3          | m/s           |
| Base angular velocity | 3          | rad/s         |
| Joint positions       | 3          | rad           |
| Joint velocities      | 3          | rad/s         |
| Actual rotor speeds   | 4          | rad/s         |
| **Total**             | **23**     |               |

This is the physical state of the robot in the nominal controller.&#x20;

Pasted text(20261210-005412).txt



## **5.11 What are the control inputs?**

The NMPC controls seven actuator commands:

\\[ u= \begin{bmatrix} \Omega\_{1,\mathrm{cmd}}\\\ \Omega\_{2,\mathrm{cmd}}\\\ \Omega\_{3,\mathrm{cmd}}\\\ \Omega\_{4,\mathrm{cmd}}\\\ \tau\_{1,\mathrm{cmd}}\\\ \tau\_{2,\mathrm{cmd}}\\\ \tau\_{3,\mathrm{cmd}} \end{bmatrix} \in\mathbb R^7 \\]

The first four commands specify the requested rotor speeds.

The remaining three specify the requested robotic arm joint torques.

This is an extremely important design choice.

Your NMPC does **not** output a desired drone position to a separate position controller and a desired arm pose to another controller.

It directly optimizes the four rotor-speed commands and three joint-torque commands together.

That allows it to coordinate the movement of the entire robot within a single optimization problem.

# **6. Modeling the drone motors**

The optimizer needs to understand how its rotor-speed commands produce forces and moments.

## **6.1 Rotor thrust**

The thrust generated by rotor \\(i\\) is modeled as:

\\[ T_i=k_f\Omega_i^2 \\]

where \\(k_f\\) is the thrust coefficient.

Your nominal model uses:

\\[ k_f=\frac{10}{1800^2} \\]

Therefore:

\\[ k_f\approx3.0864\times10^{-6} \\]

At 1800 rad/s, a rotor generates 10 N.

At 900 rad/s:

\\[ T=3.0864\times10^{-6}(900)^2 \\]

\\[ T=2.5\text{ N} \\]

### **Interactive rotor thrust model**

Actual rotor speed

## **900 rad/s**

Thrust produced by one rotor

# **2.500 N**

## **6.2 How much thrust is required to hover?**

The nominal robot weighs 1.52 kg.

Its gravitational force is:

\\[ F_g=mg \\]

\\[ F_g=1.52(9.81)=14.91\text{ N} \\]

If all four rotors share the load equally:

\\[ T_i=\frac{14.91}{4}=3.728\text{ N} \\]

The corresponding rotor speed is:

\\[ \Omega_i=\sqrt{\frac{3.728}{k_f}} \\]

\\[ \boxed{\Omega_i\approx1099\text{ rad/s}} \\]

This is a simplified symmetric hover calculation. The actual equilibrium solver may use unequal rotor speeds to compensate for the arm's center of mass and resulting moments.

## **6.3 How do the rotors control drone orientation?**

The four rotors are positioned away from the center of the drone.

Rotor centers are at ±0.1 m in the horizontal body-frame coordinates.

Total body-frame thrust is:

\\[ F\_{B,\mathrm{rotor}}= \begin{bmatrix} 0\\\0\\\\\sum\_{i=1}^4 T_i \end{bmatrix} \\]

To obtain world-frame thrust:

\\[ F\_{W,\mathrm{rotor}}=R(Q)F\_{B,\mathrm{rotor}} \\]

If the drone is level, all thrust acts vertically. If the drone tilts, part of the thrust acts horizontally.

Each rotor also generates a moment:

\\[ m_i=r_i\times F_i \\]

where \\(r_i\\) is the displacement from the base reference point to that rotor.

The cross product calculates the turning effect of a force applied away from the reference point.

Differential rotor thrust creates roll and pitch moments, while rotor reaction torques create yaw moments.

Therefore, NMPC can change individual rotor speeds to counteract the disturbance caused by arm motion.

## **6.4 Motor lag**

A rotor cannot instantly reach its requested speed.

Your motor model approximately follows a first-order differential equation:

\\[ \dot\Omega_i= \frac{\Omega\_{i,\mathrm{cmd}}-\Omega_i}{\tau_m} \\]

where \\(\tau_m\\) is the motor time constant.

Your plant uses:

| Motor behavior | Time constant |
| -------------- | ------------- |
| Accelerating   | 40 ms         |
| Decelerating   | 60 ms         |

For a constant rotor command, the exact solution is:

\\[ \Omega(t)= \Omega\_{\mathrm{cmd}}+ (\Omega(0)-\Omega\_{\mathrm{cmd}}) e^{-t/\tau_m} \\]

Suppose a rotor is initially at 900 rad/s and NMPC commands 1800 rad/s.

### **Interactive motor lag example**

40 ms constant60 ms constant

Commanded speed

Actual speed

Time after command

20 ms

Actual rotor speed

# **1254 rad/s**

Actual thrust

# **4.85 N**

Speed change completed

## **39.3%**

Commanded steady-state thrust

## **10 N**

The 60 ms setting illustrates the effect of a slower time constant on the same hypothetical step input.

After one NMPC interval of 20 ms, using the actual rising time constant:

\\[ \Omega(0.02)=1800-900e^{-0.02/0.04} \\]

\\[ \Omega(0.02)\approx1254\text{ rad/s} \\]

The rotor has completed only 39.3% of the requested speed change.

Its thrust at that instant is approximately 4.86 N, not 10 N.

This explains why modeling motor lag matters.

If your NMPC incorrectly assumes that rotor thrust changes instantaneously, it may predict that the drone can compensate for arm motion immediately. In reality, the motor requires time to develop the necessary thrust.

The predictor includes motor speed as a dynamic state specifically to account for this behavior.&#x20;

Pasted text(20261210-005412).txt



# **7. Modeling the robotic arm**

There are two different mathematical descriptions of robot motion: **kinematics** and **dynamics**.

| Kinematics                                            | Dynamics                                        |
| ----------------------------------------------------- | ----------------------------------------------- |
| Describes geometry and motion                         | Describes forces and resulting motion           |
| Determines where the end effector is                  | Determines how the end effector accelerates     |
| Uses positions and velocities                         | Includes masses, inertia, torques and forces    |
| Answers: where will the arm be at these joint angles? | Answers: what happens if I apply these torques? |

Your NMPC requires both.

## **7.1 Forward kinematics**

Forward kinematics calculates the end-effector position from the base pose and arm joint angles.

For a simple planar two-link arm:

\\[ x_e=L_1\cos(q_1)+L_2\cos(q_1+q_2) \\]

\\[ y_e=L_1\sin(q_1)+L_2\sin(q_1+q_2) \\]

These equations tell us where the end effector is positioned.

### **Interactive forward kinematics**

First joint angle

40°

Second joint angle

-75°

End-effector x

## **237.2 mm**

End-effector y

## **22.5 mm**

Simplified planar example using your 160 mm and 140 mm link lengths. The actual robot also includes the yaw joint, mount and fixed wrist geometry.

Your actual arm has a yaw–pitch–pitch structure, so the real forward kinematics is three-dimensional.

Furthermore, the arm is attached to a moving drone.

The end-effector position in world coordinates is therefore:

\\[ \boxed{ p_T=p_W+R(Q)r_T(q) } \\]

where:

- \\(p_W\\) is the drone base position.
- \\(R(Q)\\) is the drone's rotation matrix.
- \\(r_T(q)\\) is the position of the pad center relative to the drone base, calculated through arm forward kinematics.

Notice that the end-effector position can change through three mechanisms:

1. Translating the drone.
2. Rotating the drone.
3. Moving the arm joints.

Even if the arm joints remain completely stationary, tilting the drone will move the pad in world coordinates.

This is one reason why controlling the arm independently from the drone is difficult.

# **8. What is a Jacobian, and why do we need it?**

Forward kinematics tells us where the pad is.

The Jacobian tells us how its position changes as the robot moves.

Suppose:

\\[ p_T=f(q) \\]

Differentiating with respect to time:

\\[ \dot p_T= \frac{\partial f}{\partial q}\dot q \\]

We define:

\\[ J(q)=\frac{\partial f}{\partial q} \\]

Therefore:

\\[ \boxed{\dot p_T=J(q)\dot q} \\]

The Jacobian is a mapping between joint velocities and Cartesian velocities.

## **8.1 Simple numerical interpretation**

Imagine that at a particular configuration:

\\[ J= \begin{bmatrix} 0.1&0.05\\\ 0.02&0.1 \end{bmatrix} \\]

and:

\\[ \dot q= \begin{bmatrix} 1\\\2 \end{bmatrix} \\]

Then:

\\[ \dot p_T= \begin{bmatrix} 0.1&0.05\\\ 0.02&0.1 \end{bmatrix} \begin{bmatrix} 1\\\2 \end{bmatrix} = \begin{bmatrix} 0.2\\\0.22 \end{bmatrix} \\]

The end effector moves at 0.2 m/s along the first Cartesian axis and 0.22 m/s along the second.

This is simply an illustrative Jacobian, not a numerical Jacobian extracted from your robot.

## **8.2 Generalized velocity for the complete aerial manipulator**

Your robot is more complicated because the base itself can move.

We define a generalized velocity vector:

\\[ \nu= \begin{bmatrix} v_W\\\ \omega_B\\\ \dot q \end{bmatrix} \in\mathbb R^9 \\]

Why nine?

| Component        | Dimensions |
| ---------------- | ---------- |
| Base translation | 3          |
| Base rotation    | 3          |
| Arm joint motion | 3          |
| Total            | 9          |

The pad-center Jacobian becomes:

\\[ J_T\in\mathbb R^{3\times9} \\]

and the pad-center velocity is:

\\[ v_T=J_T\nu \\]

Now the Jacobian includes both drone and arm motion.

## **8.3 Geometric construction of the Jacobian**

For a revolute joint rotating about axis \\(a_j\\), the contribution to the linear velocity of a point \\(c\\) is:

\\[ J\_{v,j}=a_j\times(c-o_j) \\]

where:

- \\(a_j\\) is the joint rotation axis.
- \\(o_j\\) is the position of the joint origin.
- \\(c\\) is the position of the point being considered.

The angular Jacobian contribution of a revolute joint is simply its rotation axis:

\\[ J\_{\omega,j}=a_j \\]

A joint that is downstream of a particular link does not affect that link's movement. Its contribution to that link's Jacobian is zero.

Your predictor uses this principle to calculate the translational and angular Jacobians of every body, including the drone, links and hand.

# **9. Deriving the coupled dynamics**

This is the most important mathematical section of the entire controller.

The starting point is Newton's second law:

\\[ F=ma \\]

Rearranging:

\\[ a=\frac{F}{m} \\]

If you know the forces and the mass, you can calculate acceleration.

For rotation, the analogous relationship is approximately:

\\[ \tau=I\alpha \\]

where \\(I\\) is rotational inertia and \\(\alpha\\) is angular acceleration.

A multibody robot requires a generalized version of these equations:

\\[ \boxed{ M(q,Q)\dot\nu+b(q,Q,\nu)+G(q,Q) = \tau\_{\mathrm{rotor}} + \tau\_{\mathrm{joint}} + J_C^TF_C } \\]

This is the coupled dynamics equation used by your predictor.

We will explain every term individually.

## **9.1 The mass matrix&#x20;**\\(M\\)

For a single moving object, mass relates applied force to acceleration.

For a multibody robot, the **mass matrix** relates all generalized forces to all generalized accelerations.

\\[ M\in\mathbb R^{9\times9} \\]

Why 9×9 instead of 23×23?

Because the mechanical system has nine generalized velocity coordinates. Quaternion representation and motor states increase the full state-vector dimension, but they do not introduce additional mechanical degrees of freedom.

The matrix is constructed using the kinetic energy of every body.

For body \\(i\\), translational kinetic energy is:

\\[ K\_{v,i}=\frac12 m_i v_i^Tv_i \\]

Rotational kinetic energy is:

\\[ K\_{\omega,i}=\frac12\omega_i^TI_i\omega_i \\]

Using the Jacobians:

\\[ v_i=J\_{v,i}\nu \\]

\\[ \omega_i=J\_{\omega,i}\nu \\]

Substituting:

\\[ K\_{v,i} = \frac12 \nu^T m_iJ\_{v,i}^TJ\_{v,i} \nu \\]

Similarly:

\\[ K\_{\omega,i} = \frac12 \nu^T J\_{\omega,i}^TI_iJ\_{\omega,i} \nu \\]

Adding the two gives:

\\[ K_i=\frac12\nu^TM_i\nu \\]

where:

\\[ \boxed{ M_i=m_iJ\_{v,i}^TJ\_{v,i} + J\_{\omega,i}^TI\_{W,i}J\_{\omega,i} } \\]

The inertia tensor \\(I\_{W,i}\\) is expressed in the same frame as the angular Jacobian.

If the inertia is originally given in the body's local frame, it must be rotated into world coordinates:

\\[ I\_{W,i}=R_iI\_{\mathrm{local},i}R_i^T \\]

Finally, the total mass matrix is the sum of every body's contribution:

\\[ \boxed{ M=\sum\_{i=1}^{5}M_i } \\]

The five bodies are the drone base, three arm links and the hand.

This is how the predictor mathematically accounts for the complete mass distribution.

## **9.2 Where does dynamic coupling appear?**

We can divide the mass matrix into blocks:

\\[ M= \begin{bmatrix} M\_{bb}&M\_{ba}\\\ M\_{ab}&M\_{aa} \end{bmatrix} \\]

The off-diagonal blocks represent inertial coupling between the flying base and the robotic arm.

Let:

\\[ \dot\nu= \begin{bmatrix} a_b\\\ \ddot q \end{bmatrix} \\]

The base equations contain:

\\[ M\_{bb}a_b+M\_{ba}\ddot q \\]

The arm equations contain:

\\[ M\_{ab}a_b+M\_{aa}\ddot q \\]

Look carefully at the first equation.

The base acceleration depends on arm joint acceleration through \\(M\_{ba}\\).

Rearranging a simplified base equation:

\\[ a_b= M\_{bb}^{-1} \left( \tau_b-b_b-G_b-M\_{ba}\ddot q \right) \\]

Even if the rotor forces remain constant, changing the arm acceleration changes the drone acceleration.

**That is the mathematical meaning of inertial coupling.**

## **9.3 Numerical example of coupling**

Consider a simplified system with just two generalized accelerations:

- Drone pitch acceleration \\(\ddot\theta\\).
- Arm joint acceleration \\(\ddot q\\).

Suppose its illustrative dynamics are:

\\[ \begin{bmatrix} 0.05&0.01\\\ 0.01&0.02 \end{bmatrix} \begin{bmatrix} \ddot\theta\\\ \ddot q \end{bmatrix} = \begin{bmatrix} 0\\\ 0.1 \end{bmatrix} \\]

Assume gravity and other terms are already compensated.

The drone receives zero additional control torque. The arm receives 0.1 Nm.

Solving the simultaneous equations gives:

\\[ \ddot\theta=-1.111\text{ rad/s}^2 \\]

\\[ \ddot q=5.556\text{ rad/s}^2 \\]

Even though no additional torque was commanded on the drone, it rotates because the arm moves.

Now suppose the NMPC wants zero drone pitch acceleration.

Using:

\\[ \ddot\theta=0 \\]

the arm equation gives:

\\[ 0.02\ddot q=0.1 \\]

\\[ \ddot q=5\text{ rad/s}^2 \\]

The required drone torque is therefore:

\\[ \tau_b=0.01(5)=0.05\text{ Nm} \\]

A coupled controller can anticipate that torque requirement and coordinate the rotor commands with the arm command.

A controller with a decoupled prediction model would not see this particular inertial interaction.

## **9.4 The actual coupled predictor**

Your predictor does not use the illustrative 2×2 matrix. It constructs the full 9×9 mass matrix symbolically from the declared geometry, masses, inertias and body Jacobians.

The off-diagonal coupling is computed from the physics rather than identified through learning.&#x20;

Pasted text(20261210-005412).txt



# **10. The velocity-dependent dynamics term&#x20;**\\(b\\)

The dynamics equation contains a term:

\\[ b(q,Q,\nu) \\]

This captures velocity-dependent inertial effects, including Coriolis, centrifugal and gyroscopic contributions.

Why are these required?

Consider a rotating arm. Even if its motor stops accelerating the joint, its existing motion can generate forces because the body moves along a curved trajectory.

## **10.1 Centrifugal and centripetal effects**

Imagine rotating an object attached to a string.

Maintaining circular motion requires an inward force:

\\[ F_c=\frac{mv^2}{r} \\]

The faster the object rotates, the larger the force becomes.

Your arm experiences related effects when its links rotate.

## **10.2 Coriolis effects**

Coriolis terms arise when motion in one coordinate interacts with motion in another coordinate.

For a robotic arm, the movement of one joint can influence the dynamic forces associated with another moving joint.

These terms depend on the current configuration and velocities.

## **10.3 Where does the velocity bias come from mathematically?**

For any body:

\\[ v_i=J\_{v,i}\nu \\]

Differentiating:

\\[ \dot v_i= J\_{v,i}\dot\nu+\dot J\_{v,i}\nu \\]

There are two contributions.

The first:

\\[ J\_{v,i}\dot\nu \\]

describes acceleration caused by changing generalized velocity.

The second:

\\[ \dot J\_{v,i}\nu \\]

describes acceleration caused by the changing geometry of the velocity mapping.

Even if \\(\dot\nu=0\\), the second term may still be nonzero.

Similarly, rotational dynamics include:

\\[ \omega_i\times(I\_{W,i}\omega_i) \\]

This is a gyroscopic term.

Your implementation uses CasADi's symbolic differentiation to calculate these velocity-dependent effects and accumulates their generalized contributions into \\(b\\).

Therefore, the predictor accounts not just for where the arm is, but also how it is moving.

# **11. The gravity term&#x20;**\\(G\\)

Every body experiences gravitational force.

For body \\(i\\):

\\[ F\_{g,i}=m_i \begin{bmatrix} 0\\\0\\\\-g \end{bmatrix} \\]

Gravity contributes to the generalized forces through the translational Jacobian:

\\[ Q\_{g,i}=J\_{v,i}^TF\_{g,i} \\]

When summed over all bodies:

\\[ Q_g=\sum_iJ\_{v,i}^TF\_{g,i} \\]

Using the sign convention of the project's dynamics equation, \\(G=-Q_g\\).

Gravity affects both the drone and the arm.

The drone must generate enough upward thrust to oppose the system's weight.

The arm joints must generate torques to prevent the links from falling under their own weight.

For example, a 0.1 kg point mass located 0.2 m horizontally from a joint produces a gravitational moment of approximately:

\\[ \tau_g=0.1(9.81)(0.2) \\]

\\[ \tau_g=0.1962\text{ Nm} \\]

The actual gravitational torque changes as the arm configuration changes.

Your predictor includes these effects as part of the coupled model.

# **12. Modeling the wall contact**

Your robot is not merely flying in free space. It physically interacts with a wall.

Therefore, the predictor must estimate the force generated during contact.

## **12.1 Defining the wall gap**

The wall is positioned at:

\\[ x\_{\mathrm{wall}}=0.8\text{ m} \\]

The end-effector contact pad is a sphere with radius:

\\[ r\_{\mathrm{pad}}=0.012\text{ m} \\]

The signed distance between the wall and the nearest point on the sphere is:

\\[ \boxed{ g=x\_{\mathrm{wall}}-p\_{T,x}-r\_{\mathrm{pad}} } \\]

where \\(p\_{T,x}\\) is the world-frame x-coordinate of the sphere center.

There are three possible situations.

**Positive gap**

g > 0No contact

**Zero gap**

g = 0Touching

**Negative gap**

g < 0Modeled indentation

For example, if the pad center is at:

\\[ p\_{T,x}=0.789\text{ m} \\]

then:

\\[ g=0.8-0.789-0.012 \\]

\\[ g=-0.001\text{ m} \\]

This represents 1 mm of modeled indentation.

The indentation represents contact compliance in the physics model, rather than a rigid object literally passing through the wall.

## **12.2 Spring-damper contact model**

A standard compliant contact model behaves like a spring and damper.

The basic normal force equation is:

\\[ F_n=k\delta+c\dot\delta \\]

where:

| Symbol           | Meaning                  |
| ---------------- | ------------------------ |
| \\(k\\)          | Contact stiffness in N/m |
| \\(\delta\\)     | Indentation in meters    |
| \\(c\\)          | Contact damping in Ns/m  |
| \\(\dot\delta\\) | Rate of indentation      |

The spring component means that increasing indentation increases force.

The damping component means that approaching the wall quickly can generate additional impact force.

The nominal stiffness in your project is:

\\[ k=600\text{ N/m} \\]

For stationary contact at 1 mm indentation:

\\[ F_n=600(0.001) \\]

\\[ \boxed{F_n=0.6\text{ N}} \\]

### **Interactive static contact force**

Wall indentation

1.0 mm

Wall stiffness

600 N/m

Predicted static normal force

# **0.60 N**

Static approximation, excluding damping, friction and impact effects. The controller's force constraint is softened, not an absolute guarantee.

## **12.3 Does your NMPC directly track a desired force?**

**No. The nominal NMPC tracks a geometric reference trajectory, including a desired indentation into the wall, rather than directly minimizing normal-force tracking error.**

The approximately 0.6 N nominal force is a consequence of the 600 N/m wall stiffness and the 1 mm desired indentation.

These are different control strategies.

A true force-tracking objective would include a term such as:

\\[ J_F=w_F(F_n-F\_{\mathrm{ref}})^2 \\]

Your nominal NMPC does not contain that objective.

Instead, it tracks pad position and penalizes predicted violations of the normal-force limit.

This distinction matters when the wall stiffness changes. A geometrically accurate trajectory can still generate the wrong contact force.

## **12.4 Why smooth the contact model?**

The basic indentation equation is:

\\[ \delta=\max(0,-g) \\]

When the pad is away from the wall, indentation is zero.

When it reaches the wall, indentation becomes positive.

However, the maximum function has a sharp transition at \\(g=0\\), where its derivative changes abruptly.

Numerical optimization relies heavily on derivatives.

Your predictor therefore uses a smoothed penetration function based on softplus.

A common mathematical form is:

\\[ \delta\_{\mathrm{smooth}} = \epsilon\ln\left(1+e^{-g/\epsilon}\right) \\]

where \\(\epsilon\\) determines the smoothing region.

Hard contact transition

Smoothed contact transition

Illustrative smoothing curve. The exact smoothing coefficient is not specified in the provided walkthrough.

The predictor also uses a sigmoid-based contact gate near the wall, prevents tensile normal force and regularizes tangential friction.

These modifications produce more optimization-friendly derivatives while approximating the physical contact transition.

## **12.5 Friction**

The wall also resists tangential movement.

The nominal coefficient of friction is:

\\[ \mu=0.15 \\]

Under a simplified sliding-friction model:

\\[ \\|F_t\\|=\mu F_n \\]

and the tangential force acts opposite the sliding velocity.

If:

\\[ F_n=0.6\text{ N} \\]

then the approximate sliding friction magnitude is:

\\[ F_t=0.15(0.6)=0.09\text{ N} \\]

When tracing a path, the pad therefore experiences both a normal reaction and tangential friction.

## **12.6 Pad-center Jacobian versus surface Jacobian**

The pad is a sphere, not a mathematical point.

The center velocity is:

\\[ v_T=J_T\nu \\]

But the actual contact point on the sphere surface can have an additional velocity due to rotation of the hand:

\\[ v_C=v_T+\omega\_{\mathrm{hand}}\times r_C \\]

where \\(r_C\\) is the displacement from the sphere center to the surface contact point.

Therefore, the contact-point Jacobian \\(J_C\\) differs from the pad-center Jacobian \\(J_T\\).

Your model accounts for this distinction when predicting friction and mapping contact forces into generalized forces.&#x20;

Pasted text(20261210-005412).txt

Pasted text(20261210-005412).txt



# **13. Why does the contact force appear as&#x20;**\\(J_C^TF_C\\)**?**

This is another fundamental robotics concept.

We already established that the Jacobian maps generalized velocity into Cartesian velocity:

\\[ v_C=J_C\nu \\]

But how do we convert a Cartesian force at the contact point into joint torques and base forces?

We use the transpose of the Jacobian.

This follows from conservation of instantaneous mechanical power.

The power applied at the contact point is:

\\[ P=F_C^Tv_C \\]

Substitute \\(v_C=J_C\nu\\):

\\[ P=F_C^TJ_C\nu \\]

Rearrange:

\\[ P=(J_C^TF_C)^T\nu \\]

Generalized mechanical power is:

\\[ P=Q_C^T\nu \\]

Comparing the equations:

\\[ \boxed{Q_C=J_C^TF_C} \\]

Thus:

- \\(J_C\\) maps motion into contact-point motion.
- \\(J_C^T\\) maps contact force into generalized forces.

In your robot:

\\[ F_C\in\mathbb R^3 \\]

\\[ J_C\in\mathbb R^{3\times9} \\]

Therefore:

\\[ J_C^TF_C\in\mathbb R^9 \\]

The resulting nine-dimensional vector describes the effect of wall contact on base translation, base rotation and the three arm joints.

The wall force is not just an arm disturbance. Its effects propagate through the entire robot.

# **14. Putting the complete dynamics together**

Now we have explained all the terms:

\\[ M\dot\nu+b+G = \tau\_{\mathrm{rotor}} +\tau\_{\mathrm{joint}} +J_C^TF_C \\]

Rearranging gives:

\\[ \boxed{ \dot\nu=M^{-1} \left( \tau\_{\mathrm{rotor}} +\tau\_{\mathrm{joint}} +J_C^TF_C-b-G \right) } \\]

In implementation, solving the linear system is generally preferable to explicitly calculating the matrix inverse.

This equation tells NMPC:

> Given the current robot configuration, velocities, rotor speeds, commanded joint torques and predicted contact force, what accelerations will the entire robot experience?

The acceleration vector includes:

\\[ \dot\nu= \begin{bmatrix} \dot v_W\\\ \dot\omega_B\\\ \ddot q \end{bmatrix} \\]

Combining this with the position, quaternion, joint and motor kinematics produces the full nonlinear differential equation:

\\[ \boxed{ \dot x=f(x,u) } \\]

Its complete conceptual structure is:

\\[ \dot x= \begin{bmatrix} v_W\\\ \frac12Q\otimes[0,\omega_B]\\\ \dot v_W\\\ \dot\omega_B\\\ \dot q\\\ \ddot q\\\ \dot\Omega \end{bmatrix} \\]

This is the continuous-time model of the aerial manipulator.

It is the foundation of your NMPC's ability to predict future states.

# **15. How does NMPC predict the future using these equations?**

We now have the continuous-time dynamics:

\\[ \dot x=f(x,u) \\]

But the optimizer needs to know the robot's state at particular future times.

For example:

\\[ x(t+0.02),\quad x(t+0.04),\quad x(t+0.06) \\]

To obtain future states from differential equations, we use **numerical integration**.

## **15.1 What is numerical integration?**

Consider a simple one-dimensional vehicle moving at a constant velocity:

\\[ \dot p=v \\]

If the current position is 2 meters and the velocity is 0.5 m/s, after 20 ms:

\\[ p\_{\mathrm{next}}=p+v\Delta t \\]

\\[ p\_{\mathrm{next}}=2+0.5(0.02) \\]

\\[ p\_{\mathrm{next}}=2.01\text{ m} \\]

This is straightforward because the velocity is constant.

In your aerial manipulator, however, velocity, orientation, contact force and rotor speed can all change during the interval.

We need a more accurate numerical integration method.

## **15.2 Euler integration**

The simplest general integration method is:

\\[ x\_{k+1}=x_k+h f(x_k,u_k) \\]

where \\(h\\) is the time step.

This is called forward Euler integration.

Its main limitation is that it evaluates the derivative only at the beginning of the interval and assumes that derivative remains representative throughout the interval.

For nonlinear systems, particularly those with rapidly changing contact forces, this can introduce significant prediction errors.

## **15.3 Runge–Kutta fourth-order integration (RK4)**

Your NMPC uses fourth-order Runge–Kutta integration.

Instead of calculating the derivative once, RK4 calculates it four times at different estimated points within the integration interval.

\\[ k_1=f(x_k,u_k) \\]

\\[ k_2=f\left(x_k+\frac{h}{2}k_1,u_k\right) \\]

\\[ k_3=f\left(x_k+\frac{h}{2}k_2,u_k\right) \\]

\\[ k_4=f(x_k+hk_3,u_k) \\]

The final prediction is:

\\[ \boxed{ x\_{k+1} =x_k+\frac{h}{6}(k_1+2k_2+2k_3+k_4) } \\]

Conceptually:

| Term      | Interpretation                            |
| --------- | ----------------------------------------- |
| \\(k_1\\) | Derivative at the beginning               |
| \\(k_2\\) | First estimate of the midpoint derivative |
| \\(k_3\\) | Improved midpoint derivative              |
| \\(k_4\\) | Estimate of the derivative at the end     |

These four derivative evaluations are combined into a more accurate estimate of how the state evolves.

## **15.4 The actual integration settings in your project**

Your controller has a control interval of:

\\[ h=0.02\text{ s}=20\text{ ms} \\]

However, it does not perform only one RK4 integration over the entire 20 ms.

Each stage is divided into four RK4 substeps:

\\[ h\_{\mathrm{sub}}=\frac{20}{4}=5\text{ ms} \\]

### **Time scales in the controller**

One control interval contains four predictor RK4 substeps and 80 MuJoCo physics steps.

| Component                           | Time step | Frequency         |
| ----------------------------------- | --------- | ----------------- |
| NMPC control updates                | 20 ms     | 50 Hz             |
| NMPC predictor integration substeps | 5 ms      | 200 Hz equivalent |
| MuJoCo physics                      | 0.25 ms   | 4000 Hz           |

Each 20 ms prediction stage requires:

\\[ 4\text{ substeps}\times4\text{ RK4 evaluations}=16 \\]

evaluations of the continuous-time dynamics.

This is before accounting for the derivative calculations and other work required by the optimizer.

The rotor and joint commands are held constant throughout each prediction stage.

## **15.5 Why normalize the quaternion?**

RK4 is a numerical approximation. Small integration errors can cause the quaternion norm to drift away from one.

Therefore, the production prediction map normalizes the quaternion at the end of each stage:

\\[ Q\_{\mathrm{normalized}}= \frac{Q}{\\|Q\\|} \\]

This ensures that the quaternion remains a valid representation of orientation.

Your source also contains a separate predictor validation map that uses eight RK4 substeps and normalizes after each one. That is different from the production map, which uses four substeps and end-of-stage normalization.&#x20;

Pasted text(20261210-005412).txt



We can now describe the discrete prediction model as:

\\[ \boxed{x\_{k+1}=F_h(x_k,u_k)} \\]

Here \\(F_h\\) means: take the current state and actuator command, integrate the nonlinear dynamics for 20 ms, and return the predicted next state.

# **16. The NMPC prediction horizon**

The prediction horizon determines how far into the future the controller looks.

Your production NMPC uses:

\\[ N=10 \\]

prediction stages, each lasting:

\\[ h=0.02\text{ s} \\]

Therefore:

\\[ T\_{\mathrm{horizon}}=Nh \\]

\\[ \boxed{T\_{\mathrm{horizon}}=0.2\text{ s}} \\]

Stages

# **10**

Stage duration

# **20 ms**

Lookahead

# **200 ms**

Ten input intervals connect eleven predicted state nodes.

The predicted trajectory is:

\\[ x_0,x_1,\ldots,x\_{10} \\]

The corresponding command sequence is:

\\[ u_0,u_1,\ldots,u_9 \\]

Each command has seven actuator values.

Therefore, the optimizer is planning:

\\[ 10\times7=70 \\]

future control values.

However, it does not have to execute all 70 values. Only the first seven-value command vector is selected for execution.

## **16.1 Why not use a much longer horizon?**

A longer horizon provides more future information, which can help with anticipation and planning.

However, it increases computational cost and can make nonlinear optimization more difficult. Predictions far into the future may also become unreliable when the model does not perfectly match the physical plant.

A shorter horizon reduces computation but can make the controller shortsighted.

Your 200 ms horizon is an engineering choice balancing the need for prediction against numerical complexity. The supplied material does not establish that 200 ms is the mathematically optimal horizon.

# **17. Multiple shooting: how the optimization is formulated**

There are different ways to represent the predicted trajectory inside an optimizer.

Your implementation uses **multiple shooting**.

This term can initially sound complicated, but the idea is straightforward.

## **17.1 Single shooting**

In single shooting, the optimizer primarily chooses the future controls.

Starting from the known initial state:

\\[ x_1=F_h(x_0,u_0) \\]

\\[ x_2=F_h(x_1,u_1) \\]

\\[ x_3=F_h(x_2,u_2) \\]

and so on.

The entire state trajectory is obtained by sequentially integrating the dynamics.

If an early control command changes, every subsequent predicted state changes.

This can make long or unstable nonlinear problems difficult to optimize.

## **17.2 Multiple shooting**

In multiple shooting, the future states are also explicitly introduced as optimization variables.

The optimizer considers both:

\\[ X=[x_0,x_1,\ldots,x_N] \\]

and:

\\[ U=[u_0,u_1,\ldots,u\_{N-1}] \\]

However, the states cannot be arbitrary.

They must satisfy the dynamics constraints:

\\[ x_1-F_h(x_0,u_0)=0 \\]

\\[ x_2-F_h(x_1,u_1)=0 \\]

\\[ \vdots \\]

\\[ x_N-F_h(x\_{N-1},u\_{N-1})=0 \\]

The optimizer can adjust individual state and input guesses while enforcing dynamic consistency between them.

This exposes a sparse mathematical structure: each dynamics constraint primarily involves the state at two consecutive nodes and the control input between them.

That structure can be exploited by specialized optimal-control solvers such as acados.

# **18. Why does the solver have 30 states instead of 23?**

The physical robot state has 23 entries.

But the generated acados solver actually uses 30 entries.

The additional seven values represent the previous control command.

The augmented state is:

\\[ z_k= \begin{bmatrix} x_k\\\u\_{k-1} \end{bmatrix} \in\mathbb R^{30} \\]

The augmented dynamics are:

\\[ \boxed{ z\_{k+1}= \begin{bmatrix} F_h(x_k,u_k)\\\ u_k \end{bmatrix} } \\]

This is not adding seven physical degrees of freedom to the robot. It is an optimization bookkeeping technique.

## **18.1 Why remember the previous command?**

Suppose the previous rotor-speed command was:

\\[ \Omega\_{\mathrm{cmd,prev}}=1100 \\]

The new optimizer solution proposes:

\\[ \Omega\_{\mathrm{cmd,new}}=1500 \\]

The change is:

\\[ \Delta\Omega\_{\mathrm{cmd}}=400\text{ rad/s} \\]

Rapid command changes can produce undesirable actuator behavior or aggressive motion.

Your NMPC penalizes:

\\[ \Delta u_k=u_k-u\_{k-1} \\]

To calculate that penalty at each stage, the optimizer needs access to the previous command.

By appending the previous command to the state, the command-change cost can be calculated locally at every stage rather than directly connecting input variables across adjacent stages.

This preserves the optimal-control problem's structured representation.

## **18.2 Size of the optimization problem**

Conceptually, multiple shooting with the augmented state contains:

\\[ 11\times30=330 \\]

state entries and:

\\[ 10\times7=70 \\]

control entries.

That gives 400 state-and-control entries before including slack variables and accounting for the fixed initial state and other constraints.

This does not mean that acados solves a generic dense optimization problem with 400 independent free variables. It exploits the structure and can eliminate variables through condensing.

Your source confirms the 30-dimensional augmented state, the previous-command storage and the ten-stage horizon.&#x20;

Pasted text(20261210-005412).txt



# **19. The objective function — how does NMPC know what to do?**

At this point, NMPC knows how to predict motion.

But prediction alone does not tell it which motion is desirable.

Suppose the controller predicts three possible outcomes:

| Outcome | Pad tracking error | Drone position error |
| ------- | ------------------ | -------------------- |
| A       | 0 mm               | 10 mm                |
| B       | 2 mm               | 1 mm                 |
| C       | 10 mm              | 0 mm                 |

Which one should it choose?

The answer depends on the priorities assigned by the designer.

We mathematically express these priorities through a **cost function**, also known as the objective function.

The optimizer tries to minimize this cost.

## **19.1 A simple quadratic tracking cost**

Suppose the drone should remain at:

\\[ p\_{\mathrm{ref}}=1\text{ m} \\]

The tracking error is:

\\[ e=p-p\_{\mathrm{ref}} \\]

A common cost is:

\\[ J=w e^2 \\]

where \\(w\\) is a positive weight.

Why square the error?

A squared error is nonnegative regardless of the direction of the error. It also penalizes larger errors more strongly.

For example:

| Error | Squared error |
| ----- | ------------- |
| −3    | 9             |
| −2    | 4             |
| −1    | 1             |
| 0     | 0             |
| 1     | 1             |
| 2     | 4             |
| 3     | 9             |

If the error doubles, the cost quadruples.

This encourages the optimizer to avoid large errors.

## **19.2 Why do we need normalization?**

Your controller handles quantities with different units and numerical magnitudes.

For example:

\\[ e\_{\mathrm{position}}=0.001\text{ m} \\]

\\[ e\_{\mathrm{motor}}=100\text{ rad/s} \\]

If these values are squared directly:

\\[ (0.001)^2=0.000001 \\]

\\[ 100^2=10000 \\]

The motor-related cost could overwhelm the position cost simply because of the units being used.

That would not represent a meaningful physical priority.

Your controller normalizes each error by a selected characteristic scale:

\\[ e\_{\mathrm{normalized}}= \frac{e}{s} \\]

where \\(s\\) is the error scale.

For example, if the position scale is 1 mm:

\\[ e\_{\mathrm{normalized}}= \frac{0.001}{0.001}=1 \\]

A 1 mm position error now has a normalized value of one.

Likewise, if the rotor command-change scale is 100 rad/s:

\\[ e\_{\mathrm{normalized}}=\frac{100}{100}=1 \\]

Normalization makes it possible to compare otherwise incompatible physical quantities.

## **19.3 Square-root weights**

Your implementation multiplies normalized residuals by weights before squaring them.

A single residual is:

\\[ r=w\frac{e}{s} \\]

The contribution to the squared residual cost is:

\\[ r^2= \left(w\frac{e}{s}\right)^2 \\]

Equivalently:

\\[ r^2=w^2\frac{e^2}{s^2} \\]

This is why the source refers to these multipliers as **square-root weights**.

If you change the multiplier from 2 to 4:

\\[ 2^2=4 \\]

\\[ 4^2=16 \\]

you have quadrupled that error's quadratic cost contribution.

You have not merely doubled it.

The numerical examples below use the sum-of-squared-residuals convention in your walkthrough. Least-squares solver formulations may include a common one-half factor.

# **20. Every term in your NMPC cost function**

Your production cost uses eight residual groups.

| Residual              | Normalization scale | Ordinary multiplier | Trace multiplier |
| --------------------- | ------------------- | ------------------- | ---------------- |
| Pad position          | 1, 2, 2 mm          | 2                   | 3                |
| Pad velocity          | 5 mm/s              | 1                   | 1.5              |
| Base position         | 5 mm                | 6                   | 6                |
| Base velocity         | 0.02 m/s            | 2                   | 2                |
| Base attitude         | 0.05                | 0.3                 | 0.3              |
| Body angular velocity | 0.2 rad/s           | 1                   | 1                |
| Joint velocity        | 0.5 rad/s           | 0.2                 | 0.2              |
| Command change        | 100 rad/s, 0.2 Nm   | 0.3                 | 0.3              |

These values are taken directly from the supplied project walkthrough.&#x20;

Pasted text(20261210-005412).txt



Let's understand why every term exists.

## **20.1 Pad position tracking**

The desired pad position is:

\\[ p\_{T,\mathrm{ref}}= \begin{bmatrix} p\_{x,\mathrm{ref}}\\\ p\_{y,\mathrm{ref}}\\\ p\_{z,\mathrm{ref}} \end{bmatrix} \\]

The actual predicted pad position is:

\\[ p_T=FK(p_W,Q,q) \\]

The residual is conceptually:

\\[ r_p=w_p \begin{bmatrix} \frac{p\_{T,x}-p\_{T,x,\mathrm{ref}}}{0.001}\\\\[4pt] \frac{p\_{T,y}-p\_{T,y,\mathrm{ref}}}{0.002}\\\\[4pt] \frac{p\_{T,z}-p\_{T,z,\mathrm{ref}}}{0.002} \end{bmatrix} \\]

The scales are different in the x direction and the y-z plane.

Why?

The x direction is the wall-normal direction. A small x-axis error can determine whether the pad maintains contact, loses contact, or applies excessive force.

The y and z directions correspond to movement along the wall.

During tracing:

\\[ w_p=3 \\]

Suppose the normal-direction tracking error is 1 mm.

Then:

\\[ J\_{p,x}= \left(3\frac{0.001}{0.001}\right)^2 \\]

\\[ J\_{p,x}=9 \\]

If the same 1 mm error occurs along y:

\\[ J\_{p,y}= \left(3\frac{0.001}{0.002}\right)^2 \\]

\\[ J\_{p,y}=2.25 \\]

An equal-size normal-direction error is therefore penalized four times more heavily.

## **20.2 Pad velocity tracking**

Position tracking alone does not ensure that the end effector moves smoothly or at the correct speed.

For example, imagine the pad is currently exactly on its reference point but moving in the wrong direction.

The instantaneous position error is zero, but the future tracking error will grow.

Your cost also includes:

\\[ r_v= w_v\frac{v_T-v\_{T,\mathrm{ref}}}{0.005} \\]

where:

\\[ v_T=J_T\nu \\]

During tracing:

\\[ w_v=1.5 \\]

For a velocity tracking error of 10 mm/s:

\\[ J_v= \left(1.5\frac{0.01}{0.005}\right)^2 \\]

\\[ J_v=9 \\]

This encourages the pad to track both the correct path position and its desired motion.

## **20.3 Drone base position tracking**

The base position residual is:

\\[ r_b=6\frac{p_W-p\_{W,\mathrm{ref}}}{0.005} \\]

This term discourages the drone from translating away from its reference position while moving the arm.

For a 5 mm error along one axis:

\\[ J_b= \left(6\frac{0.005}{0.005}\right)^2 \\]

\\[ J_b=36 \\]

Compare this with the 1 mm normal pad error during tracing, which contributes 9.

The optimizer may decide that tolerating some pad error is preferable to producing a large base excursion.

That decision is encoded by the relative weights.

### **Interactive NMPC cost comparison**

Ordinary phaseTrace phase

Pad normal-position error

1.0 mm

Base position error

5.0 mm

Pad position cost

9.00

Base position cost

36.00

Combined contribution from these two errors

# **45.00**

All other residuals and constraints are omitted from this illustrative cost comparison.

## **20.4 Drone base velocity**

The base velocity residual is:

\\[ r\_{bv}=2\frac{v_W}{0.02} \\]

Why penalize base velocity if base position is already penalized?

Imagine the drone is currently at its desired position, but moving rapidly away from it.

Its position error is zero, but its velocity indicates an impending problem.

Penalizing both position and velocity helps the optimizer anticipate and reduce unwanted base movement.

## **20.5 Drone attitude**

Your controller prefers the drone to remain near a level orientation.

The attitude residual uses the skew-symmetric part of the rotation matrix.

A standard representation is:

\\[ e_R=\frac12(R-R^T)^\vee \\]

The vee operator converts a three-dimensional skew-symmetric matrix into a three-element vector.

For small rotations near level:

\\[ e_R\approx \begin{bmatrix} \phi\\\\\theta\\\\\psi \end{bmatrix} \\]

where \\(\phi,\theta,\psi\\) are small roll, pitch and yaw angles.

The corresponding residual is approximately:

\\[ r_R=0.3\frac{e_R}{0.05} \\]

Notice that the attitude cost is relatively moderate.

This gives the drone some freedom to tilt when necessary to generate horizontal thrust or counteract contact forces.

There is also a separate tilt constraint, which we will explain later.

## **20.6 Body angular velocity**

The angular-rate residual is:

\\[ r\_\omega=\frac{\omega_B}{0.2} \\]

The controller discourages rapid unwanted body rotation.

As with position and velocity, attitude and angular velocity provide complementary information.

A drone can be perfectly level at the current instant but rotating quickly.

Penalizing angular velocity helps reduce such behavior.

## **20.7 Joint velocity**

The joint velocity residual is:

\\[ r_q=0.2\frac{\dot q}{0.5} \\]

This term discourages excessive joint motion.

It does not prevent the arm from moving. The pad-position and velocity tracking objectives provide the incentive to move the arm when necessary.

There is no direct requirement here for the arm to track a particular joint-angle trajectory. NMPC has freedom to determine suitable arm configurations through its optimization, subject to the joint limits and other constraints.

## **20.8 Control command changes**

The final residual is:

\\[ r\_{\Delta u}=0.3 \begin{bmatrix} \frac{\Omega\_{\mathrm{cmd},k}-\Omega\_{\mathrm{cmd},k-1}}{100}\\\\[4pt] \frac{\tau\_{\mathrm{cmd},k}-\tau\_{\mathrm{cmd},k-1}}{0.2} \end{bmatrix} \\]

The rotor part contains four entries. The joint part contains three.

For example, a single rotor command changes by 200 rad/s.

Its cost is:

\\[ J\_{\Delta\Omega}= \left(0.3\frac{200}{100}\right)^2 \\]

\\[ J\_{\Delta\Omega}=0.36 \\]

This encourages smooth commands.

It is a **slew penalty**, not an explicit energy-consumption model or direct penalty on absolute actuator effort.

# **21. The complete stage cost and terminal cost**

We combine all the residuals into a single vector:

\\[ r_k= \begin{bmatrix} r_p\\\ r_v\\\ r_b\\\ r\_{bv}\\\ r_R\\\ r\_\omega\\\ r_q\\\ r\_{\Delta u} \end{bmatrix} \\]

The number of residuals is:

\\[ 3+3+3+3+3+3+3+7=28 \\]

The stage cost is conceptually:

\\[ \ell_k=r_k^Tr_k \\]

This is the sum of all the squared residual components.

## **21.1 Why do we need a terminal cost?**

The stage cost evaluates behavior throughout the prediction horizon.

A terminal cost additionally evaluates the final predicted state.

Imagine the optimizer reaches the desired position at the final instant of the horizon but with a high velocity that would immediately cause overshoot afterward.

A suitable terminal cost discourages such undesirable final conditions.

Your terminal cost contains the 21 state-dependent residuals but drops the seven command-change residuals.

\\[ r_N\in\mathbb R^{21} \\]

\\[ V_f=r_N^Tr_N \\]

The resulting trajectory objective, before including slack penalties, can be written as:

\\[ \boxed{ J= \sum\_{k=0}^{N-1}\ell_k+V_f } \\]

The optimizer minimizes the accumulated predicted cost across the entire horizon, not just the next state.

The presence of this terminal cost alone does not establish formal closed-loop stability. Your project does not provide a stability proof based on a terminal invariant set or a verified Lyapunov condition.

# **22. Constraints — preventing undesirable behavior**

An objective function describes preferred behavior.

A constraint describes allowable behavior or, in the case of softened constraints, behavior whose violation is explicitly penalized.

These are not the same thing.

For example, you may prefer the drone to remain level, but you also want to discourage it from exceeding 15° tilt.

The attitude residual handles the preference, while the tilt inequality handles the limit.

Your controller includes two types of constraints:

| Hard constraints                                        | Soft constraints                                 |
| ------------------------------------------------------- | ------------------------------------------------ |
| Must be satisfied by the mathematical feasible solution | Can be violated using slack variables            |
| Actuator command bounds and model equalities            | State and contact inequalities                   |
| Violation is not deliberately permitted                 | Violation incurs an additional optimization cost |

## **22.1 Hard rotor command bounds**

The rotor command limits are:

\\[ 180\leq\Omega\_{i,\mathrm{cmd}}\leq1800 \\]

These correspond to the nominal steady-state thrust range:

\\[ 0.1\leq T_i\leq10\text{ N} \\]

The optimizer cannot intentionally select a rotor command outside those bounds in a feasible solution.

However, actual instantaneous thrust still depends on motor speed dynamics.

## **22.2 Hard joint torque command bounds**

The commanded torque for each arm joint is bounded by:

\\[ -1\leq\tau\_{i,\mathrm{cmd}}\leq1\text{ Nm} \\]

There is an important difference between commanded torque and delivered torque.

Your MuJoCo plant includes a torque-speed limitation for driving motion, approximately:

\\[ \tau\_{\mathrm{available}}= \max\left( 0, \min\left[ 1,\\, 3\left(1-\frac{|\dot q|}{8.06}\right) \right] \right) \\]

At a joint speed of 7 rad/s:

\\[ \tau\_{\mathrm{available}} = 3\left(1-\frac{7}{8.06}\right) \\]

\\[ \tau\_{\mathrm{available}}\approx0.39\text{ Nm} \\]

If NMPC requests 0.8 Nm while the joint is driving at that speed, the plant may deliver substantially less.

Braking is treated differently and can use the continuous torque limit.

The prediction model uses commanded joint torque minus damping rather than reproducing this entire torque-speed envelope.

**This is a specific source of model mismatch between the NMPC predictor and MuJoCo.**

## **22.3 Tilt constraint**

The desired maximum tilt is:

\\[ \theta\_{\max}=15^\circ \\]

Using the rotation matrix:

\\[ R\_{33}=\cos(\theta\_{\mathrm{tilt}}) \\]

Therefore, a suitable inequality is:

\\[ R\_{33}\geq\cos(15^\circ) \\]

or equivalently:

\\[ \cos(15^\circ)-R\_{33}\leq0 \\]

The controller penalizes predicted violations of this inequality.

## **22.4 Joint position constraints**

The operational ranges are:

| Joint   | Minimum | Maximum |
| ------- | ------- | ------- |
| Joint 1 | −35°    | 35°     |
| Joint 2 | −80°    | −5°     |
| Joint 3 | −125°   | −30°    |

For each joint:

\\[ q\_{i,\min}\leq q_i\leq q\_{i,\max} \\]

These become two inequalities per joint:

\\[ q_i-q\_{i,\max}\leq0 \\]

\\[ q\_{i,\min}-q_i\leq0 \\]

With three joints, there are six joint-position inequalities.

These are the controller's operational bounds, not necessarily the same as the mechanical limits in the MuJoCo XML model.

## **22.5 Joint velocity constraints**

Each joint's predicted velocity is limited to approximately:

\\[ -3\leq\dot q_i\leq3\text{ rad/s} \\]

Again, this gives two inequalities for each joint, totaling six.

## **22.6 Normal contact force constraint**

The predicted normal contact force should satisfy:

\\[ F_n\leq4\text{ N} \\]

Equivalently:

\\[ F_n-4\leq0 \\]

This discourages the optimizer from generating excessive contact force.

However, because the force is predicted by the internal model and the constraint is softened, it does not guarantee that the actual MuJoCo contact force always remains below 4 N.

## **22.7 Wall closing-speed constraint**

Closing speed describes how quickly the pad approaches the wall.

Using the gap:

\\[ g=x\_{\mathrm{wall}}-p\_{T,x}-r \\]

its derivative is:

\\[ \dot g=-\dot p\_{T,x} \\]

A positive closing speed can be defined as:

\\[ v\_{\mathrm{close}}=-\dot g \\]

During position, approach and recovery phases:

\\[ v\_{\mathrm{close,max}}=0.04\text{ m/s} \\]

That is 40 mm/s.

During other phases, the cap is:

\\[ v\_{\mathrm{close,max}}=0.5\text{ m/s} \\]

This phase-dependent constraint helps avoid excessive approach speed and impact.

## **22.8 Arm clearance constraints**

The controller also checks the height of two points on the arm: the elbow and wrist.

The specified height ceiling is 45 mm below the base origin along world up.

Conceptually:

\\[ p\_{\mathrm{elbow},z}-p\_{W,z}+0.045\leq0 \\]

\\[ p\_{\mathrm{wrist},z}-p\_{W,z}+0.045\leq0 \\]

These inequalities help keep those points below the specified height relative to the vehicle.

They are not a complete collision-avoidance guarantee for every part of the robot.

## **22.9 Total state inequalities**

| Constraint             | Number |
| ---------------------- | ------ |
| Tilt                   | 1      |
| Joint position         | 6      |
| Joint velocity         | 6      |
| Normal force           | 1      |
| Closing speed          | 1      |
| Elbow and wrist height | 2      |
| **Total**              | **17** |

All 17 are softened in the nominal NMPC formulation.&#x20;

Pasted text(20261210-005412).txt



# **23. Soft constraints and slack variables**

Understanding slack variables is essential for understanding why the NMPC sometimes returns a successful solution even when the robot violates physical limits.

## **23.1 Why not make every constraint hard?**

Suppose the robot is already tilted at 17° due to an external disturbance.

The optimizer's initial state is fixed to the measured or latency-predicted state.

If it is also required to satisfy:

\\[ \theta_0\leq15^\circ \\]

there may be no feasible solution because the initial condition already violates the constraint.

The optimizer cannot change the robot's past or instantaneously reset its attitude.

Likewise, a requested trajectory may be unreachable without temporarily violating some limits.

Hard state constraints can therefore result in infeasibility.

## **23.2 Introducing a slack variable**

Suppose the original inequality is:

\\[ c(x,u)\leq0 \\]

Introduce:

\\[ s\geq0 \\]

Then replace the original inequality with:

\\[ c(x,u)\leq s \\]

If \\(s=0\\), the original constraint is satisfied.

If \\(s>0\\), the optimizer is permitted to violate the original constraint by an amount represented by the slack.

For example:

\\[ F_n-4\leq s_F \\]

The optimizer can now return a solution even if the predicted force exceeds 4 N.

However, it must pay an additional cost.

## **23.3 Why normalize slack?**

Your constraints involve different units, including radians, meters, rad/s and Newtons.

They are normalized before adding slack.

| Constraint      | Normalization scale |
| --------------- | ------------------- |
| Tilt expression | 0.1                 |
| Joint position  | 0.05 rad            |
| Joint velocity  | 0.5 rad/s           |
| Normal force    | 0.1 N               |
| Closing speed   | 0.005 m/s           |
| Arm height      | 0.005 m             |

Consider the normal force constraint:

\\[ \frac{F_n-4}{0.1}\leq s_F \\]

If the predicted force is 4.1 N:

\\[ s_F\geq\frac{4.1-4}{0.1}=1 \\]

## **23.4 Slack penalty**

The intended slack penalty is:

\\[ \boxed{ J_s=1000(s+s^2) } \\]

Why include both a linear and quadratic term?

The linear term penalizes even small constraint violations. The quadratic term increasingly discourages larger violations.

### **Interactive soft-force constraint**

Predicted contact force

## **4.10 N**

Required normalized slack

# **1.00**

Slack penalty

# **2,000**

Even a small force-limit violation is expensive, but it remains mathematically possible.

For a force of 4.1 N:

\\[ s_F=1 \\]

\\[ J_s=1000(1+1)=2000 \\]

For 4.2 N:

\\[ s_F=2 \\]

\\[ J_s=1000(2+4)=6000 \\]

For 4.5 N:

\\[ s_F=5 \\]

\\[ J_s=1000(5+25)=30000 \\]

This is a much larger contribution than many ordinary tracking costs.

Nevertheless, **soft constraints are not safety guarantees**. The optimizer can still accept a violation if the alternative is more expensive or infeasible.

# **24. Writing the complete NMPC optimization problem**

We now have all the ingredients needed to formulate the problem.

The optimizer must find:

\\[ X^\*,U^\*,S^\* \\]

where \\(X\\) is the future state trajectory, \\(U\\) is the future control trajectory, and \\(S\\) represents slack variables.

The complete optimization can be expressed conceptually as:

\\[ \boxed{ \begin{aligned} \min\_{Z,U,S}\quad& \sum\_{k=0}^{N-1} \left[ \\|r_k\\|^2+\Phi(s_k) \right] +\\|r_N\\|^2+\Phi(s_N) \end{aligned} } \\]

where:

\\[ \Phi(s_k)=1000\sum_j(s\_{k,j}+s\_{k,j}^2) \\]

Subject to the following constraints.

**Initial state:**

\\[ z_0=\hat z\_{\mathrm{initial}} \\]

The optimizer must start from the estimated condition of the robot at the time the new command becomes active.

**Nonlinear dynamics:**

\\[ z\_{k+1}=F\_{\mathrm{aug}}(z_k,u_k) \\]

The predicted states must be consistent with the robot's mathematical model.

**Hard input bounds:**

\\[ u\_{\min}\leq u_k\leq u\_{\max} \\]

Rotor speeds and joint torque commands must remain within their specified bounds.

**Soft state inequalities:**

\\[ c_j(z_k,u_k)\leq s\_{k,j} \\]

The optimizer should satisfy tilt, joint, force, closing-speed and arm-height limits, with penalized slack available where configured.

**Nonnegative slack:**

\\[ s\_{k,j}\geq0 \\]

The exact implementation details include generated solver scaling and stage-specific parameter handling, but this captures the nominal optimization problem's essential mathematical structure.

**This is what your coupled NMPC is solving repeatedly at each control interval.**

# **25. How does the optimizer actually solve this problem?**

We have formulated a constrained nonlinear optimization problem.

But how does the computer determine the 70 future actuator commands?

Your project uses three important computational tools:

| Tool   | Responsibility                                             |
| ------ | ---------------------------------------------------------- |
| CasADi | Symbolic modeling and automatic differentiation            |
| acados | Solving the structured nonlinear optimal-control problem   |
| HPIPM  | Solving the quadratic programming subproblem inside acados |

These are not three separate controllers. They perform different mathematical tasks within the same NMPC architecture.

## **25.1 What does CasADi do?**

Consider a simple nonlinear equation:

\\[ f(x,u)=x^2+\sin(u) \\]

To optimize a function involving this equation, we often need its derivatives:

\\[ \frac{\partial f}{\partial x}=2x \\]

\\[ \frac{\partial f}{\partial u}=\cos(u) \\]

Calculating these derivatives manually is simple for this example.

But your model contains quaternion rotations, multibody Jacobians, a 9×9 mass matrix, nonlinear motor dynamics, contact forces and numerical integration.

Manually deriving every required derivative would be extremely difficult and error-prone.

CasADi represents the mathematical operations as a computational graph and uses **automatic differentiation** to obtain the derivatives.

A simplified computational graph. CasADi applies differentiation rules through the graph to obtain derivatives of the complete mathematical expression.

For your NMPC, CasADi provides mathematical functions for the nonlinear dynamics, integration map, forward kinematics, contact prediction, residuals and constraints, along with the derivatives needed by the solver.

CasADi is not the physical simulator, and automatic differentiation is not machine learning.

## **25.2 What does acados do?**

acados is an optimization framework designed for problems with the structure of optimal control and MPC.

Your `Formulation` defines the mathematical problem.

`AcadosNMPC` translates that problem into the generated solver.

The generated solver then numerically determines improved state and actuator trajectories.

Your production solver uses an algorithm called:

\\[ \boxed{\text{SQP-RTI}} \\]

which stands for Sequential Quadratic Programming — Real-Time Iteration.

To understand that, we first need to understand quadratic programming.

# **26. What is a Quadratic Program (QP)?**

A standard quadratic program has the form:

\\[ \min_d\quad \frac12d^THd+g^Td \\]

subject to linear constraints such as:

\\[ Ad=b \\]

\\[ Cd\leq e \\]

The objective is quadratic, while the constraints are linear.

Quadratic programs are generally much easier to solve numerically than arbitrary nonlinear optimization problems, particularly when the Hessian is positive semidefinite and the problem has useful structure.

## **26.1 Simple QP example**

Suppose we want to minimize:

\\[ J(u)=(u-5)^2 \\]

Without any constraints:

\\[ u^\*=5 \\]

Now impose:

\\[ 0\leq u\leq3 \\]

The optimal feasible solution becomes:

\\[ u^\*=3 \\]

The optimizer chooses the best solution it can achieve within the feasible region.

Your NMPC performs a much larger version of this process, involving nonlinear dynamics and many constraints.

# **27. Sequential Quadratic Programming (SQP)**

Your original NMPC problem is nonlinear.

For instance, the state dynamics contain:

\\[ T_i=k_f\Omega_i^2 \\]

The arm kinematics contain trigonometric functions.

The contact model contains nonlinear force and smoothing functions.

We cannot simply treat the entire original problem as a QP.

Instead, SQP repeatedly approximates the nonlinear problem with a quadratic programming problem.

## **27.1 Step 1: Start from an initial guess**

The optimizer starts with a guessed state and control trajectory:

\\[ \bar X,\bar U \\]

For example, during hover, a reasonable guess could be a stable hover trajectory with approximately balanced thrust.

## **27.2 Step 2: Linearize the nonlinear dynamics**

The original dynamics constraint is:

\\[ x\_{k+1}=F_h(x_k,u_k) \\]

Around a guessed trajectory:

\\[ x_k=\bar x_k+\Delta x_k \\]

\\[ u_k=\bar u_k+\Delta u_k \\]

we approximate:

\\[ F_h(x_k,u_k) \approx F_h(\bar x_k,\bar u_k) + A_k\Delta x_k + B_k\Delta u_k \\]

where:

\\[ A_k= \left. \frac{\partial F_h}{\partial x} \right|\_{\bar x_k,\bar u_k} \\]

\\[ B_k= \left. \frac{\partial F_h}{\partial u} \right|\_{\bar x_k,\bar u_k} \\]

These matrices describe local sensitivity.

For example:

- How does increasing rotor 1's command affect future pitch?
- How does increasing joint 2's torque affect future drone position?
- How does changing joint configuration affect predicted pad position?

Because the predictor is coupled, these derivatives include interactions between the drone and arm.

## **27.3 Step 3: Linearize the constraints**

Consider a nonlinear inequality:

\\[ c(x,u)\leq0 \\]

Around the current guess:

\\[ c(x,u)\approx c(\bar x,\bar u) + C_x\Delta x + C_u\Delta u \\]

This gives a locally linear approximation of the constraint.

The optimizer can now include that approximation in the QP.

## **27.4 Step 4: Construct a quadratic approximation of the cost**

Your cost is based on nonlinear least squares:

\\[ J(z)=\frac12r(z)^Tr(z) \\]

Here, \\(z\\) denotes optimization variables generally, rather than specifically the 30-entry augmented state.

Linearize the residual:

\\[ r(z+\Delta z) \approx r(z)+J_r\Delta z \\]

where \\(J_r\\) is the Jacobian of the residual vector.

Substituting into the cost:

\\[ J(z+\Delta z) \approx \frac12 \\|r(z)+J_r\Delta z\\|^2 \\]

Expanding produces:

\\[ J\_{\mathrm{approx}} = \frac12\Delta z^TH\Delta z + g^T\Delta z +\text{constant} \\]

This is quadratic in the optimization step \\(\Delta z\\).

The resulting approximation can be solved as a QP.

## **27.5 Step 5: Solve the QP**

The QP solver determines the preferred local changes:

\\[ \Delta X^\*,\Delta U^\* \\]

These changes should reduce the approximate cost while satisfying the locally approximated constraints.

## **27.6 Step 6: Update the trajectory**

The new trajectory is:

\\[ X\_{\mathrm{new}}=\bar X+\alpha\Delta X^\* \\]

\\[ U\_{\mathrm{new}}=\bar U+\alpha\Delta U^\* \\]

where \\(\alpha\\) is a step size.

A conventional full SQP algorithm repeats this process until its stopping criteria are satisfied.

# **28. Gauss–Newton Hessian approximation**

You may hear that your solver uses the Gauss–Newton method.

This specifically refers to how it approximates the Hessian of the nonlinear least-squares cost.

The Hessian is a matrix of second derivatives that describes the local curvature of the objective.

For:

\\[ J(z)=\frac12\sum_i r_i(z)^2 \\]

the gradient is:

\\[ \nabla J=J_r^Tr \\]

The exact Hessian is:

\\[ \nabla^2J= J_r^TJ_r+ \sum_i r_i\nabla^2r_i \\]

The second term requires second derivatives of every nonlinear residual.

Gauss–Newton approximates the Hessian by dropping that term:

\\[ \boxed{H\_{\mathrm{GN}}=J_r^TJ_r} \\]

Why use this approximation?

It is computationally simpler, exploits the least-squares structure and produces a positive-semidefinite cost Hessian approximation.

It is particularly reasonable near a good tracking solution, where the residuals are relatively small.

However, it is still an approximation. When the residuals become large or the nonlinear model changes rapidly, the dropped term may become important.

# **29. Levenberg–Marquardt regularization**

Your solver also uses Levenberg–Marquardt regularization with coefficient:

\\[ \lambda=10^{-4} \\]

The basic idea is to modify the Hessian approximation:

\\[ H\_{\mathrm{reg}}=H\_{\mathrm{GN}}+\lambda I \\]

where \\(I\\) is the identity matrix.

Why do this?

Suppose the objective is almost insensitive to changes in a particular direction. The Hessian may become poorly conditioned, making the numerical solution unstable.

Adding a small positive regularization term makes the quadratic approximation better conditioned and discourages excessively large optimization steps in weakly determined directions.

It does not add a new physical model to the robot, nor does it guarantee convergence to the globally optimal control sequence.

# **30. What is HPIPM?**

HPIPM is the numerical solver used for the quadratic programming subproblem.

The division of responsibility is:

\\[ \text{Nonlinear optimal-control problem} \\]

\\[ \downarrow \\]

\\[ \text{SQP approximation} \\]

\\[ \downarrow \\]

\\[ \text{Quadratic program} \\]

\\[ \downarrow \\]

\\[ \text{HPIPM solution} \\]

HPIPM exploits the structure of optimal-control QPs and uses an interior-point method.

A standard constrained QP solution must satisfy optimality conditions involving the objective gradient, constraints and Lagrange multipliers.

For an inequality-constrained QP, these include the Karush–Kuhn–Tucker (KKT) conditions:

\\[ Hd+g+A^T\lambda+C^T\mu=0 \\]

\\[ Ad=b \\]

\\[ Cd-e\leq0 \\]

\\[ \mu\geq0 \\]

\\[ \mu_i(C_id-e_i)=0 \\]

Their meanings are:

| Condition               | Meaning                                                 |
| ----------------------- | ------------------------------------------------------- |
| Stationarity            | No allowable first-order direction improves the optimum |
| Equality feasibility    | Equality constraints are satisfied                      |
| Inequality feasibility  | Inequality constraints are satisfied                    |
| Dual feasibility        | Inequality multipliers have the correct sign            |
| Complementary slackness | Inactive inequalities have zero associated multiplier   |

Interior-point methods numerically approach these conditions using a sequence of related systems while treating the inequality constraints through interior variables and barrier-style relationships.

You do not implement HPIPM's numerical algorithm yourself. acados calls it to solve the structured QP.

The configured QP iteration cap in your production solver is 100.

This means up to 100 inner QP solver iterations may be permitted. It does **not** mean that your NMPC performs 100 nonlinear SQP iterations every control tick.

## **30.1 Partial condensing**

Your solver uses a partially condensed QP.

Condensing exploits the fact that the predicted states are linked through the linearized dynamics.

For example:

\\[ \Delta x_1=A_0\Delta x_0+B_0\Delta u_0 \\]

\\[ \Delta x_2=A_1\Delta x_1+B_1\Delta u_1 \\]

Substituting the first equation into the second:

\\[ \Delta x_2= A_1A_0\Delta x_0+ A_1B_0\Delta u_0+ B_1\Delta u_1 \\]

Some state variables can therefore be eliminated algebraically.

Full condensing eliminates many state variables but can produce dense matrices.

Partial condensing eliminates groups of intermediate variables while preserving some of the useful temporal structure.

This can reduce the computational cost of the QP without completely destroying its sparsity.

# **31. What is SQP-RTI, and why does your controller use it?**

Ordinary full SQP may require many nonlinear iterations to reach a converged solution.

Imagine each iteration takes several milliseconds. If the controller must operate every 20 ms, waiting for complete nonlinear convergence can become impractical.

Real-Time Iteration (RTI) takes a different approach.

Instead of performing many SQP iterations per control interval, it performs **one SQP iteration per control call**, using the previous solution as a starting point.

### **Full SQP versus SQP-RTI**

Conceptual comparison of iteration scheduling, not measured execution times.

Why can one iteration be sufficient in practice?

Because the robot's state and desired trajectory often change only slightly between consecutive control intervals.

At time \\(t\\), the optimizer has already calculated a good trajectory.

At time \\(t+20\\) ms, that trajectory can still be a useful starting guess.

Rather than solving from scratch, RTI continuously refines the predicted trajectory while the robot operates.

**RTI does not guarantee that each returned solution is the fully converged nonlinear optimum.**

Your production configuration uses fixed-step RTI, Gauss–Newton Hessian approximation, partial condensing, HPIPM and Levenberg–Marquardt regularization. A selectable full-SQP mode and a separate IPOPT reference implementation also exist.&#x20;

Pasted text(20261210-005412).txt



# **32. Warm starting the optimization**

Warm starting means initializing a new optimization problem using the solution from the previous problem.

Suppose the previous solution was:

\\[ U\_{\mathrm{old}}= [u_0,u_1,u_2,u_3,u_4] \\]

After the first command is committed, a useful initial guess for the next optimization is:

\\[ U\_{\mathrm{guess}}= [u_1,u_2,u_3,u_4,u_4] \\]

The old sequence is shifted forward, and the final value is repeated to fill the horizon.

The state trajectory is shifted similarly.

For the first optimization call, there is no previous solution.

Your controller initializes the trajectories using repeated equilibrium states and commands.

For subsequent calls, it shifts the previous trajectories.

Warm starting is particularly important for SQP-RTI because the solver performs only one nonlinear iteration per call. A poor initial guess can substantially reduce the quality of the returned solution.

# **33. Numerical scaling**

Your solver also scales certain state and command variables before optimization.

The relevant scales include:

| Variable              | Scaling factor |
| --------------------- | -------------- |
| Rotor speed states    | 1000 rad/s     |
| Rotor speed commands  | 1000 rad/s     |
| Joint torque commands | 0.5 Nm         |

For example:

\\[ \Omega=1200\text{ rad/s} \\]

becomes:

\\[ \Omega\_{\mathrm{scaled}}=\frac{1200}{1000}=1.2 \\]

A torque command of 0.25 Nm becomes:

\\[ \tau\_{\mathrm{scaled}}=\frac{0.25}{0.5}=0.5 \\]

This reduces the numerical disparity between optimization variables.

It is related to, but different from, residual normalization.

| Variable scaling                                            | Residual normalization                      |
| ----------------------------------------------------------- | ------------------------------------------- |
| Improves numerical representation of optimization variables | Determines how tracking errors are compared |
| Applied to states and commands                              | Applied to cost residuals and constraints   |
| Helps solver conditioning                                   | Helps express physical priorities           |

The solver converts its outputs back into physical units before returning commands.

# **34. Accounting for one control interval of delay**

This is another particularly important part of your implementation.

Many textbook explanations of MPC assume that a newly calculated command is applied immediately after measuring the state.

Your project explicitly models a one-period command delay.

The control interval is 20 ms.

At time \\(t\\), a previously calculated command has already been committed to the interval:

\\[ [t,t+20\text{ ms}) \\]

The new command calculated at time \\(t\\) will only become active at:

\\[ t+20\text{ ms} \\]

Therefore, if the controller optimizes from the state measured at time \\(t\\), it would be assuming that its new command can influence an interval that is already committed to the previous command.

That would misalign the prediction.

## **34.1 Latency compensation**

Your controller first predicts the state at which the new command will actually begin:

\\[ \boxed{ \hat x(t+h)=F_h(x_m(t),u\_{\mathrm{pending}}) } \\]

where:

- \\(x_m(t)\\) is the measured state.
- \\(u\_{\mathrm{pending}}\\) is the command already committed.
- \\(h=20\\) ms.

The future prediction starts from this latency-compensated state.

The first expression in your `NMPC.compute` implementation performs this state propagation:

```
self.form.step(xm, self.u_pend)
```

The controller does not know the true future state exactly. It estimates it using the nominal predictor and the known pending command.

## **34.2 Actuation delay is not the same as motor lag**

These are two distinct effects.

| Actuation scheduling delay                  | Motor lag                                    |
| ------------------------------------------- | -------------------------------------------- |
| New command becomes active one period later | Rotor takes time to reach the active command |
| 20 ms in your control architecture          | 40 ms rising, 60 ms falling time constants   |
| Handled through initial-state propagation   | Handled through rotor-speed dynamics         |

Both must be modeled to align the prediction with the physical plant.

# **35. How does the reference trajectory enter NMPC?**

The NMPC needs to know not only where the pad should be now, but where it should be at every future node.

Suppose the desired task is tracing a circle.

A reference trajectory may have the form:

\\[ p\_{T,\mathrm{ref}}(t)= \begin{bmatrix} x\_{\mathrm{contact}}\\\ y_c+r\cos(\omega t)\\\ z_c+r\sin(\omega t) \end{bmatrix} \\]

Its desired velocity is the time derivative:

\\[ v\_{T,\mathrm{ref}}(t)= \begin{bmatrix} 0\\\ -r\omega\sin(\omega t)\\\ r\omega\cos(\omega t) \end{bmatrix} \\]

The reference changes over time.

Therefore, NMPC receives a sequence:

\\[ p\_{\mathrm{ref},0}, p\_{\mathrm{ref},1}, \ldots, p\_{\mathrm{ref},10} \\]

and the corresponding velocities.

This lets it anticipate upcoming turns instead of only correcting current position errors.

## **35.1 Time-aligned reference preview**

Your code obtains the preview using:

```
task.horizon(self.N + 1, self.h)[1:]
```

The current reference is skipped because the new command starts one period later.

The preview contains 11 future reference nodes, aligned with the latency-compensated prediction horizon.

Each node has 21 parameters:

| Parameter group                                              | Dimensions |
| ------------------------------------------------------------ | ---------- |
| Pad reference position                                       | 3          |
| Pad reference velocity                                       | 3          |
| Base position reference                                      | 3          |
| Force limit                                                  | 1          |
| Closing-speed limit                                          | 1          |
| Optional correction channels, fixed at zero for nominal NMPC | 2          |
| Residual multipliers                                         | 8          |
| **Total**                                                    | **21**     |

These parameters are supplied to the optimizer. They are not additional physical robot states, and they are not variables the optimizer is free to change.

## **35.2 Can NMPC predict future contact detection events?**

Not exactly.

The task generator creates future references by copying its current state and advancing its nominal timeline.

It cannot know whether the real robot will lose contact 100 ms into the future.

The physical predictor estimates contact behavior, but actual task transitions that depend on measured contact are updated through feedback.

This means reference preview is a prediction of intended task progression, not advance knowledge of every future measurement.

# **36. The complete task sequence**

The task generator determines the references and phase-dependent settings that NMPC receives.

Your nominal wall task progresses approximately as follows.

**1. Hover**

Maintain the equilibrium base position and initial arm configuration for 1 second.

**2. Position the arm**

Move toward a pre-approach point over 2 seconds, leaving a nominal 40 mm wall gap.

**3. Approach**

Move toward the wall at a controlled closing speed. Confirm contact from measured normal force.

**4. Settle**

Ramp the reference indentation to 1 mm and allow 0.5 seconds to settle.

**5. Trace**

Follow the desired wall trajectory with increased pad tracking weights.

**6. Release and retreat**

Finish the path, remove indentation and move the pad safely away from the wall.

## **36.1 Contact detection**

Contact is confirmed when measured normal force exceeds:

\\[ 0.15\text{ N} \\]

continuously for:

\\[ 60\text{ ms} \\]

At a 20 ms control period, this corresponds to three control intervals.

Contact loss is confirmed when the normal force remains below:

\\[ 0.08\text{ N} \\]

for:

\\[ 100\text{ ms} \\]

This corresponds to five control intervals.

Different thresholds for establishing and losing contact introduce hysteresis, which reduces repeated switching when the measured force fluctuates around a single threshold.

## **36.2 Recovery behavior**

If contact is lost during tracing, the task pauses path progression and attempts recovery.

The recovery phase has a 3-second timeout.

The task's progression can be represented as:

\\[ \dot t\_{\mathrm{path}}=\rho \\]

where \\(\rho\\) is the path progress rate.

When \\(\rho=1\\), the reference progresses normally.

When \\(\rho=0\\), progression pauses.

For a reference trajectory parameterized by \\(t\_{\mathrm{path}}\\), the actual velocity reference must obey the chain rule:

\\[ \dot p\_{\mathrm{ref}} = \frac{\partial p\_{\mathrm{ref}}}{\partial t\_{\mathrm{path}}} \rho \\]

This is why the desired velocity must also change when the task progression rate changes.

Your implementation corrected an earlier inconsistency between the position and velocity references in this respect.&#x20;

Pasted text(20261210-005412).txt



Importantly, this task-state logic is separate from the NMPC optimization. The task generator decides what the reference should be; NMPC decides how to move the robot toward it.

# **37. One complete NMPC control cycle**

We can now connect every component.

Suppose the robot is tracing a line on the wall at time:

\\[ t=5.000\text{ s} \\]

Here is what happens during one control call.

## **Step 1: Obtain measurements**

The controller receives the measured physical state:

\\[ x_m(t)\in\mathbb R^{23} \\]

It also receives a scalar normal-force measurement for the contact task logic.

The state contains the drone position, quaternion, velocities, joint positions, joint velocities and actual rotor speeds.

The nominal simulation uses synthetic full-state measurements with added noise, rather than implementing a complete hardware navigation estimator.

## **Step 2: Update the task**

The measured contact state and pad gap are used to determine whether the robot should continue tracing, pause, recover or move to the next phase.

The common measured-state failsafe is also checked.

## **Step 3: Compensate for the already committed command**

The previous command is committed to the interval:

\\[ [5.000,5.020)\text{ s} \\]

Therefore, the controller predicts:

\\[ \hat x(5.020)= F_h(x_m(5.000),u\_{\mathrm{pending}}) \\]

## **Step 4: Generate the reference preview**

The controller constructs desired pad positions and velocities from:

\\[ 5.020\text{ s} \\]

through:

\\[ 5.220\text{ s} \\]

It also supplies the fixed base target, constraint limits and cost weights.

## **Step 5: Initialize the optimization**

The previously calculated state and control trajectories are shifted forward.

The initial augmented state is fixed to:

\\[ z_0= \begin{bmatrix} \hat x(5.020)\\\ u\_{\mathrm{pending}} \end{bmatrix} \\]

The solver receives the scaled state and input guesses and the stage parameters.

## **Step 6: Linearize the problem**

CasADi-generated derivative functions provide the local derivatives of the nonlinear dynamics, objective residuals and constraints.

acados constructs the QP approximation around the current trajectory guess.

## **Step 7: Solve the QP**

HPIPM calculates a local improvement to the trajectory.

acados updates the state and input solution through its SQP-RTI iteration.

## **Step 8: Retrieve the first command**

The full optimized input trajectory is:

\\[ U^\*= [u_0^\*,u_1^\*,\ldots,u_9^\*] \\]

Only the first command is returned:

\\[ u\_{\mathrm{new}}=u_0^\* \\]

That command contains four rotor-speed requests and three joint-torque requests.

## **Step 9: Apply the correctly scheduled command**

The old pending command is applied to the plant for 80 MuJoCo physics steps, corresponding to the current 20 ms interval.

The newly calculated command becomes pending for the next interval.

## **Step 10: Repeat**

At:

\\[ t=5.020\text{ s} \\]

the next control call begins with updated measurements.

This process repeats until the task finishes or a failsafe terminates the episode.

This is the complete operating principle of your nominal controller.&#x20;

Pasted text(20261210-005412).txt



# **38. What happens when the solver fails?**

A nonlinear optimizer may fail for several reasons, including infeasibility, poor initialization, numerical conditioning problems or difficulty approximating the nonlinear problem.

Your controller includes a fallback mechanism.

The sequence is:

Holding the previous command avoids immediately applying an undefined or invalid optimization output.

However, this is not a fully certified emergency controller. If the previously applied command is unsuitable for the changing robot state, holding it can still result in unsafe behavior.

Also, an accepted solver status does not necessarily mean that:

- The nonlinear problem reached the global optimum.
- Every soft constraint is satisfied.
- The predicted behavior matches the actual plant.
- The controller completed within its deadline.

Your production RTI implementation accepts solver status 0. The selectable full-SQP mode also accepts iteration-limit status 2. The provided walkthrough notes that there is no separate post-solve nonlinear KKT-residual acceptance check.

# **39. Is the NMPC actually real-time?**

Your NMPC operates at a scheduled simulation frequency of 50 Hz.

That means the control period is:

\\[ T_s=\frac{1}{50}=0.02\text{ s} \\]

For actual hard real-time operation, the controller must reliably finish computing its new command before the scheduled deadline.

A median solve time below 20 ms is not enough.

For example, consider the following recorded timings from a particular arm-motion experiment:

Median

# **15.49 ms**

99th percentile

# **17.32 ms**

Maximum

# **20.78 ms**

Median

15.49 ms

99th percentile

17.32 ms

Maximum

20.78 ms

The dashed threshold corresponds to the 20 ms control deadline.

The maximum exceeds the deadline.

Your earlier timing study also reported approximately 1.5% of control cycles exceeding 20 ms, with loss of control in deadline-enforced testing.

There are two different modes to distinguish.

**Ordinary functional simulation:** The simulation can wait for the optimizer to finish, then advance the scheduled physics interval. This demonstrates the controller's behavior at a simulated 50 Hz.

**Deadline-enforced simulation:** A late solution can be discarded, causing the previously committed command to remain active. This more closely examines the consequences of computation delays.

Therefore, you can legitimately say that the controller demonstrates closed-loop behavior at a scheduled 50 Hz simulation rate.

You cannot claim that the project proves guaranteed hard real-time execution at 50 Hz.&#x20;

Pasted text(20261210-005412).txt



# **40. How do we know the mathematical model is correct?**

Before trusting the NMPC, you need to establish that its predictions reasonably match the plant.

Your project constructs the MuJoCo plant and CasADi predictor independently, using shared geometric and inertial parameters.

The predictor is validated against MuJoCo at multiple levels.

## **40.1 Forward kinematics validation**

The independently calculated pad position is compared with MuJoCo's pad position.

The recorded maximum absolute difference is approximately:

\\[ 3.33\times10^{-16} \\]

This supports agreement in the geometric calculations at the sampled states.

## **40.2 Jacobian validation**

The joint Jacobian columns are compared against MuJoCo and independently checked using finite differences.

For example, a finite-difference approximation of a Jacobian column is:

\\[ J_j\approx \frac{FK(q+\epsilon e_j)-FK(q-\epsilon e_j)} {2\epsilon} \\]

where \\(e_j\\) selects joint \\(j\\).

The analytic Jacobian should closely match the numerical change in position.

## **40.3 Mass matrix validation**

The independently derived mass matrix is compared with MuJoCo's mass matrix.

The recorded maximum component difference is approximately:

\\[ 10^{-9} \\]

A physically consistent inertia matrix should also be symmetric and positive definite for the nonredundant generalized velocity coordinates.

The recorded sampled minimum eigenvalue is positive:

\\[ 3.56\times10^{-4} \\]

This supports the physical consistency of the mass matrix in the sampled configurations.

## **40.4 Velocity bias and gravity validation**

The predicted \\(b+G\\) terms are compared against MuJoCo.

The recorded maximum component difference is approximately:

\\[ 1.08\times10^{-8} \\]

This checks the implementation of gravitational and velocity-dependent dynamics, including coordinate-frame consistency.

## **40.5 Acceleration validation**

The predictor and MuJoCo are initialized to the same state and evaluated using matching conditions.

The resulting generalized accelerations are compared.

The recorded maximum component difference in the free-motion check is:

\\[ 5.44\times10^{-6} \\]

This value combines acceleration channels with different units, so it should not be described as a single error in m/s².

## **40.6 Rollout validation**

Matching instantaneous acceleration is not sufficient.

Small errors can accumulate when integrating the dynamics over time.

The project also compares free-motion rollouts.

| Prediction duration | Recorded position error |
| ------------------- | ----------------------- |
| 200 ms              | Approximately 0.209 mm  |
| 500 ms              | Approximately 0.911 mm  |

This is particularly relevant because the NMPC's production prediction horizon is 200 ms.

However, the recorded validation integration settings differ from the production settings, so these results are supporting evidence rather than a universal bound on production NMPC prediction error.

## **40.7 Contact validation**

Contact modeling is validated separately because matching free-flight dynamics does not establish that wall interaction is modeled correctly.

The project calibrates static stiffness and examines impact-force peaks and impulse.

The nominal 600 N/m wall stiffness was calibrated to a measured static regression of approximately 600.23 N/m.

The impact tests compare both peak force and force impulse between the predictor and plant.

These checks support agreement between the two simulation models under the examined conditions. They do not establish that the declared masses, actuator parameters and contact properties accurately represent physical hardware.&#x20;

Pasted text(20261210-005412).txt



# **41. Why is coupled NMPC better than the separate geometric baseline?**

The conventional baseline in your project uses:

- A geometric controller for the drone.
- A separate arm controller using inverse kinematics and joint torque control.

The drone controller uses a fixed nominal locked-arm inertia and center of mass.

The arm controller calculates its desired motion using an assumed base configuration.

Each controller handles its respective part of the robot.

The coupled NMPC, however, incorporates both systems into one predictive optimization.

**Separate controllers**

**Coupled NMPC**

Consider the moment immediately before the arm is about to accelerate.

The coupled NMPC can predict the resulting reaction torque on the drone.

It can therefore plan rotor and joint commands together to anticipate that disturbance.

The separate baseline can include feedback, feedforward and fixed mass-distribution compensation, but it does not jointly optimize the complete coupled system over a future horizon.

The distinction is not that conventional controllers can never compensate for arm disturbances. It is that your NMPC explicitly incorporates those interactions into its future trajectory calculations.

# **42. What did the NMPC experiments establish?**

The nominal held-out evaluation contained 30 scenarios: 27 wall tasks and three free-arm tasks.

### **Nominal functional acceptance**

Coupled NMPC

# **29/30**

Geometric baseline v4

# **0/30**

Both controllers completed all 30 episodes. Passing required meeting the additional frozen functional criteria.

The nominal gate evaluated multiple criteria, including pad tracking error, base position error, tilt, contact coverage, force, contact losses, rotor reserve and final clearance.

## **42.1 Base position stability**

### **Median per-episode maximum base error**

Coupled NMPC

0.58 mm

Geometric baseline

33.3 mm

# **Approximately 57× lower**

Comparison of reported median maximum base errors.

## **42.2 Pad tracking accuracy**

### **Median wall-trace RMS error**

Coupled NMPC

0.42 mm

Geometric baseline

18.3 mm

# **Approximately 44× lower**

Comparison of reported median wall-trace RMS errors.

RMS means root mean square error:

\\[ e\_{\mathrm{RMS}} = \sqrt{ \frac1K \sum\_{k=1}^K \\|p\_{T,k}-p\_{\mathrm{ref},k}\\|^2 } \\]

Unlike simply measuring whether the pad passed near a path, RMS measures tracking error at the corresponding times.

A controller can trace approximately the correct shape while lagging behind the desired trajectory and still have a large time-aligned RMS error.

## **42.3 Can all this improvement be attributed to coupling?**

No.

This comparison changes several factors simultaneously: the coupled dynamics, prediction horizon, control formulation, constraints, information flow, timing and tuning.

The results demonstrate that the complete implemented NMPC outperformed the complete implemented geometric baseline on the nominal functional criteria.

To isolate the contribution of coupling, your project also contains a decoupled NMPC predictor that removes the off-diagonal base-arm mass blocks and separates velocity-bias calculations while keeping the plant fully coupled.

That is a closer ablation for studying inertial coupling, but the supplied walkthrough explicitly identifies the missing post-audit frozen-gate rerun.

Therefore, a scientifically defensible conclusion is narrower than claiming that dynamic coupling alone caused the entire improvement.&#x20;

Pasted text(20261210-005412).txt

Pasted text(20261210-005412).txt



# **43. What are the limitations of your NMPC?**

NMPC is powerful, but its success depends on model accuracy, actuator authority, state estimation and numerical performance.

## **43.1 Model mismatch**

If the real robot becomes heavier than the prediction model assumes, NMPC underestimates the required forces and torques.

The same issue occurs when wall stiffness, friction, thrust coefficient, motor time constants or joint damping differ substantially from their nominal values.

Your separate mismatch study recorded the following results for ordinary NMPC:

### **Nominal NMPC under model mismatch**

Functional passes out of 12 scenarios per disturbance family

Payload mismatch

0/12

Contact mismatch

5/12

Propulsion mismatch

6/12

Slow base disturbances

12/12

Sudden base disturbances

12/12

Overall functional passes

# **35/60**

This demonstrates an important point: good nominal performance does not necessarily imply robustness to substantial parameter changes.

## **43.2 State estimation errors**

The NMPC assumes that the state supplied to the predictor is reasonably accurate.

Suppose the estimated pitch is wrong by 1°.

For a relevant moment arm of 0.16 m, the approximate position error is:

\\[ \Delta p\approx L\Delta\theta \\]

\\[ \Delta p\approx 0.16\left(\frac{\pi}{180}\right) \\]

\\[ \Delta p\approx2.8\text{ mm} \\]

The desired nominal indentation is only 1 mm.

Therefore, a relatively small orientation estimation error can be larger than the intended wall indentation, significantly affecting contact prediction.

The exact displacement depends on the configuration and rotation axis.

## **43.3 Limited control authority**

Even a perfect mathematical model cannot generate physically unavailable rotor thrust or joint torque.

If the required corrective moment exceeds the rotor capability, no optimization algorithm can make the actuator produce that moment.

Your wider free-arm experiments exposed this issue. At 2 Hz, NMPC completed a demanding 60 mm circle but missed the rotor-reserve criterion. At 3 Hz, both controllers aborted.

## **43.4 Soft constraint violations**

The nominal failed held-out scenario produced approximately:

| Metric             | Recorded value | Nominal acceptance limit |
| ------------------ | -------------- | ------------------------ |
| Maximum base error | 113.8 mm       | 20 mm                    |
| Maximum tilt       | 22.5°          | 15°                      |
| Rotor reserve      | Exhausted      | At least 0.3 N           |

A subsequent diagnosed run reported no solver failures or fallbacks, while normalized slack reached 7.2.

This illustrates why solver success and physical task success must be evaluated separately.

The precise root cause of that failed scenario was not conclusively established; the evidence indicates sensitivity to waypoint frame and constraints.

## **43.5 Contact force is not guaranteed**

The NMPC's 4 N force constraint applies to predicted force and allows slack.

Actual MuJoCo force is evaluated independently at the physics rate.

Under model mismatch or rapid impact, the actual force can exceed the predicted value.

Consequently, passing the optimizer's internal force inequality is not equivalent to proving physical contact safety.

# **44. The entire NMPC summarized mathematically**

Everything we have discussed can be reduced to a chain of mathematical operations.

1\. Measure the robot

\\[ x_m=[p,Q,v,\omega,q,\dot q,\Omega] \\]

2\. Compensate for the scheduled delay

\\[ \hat x_0=F_h(x_m,u\_{\mathrm{pending}}) \\]

3\. Predict coupled mechanical accelerations

\\[ M\dot\nu=\tau_r+\tau_j+J_C^TF_C-b-G \\]

4\. Integrate the complete nonlinear dynamics

\\[ x\_{k+1}=F_h(x_k,u_k) \\]

5\. Optimize the 200 ms future trajectory

\\[ \min\_{X,U,S}\sum_k\left(\\|r_k\\|^2+\Phi(s_k)\right)+V_f \\]

6\. Retrieve the first optimized command

\\[ u_0^\*=[\Omega\_{\mathrm{cmd}}^\*(4),\tau\_{\mathrm{cmd}}^\*(3)] \\]

7\. Apply the scheduled input, measure again and repeat

**50 Hz receding horizon feedback**

# **45. Important numbers to remember for your project**

| Parameter                              | Value          |
| -------------------------------------- | -------------- |
| Total robot mass                       | 1.52 kg        |
| Mechanical degrees of freedom          | 9              |
| Physical state dimension               | 23             |
| Augmented solver state dimension       | 30             |
| Control input dimension                | 7              |
| Per-node reference parameter dimension | 21             |
| Mass matrix dimension                  | 9×9            |
| Prediction stages                      | 10             |
| Prediction state nodes                 | 11             |
| Prediction horizon                     | 200 ms         |
| Control period                         | 20 ms          |
| Scheduled control frequency            | 50 Hz          |
| RK4 substeps per stage                 | 4              |
| RK4 substep duration                   | 5 ms           |
| MuJoCo physics step                    | 0.25 ms        |
| Motor rising time constant             | 40 ms          |
| Motor falling time constant            | 60 ms          |
| Rotor command range                    | 180–1800 rad/s |
| Joint torque command range             | ±1 Nm          |
| Nominal wall stiffness                 | 600 N/m        |
| Friction coefficient                   | 0.15           |
| Desired indentation                    | 1 mm           |
| Corresponding nominal static force     | 0.6 N          |
| Predicted contact force limit          | 4 N, soft      |
| Tilt limit                             | 15°, soft      |
| Joint velocity limit                   | 3 rad/s, soft  |
| State inequalities                     | 17             |
| Stage residual dimension               | 28             |
| Terminal residual dimension            | 21             |
| Slack penalty coefficient              | 1000           |
| Nonlinear solver                       | SQP-RTI        |
| QP solver                              | HPIPM          |
| Hessian approximation                  | Gauss–Newton   |
| Regularization                         | \\(10^{-4}\\)  |
| Nominal functional performance         | 29/30          |

# **46. Questions your professor might ask**

**Q1. Why NMPC instead of linear MPC?**

Because the drone-arm system has configuration-dependent inertia, nonlinear rotations, nonlinear rotor thrust, velocity-dependent coupling and nonlinear wall contact. NMPC incorporates these nonlinear relationships directly into its prediction model.

**Q2. Is your controller kinematic or dynamic?**

Dynamic. It predicts accelerations using generalized forces, mass matrices, gravity, velocity-dependent inertial effects and contact forces. It also includes rotor-speed dynamics.

**Q3. What exactly is coupled in your controller?**

The base and arm dynamics. The off-diagonal blocks of the mass matrix and velocity-dependent terms represent interactions between their movements. The optimizer simultaneously selects rotor-speed and joint-torque commands.

**Q4. Why is the mass matrix 9×9 when the state is 23-dimensional?**

The mass matrix relates nine generalized mechanical velocities to generalized forces. The complete state additionally contains position coordinates, a quaternion representation and rotor-speed states.

**Q5. Why are rotor speeds included as states?**

Because commanded motor speed and actual motor speed differ due to actuator lag. Thrust depends on actual motor speed.

**Q6. Why use RK4?**

It provides a more accurate approximation of nonlinear state evolution than basic Euler integration at comparable step sizes, which is valuable for predicting coupled dynamics and contact.

**Q7. Why use multiple shooting?**

It introduces future states as explicit optimization variables and connects them through dynamics constraints. This exposes useful numerical structure and can improve optimization behavior for nonlinear optimal-control problems.

**Q8. Why use SQP-RTI rather than fully converged SQP?**

To reduce the computation required per control call. RTI performs one nonlinear iteration using a warm-started trajectory and continuously refines the solution as new measurements arrive.

**Q9. Are you directly controlling wall contact force?**

Not in the nominal force-tracking sense. The controller tracks a geometric indentation reference and penalizes predicted force-limit violations. Nominal contact force results from indentation, stiffness and damping.

**Q10. Why use soft constraints?**

To permit controlled compromises when the current state or requested trajectory makes strict constraint satisfaction infeasible. Violations are penalized but remain possible.

**Q11. If your model predicts the future, why do you still need feedback?**

Because prediction errors, disturbances, numerical approximations and measurement uncertainty accumulate. Repeated feedback corrects the initial condition and updates the optimization.

**Q12. How did you validate the coupled model?**

By comparing independently calculated kinematics, Jacobians, mass matrices, velocity bias, gravity, accelerations and rollout trajectories against MuJoCo, along with specific joint-pulse and contact experiments.

**Q13. Does the successful solver status guarantee safe behavior?**

No. The solver may return a locally improved solution with positive slack, model prediction errors or excessive computation time.

**Q14. Is your NMPC guaranteed to operate at 50 Hz?**

The nominal simulation uses a scheduled 50 Hz control period, but measured deadline misses mean hard real-time execution has not been established.

# **47. The central intuition you should remember**

Imagine the arm is about to move rapidly toward the right.

A separate drone controller might primarily respond after it detects that the base has moved or rotated, although feedforward compensation can improve this behavior.

Your coupled NMPC reasons about the upcoming motion before choosing its commands.

It predicts how the arm torque will accelerate the arm, how that acceleration will react against the drone, how long the rotor motors will take to respond, how those combined movements will affect the end-effector position, and whether the resulting trajectory will violate contact or actuator constraints.

It then chooses the rotor commands and arm torques together.

That is the fundamental advantage of your formulation.

**The essential contribution of coupled NMPC is that it treats the drone and arm as one physical system, predicts their interactions over a future horizon, and jointly optimizes their actuator commands to achieve the task while balancing tracking accuracy, stability and constraints.**

*Scope and verification:* This explanation is grounded in your uploaded project walkthrough. The simplified numerical examples, diagrams and interactive models were constructed to explain the mathematics and are not additional experimental results. I have not independently rerun the simulator or inspected the complete repository source in this response. Where the walkthrough does not specify exact coefficients or implementation expressions, I have used standard mathematical formulations and identified the relevant approximations. All learned components have been excluded.
