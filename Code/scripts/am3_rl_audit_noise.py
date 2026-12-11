"""RL audit: how much per-step command noise does the frozen controller C survive?  C (deterministic) + Gaussian noise on the 7 commands, noise std = sigma x scale, scale = actuator half-range (the RL action unit) or C's own command spread (label std).
Same scenarios/seeds for every setting.  Usage: am3_rl_audit_noise.py [--n 20] -> results/am3_rlC/audit_noise.json"""
import sys, os, json, argparse, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
M = os.path.join(HERE, "..", "results", "am3_ctrlC", "c1_v1", "model.npz")
class Noisy:
    period = 0.02; name = "C_noisy"
    def __init__(self, sig, scale, seed): from ocrl.am3_ctrl_learned import LearnedController; self.c = LearnedController(dict(np.load(M))); self.sig, self.scale, self.rng = sig, scale, np.random.default_rng(seed)
    def reset(self, *a): self.c.reset(*a)
    def held(self, u): self.c.held(u)
    def compute(self, t, xm, Fm, task):
        from ocrl.am3_ctrl_learned import U_LO, U_HI
        u, info = self.c.compute(t, xm, Fm, task); u = np.clip(u + self.sig * self.scale * self.rng.standard_normal(7), U_LO, U_HI); self.c.held(u); return u, info
def run1(job):
    from ocrl.am3_episode import Episode, initial_state
    from ocrl.am3_eval import metrics, passes
    from ocrl.am3_rl import CRIT
    from am3_run import free_waypoints
    s, name, sig, scale = job; wp, seg = free_waypoints(s["path"]) if s["path"].startswith("free") else (None, None)
    ep = Episode(Noisy(sig, scale, s["seed"]), s["path"], seed=s["seed"], mismatch=s.get("mismatch") or {}, T_max=40.0, free_waypoints=wp, segment_s=seg, x0=initial_state(s["gap0"], (s["dyz"][0], 1.04 + s["dyz"][1]))).run()
    return dict(kind=s["kind"], setting=name, ok=bool(passes(metrics(ep), CRIT)["all"]), abort=str(ep.abort[1]) if ep.abort else None, steps=len(ep.rows))
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("tag", nargs="?"); ap.add_argument("--n", type=int, default=20); a = ap.parse_args()
    from ocrl.am3_rl_control import make_scenario, HALF
    P = dict(np.load(M)); rng = np.random.default_rng(123); S = []
    while sum(s["kind"] == 0 for s in S) < a.n or sum(s["kind"] == 1 for s in S) < a.n or sum(s["kind"] == 2 for s in S) < a.n or sum(s["kind"] == 3 for s in S) < a.n:
        s = make_scenario(rng, (0.25, 0.25, 0.25, 0.25))
        if sum(x["kind"] == s["kind"] for x in S) < a.n: S.append(s)
    cfg = [("none", 0.0, HALF)] + [(f"act{x}", x, HALF) for x in (0.002, 0.005, 0.02)] + [(f"work{x}", x, P["ys"]) for x in (0.05, 0.15, 0.5)]
    from multiprocessing import Pool
    with Pool(8, maxtasksperchild=1) as p: res = p.map(run1, [(s, n, g, sc) for s in S for n, g, sc in cfg], chunksize=1)
    print("rotor half-range", np.round(HALF[:4]), "torque half-range", HALF[4:], "C command std", np.round(P["ys"], 4))
    for n, _, _ in cfg:
        print(n.ljust(10), {k: f"{sum(r['ok'] for r in res if r['setting'] == n and r['kind'] == k)}/{a.n}" for k in (0, 1, 2, 3)})
    json.dump(res, open(os.path.join(HERE, "..", "results", "am3_rlC", "audit_noise.json"), "w"), indent=1)
