"""Test whether the observation separates clean from biased: roll out the env with the known-good constant correction per scenario (label), clone it into a SAC actor by regression, save a model that the evaluator can load.
Label: clean -> (0, 0); pitch -0.25 deg -> (A_F, 0) (a_F in the passing basin -0.25..-0.5 of the constant-action grid).  Executed action = label + episode-constant offset N(0, 0.1) for state coverage (the label stays the target)."""
import sys, os, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
A_F = -0.375
def rollout(args):
    seed, = args
    from ocrl.am3_rl import CorrectionEnv
    pool = json.load(open(os.path.join(HERE, "..", "config", os.environ.get("POOL", "am3_domain_imu_r1d.json"))))["scenarios"]; env = CorrectionEnv(seed=seed, pool=pool, reward="ordered2", noise_aug=True)
    rng = np.random.default_rng(seed); o, _ = env.reset(); bias = bool(env.sc["mismatch"]); y = np.array(env.sc.get("label", [A_F, 0.0] if bias else [0.0, 0.0])); off = rng.normal(0, 0.1, 2); O = []
    while True:
        O.append(o); o, r, te, tr, info = env.step(np.clip(y + off, -1, 1))
        if te or tr: return np.array(O), np.tile(y, (len(O), 1)), bias, info["success"]
if __name__ == "__main__":
    from multiprocessing import Pool
    tag, n = sys.argv[1], int(sys.argv[2])
    with Pool(8) as p: R = p.map(rollout, [(s,) for s in range(n)], chunksize=1)
    print("rollouts", n, "biased", sum(r[2] for r in R), "success under label", sum(r[3] for r in R), flush=True)
    import torch; torch.set_num_threads(4)
    from stable_baselines3 import SAC
    from ocrl.am3_rl import CorrectionEnv
    pool = json.load(open(os.path.join(HERE, "..", "config", os.environ.get("POOL", "am3_domain_imu_r1d.json"))))["scenarios"]
    model = SAC("MlpPolicy", CorrectionEnv(seed=0, pool=pool, reward="ordered2"), policy_kwargs=dict(net_arch=[128, 128]), device="cpu")
    X = torch.tensor(np.concatenate([r[0] for r in R]), dtype=torch.float32); Y = torch.tensor(np.concatenate([r[1] for r in R]), dtype=torch.float32)
    opt = torch.optim.Adam(model.actor.parameters(), 1e-3)
    for ep in range(60):
        perm = torch.randperm(len(X)); tot = 0
        for i in range(0, len(X), 512):
            b = perm[i:i + 512]; loss = ((model.actor(X[b], deterministic=True) - Y[b]) ** 2).mean(); opt.zero_grad(); loss.backward(); opt.step(); tot += loss.item() * len(b)
        if ep % 10 == 9: print("epoch", ep + 1, "mse", tot / len(X), flush=True)
    out = os.path.join(HERE, "..", "results", "am3_rl", tag, "ckpt"); os.makedirs(out, exist_ok=True); model.save(os.path.join(out, "model.zip"))
