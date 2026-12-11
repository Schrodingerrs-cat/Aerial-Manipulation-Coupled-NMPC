"""RL audit: ControlEnv stepping vs the plain Episode loop with the same policy (c3_v6 network): compare observations, commands, true state and termination step.  Usage: am3_rl_audit_env.py TAG MODEL.npz [--n 2]"""
import sys, os, argparse, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
def run(job):
    from ocrl.am3_episode import Episode, initial_state
    from ocrl.am3_rl_control import DirectController, ControlEnv
    from am3_rl_audit_equiv import Pol
    from am3_run import free_waypoints
    s, model = job; P = dict(np.load(model)); pol = Pol(P); wp, seg = free_waypoints(s["path"]) if s["path"].startswith("free") else (None, None)
    c = DirectController(P, pol); O = []; _c = c.compute
    def comp(*a, **k): out = _c(*a, **k); O.append(c.obs.copy()); return out
    c.compute = comp
    ep = Episode(c, s["path"], seed=s["seed"], mismatch=s.get("mismatch") or {}, T_max=40.0, free_waypoints=wp, segment_s=seg, x0=initial_state(s["gap0"], (s["dyz"][0], 1.04 + s["dyz"][1]))).run()
    env = ControlEnv(model, sampler=lambda rng: s); obs, _ = env.reset(seed=0); O2 = [obs]
    while True:
        obs, r, te, tr, info = env.step(pol.predict(obs)[0]); O2.append(obs)
        if te or tr: break
    A, B = env.ep.rows, ep.rows; n = min(len(A), len(B)); u = lambda R: np.array([r["u_cmd"] for r in R[:n]]); x = lambda R: np.array([r["x"] for r in R[:n]])
    no = min(len(O), len(O2))
    return s["kind"], len(B), len(A), env.ep.abort, ep.abort, float(np.abs(np.array(O[:no]) - np.array(O2[:no])).max()), float(np.abs(u(A) - u(B)).max()), float(np.abs(x(A) - x(B)).max())
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("tag"); ap.add_argument("model"); ap.add_argument("--n", type=int, default=2); a = ap.parse_args()
    from ocrl.am3_rl_control import make_scenario; from multiprocessing import Pool
    rng = np.random.default_rng(3); S = [make_scenario(rng, tuple(1.0 if i == k else 0.0 for i in range(4))) for k in range(4) for _ in range(a.n)]
    with Pool(8, maxtasksperchild=1) as p: R = p.map(run, [(s, a.model) for s in S], chunksize=1)
    for r in R: print("kind %d steps Episode/Env %d/%d abort %s/%s  max|obs diff| %.2e  max|u diff| %.2e  max|x diff| %.2e" % r)
