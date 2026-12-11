"""RL control environment: the policy outputs the 7 actuator commands directly, a in [-1,1]^7 -> u = MID + HALF * a (rotor speeds and joint torques within the same bounds N obeys).  The observation is the learned controller C's
normalised features (so a copy of C's weights is an exact warm start), the bias-revealing features (measured attitude, contact-force-residual history) and the last action; no privileged information.  The scenario mix covers ordinary
clean wall tasks, arm motions in and beyond C's training range and biased wall tasks (effort term off: the action midpoint is not a physical rest point).  Reward (`ordered2`, same terms and weights as the correction environment): time-integrated normalised costs (base error, pad error, contact loss, force excess,
tilt limit, rotor reserve, effort, slew), terminal +1 success / -1 failure (common evaluator, acceptance v2) and, on failure, the cost of the time not yet flown."""
import os, sys, numpy as np, gymnasium as gym
from gymnasium import spaces
from ocrl.am3_episode import initial_state
from ocrl.am3_eval import metrics, passes
from ocrl.am3_rl import StepEpisode, CRIT, W, RESERVE_SOFT_N, CONTACT_PHASES, F_BOUND, T_NORM, T_MAX, MAX_STEPS
from ocrl.am3_rl import DT_C, BASE
from ocrl.am3_plant import KF
from ocrl.am3_task import TASK
from ocrl.am3_ctrl_learned import LearnedController, features, U_LO, U_HI
def soft(z, cap=3.0): return z / (1.0 + z / cap)          # normalised error, bounded by cap but with slope 1 at zero
C_MAX = 3.0 + 3.0 + 1.0 + 2.0 + 1.0 + 1.0 + 0.1          # largest possible summed per-step cost (base, pad, loss, force, tilt, reserve, slew)
MID = (U_LO + U_HI) / 2; HALF = (U_HI - U_LO) / 2
HOVER_S = TASK["hover_s"]
NOBS = 114 + 8 + 7          # C features (114) + bias features (8) + last action (7)

class DirectController:
    period = 0.02; name = "RL"
    def __init__(self, P_norm, policy=None): self.P, self.policy, self.base = P_norm, policy, LearnedController(P_norm, bias=False); self.next_a = np.zeros(7); self.a_last = np.zeros(7)          # P_norm: input normalisation (C's feature statistics)
    def reset(self, x0, u0, task): self.base.reset(x0, u0, task); self.next_a = np.zeros(7); self.a_last = np.zeros(7)
    def prepare(self, xm, Fm, task):          # once per control step, after the measurement
        o = features(self.base.f, xm, Fm, self.base.u_pend, task); b = self.base.bias_features(xm, Fm, task); z = (np.r_[o, b] - self.P["xm"]) / self.P["xs"] if len(self.P["xm"]) == len(o) + len(b) else np.r_[(o - self.P["xm"]) / self.P["xs"], b]          # bias-capable C normalises all 122 inputs, the clean C only its 114
        self.obs = np.clip(np.nan_to_num(np.r_[z, self.a_last]), -10, 10).astype(np.float32); return self.obs
    def compute(self, t, xm, Fm, task):
        if self.policy is not None: self.prepare(xm, Fm, task); self.next_a = np.asarray(self.policy.predict(self.obs, deterministic=True)[0], float)
        a = np.clip(self.next_a, -1, 1); u = np.clip(MID + HALF * a, U_LO, U_HI); self.base.u_pend = u.copy(); self.slew = float((a - self.a_last) @ (a - self.a_last)); self.a_last = a
        return u, dict(solve_s=0.0, status=0, ok=True, slack=0.0, fallback=False, iters=0)

def make_scenario(rng, mix=(0.3, 0.15, 0.15, 0.4)):
    """kind 0 clean wall task (the 7 wall path families, no bias), 1 free-arm motion in C's trained range, 2 free-arm motion beyond it, 3 biased wall task (pitch up to +-4.5 deg, roll +-3, drift).  mix = probabilities of the four kinds."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")); from am3_c1_dagger import scen, PATHS
    s = scen(rng, 1, "rl")[0]; s["kind"] = int(rng.choice(4, p=mix)); wall = PATHS[int(rng.integers(0, 7))]          # scen() index 0 is always a free-arm motion (in C's range), PATHS[:7] are the wall paths
    if s["kind"] == 1: return s
    if s["kind"] == 2: s["path"] = f"free_osc{rng.uniform(0.02, 0.09):.3f}_T{rng.uniform(0.25, 1.2):.2f}" if rng.random() < 0.5 else f"free_s{rng.uniform(0.7, 2.2):.2f}_T{rng.uniform(0.6, 1.4):.2f}"; return s
    s["path"] = wall
    if s["kind"] == 3:
        imu = dict(att_bias_deg=[float(rng.uniform(-3, 3)) if rng.random() < 0.3 else 0.0, float(rng.uniform(-4.5, 4.5)) if rng.random() < 0.8 else 0.0, 0.0])
        if rng.random() < 0.3: imu["att_drift_deg_s"] = [0.0, float(rng.uniform(-0.1, 0.1)), 0.0]
        s["mismatch"] = dict(imu=imu)
    return s

class ControlEnv(gym.Env):
    metadata = {}
    def __init__(self, norm_model, seed=0, sampler=make_scenario, max_steps=MAX_STEPS):
        super().__init__(); self.P = dict(np.load(norm_model)); self.rng = np.random.default_rng(seed); self.sampler = sampler; self.max_steps = max_steps
        self.observation_space = spaces.Box(-10, 10, (NOBS,), np.float32); self.action_space = spaces.Box(-1, 1, (7,), np.float32); self.ep = None
    def reset(self, seed=None, options=None):
        if seed is not None: self.rng = np.random.default_rng(seed)
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts")); from am3_run import free_waypoints
        s = self.sampler(self.rng); self.sc = s; TASK["hover_s"] = HOVER_S          # free-arm setup patches the global hover time: restore it first
        wp, seg = free_waypoints(s["path"]) if s["path"].startswith("free") else (None, None); self.ctrl = DirectController(self.P)
        self.ep = StepEpisode(self.ctrl, s["path"], seed=s["seed"], mismatch=s.get("mismatch") or {}, T_max=T_MAX, free_waypoints=wp, segment_s=seg, x0=initial_state(s["gap0"], (s["dyz"][0], 1.04 + s["dyz"][1])))
        self.n = 0; self.a_prev = np.zeros(7); self.comp = dict.fromkeys(W, 0.0); xm, Fm = self.ep.start(); return self.ctrl.prepare(xm, Fm, self.ep.task), {}
    def step(self, a):
        ep = self.ep; a = np.clip(np.asarray(a, float), -1, 1); self.ctrl.next_a = a; ep.commit(); self.n += 1
        row = ep.rows[-1]; x = row["x"]; peak = max(ep.pl.log["Fn"][-ep.n_sub:]); tilt = np.degrees(2 * np.arcsin(min(1.0, np.hypot(x[4], x[5])))); f = KF * np.asarray(x[19:23]) ** 2
        c = dict(base=soft(np.linalg.norm(x[0:3] - BASE) / 0.005), pad=soft(np.linalg.norm(row["pad"] - row["ref"]["p"]) / 0.003), loss=float(row["phase"] in CONTACT_PHASES and not ep.task.free and row["F"] < 0.08), force=min(max(0.0, (peak - 0.5 * F_BOUND) / F_BOUND), 2.0),
                 tilt=float(tilt > CRIT["tilt_max_deg"]), effort=0.0, slew=min(self.ctrl.slew, 1.0), reserve=float(np.clip((RESERVE_SOFT_N - min(f.min() - 0.1, 10.0 - f.max())) / (RESERVE_SOFT_N - 0.3), 0.0, 1.0)))
        for k in c: self.comp[k] += W[k] * c[k] * DT_C / T_NORM
        xm, Fm = ep.observe(); fail = ep.abort is not None; success = bool(ep.finished and passes(metrics(ep), CRIT)["all"]); terminated = bool(fail or ep.finished); truncated = bool(self.n >= self.max_steps and not terminated)
        r = -sum(W[k] * c[k] for k in c) * DT_C / T_NORM + (1.0 if success else -1.0 if terminated else 0.0)
        if fail: r -= C_MAX * max(0.0, T_MAX - ep.pl.d.time) / T_NORM          # only an abort (loss of control, task failure, deadline) is charged the worst cost of the unflown time; an episode that finishes but misses the criteria gets the terminal -1 plus its tracking costs
        obs = self.ctrl.prepare(xm, Fm, ep.task); return obs, float(r), terminated, truncated, {"success": float(success), "stage": float(self.sc.get("kind", 0)), "reason": (ep.abort[1] if ep.abort else "finished" if terminated else "truncated") if terminated or truncated else "", **{"comp_" + k: v for k, v in self.comp.items()}}
