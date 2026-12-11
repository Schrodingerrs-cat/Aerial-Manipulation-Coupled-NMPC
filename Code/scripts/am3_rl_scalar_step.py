"""One-dimensional learnability test, part 3: does the update PPO's own data proposes move uphill?  Start: C with the known offset (theta = 1; command mean = C's mean + v, v = 0.004*s, action units).
(a) From K full-length on-policy rollouts (n_steps 2400 per environment, longer than every episode) compute the surrogate gradient with respect to the 7-vector offset: g_b = mean_t( A_t * d log pi / d b ), d log pi/d b_i = (a_i - mu_i)/sigma_i^2, with
   GAE advantages (what PPO uses), and complete Monte-Carlo advantages using ONLY samples whose episode ends inside the buffer (G_t discounted with the same gamma, baseline = critic V, and a critic-free baseline = mean G).
(b) Closed-loop paired evaluation (same 24 clean-wall/free-arm scenarios, seeds, deterministic and noisy x3) of: unchanged offset; offset + s*t*|v|*g_hat for s = +1 (the estimated uphill direction of the maximised surrogate) and s = -1 (opposite), t in {0.1, 0.25}, for each of the three gradient estimates.
Sign: the update proposed by PPO is b <- b + eta*g_b (ascent on the surrogate = descent on its loss).  Usage: am3_rl_scalar_step.py TAG"""
import sys, os, copy, numpy as np, torch
os.environ.setdefault("OCRL_NSTEPS", "2400")
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
V = 0.004 * np.random.default_rng(99).choice([-1.0, 1.0], 7); K = 8
def gradient_estimates():
    from am3_rl_audit_optim import build, collect, install
    m, env, actor, cb = build(False); m.policy.action_net.bias.data += torch.tensor(V, dtype=torch.float32); frozen = copy.deepcopy(m.policy); gamma = m.gamma
    for _ in range(3): collect(m, cb); rec, undo = install(m, actor, frozen, "B", dict(released=False, warm=False, diag=False)); m.train(); undo()
    mean = lambda o: m.policy.action_net(m.policy.mlp_extractor.forward_actor(o)); sig = torch.exp(m.policy.log_std).detach(); out = {"gae": [], "mc_V": [], "mc_mean": []}; used = []
    for _ in range(K):
        collect(m, cb); rb = m.rollout_buffer; T, E = rb.rewards.shape
        with torch.no_grad(): lv = m.policy.predict_values(torch.as_tensor(m._last_obs)).flatten().numpy()
        G = np.zeros((T, E)); valid = np.zeros((T, E), bool); nxt = np.zeros(E); es_next = np.array(m._last_episode_starts, float); complete = np.zeros(E, bool)          # complete: this step's episode ends inside the buffer
        for t in reversed(range(T)):
            complete = np.where(es_next > 0, True, complete); G[t] = rb.rewards[t] + gamma * (1.0 - es_next) * nxt; valid[t] = complete; nxt = G[t]; es_next = rb.episode_starts[t]
        O = torch.as_tensor(rb.observations.reshape(-1, rb.observations.shape[-1])); A = torch.as_tensor(rb.actions.reshape(-1, rb.actions.shape[-1]))
        with torch.no_grad(): dlogp = ((A - mean(O)) / sig ** 2).numpy()          # (T*E, 7) = d log pi / d b
        vm = valid.reshape(-1); used.append(float(vm.mean())); norm = lambda a: (a - a.mean()) / (a.std() + 1e-8)
        out["gae"].append((norm(rb.advantages.reshape(-1))[:, None] * dlogp).mean(0))
        g = G.reshape(-1); v = rb.values.reshape(-1)
        out["mc_V"].append((norm((g - v)[vm])[:, None] * dlogp[vm]).mean(0)); out["mc_mean"].append((norm((g - g[vm].mean())[vm])[:, None] * dlogp[vm]).mean(0))
    return {k: np.array(x) for k, x in out.items()}, float(np.mean(used))
def job(j):
    kind, s, delta, seed = j; from am3_rl_scalar_landscape import shifted, episode, Noisy; from ocrl.am3_ctrl_learned import LearnedController; from ocrl.am3_rl_control import HALF
    P = dict(np.load(os.path.join(HERE, "..", "results", "am3_ctrlC", "c3_v6", "model_best.npz"))); P["b3"] = P["b3"] + HALF * delta / P["ys"]
    Rd, ok, U = episode(s, LearnedController(P, bias=True) if kind == "det" else Noisy(P, 100 * seed + int(s["seed"]))); return Rd
if __name__ == "__main__":
    est, frac = gradient_estimates(); np.save(os.path.join(HERE, "..", "results", "am3_rlC", "scalar_step_gradients.npy"), np.array([est["gae"], est["mc_V"], est["mc_mean"]], dtype=object), allow_pickle=True)
    print(f"samples with complete Monte-Carlo return: {frac:.2f} of each buffer", flush=True); cos = lambda a, b: float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b)))
    for name, g in est.items(): gm = g.mean(0); print(f"{name}: surrogate gradient wrt offset (mean over {K} rollouts) {np.round(gm, 4).tolist()} | component along the offset v (>0 means 'increase damage'): {float(gm @ V / np.linalg.norm(V)):+.4f} +- {float(np.std(g @ V / np.linalg.norm(V)) / np.sqrt(K)):.4f} | cosine with +v {cos(gm, V):+.3f}", flush=True)
    from multiprocessing import Pool; from am3_rl_es import suite
    pool = Pool(16, maxtasksperchild=1); S = suite(31337, 24, mix=(0.5, 0.5, 0.0, 0.0)); base = V.copy(); nv = np.linalg.norm(V); rows = {}
    def evaluate(delta): d = np.mean(pool.map(job, [("det", s, delta, 0) for s in S], chunksize=1)); n = [np.mean(pool.map(job, [("noisy", s, delta, sd) for s in S], chunksize=1)) for sd in range(3)]; return d, float(np.mean(n)), float(np.std(n))
    print("paired closed-loop evaluation on 24 scenarios (same seeds): configuration -> J_det, J_noisy (mean over 3 noise seeds, sd)", flush=True); d0 = evaluate(base); print(f"   unchanged offset: J_det {d0[0]:+.4f}  J_noisy {d0[1]:+.4f} sd {d0[2]:.4f}", flush=True)
    for name, g in est.items():
        gh = g.mean(0) / np.linalg.norm(g.mean(0))
        for t in (0.1, 0.25):
            for sgn in (+1, -1): r = evaluate(base + sgn * t * nv * gh); print(f"   {name}: step {sgn:+d}*{t}*|v| along the gradient estimate -> J_det {r[0]:+.4f} (change {r[0] - d0[0]:+.4f})  J_noisy {r[1]:+.4f} (change {r[1] - d0[1]:+.4f}, sd {r[2]:.4f})", flush=True)
