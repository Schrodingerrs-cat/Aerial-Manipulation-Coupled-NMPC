"""Small-step SAC updates from the same pre-release state as am3_rl_sac_firststep.py (critic-only burn-in for 40k steps, whole-network warm start from c3_v6, optional known offset theta*v).  The critic is then frozen and the actor takes N updates (fresh minibatch each, full actor loss = entropy term + (-min Q)) with a fresh Adam optimizer at learning rate LR, for LR in {1e-6, 3e-6, 1e-5} and N in {10, 100}.
For each: rms change of the deterministic command (physical units, 2000 replay states) and the mean policy std; checkpoints are saved to results/am3_rlC/sac_small_TAG/lr{LR}_n{N}.zip (plus none.zip) for closed-loop evaluation.  Usage: am3_rl_sac_smallstep.py TAG THETA"""
import sys, os, copy, numpy as np, torch
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
from functools import partial
from stable_baselines3 import SAC as _SAC
from stable_baselines3.common.vec_env import DummyVecEnv
from am3_rl_control_train import make_env, warm_start, C_MODEL
from ocrl.am3_rl_control import MID, HALF, ControlEnv
tag, theta = sys.argv[1], float(sys.argv[2]); V = 0.004 * np.random.default_rng(99).choice([-1.0, 1.0], 7); Vt = torch.tensor(V, dtype=torch.float32); G = float(np.exp(-0.02 / 30.0))
class SAC(_SAC):
    def _sample_action(self, learning_starts, action_noise=None, n_envs=1): return super()._sample_action(0, action_noise, n_envs)
env = DummyVecEnv([partial(make_env, i) for i in range(5)]); torch.manual_seed(0)
model = SAC("MlpPolicy", env, policy_kwargs=dict(net_arch=dict(pi=[256, 256, 256], qf=[256, 256]), activation_fn=torch.nn.SiLU), learning_rate=1e-4, buffer_size=500000, learning_starts=2000, batch_size=256, tau=0.005, gamma=G, ent_coef=1e-5, seed=0, device="cpu", verbose=0)
warm_start(model, torch); model.actor.log_std.weight.data.zero_(); model.actor.log_std.bias.data.fill_(float(np.log(0.005)))
if theta: model.actor.mu.bias.data += theta * Vt
model.actor.optimizer.step = lambda *a, **k: None          # critic-only phase
model.learn(total_timesteps=40000); print("critic-only phase done: replay", model.replay_buffer.size(), flush=True)
U = lambda a: a * torch.tensor(HALF, dtype=torch.float32); rb = model.replay_buffer
fixed = rb.sample(2000).observations; qmin = lambda o, a: torch.min(*model.critic(o, a))

U = lambda a: a * torch.tensor(HALF, dtype=torch.float32); rb = model.replay_buffer; fixed = rb.sample(2000).observations; base = copy.deepcopy(model.actor.state_dict()); ent = float(model.ent_coef_tensor); out = os.path.join(HERE, "..", "results", "am3_rlC", f"sac_small_{tag}"); os.makedirs(out, exist_ok=True)
with torch.no_grad(): a0 = model.actor(fixed, deterministic=True)
model.save(os.path.join(out, "none.zip")); print("variant | rms command change (rotors rad/s x4 / torques Nm x3) | mean policy std after", flush=True)
for lr in (1e-6, 3e-6, 1e-5):
    for n in (10, 100):
        model.actor.load_state_dict(base); opt = torch.optim.Adam(model.actor.parameters(), lr=lr); torch.manual_seed(1)
        for _ in range(n):
            o = rb.sample(256).observations; a, lp = model.actor.action_log_prob(o); loss = ent * lp.mean() - torch.min(*model.critic(o, a)).mean(); opt.zero_grad(); loss.backward(); opt.step()
        with torch.no_grad(): a1 = model.actor(fixed, deterministic=True); d = U(a1 - a0).pow(2).mean(0).sqrt().numpy(); sd = float(torch.exp(model.actor.get_action_dist_params(fixed)[1]).mean())
        print(f"   lr {lr:g} n {n:3d} | {np.round(d, 3).tolist()} | {sd:.5f}", flush=True); model.save(os.path.join(out, f"lr{lr:g}_n{n}.zip"))
