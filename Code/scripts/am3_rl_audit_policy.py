"""RL audit: inspect saved SAC checkpoints: policy std (action units) and mean-action distance to the first checkpoint, on states visited by C-like rollouts.  Usage: am3_rl_audit_policy.py TAG CKPT [CKPT ...]"""
import sys, os, numpy as np, torch
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
from stable_baselines3 import SAC
from am3_rl_control_train import make_env
tag, cks = sys.argv[1], sys.argv[2:]; env = make_env(0); obs, _ = env.reset(); O = [obs]
from stable_baselines3 import SAC as S
m0 = S.load(os.path.join(HERE, "..", "results", "am3_rlC", tag, "ckpt", cks[0]), device="cpu")
for _ in range(120):
    a = m0.predict(obs, deterministic=True)[0]; obs, r, te, tr, _ = env.step(a); O.append(obs)
    if te or tr: break
O = torch.tensor(np.array(O), dtype=torch.float32); print("states", len(O)); ref = None
for ck in cks:
    m = S.load(os.path.join(HERE, "..", "results", "am3_rlC", tag, "ckpt", ck), device="cpu")
    with torch.no_grad(): mu, ls, _ = m.actor.get_action_dist_params(O)
    mean = torch.tanh(mu); ref = mean if ref is None else ref
    print(ck.ljust(16), "std (action units) per channel", np.round(ls.exp().mean(0).numpy(), 4), "| mean-action shift vs first ckpt rms", np.round(((mean - ref) ** 2).mean(0).sqrt().numpy(), 4))
