"""One-dimensional learnability test, part 4: which advantage estimator points the right way?  Same scalar problem (command mean = C's mean + theta*v, v = 0.004*s).  For one theta, collect K on-policy rollouts (2 envs x 2400 steps, exploration std 0.003, clean wall + free arm in range) after a critic-only burn-in, and from THE SAME rollouts compute the surrogate gradient wrt the 7-vector offset with different advantage estimators:
 GAE(lambda) with the trained critic for lambda in {0, 0.95, 0.99, 1.0};  critic-free truncated returns sum_k (gamma*lambda)^k r_{t+k} (no value function, mean baseline) for lambda in {0.95, 0.99}.
Sign: g > 0 along v means 'proposes more damage' (theta = 1 is degraded, 0 the exact inverse).  Reported per estimator: component of the mean gradient along v/|v| with its standard error over rollouts, and the cosine of the mean 7-vector with v.
Usage: am3_rl_scalar_estimators.py TAG THETA [K]"""
import sys, os, copy, numpy as np, torch
os.environ.setdefault("OCRL_NSTEPS", "2400")
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
from am3_rl_audit_optim import build, collect, install
V = 0.004 * np.random.default_rng(99).choice([-1.0, 1.0], 7); theta = float(sys.argv[2]); K = int(sys.argv[3]) if len(sys.argv) > 3 else 24
m, env, actor, cb = build(False); m.policy.action_net.bias.data += torch.tensor(theta * V, dtype=torch.float32); frozen = copy.deepcopy(m.policy); gamma = m.gamma
for _ in range(4): collect(m, cb); rec, undo = install(m, actor, frozen, "B", dict(released=False, warm=False, diag=False)); m.train(); undo()
mean = lambda o: m.policy.action_net(m.policy.mlp_extractor.forward_actor(o)); sig = torch.exp(m.policy.log_std).detach(); names = ["GAE0", "GAE0.95", "GAE0.99", "GAE1.0", "noV_0.95", "noV_0.99"]; G = {n: [] for n in names}
def gae(r, v, es, lv, es_last, lam):
    T, E = r.shape; adv = np.zeros((T, E)); last = np.zeros(E)
    for t in reversed(range(T)):
        nt = 1.0 - (es_last if t == T - 1 else es[t + 1]); nv = lv if t == T - 1 else v[t + 1]; d = r[t] + gamma * nv * nt - v[t]; last = d + gamma * lam * nt * last; adv[t] = last
    return adv
def noV(r, es, es_last, lam):
    T, E = r.shape; out = np.zeros((T, E)); nxt = np.zeros(E)
    for t in reversed(range(T)): nt = 1.0 - (es_last if t == T - 1 else es[t + 1]); out[t] = r[t] + gamma * lam * nt * nxt; nxt = out[t]
    return out
for _ in range(K):
    collect(m, cb); rb = m.rollout_buffer; es_last = np.array(m._last_episode_starts, float)
    with torch.no_grad(): lv = m.policy.predict_values(torch.as_tensor(m._last_obs)).flatten().numpy()
    O = torch.as_tensor(rb.observations.reshape(-1, rb.observations.shape[-1])); A = torch.as_tensor(rb.actions.reshape(-1, rb.actions.shape[-1]))
    with torch.no_grad(): dlogp = ((A - mean(O)) / sig ** 2).numpy()
    advs = {"GAE0": gae(rb.rewards, rb.values, rb.episode_starts, lv, es_last, 0.0), "GAE0.95": gae(rb.rewards, rb.values, rb.episode_starts, lv, es_last, 0.95), "GAE0.99": gae(rb.rewards, rb.values, rb.episode_starts, lv, es_last, 0.99), "GAE1.0": gae(rb.rewards, rb.values, rb.episode_starts, lv, es_last, 1.0),
            "noV_0.95": noV(rb.rewards, rb.episode_starts, es_last, 0.95), "noV_0.99": noV(rb.rewards, rb.episode_starts, es_last, 0.99)}
    for n, a in advs.items(): a = a.reshape(-1); G[n].append((((a - a.mean()) / (a.std() + 1e-8))[:, None] * dlogp).mean(0))
u = V / np.linalg.norm(V); print(f"theta = {theta}: {K} rollouts x {2 * 2400} samples; component of the surrogate gradient along v/|v| (>0: proposes more damage), standard error, fraction of rollouts < 0, cosine of the mean 7-vector with +v", flush=True)
for n in names: g = np.array(G[n]); c = g @ u; gm = g.mean(0); print(f"  {n:9s} {c.mean():+8.3f} +- {c.std() / np.sqrt(K):6.3f}   {np.mean(c < 0):.2f}   cos {float(gm @ V / (np.linalg.norm(gm) * np.linalg.norm(V))):+.3f}", flush=True)
