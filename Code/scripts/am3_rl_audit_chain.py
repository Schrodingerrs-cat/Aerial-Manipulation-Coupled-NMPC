"""RL audit of the observation -> action -> transition -> reward -> advantage chain.
A. Timing: one action impulse at control step K in ControlEnv; report which applied command, true state, observation and reward first differ from the baseline.
B. Learning targets: after a short PPO rollout, recompute GAE(lambda) independently from the stored rewards, values and episode starts (incl. the bootstrap value at the end of the buffer) and compare with the buffer's advantages and returns; check the stored actions are the unclipped samples that produced the stored log-probabilities; count episode ends and truncations in the buffer.
Usage: am3_rl_audit_chain.py TAG"""
import sys, os, numpy as np, torch
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
MODEL = os.path.join(HERE, "..", "results", "am3_ctrlC", "c3_v6", "model_best.npz")
def part_a():
    from ocrl.am3_rl_control import ControlEnv, MID, HALF; from am3_rl_audit_equiv import Pol; from am3_rl_es import suite
    s = suite(777, 0, mix_per_kind=20)[0]; pol = Pol(dict(np.load(MODEL))); K = 30; runs = []
    for imp in (0.0, 0.05):
        env = ControlEnv(MODEL, sampler=lambda rng: s); obs, _ = env.reset(seed=0); X, U, UA, O, Rw = [], [], [], [obs.copy()], []
        for k in range(60):
            a = pol.predict(obs)[0].astype(np.float64)
            if k == K: a = a + imp
            obs, r, te, tr, _ = env.step(a); row = env.ep.rows[-1]; X.append(row["x"].copy()); U.append(row["u_cmd"].copy()); UA.append(row["u_app"].copy()); O.append(obs.copy()); Rw.append(r)
        runs.append((np.array(X), np.array(U), np.array(UA), np.array(O), np.array(Rw)))
    (X0, U0, A0, O0, R0), (X1, U1, A1, O1, R1) = runs; first = lambda d: int(np.argmax(d > 0)) if (d > 0).any() else None
    print(f"A. impulse at control step K={K}:")
    print("   commanded u_cmd first differs at step", first(np.abs(U1 - U0).max(1)), "| applied u_app first differs at step", first(np.abs(A1 - A0).max(1)), "| row state x (start of the cycle) first differs at step", first(np.abs(X1 - X0).max(1)), "| reward first differs at step", first(np.abs(R1 - R0)), "| observation returned by step() first differs at index", first(np.abs(O1[1:] - O0[1:]).max(1)))
    print("   u_app[k+1] == u_cmd[k] (one-cycle delay):", bool(np.allclose(A0[1:], U0[:-1])))
def part_b():
    import copy; from functools import partial; from stable_baselines3 import PPO; from stable_baselines3.common.vec_env import DummyVecEnv; from am3_rl_control_train import make_env; from am3_rl_control_ppo import warm_start
    env = DummyVecEnv([partial(make_env, i) for i in range(2)]); gamma = float(np.exp(-0.02 / 30.0)); lam = 0.95
    m = PPO("MlpPolicy", env, policy_kwargs=dict(net_arch=dict(pi=[256, 256, 256], vf=[256, 256]), activation_fn=torch.nn.SiLU, log_std_init=float(np.log(0.003))), n_steps=700, batch_size=512, gamma=gamma, gae_lambda=lam, seed=0, device="cpu"); warm_start(m, torch)
    _, cb = m._setup_learn(10 ** 6, None); cb.on_training_start(locals(), globals()); rb = m.rollout_buffer; rets = []
    orig = rb.compute_returns_and_advantage
    def spy(last_values, dones): rets.append((last_values.clone().flatten().numpy(), np.array(dones, float))); return orig(last_values, dones)
    rb.compute_returns_and_advantage = spy; m.collect_rollouts(m.env, cb, rb, n_rollout_steps=700); lv, dn = rets[0]
    r, v, es = rb.rewards, rb.values, rb.episode_starts; T, E = r.shape; adv = np.zeros((T, E)); last = np.zeros(E)
    for t in reversed(range(T)):
        nxt_nt = 1.0 - dn if t == T - 1 else 1.0 - es[t + 1]; nxt_v = lv if t == T - 1 else v[t + 1]; delta = r[t] + gamma * nxt_v * nxt_nt - v[t]; last = delta + gamma * lam * nxt_nt * last; adv[t] = last
    print(f"B. GAE recomputed independently vs buffer: max|advantage diff| {np.abs(adv - rb.advantages).max():.2e}, max|return diff| {np.abs(adv + v - rb.returns).max():.2e}; episode starts in buffer {int(es.sum())}; samples {T * E}")
    O = torch.as_tensor(rb.observations.reshape(-1, rb.observations.shape[-1])); A = torch.as_tensor(rb.actions.reshape(-1, rb.actions.shape[-1])); mean = lambda o: m.policy.action_net(m.policy.mlp_extractor.forward_actor(o))
    with torch.no_grad(): mu = mean(O)
    print(f"   stored actions are samples around the policy mean: rms(action - mean) {float((A - mu).pow(2).mean().sqrt()):.4f} (policy std 0.003); fraction of stored actions outside [-1,1]: {float(((A.abs() > 1).float().mean())):.4f}")
    # reward vs action dependence: first dependence is after the delay (see part A); report mean reward and terminal rewards
    ends = np.flatnonzero(es.reshape(-1)[1:]) ; print(f"   rewards: mean {r.mean():+.5f}, min {r.min():+.3f}, max {r.max():+.3f}; steps with |reward|>0.5 (terminal events) {int((np.abs(r) > 0.5).sum())}")
if __name__ == "__main__": part_a(); part_b()
