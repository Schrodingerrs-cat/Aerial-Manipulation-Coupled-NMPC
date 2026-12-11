"""D_bias: the classical corrector D (am3_ekf.ClassicalCorrector) with three extra EKF states b = attitude-measurement bias (body-axis small rotation, the same convention as Sensors.imu_error:
measured attitude = true attitude (+) b).  The bias is observable only through the dynamics (thrust direction -> acceleration -> measured p, v), so yaw is expected to be weakly observed.  The NMPC receives the
measured state with the estimated bias removed from the attitude; other channels stay raw.  am3_ekf.py and am3_ctrl_corr.py are frozen; this module only extends them."""
import numpy as np
from ocrl.am3_ekf import ClassicalCorrector, tangent_basis
from ocrl.am3_ctrl_corr import CorrectedNMPC, ZeroCorrector

def quat_mul(a, b):
    return np.array([a[0] * b[0] - a[1] * b[1] - a[2] * b[2] - a[3] * b[3], a[0] * b[1] + a[1] * b[0] + a[2] * b[3] - a[3] * b[2], a[0] * b[2] - a[1] * b[3] + a[2] * b[0] + a[3] * b[1], a[0] * b[3] + a[1] * b[2] - a[2] * b[1] + a[3] * b[0]])
def rotvec_quat(v):
    ang = np.linalg.norm(v); return np.r_[np.cos(ang / 2), np.sin(ang / 2) * v / ang] if ang > 1e-12 else np.r_[1.0, 0.5 * v]

class BiasCorrector(ClassicalCorrector):
    def __init__(self, *a, q_b=3e-5, p0_b=0.035, **k): super().__init__(*a, **k); self.Qb = np.full(3, q_b ** 2); self.P0b = np.full(3, p0_b ** 2); self.reset()
    def reset(self): super().reset(); self.bh = np.zeros(3)
    def debias(self, xm): x = xm.copy(); x[3:7] = quat_mul(xm[3:7], rotvec_quat(-self.bh)); return x
    def update(self, xm, Fm, us_applied, contact, **ctx):
        h = self.h
        if self.xh is None:
            self.xh = xm.copy(); self.P = np.diag(np.r_[1e-6 * np.ones(18), 1.0 * np.ones(4), self.P0d, self.P0b]); return self.dh * self.mask
        for u in us_applied:
            A, Bd = (np.array(a) for a in self.jac(self.xh, u, self.dh)); T = tangent_basis(self.xh[3:7]); Tp = np.linalg.pinv(T)
            F = np.eye(27); F[:22, :22] = Tp @ (np.eye(23) + h * A) @ T; F[:22, 22:24] = Tp @ (h * Bd); self.P = F @ self.P @ F.T + np.diag(np.r_[self.Qx, self.Qd, self.Qb])
            self.xh = np.array(self.step_d(self.xh, u, self.dh)).ravel()
        xp = self.xh; T = tangent_basis(xp[3:7]); Fmod, JF = self.Fn(xp); Fmod = float(Fmod); JF = np.array(JF).ravel() @ T
        Qh, Qm = xp[3:7], xm[3:7]; qe = 2 * quat_mul(np.r_[Qh[0], -Qh[1:]], Qm)[1:] * np.sign(Qh @ Qm)          # measured attitude relative to the predicted one, body frame
        contact = bool(contact) or Fm > 0.05
        if not contact: self.dh[0] = 0.0; self.P[22, :] = 0.0; self.P[:, 22] = 0.0; self.P[22, 22] = self.P0d[0]
        z = np.r_[xm[0:3] - xp[0:3], qe, xm[7:23] - xp[7:23], Fm - (Fmod + self.dh[0])]; H = np.zeros((23, 27)); H[:22, :22] = np.eye(22); H[22, :22] = JF; H[22, 22] = 1.0 if contact else 0.0; H[3:6, 24:27] = np.eye(3)          # qe = dtheta + b
        Rm = np.diag(self.Rdiag); S = H @ self.P @ H.T + Rm; K = self.P @ H.T @ np.linalg.solve(S, np.eye(23)); dx = K @ z; IKH = np.eye(27) - K @ H; self.P = IKH @ self.P @ IKH.T + K @ Rm @ K.T; self.nis.append(float(z @ np.linalg.solve(S, z)))
        dth = dx[3:6]; xn = xp.copy(); xn[0:3] += dx[0:3]; xn[3:7] = quat_mul(xp[3:7], rotvec_quat(dth)); xn[7:23] += dx[6:22]; self.xh = xn; self.dh = self.dh + dx[22:24]; self.bh = self.bh + dx[24:27]
        G = np.eye(27); G[3:6, 3:6] = np.eye(3) - 0.5 * np.array([[0, -dth[2], dth[1]], [dth[2], 0, -dth[0]], [-dth[1], dth[0], 0]]); self.P = G @ self.P @ G.T; return self.dh * self.mask

class BiasCorrectedNMPC(CorrectedNMPC):
    def compute(self, t, xm, Fm, task):
        from ocrl.am3_nmpc import D_MAX, D_RATE
        us, self.applied = self.applied, [self.u_pend.copy()]
        d = np.asarray(self.corrector.update(xm, Fm, us, task.contact, task=task, d_prev=self.d, info=self.last_info, u_next=self.applied[0]), float); self.d = np.clip(np.clip(d, self.d - D_RATE, self.d + D_RATE), -D_MAX, D_MAX)
        u, info = super(CorrectedNMPC, self).compute(t, self.corrector.debias(xm), Fm, task); info["d"] = self.d.copy(); info["bias_deg"] = np.degrees(self.corrector.bh); self.last_info = info; return u, info
