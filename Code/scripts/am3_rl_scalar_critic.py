"""One-dimensional learnability test, part 5: is the bias of the one-step advantage caused by the critic's dependence on the pending-command inputs?  Same scalar problem (command mean = C's mean + theta*v).  K_train on-policy rollouts (no policy updates) give a training set for two critics fitted by regression to complete discounted Monte-Carlo returns (valid samples only):
 'full' sees the whole observation; 'masked' has the pending command (features 23:30) and the previous action (last 7 features) set to zero.  On K_test fresh rollouts the surrogate gradient along v/|v| is computed from the one-step TD advantage r + gamma V(s') - V(s) and GAE(0.95) with each critic, and with the PPO-style critic of the burn-in.  Held-out R^2 of both critics is reported.
Usage: am3_rl_scalar_critic.py TAG THETA [K_train K_test]"""
import sys, os, copy, numpy as np, torch
os.environ.setdefault("OCRL_NSTEPS", "2400")
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
from am3_rl_audit_optim import build, collect, install
V = 0.004 * np.random.default_rng(99).choice([-1.0, 1.0], 7); theta = float(sys.argv[2]); KT = int(sys.argv[3]) if len(sys.argv) > 3 else 16; KE = int(sys.argv[4]) if len(sys.argv) > 4 else 24
m, env, actor, cb = build(False); m.policy.action_net.bias.data += torch.tensor(theta * V, dtype=torch.float32); gamma = m.gamma; frozen = copy.deepcopy(m.policy)
for _ in range(4): collect(m, cb); rec, undo = install(m, actor, frozen, "B", dict(released=False, warm=False, diag=False)); m.train(); undo()          # PPO-style critic-only burn-in (the 'ppo' critic)
mean = lambda o: m.policy.action_net(m.policy.mlp_extractor.forward_actor(o)); sig = torch.exp(m.policy.log_std).detach()
def rollout():
    collect(m, cb); rb = m.rollout_buffer; T, E = rb.rewards.shape; es_last = np.array(m._last_episode_starts, float); Gt = np.zeros((T, E)); valid = np.zeros((T, E), bool); nxt = np.zeros(E); es_next = es_last.copy(); comp = np.zeros(E, bool)
    for t in reversed(range(T)): comp = np.where(es_next > 0, True, comp); Gt[t] = rb.rewards[t] + gamma * (1.0 - es_next) * nxt; valid[t] = comp; nxt = Gt[t]; es_next = rb.episode_starts[t]
    O = rb.observations.copy(); A = rb.actions.copy()
    with torch.no_grad(): lastO = np.array(m._last_obs); dlogp = ((torch.as_tensor(A.reshape(-1, 7)) - mean(torch.as_tensor(O.reshape(-1, O.shape[-1])))) / sig ** 2).numpy().reshape(T, E, 7)
    return dict(O=O, lastO=lastO, r=rb.rewards.copy(), es=rb.episode_starts.copy(), es_last=es_last, G=Gt, valid=valid, dlogp=dlogp, v_ppo=rb.values.copy())
class Net(torch.nn.Module):
    def __init__(s, mask): super().__init__(); s.f = torch.nn.Sequential(torch.nn.Linear(129, 256), torch.nn.SiLU(), torch.nn.Linear(256, 256), torch.nn.SiLU(), torch.nn.Linear(256, 1)); s.m = torch.ones(129); s.m[23:30] = 0 if mask else 1; s.m[122:129] = 0 if mask else 1
    def forward(s, x): return s.f(x * s.m).squeeze(-1)
tr = [rollout() for _ in range(KT)]; X = torch.as_tensor(np.concatenate([d["O"].reshape(-1, 129)[d["valid"].reshape(-1)] for d in tr])); Y = torch.as_tensor(np.concatenate([d["G"].reshape(-1)[d["valid"].reshape(-1)] for d in tr]), dtype=torch.float32)
perm = torch.randperm(len(X), generator=torch.Generator().manual_seed(0)); ntest = len(X) // 5; te, trn = perm[:ntest], perm[ntest:]; nets = {}
for name, mask in (("full", False), ("masked", True)):
    torch.manual_seed(0); net = Net(mask); opt = torch.optim.Adam(net.parameters(), 1e-3)
    for ep in range(40):
        p = trn[torch.randperm(len(trn))]
        for i in range(0, len(p), 512): b = p[i:i + 512]; loss = ((net(X[b]) - Y[b]) ** 2).mean(); opt.zero_grad(); loss.backward(); opt.step()
    with torch.no_grad(): pr = net(X[te]); r2 = 1 - float(((pr - Y[te]) ** 2).sum() / ((Y[te] - Y[te].mean()) ** 2).sum())
    nets[name] = net; print(f"critic {name}: held-out R^2 {r2:.3f} on {ntest} samples", flush=True)
res = {k: [] for k in ("ppo_TD", "ppo_GAE", "full_TD", "full_GAE", "masked_TD", "masked_GAE")}
def gae(r, v, es, lv, es_last, lam):
    T, E = r.shape; adv = np.zeros((T, E)); last = np.zeros(E)
    for t in reversed(range(T)): nt = 1.0 - (es_last if t == T - 1 else es[t + 1]); nv = lv if t == T - 1 else v[t + 1]; last = r[t] + gamma * nv * nt - v[t] + gamma * lam * nt * last; adv[t] = last
    return adv
for _ in range(KE):
    d = rollout(); T, E = d["r"].shape; Ot = torch.as_tensor(d["O"].reshape(-1, 129))
    with torch.no_grad(): lv = {"ppo": m.policy.predict_values(torch.as_tensor(d["lastO"])).flatten().numpy(), "full": nets["full"](torch.as_tensor(d["lastO"])).numpy(), "masked": nets["masked"](torch.as_tensor(d["lastO"])).numpy()}; vv = {"ppo": d["v_ppo"], "full": nets["full"](Ot).numpy().reshape(T, E), "masked": nets["masked"](Ot).numpy().reshape(T, E)}
    for c in ("ppo", "full", "masked"):
        for lam, tag in ((0.0, "TD"), (0.95, "GAE")): a = gae(d["r"], vv[c], d["es"], lv[c], d["es_last"], lam).reshape(-1); res[f"{c}_{tag}"].append((((a - a.mean()) / (a.std() + 1e-8))[:, None] * d["dlogp"].reshape(-1, 7)).mean(0))
u = V / np.linalg.norm(V); print(f"theta = {theta}: gradient component along v/|v| (>0 proposes more damage), s.e., share of rollouts < 0 ({KE} test rollouts)", flush=True)
for k, g in res.items(): c = np.array(g) @ u; print(f"  {k:11s} {c.mean():+8.3f} +- {c.std() / np.sqrt(KE):6.3f}   {np.mean(c < 0):.2f}", flush=True)
