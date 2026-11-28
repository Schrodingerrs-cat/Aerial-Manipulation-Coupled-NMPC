"""NDA (2026-11-28): NDF with the motor time constant (and optionally the wall stiffness) as solver parameters, a classical answer to motor lag and a soft wall.
The prediction uses Omega' = r (u - Omega) / tau_m, where tau_m is the nominal up/down blend of am3_pred and r = 1 / (lag scale).
r is either fixed ("oracle": told the true lag, an upper bound for adaptation) or estimated online from the measured rotor speeds:
over one control period the plant gives  Omega_k - u = (Omega_{k-1} - u) exp(-h r / tau)  per motor, so r is the grid value with the
smallest exponentially forgotten squared residual of that relation (no tuning beyond the forgetting time).
Wall ("NDAW"): the predicted normal force is scaled by s through the predictor's normal-force input, d[0] += (s - 1) Fn_model(x) (friction keeps the
model force); s is the forgotten least-squares ratio of measured to model force over steps in contact, on the filtered state."""
import numpy as np, casadi as ca
from ocrl.am3_pred import quat_rate
from ocrl.am3_nmpc import Formulation
from ocrl.am3_nmpc_dob import ND, K_DOB
from ocrl.am3_nmpc_filt import NMPCDF

R_GRID = 1.0 / np.linspace(0.6, 3.5, 59)          # lag scale 0.6x .. 3.5x in 0.05 steps
T_FORGET = 2.0                                    # s


class FormulationA(Formulation):
    """FormulationD with g = [d (9), r, s]."""
    def __init__(self, pred, N=10, h=0.02, nsub=4):
        super().__init__(pred, N, h, nsub); pr = pred
        x = ca.MX.sym("x", 23); u = ca.MX.sym("u", 7); d2 = ca.MX.sym("d2", 2); g = ca.MX.sym("g", ND + 2)
        dw = d2 + ca.vertcat((g[ND + 1] - 1) * pr.contact_f(x, u, ca.DM.zeros(2))[2], 0)
        nud = ca.solve(pr.M_f(x), pr.rhs_f(x, u, dw) + g[0:ND], "qr")
        f = ca.Function("xdot_ga", [x, u, d2, g], [ca.vertcat(x[7:10], quat_rate(x[3:7], x[10:13]), nud[0:3], nud[3:6], x[16:19], nud[6:9], g[ND] * pr.Om_dot_f(x, u))])
        xs = x; hh = h / nsub
        for _ in range(nsub):
            k1 = f(xs, u, d2, g); k2 = f(xs + hh / 2 * k1, u, d2, g); k3 = f(xs + hh / 2 * k2, u, d2, g); k4 = f(xs + hh * k3, u, d2, g); xs = xs + hh / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        xs = ca.vertcat(xs[0:3], xs[3:7] / ca.norm_2(xs[3:7]), xs[7:23]); self.step_dg = ca.Function("step_dga", [x, u, d2, g], [xs])
        self.step_ga = ca.Function("step_ga", [x, u, g], [self.step_dg(x, u, ca.DM.zeros(2), g)]); self.ng, self.g0 = ND + 2, np.r_[np.zeros(ND), 1.0, 1.0]


class NMPCDA(NMPCDF):
    FORM, TAG = FormulationA, "nda"

    def __init__(self, alpha=0.5, k=None, lag=None, wall=False, wall_fixed=None, obs_on_filtered=True):
        if k is None: k = K_DOB.copy(); k[6:9] = 10.0                          # NDF's gains (am3_write_eval.make)
        super().__init__(alpha, k, obs_on_filtered); self.name = "NDAW" if wall else "NDA"; self.lag, self.wall, self.wall_fixed = lag, wall, wall_fixed            # wall_fixed: told the true stiffness scale (oracle)
        self.form.step_g = lambda x, u, g: self.form.step_ga(x, u, np.r_[g, self.r, self.s])      # NDF's code calls step_g(x, u, d)
        P = self.pr.P; self.tau_up, self.tau_dn = P["tau_up_s"], P["tau_down_s"]

    def reset(self, x0, u0, task):
        super().reset(x0, u0, task); self.r = 1.0 / self.lag if self.lag else 1.0; self.J = np.zeros(len(R_GRID)); self.Om_prev = None; self.r_log = []; self.s = self.wall_fixed or 1.0; self.Sff = self.Sfm = 0.0; self.s_log = []

    def params(self, task):
        P = super().params(task); return np.r_[P, np.full((1, P.shape[1]), self.r), np.full((1, P.shape[1]), self.s)]

    def estimate(self, Om, u):
        """Om: measured rotor speeds now; u: rotor command that acted over the period that just ended (clipped as the plant does)."""
        if self.Om_prev is not None:
            u = np.clip(u, self.pr.om_min, self.pr.om_max); e0, e1 = self.Om_prev - u, Om - u
            tau = np.where(u > self.Om_prev, self.tau_up, self.tau_dn)
            pred = e0[None, :] * np.exp(-self.period * R_GRID[:, None] / tau[None, :])
            self.J = self.J * np.exp(-self.period / T_FORGET) + np.sum((e1[None, :] - pred) ** 2, axis=1)
            self.r = float(R_GRID[np.argmin(self.J)])
        self.Om_prev = Om.copy(); self.r_log.append(self.r)

    def estimate_wall(self, Fm):
        if self.xh is None: return
        Fn = float(self.pr.contact_f(self.xh, self.u_act, np.zeros(2))[2]); f = np.exp(-self.period / T_FORGET)
        self.Sff, self.Sfm = f * self.Sff + Fn * Fn, f * self.Sfm + Fn * Fm
        if Fn > 0.1 and self.Sff > 1.0: self.s = float(np.clip(self.Sfm / self.Sff, 0.1, 20.0))
        self.s_log.append(self.s)

    def compute(self, t, xm, Fm, task):
        if self.wall and not self.wall_fixed: self.estimate_wall(float(Fm))                                      # model force on the filtered state of the previous step
        if not self.lag: self.estimate(np.asarray(xm, float)[19:23], self.u_act[0:4])        # u_act: command of the period that just ended (updated in super)
        u, info = super().compute(t, xm, Fm, task); info["lag_hat"], info["wall_hat"] = 1.0 / self.r, self.s; return u, info
