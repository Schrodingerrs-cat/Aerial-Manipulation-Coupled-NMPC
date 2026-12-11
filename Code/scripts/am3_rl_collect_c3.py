"""Collect (observation, command) pairs of the bias-capable imitation controller C (c3_v6) on a mix of all four task kinds, for the supervised part of the SAC warm start (the tanh squash of the SAC actor cannot be matched by copying weights alone).  The 122 inputs are C's raw features (114) + bias features (8), exactly as C computes them.
Usage: am3_rl_collect_c3.py TAG [N=200] -> results/am3_ctrlC/c3_v6/data_rl.npz (X: raw 122 features, Y: commands)"""
import sys, os, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
MODEL = os.path.join(HERE, "..", "results", "am3_ctrlC", "c3_v6", "model_best.npz")
def run(s):
    from ocrl.am3_episode import Episode, initial_state
    from ocrl.am3_ctrl_learned import LearnedController, features, mlp, U_LO, U_HI
    from am3_run import free_waypoints
    class Rec(LearnedController):
        def compute(self, t, xm, Fm, task):
            o = np.r_[features(self.f, xm, Fm, self.u_pend, task), self.bias_features(xm, Fm, task)]; u = np.clip(mlp(self.P, o), U_LO, U_HI); self.data.append((o, u.copy())); self.u_pend = u.copy(); return u.copy(), dict(solve_s=0.0, status=0, ok=True, slack=0.0, fallback=False, iters=0)
    c = Rec(dict(np.load(MODEL)), bias=True); wp, seg = free_waypoints(s["path"]) if s["path"].startswith("free") else (None, None)
    Episode(c, s["path"], seed=s["seed"], mismatch=s.get("mismatch") or {}, T_max=40.0, free_waypoints=wp, segment_s=seg, x0=initial_state(s["gap0"], (s["dyz"][0], 1.04 + s["dyz"][1]))).run(); return np.array([d[0] for d in c.data]), np.array([d[1] for d in c.data])
if __name__ == "__main__":
    from multiprocessing import Pool; from am3_rl_es import suite
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 200; S = suite(4242, n, mix=(0.3, 0.2, 0.2, 0.3))
    with Pool(16, maxtasksperchild=1) as p: R = p.map(run, S, chunksize=1)
    X = np.concatenate([r[0] for r in R]); Y = np.concatenate([r[1] for r in R]); np.savez(os.path.join(HERE, "..", "results", "am3_ctrlC", "c3_v6", "data_rl.npz"), X=X, Y=Y); print("saved", X.shape, Y.shape)
