"""Why does a trained L fail on the nominal task?  For one checkpoint: 6 episodes of the zero-mismatch line task with (a) zero action (= N), (b) the deterministic policy, (c) the stochastic policy.  Prints success, mean |action|, fraction of saturated actions, abort cause.
Usage: am3_policy_diag.py MODEL.zip"""
import sys, os, json, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from ocrl.am3_rl import CorrectionEnv
from stable_baselines3 import SAC, PPO
path = sys.argv[1]; M = (PPO if "ppo_" in path else SAC).load(path, device="cpu")
pool = [dict(id=f"nom{i}", family="none", path="line", seed=100 + i, gap0=0.06, dyz=[0.0, 0.0], mismatch={}) for i in range(6)]
for mode in ("zero", "deterministic", "stochastic"):
    env = CorrectionEnv(seed=0, pool=pool, reward="sparse"); res = []; acts = []
    for i in range(6):
        o, _ = env.reset(); done = False
        while not done:
            a = np.zeros(2) if mode == "zero" else M.predict(o, deterministic=(mode == "deterministic"))[0]; acts.append(np.abs(a)); o, r, te, tr, info = env.step(a); done = te or tr
        res.append((info["success"], env.ep.abort[1] if env.ep.abort else None, env.n))
    A = np.array(acts); print(mode, "success", sum(r[0] for r in res), "/6", "mean|a|", A.mean(0).round(2), "sat>0.95", (A > 0.95).mean(0).round(2), [r[1] for r in res if not r[0]][:3], "steps", [r[2] for r in res], flush=True)
