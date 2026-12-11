"""Track B: N with a learned attitude-measurement correction.  A network estimates the attitude bias b (roll, pitch, yaw, deg) from the contact history (measured minus predicted normal force, its running means during contact, contact time, phase)
and N runs on the measured attitude with exp(-b_hat) removed (same body-axis convention as Sensors.imu_error).  mode 'oracle' removes the true bias (data collection and reach test), 'est' uses the network, with probability beta the true bias (DAgger).
The label is the instantaneous true bias (bias + drift*t), available in simulation only; the network never sees it."""
import numpy as np
from ocrl.am3_ctrl_n import NMPC
from ocrl.am3_ekf_bias import quat_mul, rotvec_quat
from ocrl.am3_ctrl_learned import mlp
from ocrl.am3_rl import PH
from ocrl.am3_task import BASE
TAUS = (0.1, 0.5, 2.0); B_MAX = 6.0

class BiasEstimatingNMPC(NMPC):
    name = "N_bias_est"
    def __init__(self, P=None, mode="est", beta=0.0, imu=None, seed=0):
        super().__init__("full"); self.P, self.mode, self.beta, self.imu, self.rng = P, mode, beta, imu or {}, np.random.default_rng(seed)
    def reset(self, x0, u0, task): super().reset(x0, u0, task); self.ema = np.zeros(len(TAUS)); self.tc = 0.0; self.data = []; self.err = []; self.trace = []
    def b_true(self, t): z = np.zeros(3); return np.array(self.imu.get("att_bias_deg", z), float) + np.array(self.imu.get("att_drift_deg_s", z), float) * t
    def feat(self, xm, Fm, task):
        g, vc, Fn, _, _ = (np.array(a).ravel() for a in self.form.pr.contact_f(xm, np.zeros(7), np.zeros(2))); r = Fm - float(Fn[0])
        if task.contact: self.ema += (1 - np.exp(-0.02 / np.array(TAUS))) * (r - self.ema); self.tc += 0.02
        else: self.tc = 0.0
        ph = np.zeros(len(PH)); ph[PH.index(task.phase)] = 1
        att = 2 * xm[4:7] * np.sign(xm[3])          # measured attitude (small-angle rotation vector): in a static hover the true body is level, so it reads the bias
        return np.r_[ph, float(task.contact), self.tc / 5.0, Fm, float(Fn[0]), r, self.ema, np.clip(g[0] / 0.01, -3, 10), float(vc[0]) / 0.02, att / 0.05, (xm[0:3] - BASE) / 0.005, xm[10:13] / 0.3]
    def compute(self, t, xm, Fm, task):
        o = self.feat(xm, Fm, task); bt = self.b_true(t); bh = np.clip(mlp(self.P, o), -B_MAX, B_MAX) if self.P is not None else np.zeros(3)
        if task.contact: self.err.append(bh - bt)
        self.trace.append((t, task.phase, bh.copy(), bt.copy()))
        self.data.append((o, bt)); b = bt if (self.mode == "oracle" or self.rng.random() < self.beta) else bh
        x = xm.copy(); x[3:7] = quat_mul(xm[3:7], rotvec_quat(-np.radians(b))); return super().compute(t, x, Fm, task)
