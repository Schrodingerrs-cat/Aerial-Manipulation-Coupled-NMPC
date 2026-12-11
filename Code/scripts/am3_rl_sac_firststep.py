"""Examine the first destructive SAC update (review of the SAC gate).  The pre-release state is reproduced in-process (whole-network warm start from the imitation controller C = c3_v6, optional known output offset theta*v with v = 0.004*s, exploration std 0.005, fixed entropy coefficient 1e-5, clean wall + free arm in range, critic-only training for 40k steps; the actor optimizer is not stepped).
D1  the critic's action-gradient along the known damage direction: mean over replay states of v.grad_a min(Q1,Q2)(s, pi_det(s)).  If the critic is right at theta = 1, moving the action along +v lowers Q (negative value).
D2  exactly one actor update with a fresh Adam optimizer (lr 1e-4) in four variants - full actor loss, Q term only, entropy term only, random gradient of the full loss's norm - plus no update: change of the deterministic command (physical units, rms over 2000 replay states) and of the policy std; checkpoints are saved for closed-loop evaluation.
D3  the critic's ranking of nearby actions against paired simulator rollouts: at 6 (scenario, step) points, 6 random single-step action perturbations of size 0.003: Q(s, a+d) - Q(s, a) versus the true change of the discounted return (rollout to the episode end, deterministic policy).
Usage: am3_rl_sac_firststep.py TAG THETA"""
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
# D1
g = []; gq = [[], []]
for _ in range(20):
    o = rb.sample(1000).observations
    with torch.no_grad(): a = model.actor(o, deterministic=True)
    a = a.clone().requires_grad_(True); q1, q2 = model.critic(o, a); torch.min(q1, q2).sum().backward(); g.append(float((a.grad @ Vt).mean() / np.linalg.norm(V)))
    for k, q in enumerate((q1, q2)): a2 = a.detach().clone().requires_grad_(True); qq = model.critic(o, a2)[k]; qq.sum().backward(); gq[k].append(float((a2.grad @ Vt).mean() / np.linalg.norm(V)))
print(f"D1 theta={theta}: critic action-gradient along v/|v|: min(Q1,Q2) {np.mean(g):+.4f} +- {np.std(g) / np.sqrt(len(g)):.4f} (share of batches < 0: {np.mean(np.array(g) < 0):.2f}); Q1 {np.mean(gq[0]):+.4f}, Q2 {np.mean(gq[1]):+.4f}; mean |Q| {float(qmin(fixed, model.actor(fixed, deterministic=True)).abs().mean()):.3f}", flush=True)
# D2
base = copy.deepcopy(model.actor.state_dict()); batch = rb.sample(256); o = batch.observations; ent = float(model.ent_coef_tensor) if hasattr(model, "ent_coef_tensor") and model.ent_coef_tensor is not None else 1e-5; out = os.path.join(HERE, "..", "results", "am3_rlC", f"sac_first_{tag}"); os.makedirs(out, exist_ok=True)
def losses():
    a, lp = model.actor.action_log_prob(o); return -torch.min(*model.critic(o, a)).mean(), ent * lp.mean()
with torch.no_grad(): a0 = model.actor(fixed, deterministic=True); s0 = torch.exp(model.actor.get_action_dist_params(fixed)[1]).mean(0)
print(f"D2 one actor update (fresh Adam lr 1e-4), entropy coefficient {ent}: variant | rms command change per channel (rotors rad/s, torques Nm) | mean policy std before -> after", flush=True)
for variant in ("none", "full", "q_only", "entropy_only", "random"):
    model.actor.load_state_dict(base); opt = torch.optim.Adam(model.actor.parameters(), lr=1e-4)
    if variant != "none":
        opt.zero_grad(); lq, le = losses(); torch.manual_seed(1)
        if variant == "full": (lq + le).backward()
        elif variant == "q_only": lq.backward()
        elif variant == "entropy_only": le.backward()
        else:
            (lq + le).backward(); gn = torch.sqrt(sum((p.grad ** 2).sum() for p in model.actor.parameters() if p.grad is not None))
            for p in model.actor.parameters():
                if p.grad is not None: p.grad = torch.randn_like(p.grad)
            rn = torch.sqrt(sum((p.grad ** 2).sum() for p in model.actor.parameters() if p.grad is not None))
            for p in model.actor.parameters():
                if p.grad is not None: p.grad *= gn / rn
        gnorm = float(torch.sqrt(sum((p.grad ** 2).sum() for p in model.actor.parameters() if p.grad is not None))); opt.step()
    else: gnorm = 0.0
    with torch.no_grad(): a1 = model.actor(fixed, deterministic=True); s1 = torch.exp(model.actor.get_action_dist_params(fixed)[1]).mean(0); d = U(a1 - a0).pow(2).mean(0).sqrt().numpy()
    print(f"   {variant:13s} grad norm {gnorm:9.4f} | {np.round(d, 3).tolist()} | {float(s0.mean()):.5f} -> {float(s1.mean()):.5f}", flush=True); model.save(os.path.join(out, f"{variant}.zip"))
model.actor.load_state_dict(base)
# D3
from am3_rl_es import suite
S = {s["id"]: s for s in suite(777, 0, mix_per_kind=20)}; pts = [(S["k0_0"], 150), (S["k0_0"], 400), (S["k0_1"], 150), (S["k1_0"], 150), (S["k1_0"], 400), (S["k1_1"], 150)]; rng = np.random.default_rng(5); qd, td = [], []
def roll(s, t, delta):
    e = ControlEnv(os.path.join(HERE, "..", C_MODEL), sampler=lambda r: s); ob, _ = e.reset(seed=0); R = []; k = 0; at = ot = None
    while True:
        a = model.predict(ob, deterministic=True)[0]
        if k == t: at, ot = a.copy(), ob.copy(); a = np.clip(a + (delta if delta is not None else 0), -1, 1)
        ob, r, te, tr, _ = e.step(a.astype(np.float64)); R.append(r); k += 1
        if te or tr: break
    return sum(G ** (j - t) * R[j] for j in range(t, len(R))), at, ot
for s, t in pts:
    Gb, at, ot = roll(s, t, None)
    for _ in range(6):
        d = rng.standard_normal(7); d = 0.003 * d / np.linalg.norm(d); Gp, _, _ = roll(s, t, d)
        with torch.no_grad(): o_ = torch.as_tensor(ot[None]); q0 = float(qmin(o_, torch.as_tensor(at[None]))); q1 = float(qmin(o_, torch.as_tensor(np.clip(at + d, -1, 1)[None].astype(np.float32))))
        qd.append(q1 - q0); td.append(Gp - Gb)
qd, td = np.array(qd), np.array(td); print(f"D3 {len(qd)} single-step perturbations of size 0.003: true change of the discounted return std {td.std():.5f}; critic's change in Q std {qd.std():.5f}; correlation {np.corrcoef(qd, td)[0, 1]:+.3f}; sign agreement {np.mean(np.sign(qd) == np.sign(td)):.2f}", flush=True)
