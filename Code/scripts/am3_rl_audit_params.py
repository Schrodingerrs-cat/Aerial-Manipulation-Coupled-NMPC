"""RL audit: parameter integrity of the update-size runs.  For each saved upd_TAG/model.zip compare actor (policy_net, action_net, log_std) and critic parameters with the freshly built imported policy (c3_v6 warm start).  Usage: am3_rl_audit_params.py TAG [TAG ...]"""
import sys, os, numpy as np, torch
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
from stable_baselines3 import PPO
from am3_rl_audit_reward_traj import load_policy_only
from am3_rl_audit_optim import build
m0, _, actor0, _ = build(False); ids0 = {n: p.detach().clone() for n, p in m0.policy.named_parameters()}; is_actor = lambda n: n.startswith(("mlp_extractor.policy_net", "action_net", "log_std"))
from am3_rl_audit_optim import collect, BC_W
from ocrl.am3_rl_control import HALF
_, cb0 = m0._setup_learn(10 ** 6, None); cb0.on_training_start(locals(), globals()); collect(m0, cb0); O = torch.as_tensor(m0.rollout_buffer.observations.reshape(-1, m0.rollout_buffer.observations.shape[-1])); mean = lambda pol, o: pol.action_net(pol.mlp_extractor.forward_actor(o))          # fixed observation set: states visited by the imported policy
with torch.no_grad(): ref = mean(m0.policy, O)
for tag in sys.argv[2:]:          # argv[1] is the launcher's TAG
    m = load_policy_only(os.path.join(HERE, "..", "results", "am3_rlC", f"upd_{tag}", "model.zip")); d = {n: float((p.detach() - ids0[n]).abs().max()) for n, p in m.policy.named_parameters()}
    print(f"{tag}: max |actor param change| {max(v for n, v in d.items() if is_actor(n)):.3e} (log_std {d['log_std']:.3e}), max |critic param change| {max(v for n, v in d.items() if not is_actor(n)):.3e}", flush=True)
    with torch.no_grad(): sh = ((mean(m.policy, O) - ref) * torch.tensor(HALF, dtype=torch.float32)).pow(2).mean(0).sqrt().numpy(); pen = float(BC_W * (((mean(m.policy, O) - ref) / 0.01) ** 2).mean())
    print(f"   actor-mean change on fixed states: rotors {np.round(sh[:4], 2).tolist()} rad/s, torques {np.round(sh[4:], 4).tolist()} Nm, penalty value {pen:.4f}", flush=True)
