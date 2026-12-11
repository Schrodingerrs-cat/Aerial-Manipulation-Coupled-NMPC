"""Closed-loop episode shared by every controller: the same plant, sensors, latency, task logic and logging.  Each control period (20 ms): noisy measurement of the true state and normal force ->
task.advance (contact state machine on measured force and measured pad gap) -> controller.compute -> command applied one period later (simulated computation latency) -> 80 plant steps of 0.25 ms.
A controller has compute(t, xm, Fm, task) -> (u (7), info dict) and optional reset(x0).  Deadline misses can be injected: on a missed period the previous command stays pending."""
import time, numpy as np
from ocrl.am3_plant import AMPlant3, WALL_X, R_PAD
from ocrl.am3_pred import AMPred3, C
from ocrl.am3_task import Task, BASE, TASK, CP
from ocrl.am3_ref import Equilibrium, quat_from_rp

DT_C = TASK["control_period_s"]          # default period (NMPC); a controller can set its own `period`

class Sensors:
    """Noisy full state (output of a high-grade estimator: mocap + IMU fusion; rotor speeds as telemetry) and a scalar normal-force sensor.  Identical for every controller."""
    SIG = dict(p=1e-4, att=np.radians(0.01), v=1e-3, w=5e-4, q=5e-5, qd=1e-3, Om=0.5, F=0.01)
    def __init__(self, seed=0, enabled=True, imu=None): self.seed = seed; self.on = enabled; self.imu = imu or {}; self.t_ev = None
    def imu_error(self, F, t):
        """Opt-in IMU/estimator error (default none), identical for every controller.  imu keys: att_bias_deg [roll, pitch, yaw] and att_drift_deg_s (body-axis small rotation applied to the measured attitude), gyro_bias [rad/s] and gyro_drift [rad/s^2] (added to the measured body rates),
        vel_bias [m/s] and vel_drift [m/s^2] (added to the measured world velocity), contact_event {att_deg [r, p, y], t_ramp, tau_decay}: attitude error that ramps in when the pad first presses (F > 0.1 N) and decays with tau_decay (None = stays).  Returns (attitude rad, rate, velocity)."""
        i = self.imu; z = np.zeros(3); a = np.radians(np.array(i.get("att_bias_deg", z), float) + np.array(i.get("att_drift_deg_s", z), float) * t); w = np.array(i.get("gyro_bias", z), float) + np.array(i.get("gyro_drift", z), float) * t; v = np.array(i.get("vel_bias", z), float) + np.array(i.get("vel_drift", z), float) * t
        ev = i.get("contact_event")
        if ev:
            if self.t_ev is None and F > 0.1: self.t_ev = t
            if self.t_ev is not None: u = t - self.t_ev; k = min(1.0, u / ev.get("t_ramp", 0.1)) * (np.exp(-max(0.0, u - ev.get("t_ramp", 0.1)) / ev["tau_decay"]) if ev.get("tau_decay") else 1.0); a = a + np.radians(np.array(ev["att_deg"], float)) * k
        return a, w, v
    def measure(self, x, F, t=0.0):
        """Noise is a deterministic function of (seed, physical time on a 5 ms grid): two controllers sampling at different rates see the same noise values at coincident times."""
        if not self.on: return x.copy(), F
        s, r = self.SIG, np.random.default_rng([int(self.seed), int(round(t / 0.005))]).standard_normal; xm = x.copy(); xm[0:3] += s["p"] * r(3); dth = s["att"] * r(3); ea, ew, ev_ = self.imu_error(F, t) if self.imu else (0.0, 0.0, 0.0); dth = dth + ea; Q = x[3:7]
        dq = 0.5 * np.array([-Q[1] * dth[0] - Q[2] * dth[1] - Q[3] * dth[2], Q[0] * dth[0] + Q[2] * dth[2] - Q[3] * dth[1], Q[0] * dth[1] - Q[1] * dth[2] + Q[3] * dth[0], Q[0] * dth[2] + Q[1] * dth[1] - Q[2] * dth[0]])
        xm[3:7] = (Q + dq) / np.linalg.norm(Q + dq); xm[7:10] += s["v"] * r(3) + ev_; xm[10:13] += s["w"] * r(3) + ew; xm[13:16] += s["q"] * r(3); xm[16:19] += s["qd"] * r(3); xm[19:23] += s["Om"] * r(4); return xm, F + s["F"] * r()

def initial_state(gap0=0.06, yz=(0.0, 1.04)):
    """Hover in free flight, base at its fixed reference, pad at gap0 from the wall in front of the patch centre; rotor speeds, joints and torques at the predictor's equilibrium for that pose (no wall force)."""
    pr = AMPred3(); e = Equilibrium(pr, BASE).solve([WALL_X - R_PAD - gap0, *yz], [0, 0, 0]); return e["x"], e["u"]

class Episode:
    def __init__(self, controller, path_name, seed=0, mismatch=None, T_max=40.0, free_waypoints=None, miss=None, sensors=True, record=None, x0=None, enforce_deadline=False, segment_s=None, wall_limit_s=400.0):
        self.ctrl, self.name, self.seed, self.T_max, self.miss, self.enforce = controller, path_name, seed, T_max, miss or (lambda k: False), enforce_deadline; self.wall_limit = wall_limit_s; mm = mismatch or {}; from ocrl.am3_plant import CFG; self.pl = AMPlant3(k=CFG["contact"]["k_N_m"] * mm.get("k_scale", 1.0), c=CFG["contact"]["c_Ns_m"] * mm.get("c_scale", 1.0), mu=CFG["contact"]["mu"] * mm.get("mu_scale", 1.0))
        if mm: self.pl.apply_mismatch(mm)
        self.x0, self.u0 = initial_state() if x0 is None else x0; self.pl.set_state(self.x0); self.kin = AMPred3(); self.sens = Sensors(seed, sensors, imu=mm.get("imu")); self.record = record
        self.p0 = np.array(self.kin.pad_f(self.x0)[0]).ravel(); self.task = Task(path_name, self.p0, free_waypoints, segment_s); self.rows = []; self.abort = None
        if hasattr(controller, "reset"): controller.reset(self.x0, self.u0, self.task)
    def gap_meas(self, xm): return WALL_X - R_PAD - float(self.kin.pad_f(xm)[0][0])
    def run(self):
        pl, task = self.pl, self.task; u_pend = self.u0.copy(); u_app = self.u0.copy(); k = 0; dt_c = getattr(self.ctrl, "period", DT_C); n_sub = int(round(dt_c / pl.dt)); t_wall0 = time.time()
        while pl.d.time < self.T_max:
            if time.time() - t_wall0 > self.wall_limit: self.abort = (pl.d.time, "wall-clock limit (stuck solver or plant)"); break
            x = pl.state()
            if not np.isfinite(x).all() or (self.rows and pl.d.time < self.rows[-1]["t"]): self.abort = (self.rows[-1]["t"] if self.rows else 0.0, "numerical instability in the plant (MuJoCo reset)"); break          # MuJoCo resets its data (and time) on divergence
            F, ft = pl.pad_force(); xm, Fm = self.sens.measure(x, F, pl.d.time); gm = self.gap_meas(xm) if getattr(self.ctrl, 'task_uses_state', True) else task.gap_ref; task.advance(dt_c, Fm, gm) if k else None
            if task.failed: self.abort = (pl.d.time, task.failed); break
            tilt_m = np.degrees(2 * np.arcsin(min(1.0, np.hypot(xm[4], xm[5]))))
            if tilt_m > 40 or np.linalg.norm(xm[0:3] - BASE) > 0.25: self.abort = (pl.d.time, f"loss of control (failsafe): tilt {tilt_m:.0f} deg, base error {np.linalg.norm(xm[0:3] - BASE) * 1e3:.0f} mm"); break          # same monitor for every controller
            t0 = time.perf_counter(); missed = bool(self.miss(k)); info = {}
            if not missed: u_new, info = self.ctrl.compute(pl.d.time, xm, Fm, task); u_new = np.asarray(u_new, float)
            else:
                u_new = u_pend.copy()
                if hasattr(self.ctrl, "skipped"): self.ctrl.skipped()
            cyc = time.perf_counter() - t0
            if self.enforce and not missed and cyc > dt_c:                                  # result not ready at the next boundary: the previous command stays
                u_new = u_pend.copy(); missed = True; info = dict(info, deadline_miss=True)
                if hasattr(self.ctrl, "held"): self.ctrl.held(u_new)
            ref = task.ref(); pad = np.array(self.kin.pad_f(x)[0]).ravel()
            self.rows.append(dict(t=pl.d.time, x=x, xm=xm, F=F, Fm=Fm, ft=ft.copy(), phase=task.phase, ref=ref, pad=pad, gap=pl.gap(), u_cmd=u_new.copy(), u_app=u_app.copy(), u_next=u_pend.copy(), com=pl.com(), cycle_s=cyc, missed=missed, contact=task.contact, other=len(pl.other_contacts()), info=info))
            if self.record is not None: self.record(self, pl.d.time)
            u_app, u_pend = u_pend, u_new                                              # one-period computation latency
            for _ in range(n_sub): pl.step(u_app)
            k += 1; tilt = np.degrees(np.arccos(np.clip(1 - 2 * (x[4] ** 2 + x[5] ** 2), -1, 1)))
            if task.phase == "done" and pl.d.time > task.t_done + 1.0: break
            if tilt > 60 or np.linalg.norm(x[0:3] - BASE) > 0.4 or x[2] < 0.3: self.abort = (pl.d.time, f"divergence: tilt {tilt:.0f} deg, base error {np.linalg.norm(x[0:3] - BASE):.2f} m"); break
        self.wall_s = time.time() - t_wall0; return self
