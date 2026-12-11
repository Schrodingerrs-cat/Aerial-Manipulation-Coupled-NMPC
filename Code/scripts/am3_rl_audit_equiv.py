"""RL audit: is the RL controller wrapper (DirectController + ControlEnv observation/action mapping) equivalent to the learned controller it imports?  Runs the same scenarios with LearnedController(P) and with DirectController using a
policy that computes C's own network from the wrapper's observation; compares command sequences and outcomes.  Usage: am3_rl_audit_equiv.py MODEL.npz [--n 2] [--bias]"""
import sys, os, argparse, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
class Pol:
    def __init__(self, P): from ocrl.am3_rl_control import MID, HALF; self.P = dict(P, xm=np.zeros(len(P["xm"])), xs=np.ones(len(P["xm"]))); self.n = len(P["xm"]); self.MID, self.HALF = MID, HALF
    def predict(self, obs, deterministic=True):
        from ocrl.am3_ctrl_learned import mlp; return ((mlp(self.P, np.asarray(obs, float)[:self.n]) - self.MID) / self.HALF).astype(np.float32), None
def run(job):
    from ocrl.am3_episode import Episode, initial_state
    from ocrl.am3_ctrl_learned import LearnedController
    from ocrl.am3_rl_control import DirectController
    from ocrl.am3_eval import metrics, passes
    from ocrl.am3_rl import CRIT
    from am3_run import free_waypoints
    s, model, wrapped, bias = job; P = dict(np.load(model)); wp, seg = free_waypoints(s["path"]) if s["path"].startswith("free") else (None, None)
    c = DirectController(P, Pol(P)) if wrapped else LearnedController(P, bias=bias)
    ep = Episode(c, s["path"], seed=s["seed"], mismatch=s.get("mismatch") or {}, T_max=40.0, free_waypoints=wp, segment_s=seg, x0=initial_state(s["gap0"], (s["dyz"][0], 1.04 + s["dyz"][1]))).run()
    return np.array([r["u_cmd"] for r in ep.rows]), bool(passes(metrics(ep), CRIT)["all"]), np.array([r["x"][0:3] for r in ep.rows])
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("tag"); ap.add_argument("model"); ap.add_argument("--n", type=int, default=2); ap.add_argument("--bias", action="store_true"); a = ap.parse_args()
    from ocrl.am3_rl_control import make_scenario; from multiprocessing import Pool
    rng = np.random.default_rng(5); S = []
    for k in range(4):
        while sum(s["kind"] == k for s in S) < a.n:
            s = make_scenario(rng, tuple(1.0 if i == k else 0.0 for i in range(4))); S.append(s)
    with Pool(8, maxtasksperchild=1) as p: R = p.map(run, [(s, a.model, w, a.bias) for s in S for w in (False, True)], chunksize=1)
    for i, s in enumerate(S):
        (u0, ok0, x0), (u1, ok1, x1) = R[2 * i], R[2 * i + 1]; n = min(len(u0), len(u1))
        print(f"kind {s['kind']} {s['path'][:22].ljust(22)} steps {len(u0)}/{len(u1)}  pass {ok0}/{ok1}  max|du| rotors {np.abs(u0[:n, :4] - u1[:n, :4]).max():.4f} rad/s torques {np.abs(u0[:n, 4:] - u1[:n, 4:]).max():.6f} Nm  max base diff {np.abs(x0[:n] - x1[:n]).max() * 1e3:.4f} mm")
