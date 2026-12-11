"""One-dimensional learnability test, part 2: what direction does PPO's own data say?  Same scalar problem as am3_rl_scalar_landscape.py (command mean = C's mean + theta*v, v = 0.004*s).  For several theta: critic-only burn-in on the policy at theta, then K on-policy rollouts
(exploration std 0.003, clean wall + free arm in range) from which the policy-gradient estimate for theta is computed exactly as PPO would use it (ratio = 1 at the collecting policy):  g = mean_t( A_t * d log pi(a_t|s_t)/d theta ),  d log pi/d theta = sum_i (a_i - mu_i)/sigma_i^2 * v_i.
A_t is the batch-normalised GAE advantage (what PPO trains on) and, separately, the Monte-Carlo advantage G_t - V(s_t) (discounted return to the episode end minus the critic).  Sign convention: g > 0 means increasing theta raises the surrogate; if the return landscape peaks at theta = 0, a correct estimate is negative for theta > 0.
Usage: am3_rl_scalar_gradient.py TAG"""
import sys, os, copy, numpy as np, torch
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
from am3_rl_audit_optim import build, collect, install
V = 0.004 * np.random.default_rng(99).choice([-1.0, 1.0], 7); K = 12
print("theta  | GAE-advantage gradient: mean +- s.e. (rollouts), fraction of rollouts < 0 | MC-advantage gradient: mean +- s.e., fraction < 0 | samples per rollout", flush=True)
for theta in (1.0, 0.5, 0.25, 0.0):
    m, env, actor, cb = build(False); m.policy.action_net.bias.data += torch.tensor(theta * V, dtype=torch.float32); frozen = copy.deepcopy(m.policy); gamma = m.gamma
    for _ in range(4): collect(m, cb); rec, undo = install(m, actor, frozen, "B", dict(released=False, warm=False, diag=False)); m.train(); undo()          # critic-only burn-in
    mean = lambda o: m.policy.action_net(m.policy.mlp_extractor.forward_actor(o)); sig = torch.exp(m.policy.log_std).detach(); v = torch.tensor(V, dtype=torch.float32); gG, gM = [], []
    for _ in range(K):
        collect(m, cb); rb = m.rollout_buffer; T, E = rb.rewards.shape
        with torch.no_grad(): lv = m.policy.predict_values(torch.as_tensor(m._last_obs)).flatten().numpy()
        Gt = np.zeros((T, E)); nxt = lv; es_next = np.array(m._last_episode_starts, float)
        for t in reversed(range(T)): Gt[t] = rb.rewards[t] + gamma * (1.0 - es_next) * nxt; nxt = Gt[t]; es_next = rb.episode_starts[t]
        O = torch.as_tensor(rb.observations.reshape(-1, rb.observations.shape[-1])); A = torch.as_tensor(rb.actions.reshape(-1, rb.actions.shape[-1]))
        with torch.no_grad(): dlogp = (((A - mean(O)) / sig ** 2) * v).sum(1).numpy()
        for adv, store in ((rb.advantages.reshape(-1), gG), ((Gt - rb.values).reshape(-1), gM)): a = (adv - adv.mean()) / (adv.std() + 1e-8); store.append(float(np.mean(a * dlogp)))
    f = lambda g: f"{np.mean(g):+.4f} +- {np.std(g) / np.sqrt(len(g)):.4f}, {np.mean(np.array(g) < 0):.2f}"
    print(f"{theta:5.2f}  | {f(gG)} | {f(gM)} | {T * E}", flush=True)
