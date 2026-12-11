"""RL audit: do critic-based advantages predict the true effect of an action change?  For a few scenarios and time steps: a deterministic rollout of the imported policy (checkpoint at the end of the critic-only phase) is the baseline.  At step t the action is perturbed (random direction, size SIGMA in action units = the training exploration std; and 1e-9 as a numerical-noise control) and the rollout continues with the deterministic policy to the end.  True effect = difference in discounted return from t.
Critic-based estimates of the same perturbation: one-step (r + gamma V(s')) difference and 20-step return with V bootstrap difference.  Reports the spread of true effects (perturbation vs noise control) and the correlation / sign agreement of the critic-based estimates with the true effect.
Usage: am3_rl_audit_adv.py TAG CKPT"""
import sys, os, numpy as np, torch
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
SIGMA, G = 0.003, float(np.exp(-0.02 / 30.0))
DUR = int(os.environ.get("OCRL_ADV_DUR", "1"))          # number of consecutive steps the same perturbation is applied
def roll(model, s, t, delta):
    from ocrl.am3_rl_control import ControlEnv
    env = ControlEnv(os.path.join(HERE, "..", os.environ["OCRL_RL_MODEL"]), sampler=lambda rng: s); obs, _ = env.reset(seed=0); R, V = [], []; k = 0
    while True:
        a = model.predict(obs, deterministic=True)[0]
        if t <= k < t + DUR and delta is not None: a = np.clip(a + delta, -1, 1)
        with torch.no_grad(): V.append(float(model.policy.predict_values(torch.as_tensor(obs[None]))))
        obs, r, te, tr, _ = env.step(a.astype(np.float64)); R.append(r); k += 1
        if te or tr: V.append(0.0); break
    return np.array(R), np.array(V)
def est(R, V, t, n):          # n-step return with value bootstrap from step t
    end = min(t + n, len(R)); return float(sum(G ** (k - t) * R[k] for k in range(t, end)) + (G ** (end - t) * V[end] if end < len(V) else 0.0))
def job(j):
    from stable_baselines3 import PPO
    s, t, seed, ck = j; model = PPO.load(ck, device="cpu"); Rb, Vb = roll(model, s, t, None); rng = np.random.default_rng(seed); out = []
    full = lambda R: float(sum(G ** (k - t) * R[k] for k in range(t, len(R))))
    for i in range(8):
        d = rng.standard_normal(7); d = SIGMA * d / np.linalg.norm(d); R, V = roll(model, s, t, d)
        out.append(("sigma", full(R) - full(Rb), est(R, V, t, DUR) - est(Rb, Vb, t, DUR), est(R, V, t, DUR + 20) - est(Rb, Vb, t, DUR + 20)))
    for i in range(2):
        d = rng.standard_normal(7); d = 1e-9 * d / np.linalg.norm(d); R, V = roll(model, s, t, d); out.append(("noise", full(R) - full(Rb), est(R, V, t, DUR) - est(Rb, Vb, t, DUR), est(R, V, t, DUR + 20) - est(Rb, Vb, t, DUR + 20)))
    return s["id"], t, out
if __name__ == "__main__":
    ck = os.path.join(HERE, "..", sys.argv[2]); from ocrl.am3_rl_control import make_scenario; from multiprocessing import Pool
    rng = np.random.default_rng(777); S = {}
    for k in range(4):
        for i in range(20): s = make_scenario(rng, tuple(1.0 if j == k else 0.0 for j in range(4))); s["id"] = f"k{k}_{i}"; S[s["id"]] = s
    ids = ["k0_0", "k0_1", "k1_0", "k1_1", "k3_0", "k3_1"]; jobs = [(S[i], t, 7 * n + t, ck) for n, i in enumerate(ids) for t in (150, 400)]
    with Pool(8, maxtasksperchild=1) as p: res = p.map(job, jobs, chunksize=1)
    for kind in ("sigma", "noise"):
        rows = np.array([r[1:] for _, _, o in res for r in o if r[0] == kind]); print(f"{kind}: n={len(rows)}  std true effect {rows[:, 0].std():.4f}  max|true| {np.abs(rows[:, 0]).max():.4f}  std 1-step est {rows[:, 1].std():.4f}  std 20-step est {rows[:, 2].std():.4f}")
        if kind == "sigma":
            for nm, c in ((f"{DUR}-step", 1), (f"{DUR + 20}-step", 2)): print(f"   {nm}: correlation with true effect {np.corrcoef(rows[:, 0], rows[:, c])[0, 1]:+.3f}, sign agreement {np.mean(np.sign(rows[:, 0]) == np.sign(rows[:, c])):.2f}")
    for sid, t, o in res: sg = np.array([r[1:] for r in o if r[0] == "sigma"]); print(f"  {sid} t={t}: true effect mean {sg[:, 0].mean():+.4f} std {sg[:, 0].std():.4f} | 1-step est std {sg[:, 1].std():.4f} | 20-step est std {sg[:, 2].std():.4f}")
