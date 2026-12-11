"""Controller C: a fully learned controller (no NMPC at run time).  An MLP maps the delay-propagated measured state, the pending command, the measured force, the task phase and the reference preview to the next
rotor/joint command u (7).  It sees exactly what N sees (measurement, task, preview).  With `expert` set (data collection only) the NMPC N is queried at every visited state for the label and the executed action is the
expert's with probability beta, else the learner's (DAgger).  The network is stored as plain numpy arrays."""
import numpy as np
from ocrl.am3_pred import AMPred3
from ocrl.am3_nmpc import Formulation
from ocrl.am3_task import BASE
from ocrl.am3_rl import PH
from ocrl.am3_plant import OM_MIN, OM_MAX, TAU_C
U_LO = np.r_[[OM_MIN] * 4, -np.ones(3) * TAU_C]; U_HI = np.r_[[OM_MAX] * 4, np.ones(3) * TAU_C]          # actuator bounds N also obeys
_FORM = None
def form():
    global _FORM
    if _FORM is None: _FORM = Formulation(AMPred3(), N=10, h=0.02, nsub=4)
    return _FORM

def features(f, xm, Fm, u_pend, task, N=10, h=0.02):
    xh = np.array(f.step(xm, u_pend)).ravel(); pad = np.array(f.pr.pad_f(xh)[0]).ravel(); g, vc, Fn, _, _ = (np.array(a).ravel() for a in f.pr.contact_f(xh, np.zeros(7), np.zeros(2)))
    refs = task.horizon(N + 1, h)[1:]; ph = np.zeros(len(PH)); ph[PH.index(task.phase)] = 1
    return np.r_[xh, u_pend, Fm, float(g[0]), float(Fn[0]), ph, float(task.contact), BASE - xh[0:3], np.concatenate([r["p"] - pad for r in refs]), np.concatenate([np.asarray(r["v"], float) for r in refs])]

def mlp(P, x):          # P: dict of numpy arrays W0,b0,...; SiLU hidden; normalisation inside
    z = np.clip((x - P["xm"]) / P["xs"], -10, 10)          # clipped: a feature that never varied in training must not blow up
    for i in range(P["n"]): z = z @ P[f"W{i}"] + P[f"b{i}"]; z = z / (1 + np.exp(-z)) if i < P["n"] - 1 else z
    return z * P["ys"] + P["ym"]

class LearnedController:
    period = 0.02; name = "C"
    def __init__(self, P=None, expert=None, beta=0.0, seed=0, bias=False): self.P, self.expert, self.beta, self.rng, self.bias = P, expert, beta, np.random.default_rng(seed), bias; self.f = form(); self.data = []
    def reset(self, x0, u0, task):
        self.u_pend = np.asarray(u0, float).copy(); self.data = []; self.ema = np.zeros(3); self.tc = 0.0
        if self.expert is not None: self.expert.reset(x0, u0, task)
    def bias_features(self, xm, Fm, task):          # what reveals an attitude-measurement bias: measured attitude (level in a static hover) and the contact force residual history (running means during contact)
        r = Fm - float(np.array(self.f.pr.contact_f(xm, np.zeros(7), np.zeros(2))[2]).ravel()[0])
        if task.contact: self.ema += (1 - np.exp(-0.02 / np.array((0.1, 0.5, 2.0)))) * (r - self.ema); self.tc += 0.02
        else: self.tc = 0.0
        return np.r_[2 * xm[4:7] * np.sign(xm[3]) / 0.05, r, self.ema, self.tc / 5.0]
    def held(self, u): self.u_pend = np.asarray(u, float).copy()
    def compute(self, t, xm, Fm, task):
        o = features(self.f, xm, Fm, self.u_pend, task)
        if self.bias: o = np.r_[o, self.bias_features(xm, Fm, task)]
        info = dict(solve_s=0.0, status=0, ok=True, slack=0.0, fallback=False, iters=0)
        if self.expert is not None:
            self.expert.u_pend = self.u_pend.copy(); ue, ie = self.expert.compute(t, xm, Fm, task); ue = np.asarray(ue, float)
            if ie.get("ok", True) and not ie.get("fallback"): self.data.append((o, ue))          # no label when the expert's solve failed

            u = ue if (self.P is None or self.rng.random() < self.beta) else mlp(self.P, o)
        else: u = mlp(self.P, o)
        self.u_pend = np.clip(np.asarray(u, float), U_LO, U_HI); return self.u_pend.copy(), info
