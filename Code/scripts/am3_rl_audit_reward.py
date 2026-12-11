"""RL audit: does the discounted return rank trajectories sensibly?  Same scenarios, policies of decreasing quality in ControlEnv (c3_v6 network as the policy): good (deterministic C), noisy (0.005), offset (constant offset of 0.01 / 0.03 action units on all channels),
hold (C for 5 s, then the last command frozen: stall), zero action (actuator midpoint).  Prints per run: success, termination reason, steps, undiscounted and discounted return, reward components.  Usage: am3_rl_audit_reward.py TAG MODEL.npz"""
import sys, os, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
def run(job):
    from ocrl.am3_rl_control import ControlEnv; from am3_rl_audit_equiv import Pol; from ocrl.am3_rl import W
    s, model, name = job; env = ControlEnv(model, sampler=lambda rng: s); pol = Pol(dict(np.load(model))); obs, _ = env.reset(seed=0); rng = np.random.default_rng(1); G = float(np.exp(-0.02 / 30.0)); R = Rd = 0.0; k = 0; a_hold = None
    while True:
        a = pol.predict(obs)[0]
        if name == "noisy": a = a + 0.005 * rng.standard_normal(7)
        elif name.startswith("offset"): a = a + float(name[6:])
        elif name == "hold": a_hold = a if k < 250 else a_hold; a = a_hold if k >= 250 else a
        elif name == "zero": a = np.zeros(7)
        obs, r, te, tr, info = env.step(np.clip(a, -1, 1).astype(np.float32)); R += r; Rd += r * G ** k; k += 1
        if te or tr: break
    ab = env.ep.abort; comp = {c[5:]: round(v, 2) for c, v in info.items() if c.startswith("comp_") and abs(v) > 0.005}
    return s["kind"], s["path"][:18], name, bool(info["success"]), (ab[1] if ab else "finished"), k, round(R, 2), round(Rd, 2), comp
if __name__ == "__main__":
    from ocrl.am3_rl_control import make_scenario; from multiprocessing import Pool
    model = sys.argv[2]; rng = np.random.default_rng(11); S = [make_scenario(rng, tuple(1.0 if i == k else 0.0 for i in range(4))) for k in (0, 1, 3) for _ in range(2)]
    names = ("good", "noisy", "offset0.01", "offset0.03", "hold", "zero")
    with Pool(8, maxtasksperchild=1) as p: res = p.map(run, [(s, model, n) for s in S for n in names], chunksize=1)
    for r in res: print(*r)
