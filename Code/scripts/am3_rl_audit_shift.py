"""RL audit: how far did PPO move the policy mean from the imported one?  Deterministic actions of checkpoints vs the 50k (still imported) checkpoint on states visited by the imported policy (kinds 0-3), in action units and physical units.  Usage: am3_rl_audit_shift.py TAG TAG_RUN CKPT [CKPT ...]"""
import sys, os, numpy as np, torch
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
from stable_baselines3 import PPO
from am3_rl_control_train import make_env
from ocrl.am3_rl_control import HALF, make_scenario
run, cks = sys.argv[2], sys.argv[3:]; d = os.path.join(HERE, "..", "results", "am3_rlC", run, "ckpt"); m0 = PPO.load(os.path.join(d, "model_50k.zip"), device="cpu"); O = []
for k in range(4):
    env = make_env(k); env.sampler = lambda rng, k=k: make_scenario(rng, tuple(1.0 if j == k else 0.0 for j in range(4))); obs, _ = env.reset()
    for _ in range(300):
        O.append(obs); obs, r, te, tr, _ = env.step(m0.predict(obs, deterministic=True)[0])
        if te or tr: break
O = np.array(O, dtype=np.float32); A0 = m0.predict(O, deterministic=True)[0]; print("states", len(O), "(rotors 1 action unit = 810 rad/s, torques 1 Nm)")
for ck in cks:
    A = PPO.load(os.path.join(d, ck), device="cpu").predict(O, deterministic=True)[0]; e = np.sqrt(((A - A0) ** 2).mean(0))
    print(ck.ljust(14), "rms mean-action change (action units)", np.round(e, 5), "| physical", np.round(e * HALF, 4), "| max|change|", np.round(np.abs(A - A0).max(0), 4))
