"""Why does the policy not learn?  (user request 25 Nov 2026)  Two parts, ordered reward (training reward).
 grid   : constant action (a_F, a_tau) on a 7x7 grid held for the whole episode, on four scenarios (clean, pitch bias -0.25 / -0.5 / -1 deg, line).  Per cell: success, steps, summed normalised cost components, undiscounted and gamma(T=30 s)
          return.  Answers: does the reward have a gradient toward a better action, where is its optimum, how big is the signal against the +-1 terminal?
 critic : for a trained SAC checkpoint, states from a zero-action rollout (every 40 steps); Q1/Q2 over a 21x21 action grid, dQ/da at a=0, the actor mean/std; compared with the grid optimum of the same scenario.
Usage: am3_e26_learning_diag.py grid|critic [--ckpt DIR ...] -> results/am3_rl/e26_{grid,critic}.json"""
import sys, os, json, argparse, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, os.path.dirname(__file__))
REWARD = os.environ.get("OCRL_REWARD", "ordered"); OUT = "" if REWARD == "ordered" else "_" + REWARD
RES = os.path.join(os.path.dirname(__file__), "..", "results", "am3_rl")
SC = {"clean": {}, "pitch_m0.25": dict(imu=dict(att_bias_deg=[0, -0.25, 0])), "pitch_m0.5": dict(imu=dict(att_bias_deg=[0, -0.5, 0])), "pitch_m1": dict(imu=dict(att_bias_deg=[0, -1, 0]))}
A = (-1.0, -0.5, -0.25, 0.0, 0.25, 0.5, 1.0)
def scenario(name): return dict(id=name, family="imu", path="line", seed=0, gap0=0.06, dyz=[0.0, 0.0], mismatch=SC[name])
def rollout(job):
    from ocrl.am3_rl import CorrectionEnv
    name, aF, aT = job; env = CorrectionEnv(seed=0, pool=[scenario(name)], reward=REWARD); env.reset(); rs = []; done = False
    while not done: _, r, te, tr, info = env.step(np.array([aF, aT])); rs.append(r); done = te or tr
    rs = np.array(rs); n = len(rs); g = np.exp(-0.02 / 30.0)
    return dict(scenario=name, aF=aF, aT=aT, ok=bool(info["success"]), steps=n, abort=env.ep.abort[1] if env.ep.abort else None, G=float(rs.sum()), G30=float((g ** np.arange(n) * rs).sum()), terminal_step_reward=float(rs[-1]), comp={k[5:]: float(v) for k, v in info.items() if k.startswith("comp_")})
def grid(workers):
    from multiprocessing import Pool
    jobs = [(n, a, b) for n in SC for a in A for b in A]
    with Pool(workers) as p: res = p.map(rollout, jobs, chunksize=1)
    json.dump(res, open(os.path.join(RES, f"e26_grid{OUT}.json"), "w"), indent=1)
    for n in SC:
        R = {(r["aF"], r["aT"]): r for r in res if r["scenario"] == n}; print(f"== {n}: undiscounted ordered return G (rows aF, cols aT {A}); success cells: {sum(r['ok'] for r in R.values())}/49")
        for a in A: print(f"   aF {a:+.2f} | " + " ".join(f"{R[(a, b)]['G']:+7.1f}" for b in A))
        z = R[(0.0, 0.0)]; best = max(R.values(), key=lambda r: r["G"]); print(f"   zero: G {z['G']:+.1f} comps {{{', '.join(f'{k}={v:.2f}' for k, v in z['comp'].items())}}} steps {z['steps']}; best a=({best['aF']:+.2f},{best['aT']:+.2f}) G {best['G']:+.1f} ok={best['ok']} steps {best['steps']}")
def critic(ckpts):
    import torch; from stable_baselines3 import SAC; from ocrl.am3_rl import CorrectionEnv
    out = []
    for ck in ckpts:
        sc = "pitch_m0.25" if "r1b" in ck else "pitch_m1"; model = SAC.load(os.path.join(RES, ck, "ckpt", "model.zip"), device="cpu"); env = CorrectionEnv(seed=0, pool=[scenario(sc)], reward="ordered"); o, _ = env.reset(); obs = [o]; done = False; k = 0
        while not done:
            o, _, te, tr, _ = env.step(np.zeros(2)); done = te or tr; k += 1
            if k % 40 == 0 and not done: obs.append(o)
        g = np.linspace(-1, 1, 21); AG = np.array([[a, b] for a in g for b in g], np.float32); rows = []
        for i, o in enumerate(obs):
            ot = torch.as_tensor(np.tile(o, (len(AG), 1)), dtype=torch.float32); q = torch.min(*model.critic(ot, torch.as_tensor(AG))).detach().numpy().ravel(); a0 = torch.zeros(1, 2, requires_grad=True)
            q0 = torch.min(*model.critic(torch.as_tensor(o[None], dtype=torch.float32), a0)); q0.backward(); mean, logstd, _ = model.actor.get_action_dist_params(torch.as_tensor(o[None], dtype=torch.float32))
            rows.append(dict(i=i, Q0=float(q[len(AG) // 2]), Qmax=float(q.max()), argmax=AG[q.argmax()].tolist(), Qrange=float(q.max() - q.min()), dQda0=a0.grad.numpy().ravel().tolist(), actor_mean_tanh=np.tanh(mean.detach().numpy().ravel()).tolist(), actor_std=np.exp(logstd.detach().numpy().ravel()).tolist()))
        out.append(dict(ckpt=ck, scenario=sc, ent_coef=float(model.log_ent_coef.exp()) if getattr(model, "log_ent_coef", None) is not None else None, rows=rows)); print("==", ck, sc, "ent_coef", out[-1]["ent_coef"])
        for r in rows[::2]: print(f"   state {r['i']:2d} Q(0) {r['Q0']:+7.2f} Qmax {r['Qmax']:+7.2f} at {np.round(r['argmax'], 2).tolist()} Qrange {r['Qrange']:.2f} dQ/da(0) {np.round(r['dQda0'], 3).tolist()} actor mean {np.round(r['actor_mean_tanh'], 2).tolist()} std {np.round(r['actor_std'], 2).tolist()}")
    json.dump(out, open(os.path.join(RES, "e26_critic.json"), "w"), indent=1)
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("mode", choices=["grid", "critic"]); ap.add_argument("--ckpt", nargs="*", default=[]); ap.add_argument("--workers", type=int, default=16); a = ap.parse_args()
    grid(a.workers) if a.mode == "grid" else critic(a.ckpt)
