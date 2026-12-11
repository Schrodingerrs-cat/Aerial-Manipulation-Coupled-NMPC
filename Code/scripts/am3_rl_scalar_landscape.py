"""One-dimensional learnability test, part 1: the return landscape.  The imitation controller C (c3_v6) is frozen except for ONE scalar theta that multiplies a fixed known offset v = 0.004*s (action units, fixed random signs, the offset of the earlier degraded run):
the command mean is C's mean + theta*v.  theta = 1 is the degraded policy, theta = 0 the exact inverse (C itself).
(1) Representation/mapping check: the SB3 policy wrapper (ControlEnv path) with its output bias shifted by theta*v must produce the same commands as C with the equivalent physical shift (theta = 1) and, at theta = 0, the same commands as C; also how float32 vs float64 matters on the two fragile biased cases k3_18 and k3_5.
(2) Return J(theta) on a fresh matched batch (24 scenarios, clean wall + free arm in range, seed 31337, same sensor-noise seeds for every theta): deterministic and with training-style action noise (std 0.003 action units, 3 noise seeds), mean discounted training reward.
Usage: am3_rl_scalar_landscape.py TAG"""
import sys, os, numpy as np, torch
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
MODEL = os.path.join(HERE, "..", "results", "am3_ctrlC", "c3_v6", "model_best.npz"); V = 0.004 * np.random.default_rng(99).choice([-1.0, 1.0], 7); SIG = 0.003
def shifted(P, theta):          # C with its command mean shifted by theta*V (action units): output = (z W3 + b3)*ys + ym, so b3 += HALF*theta*V/ys
    from ocrl.am3_rl_control import HALF
    Q = dict(P); Q["b3"] = P["b3"] + HALF * theta * V / P["ys"]; return Q
def episode(s, ctrl):
    from ocrl.am3_episode import Episode, initial_state
    from ocrl.am3_eval import metrics, passes
    from ocrl.am3_rl import CRIT
    from am3_run import free_waypoints
    from am3_rl_audit_reward_traj import reward_of
    wp, seg = free_waypoints(s["path"]) if s["path"].startswith("free") else (None, None)
    ep = Episode(ctrl, s["path"], seed=s["seed"], mismatch=s.get("mismatch") or {}, T_max=40.0, free_waypoints=wp, segment_s=seg, x0=initial_state(s["gap0"], (s["dyz"][0], 1.04 + s["dyz"][1]))).run(); ok = bool(passes(metrics(ep), CRIT)["all"]); R, Rd, _ = reward_of(ep, ok); return Rd, ok, np.array([r["u_cmd"] for r in ep.rows])
class Noisy:
    period = 0.02
    def __init__(self, P, seed): from ocrl.am3_ctrl_learned import LearnedController; self.c = LearnedController(P, bias=True); self.rng = np.random.default_rng(seed)
    def reset(self, *a): self.c.reset(*a)
    def held(self, u): self.c.held(u)
    def compute(self, t, xm, Fm, task):
        from ocrl.am3_ctrl_learned import U_LO, U_HI; from ocrl.am3_rl_control import HALF
        u, info = self.c.compute(t, xm, Fm, task); u = np.clip(u + HALF * SIG * self.rng.standard_normal(7), U_LO, U_HI); self.c.held(u); return u, info
def job(j):
    kind, s, theta, seed = j; P = shifted(dict(np.load(MODEL)), theta)
    from ocrl.am3_ctrl_learned import LearnedController
    if kind == "det": Rd, ok, U = episode(s, LearnedController(P, bias=True))
    elif kind == "noisy": Rd, ok, U = episode(s, Noisy(P, 100 * seed + int(s["seed"])))
    elif kind == "ppo":          # SB3 wrapper path: output bias of the policy network shifted by theta*V (action units)
        from am3_rl_audit_optim import build; from ocrl.am3_rl_control import DirectController
        m, _, _, _ = build(False); m.policy.action_net.bias.data += torch.tensor(theta * V, dtype=torch.float32); Rd, ok, U = episode(s, DirectController(dict(np.load(MODEL)), m))
    elif kind == "fragile":          # numerical sensitivity: C with a constant 1e-7 action-unit perturbation on all steps
        from ocrl.am3_rl_control import HALF; Q = dict(np.load(MODEL)); Q["b3"] = Q["b3"] + HALF * 1e-7 * theta / Q["ys"]; Rd, ok, U = episode(s, LearnedController(Q, bias=True))
    return Rd, ok, U
if __name__ == "__main__":
    from multiprocessing import Pool; from am3_rl_es import suite
    pool = Pool(16, maxtasksperchild=1); dev = {s["id"]: s for s in suite(777, 0, mix_per_kind=20)}; fr = [dev["k3_18"], dev["k3_5"]]
    print("(1) mapping check, SB3 wrapper vs C (commands in physical units, 2 clean/free scenarios and the two fragile biased ones):", flush=True)
    S0 = suite(31337, 24, mix=(0.5, 0.5, 0.0, 0.0)); chk = S0[:2] + fr
    for theta in (0.0, 1.0):
        a = pool.map(job, [("ppo", s, theta, 0) for s in chk], chunksize=1); b = pool.map(job, [("det", s, theta, 0) for s in chk], chunksize=1)
        for s, (Ra, oa, Ua), (Rb, ob, Ub) in zip(chk, a, b): n = min(len(Ua), len(Ub)); print(f"   theta {theta}: {s['id']}: max|u_wrapper - u_C(shifted)| first 100 steps {np.abs(Ua[:100] - Ub[:100]).max():.2e} rad/s | whole run {np.abs(Ua[:n] - Ub[:n]).max():.2e} | return wrapper {Ra:+.4f} vs C-shifted {Rb:+.4f}", flush=True)
    print("   fragile cases, return change for a constant 1e-7 action-unit shift (float32 rounding scale is ~1e-7):", [(s["id"], round(r[0] - pool.map(job, [("fragile", s, 0.0, 0)])[0][0], 4)) for s, r in zip(fr, pool.map(job, [("fragile", s, 1.0, 0) for s in fr], chunksize=1))], flush=True)
    print("(2) landscape: theta, J_det, J_noisy (mean over 3 noise seeds, sd of the seed means), n=24 scenarios", flush=True); grid = [-0.5, -0.25, 0.0, 0.25, 0.5, 0.75, 1.0, 1.25, 1.5]; out = {}
    for th in grid:
        det = pool.map(job, [("det", s, th, 0) for s in S0], chunksize=1); nz = [pool.map(job, [("noisy", s, th, sd) for s in S0], chunksize=1) for sd in range(3)]
        Jd = float(np.mean([r[0] for r in det])); Jn = [float(np.mean([r[0] for r in x])) for x in nz]; out[th] = (Jd, np.mean(Jn), np.std(Jn)); print(f"   theta {th:+.2f}: J_det {Jd:+.4f} (success {sum(r[1] for r in det)}/24)  J_noisy {np.mean(Jn):+.4f} sd {np.std(Jn):.4f}", flush=True)
    np.save(os.path.join(HERE, "..", "results", "am3_rlC", "scalar_landscape.npy"), np.array([[t, *out[t]] for t in grid]))
