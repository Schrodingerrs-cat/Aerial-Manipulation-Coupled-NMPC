"""Learned model correction L (Plan s8): observation schema, step-wise episode, gymnasium environment (one NMPC control cycle per step; action a in [-1,1]^2 -> d = a * D_MAX held over the horizon) and the
policy-driven corrector used in evaluation.  Observations are measured or nominal-model quantities only (no plant parameters, no future disturbance, no privileged contact information); action 0 reproduces N exactly.
Task success is the common evaluator (am3_eval.passes, acceptance v2), evaluated when the episode finishes exactly as Episode.run ends it (phase done + 1 s).  A task failure, an abort or the 40 s task deadline is a
termination; only the infrastructure step cap truncates.  Rewards (no alignment term, no force-target term, no survival bonus):
  sparse : 0 each step, terminal +1 (evaluator success) / -1 (failure).
  ordered: shaped, plus on every failure termination the cost of the time not yet flown, -FAIL_COST_RATE*(T_MAX - t)/T_NORM (undiscounted), so that failing early is never cheaper than flying on and failing late.
  shaped : terminal +-1 plus time-integrated normalised costs  -(DT/T_NORM) * sum_i w_i c_i  (base error, pad error, contact loss in required-contact phases, force excess, tilt limit, correction effort and slew)."""
import json, os, numpy as np, gymnasium as gym
from gymnasium import spaces
from ocrl.am3_episode import Episode, DT_C, BASE, initial_state
from ocrl.am3_ctrl_corr import CorrectedNMPC
from ocrl.am3_nmpc import D_MAX
from ocrl.am3_plant import KF
from ocrl.am3_curriculum import sample_stage
from ocrl.am3_eval import metrics, passes
from ocrl.am3_pred import C

PH = ("hover", "position", "approach", "recover", "settle", "settle_resume", "trace", "endhold", "release", "retreat", "done")
U_SCALE = np.r_[[1000.0] * 4, [0.5] * 3]          # the NMPC solver's input scaling (rotor speeds, joint torques)
NOBS = len(PH) + 2 + 3 + 2 + 3 * 7 + 3 + 14 + 2 + 3 + 4          # phases, contact/progress, forces, gap/closing speed, 7 three-vectors, joint positions, last-applied and next-to-act command, correction, solver, history
F_BOUND = C["contact"]["F_max_N"]; T_NORM = 20.0; T_MAX = 40.0; MAX_STEPS = 2100; FAIL_COST_RATE = 7.0          # FAIL_COST_RATE: typical summed normalised cost of a failing episode per T_NORM (reward_grid.json, zero action on target scenarios: 6.0-7.5)
W = dict(base=1.0, pad=1.0, loss=1.0, force=1.0, tilt=1.0, effort=0.1, slew=0.1, reserve=1.0); FAIL_COST_RATE_2 = 2.5; RESERVE_SOFT_N = 0.8; CONTACT_PHASES = ("settle", "settle_resume", "trace", "endhold")
CRIT = json.load(open(os.path.join(os.path.dirname(__file__), "..", "config", "am3_acceptance_v2.json")))["criteria"]

def soft(z): return z / (1.0 + z / 20.0)          # normalised error, bounded by 20 but with a non-zero slope everywhere (no clipping plateau)

def build_obs(xm, Fm, task, pr, d_prev, info, hist, u_last, u_next):
    """Normalised features: phase one-hot, contact flag/progress, measured force vs predictor force, gap and closing speed, pad error/velocity error, base error/velocity, attitude, rates, joint rates, joint positions, last-applied and next-to-act commands, previous correction, solver diagnostics, force-residual history."""
    ref = task.ref(); g, vc, Fn, ft, vC = (np.array(a).ravel() for a in pr.contact_f(xm, np.zeros(7), np.zeros(2))); pT = np.array(pr.pad_f(xm)[0]).ravel(); vT = np.array(pr.JC_f(xm)[1]) @ np.r_[xm[7:10], xm[10:13], xm[16:19]]; vT = vT.ravel()
    Q = xm[3:7]; att = 2 * Q[1:4] * np.sign(Q[0]); ph = np.zeros(len(PH)); ph[PH.index(task.phase)] = 1
    o = np.r_[ph, float(task.contact), min(task.tau_p / task.T, 1.0), Fm, float(Fn[0]), Fm - float(Fn[0]), np.clip(g[0] / 0.01, -3, 10), float(vc[0]) / 0.02, (pT - ref["p"]) / 0.003, (vT.ravel() - ref["v"]) / 0.01, (xm[0:3] - BASE) / 0.005, xm[7:10] / 0.03,
              att / 0.1, xm[10:13] / 0.3, xm[16:19] / 1.0, xm[13:16], np.asarray(u_last) / U_SCALE, np.asarray(u_next) / U_SCALE, np.asarray(d_prev) / D_MAX, float(info.get("slack", 0.0)) / 5.0, float(info.get("status", 0) != 0), float(info.get("fallback", False)), np.pad(np.array(hist[-4:][::-1]) / 0.3, (0, 4 - len(hist[-4:])))]
    return np.clip(np.nan_to_num(o), -10, 10).astype(np.float32)

class PolicyCorrector:
    """Evaluation-time corrector driven by a trained policy (deterministic action) on the same observation as in training."""
    def __init__(self, policy, pr): self.policy, self.pr = policy, pr; self.hist = []
    def reset(self): self.hist = []
    def update(self, xm, Fm, us_applied, contact, task=None, d_prev=None, info=None, u_next=None):
        o = build_obs(xm, Fm, task, self.pr, d_prev, info, self.hist, us_applied[-1] if len(us_applied) else u_next, u_next); a, _ = self.policy.predict(o, deterministic=True); self.hist.append(Fm - float(np.array(self.pr.contact_f(xm, np.zeros(7), np.zeros(2))[2]))); return np.clip(a, -1, 1) * D_MAX

class ExternalCorrector:
    def __init__(self): self.next_d = np.zeros(2)
    def reset(self): self.next_d = np.zeros(2)
    def update(self, xm, Fm, us_applied, contact, **ctx): return self.next_d

class StepEpisode(Episode):
    """Episode with the control cycle split in observe (measure, advance task, failsafe) and commit (controller, log, plant steps) so that a learner can act between them.  `abort` and `finished` follow Episode.run."""
    def observe(self):
        pl, task = self.pl, self.task; self.x = pl.state(); F, self.ft = pl.pad_force(); self.F = F; self.xm, self.Fm = self.sens.measure(self.x, F, pl.d.time); gm = self.gap_meas(self.xm)
        if self.k: task.advance(self.dt_c, self.Fm, gm)
        tilt = np.degrees(2 * np.arcsin(min(1.0, np.hypot(self.xm[4], self.xm[5])))); t = pl.d.time
        if task.failed: self.abort = (t, task.failed)
        elif not np.isfinite(self.x).all() or (self.rows and t < self.rows[-1]["t"]): self.abort = (t, "numerical instability in the plant")
        elif tilt > 40 or np.linalg.norm(self.xm[0:3] - BASE) > 0.25: self.abort = (t, "loss of control (failsafe)")
        elif t > self.T_max: self.abort = (t, "task deadline")
        self.finished = task.phase == "done" and t > task.t_done + 1.0
        return self.xm, self.Fm
    def start(self): self.k = 0; self.dt_c = getattr(self.ctrl, "period", DT_C); self.n_sub = int(round(self.dt_c / self.pl.dt)); self.u_pend = self.u0.copy(); self.u_app = self.u0.copy(); self.wall_s = 0.0; return self.observe()
    def commit(self):
        pl = self.pl; t0 = __import__("time").perf_counter(); u_new, info = self.ctrl.compute(pl.d.time, self.xm, self.Fm, self.task); u_new = np.asarray(u_new, float); cyc = __import__("time").perf_counter() - t0; ref = self.task.ref()
        self.rows.append(dict(t=pl.d.time, x=self.x, xm=self.xm, F=self.F, Fm=self.Fm, ft=self.ft.copy(), phase=self.task.phase, ref=ref, pad=np.array(self.kin.pad_f(self.x)[0]).ravel(), gap=pl.gap(), u_cmd=u_new.copy(), u_app=self.u_app.copy(), u_next=self.u_pend.copy(), com=pl.com(), cycle_s=cyc, missed=False, contact=self.task.contact, other=len(pl.other_contacts()), info=info))
        self.u_app, self.u_pend = self.u_pend, u_new
        for _ in range(self.n_sub): pl.step(self.u_app)
        self.k += 1; return info

class CorrectionEnv(gym.Env):
    """reward in {'sparse','shaped'}; scenarios from `pool` (fixed list) or, when set_stage(s) was called, from the curriculum stage s."""
    metadata = {}
    def __init__(self, seed=0, pool=None, reward="shaped", stage=None, max_steps=MAX_STEPS, noise_aug=False):
        super().__init__(); self.rng = np.random.default_rng(seed); self.noise_aug = noise_aug; self.pool = pool; self.reward_mode = reward; self.stage = stage; self.max_steps = max_steps
        self.observation_space = spaces.Box(-10, 10, (NOBS,), np.float32); self.action_space = spaces.Box(-1, 1, (2,), np.float32); self.ep = None
    def set_stage(self, stage): self.stage = stage
    def reset(self, seed=None, options=None):
        if seed is not None: self.rng = np.random.default_rng(seed)
        sc = sample_stage(self.rng, self.stage, self.pool) if self.stage is not None else self.pool[int(self.rng.integers(0, len(self.pool)))]
        self.sc = sc; self.ext = ExternalCorrector(); ctrl = CorrectedNMPC(self.ext, "L_train")
        self.ep = StepEpisode(ctrl, sc["path"], seed=sc["seed"] + (7 * int(self.rng.integers(0, 1000)) if self.noise_aug else 0), mismatch=sc["mismatch"], T_max=T_MAX, x0=initial_state(sc["gap0"], (sc["dyz"][0], 1.04 + sc["dyz"][1]))); ctrl.reset(self.ep.x0, self.ep.u0, self.ep.task)
        self.hist = []; self.n = 0; self.sum_a = np.zeros(2); self.nloss = 0; self.a_prev = np.zeros(2); self.comp = dict.fromkeys(W, 0.0); xm, Fm = self.ep.start(); self.pr = self.ep.kin
        return self._obs(xm, Fm), {}
    def _obs(self, xm, Fm): ep = self.ep; return build_obs(xm, Fm, ep.task, self.pr, ep.ctrl.d, ep.ctrl.last_info, self.hist, ep.u_app, ep.u_pend)
    def step(self, a):
        ep = self.ep; a = np.clip(np.asarray(a, float), -1, 1); self.sum_a += np.abs(a); self.ext.next_d = a * D_MAX; self.hist.append(ep.Fm - float(np.array(self.pr.contact_f(ep.xm, np.zeros(7), np.zeros(2))[2]))); ep.commit(); self.n += 1
        row = ep.rows[-1]; x = row["x"]; peak = max(ep.pl.log["Fn"][-ep.n_sub:]); tilt = np.degrees(2 * np.arcsin(min(1.0, np.hypot(x[4], x[5]))))
        c = dict(base=soft(np.linalg.norm(x[0:3] - BASE) / 0.005), pad=soft(np.linalg.norm(row["pad"] - row["ref"]["p"]) / 0.003), loss=float(row["phase"] in CONTACT_PHASES and row["F"] < 0.08),
                 force=min(max(0.0, (peak - 0.5 * F_BOUND) / F_BOUND), 2.0), tilt=float(tilt > CRIT["tilt_max_deg"]), effort=float(a @ a), slew=float((a - self.a_prev) @ (a - self.a_prev)))
        if self.reward_mode == "ordered2": f = KF * np.asarray(x[19:23]) ** 2; c["reserve"] = float(np.clip((RESERVE_SOFT_N - min(f.min() - 0.1, 10.0 - f.max())) / (RESERVE_SOFT_N - 0.3), 0.0, 1.0))          # rotor margin below 0.8 N rises to 1 at the acceptance limit 0.3 N
        self.a_prev = a
        for k in c: self.comp[k] += W[k] * c[k] * DT_C / T_NORM
        xm, Fm = ep.observe(); fail = ep.abort is not None; success = False
        if ep.finished: success = bool(passes(metrics(ep), CRIT)["all"])
        terminated = bool(fail or ep.finished); truncated = bool(self.n >= self.max_steps and not terminated)
        r = (-sum(W[k] * c[k] for k in c) * DT_C / T_NORM if self.reward_mode in ("shaped", "ordered", "ordered2") else 0.0) + (1.0 if success else -1.0 if terminated else 0.0)
        if self.reward_mode in ("ordered", "ordered2") and terminated and not success: r -= (FAIL_COST_RATE_2 if self.reward_mode == "ordered2" else FAIL_COST_RATE) * max(0.0, T_MAX - ep.pl.d.time) / T_NORM
        return self._obs(xm, Fm), float(r), terminated, truncated, {"success": float(success), "stage": float(self.sc.get("stage", -1)), **({"comp_" + k: v for k, v in self.comp.items()} | {"ma0": self.sum_a[0] / self.n, "ma1": self.sum_a[1] / self.n} if terminated or truncated else {})}
