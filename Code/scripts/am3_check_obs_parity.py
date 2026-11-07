"""Training/evaluation observation parity: a fixed random linear policy drives (a) CorrectionEnv and (b) PolicyCorrector inside Episode.run on the same scenario; the observations seen by the policy and the commands must match.  Usage: am3_check_obs_parity.py [--tmax 10]"""
import sys, os, json, argparse, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, os.path.dirname(__file__))
from ocrl.am3_episode import Episode, initial_state
from ocrl.am3_rl import CorrectionEnv, PolicyCorrector, NOBS
from ocrl.am3_ctrl_corr import CorrectedNMPC
ap = argparse.ArgumentParser(); ap.add_argument("--tmax", type=float, default=10.0); a = ap.parse_args()
pool = json.load(open(os.path.join(os.path.dirname(__file__), "..", "config", "am3_domain_mm_train.json")))["scenarios"][:1]; sc = pool[0]
Wm = np.random.default_rng(0).standard_normal((2, NOBS)) * 0.3
class Pol:
    def __init__(self): self.obs = []
    def predict(self, o, deterministic=True): self.obs.append(o.copy()); return np.tanh(Wm @ o), None
env = CorrectionEnv(pool=pool, reward="shaped"); o, _ = env.reset(); obs_env, U_env = [o], []
while env.ep.rows.__len__() < int(a.tmax / 0.02): o, r, te, tr, info = env.step(np.tanh(Wm @ o)); obs_env.append(o); U_env.append(env.ep.rows[-1]["u_cmd"])
pol = Pol(); ctrl = CorrectedNMPC(None, "L"); ctrl.corrector = PolicyCorrector(pol, ctrl.form.pr)
ep = Episode(ctrl, sc["path"], seed=sc["seed"], mismatch=sc["mismatch"], T_max=a.tmax, x0=initial_state(sc["gap0"], (sc["dyz"][0], 1.04 + sc["dyz"][1]))).run()
n = min(len(pol.obs), len(obs_env) - 1); dobs = max(np.abs(pol.obs[i] - obs_env[i]).max() for i in range(n)); du = max(np.abs(ep.rows[i]["u_cmd"] - U_env[i]).max() for i in range(min(n, len(U_env))))
print(f"cycles compared {n}; max |obs difference| {dobs:.3e}; max |command difference| {du:.3e}; NOBS {NOBS}")
