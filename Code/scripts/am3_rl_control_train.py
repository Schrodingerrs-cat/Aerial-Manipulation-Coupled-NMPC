"""SAC for direct control of the drone-arm system (the policy outputs the 7 actuator commands).  Two initialisations, both with the same environment, observation and reward:
  --init warm   : the actor is a copy of the imitation controller C (weights loaded, then a short regression onto C's own data removes the tanh-squash error), so the policy starts at C's behaviour; critic-first burn-in (the actor optimiser does not
                  step until the critic loss EMA is below --burnin-beta) so the warm-started actor is not wrecked by a random critic; exploration std --init-std in action units.
  --init scratch: random initial actor, no imitation (default SB3 initialisation, automatic entropy coefficient).
Usage: am3_rl_control_train.py TAG --init warm|scratch [--steps 600000 --seed 0 --envs 5] -> results/am3_rlC/TAG/{episodes.csv, config.json, ckpt/model.zip}"""
import sys, os, json, time, argparse, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
C_MODEL = os.environ.get("OCRL_RL_MODEL", "results/am3_ctrlC/c1_v1/model.npz")
def make_env(seed):
    from ocrl.am3_rl_control import ControlEnv, make_scenario; from functools import partial
    mix = os.environ.get("OCRL_RL_MIX")          # optional scenario-kind probabilities "clean,free_in_range,free_extended,biased" (default mix otherwise)
    return ControlEnv(os.path.join(HERE, "..", C_MODEL), seed=seed, **(dict(sampler=partial(make_scenario, mix=tuple(float(x) for x in mix.replace("_", ",").split(",")))) if mix else {}))
def warm_start(model, torch):
    """Copy C (3x256 SiLU MLP with its input/output normalisation) into the SAC actor, then fit tanh(mu) to C's labels."""
    from ocrl.am3_rl_control import MID, HALF, NOBS
    P = dict(np.load(os.path.join(HERE, "..", C_MODEL))); lin = [m for m in model.actor.latent_pi if isinstance(m, torch.nn.Linear)]; T = lambda x: torch.tensor(x, dtype=torch.float32)
    for i, l in enumerate(lin):
        W = P[f"W{i}"].T.copy(); l.weight.data.zero_(); l.weight.data[:, :W.shape[1]] = T(W); l.bias.data = T(P[f"b{i}"])          # extra inputs (bias features, last action) start with zero weight
    ys, ym = P["ys"], P["ym"]; model.actor.mu.weight.data = T((ys / HALF)[:, None] * P["W3"].T); model.actor.mu.bias.data = T((ys * P["b3"] + ym - MID) / HALF)
    # the bias-capable C (122 inputs) has its own command data (am3_rl_collect_c3.py)
    dp = os.path.join(HERE, "..", os.path.dirname(C_MODEL), "data_rl.npz"); D = np.load(dp if len(P["xm"]) == 122 else os.path.join(HERE, "..", "results", "am3_ctrlC", "c1_v1", "data.npz")); X = np.clip((D["X"] - P["xm"]) / P["xs"], -10, 10); X = np.c_[X, np.zeros((len(X), NOBS - X.shape[1]))]; Y = np.clip((D["Y"] - MID) / HALF, -0.999, 0.999)
    Xt, Yt = T(X), T(Y); opt = torch.optim.Adam(list(model.actor.latent_pi.parameters()) + list(model.actor.mu.parameters()), 1e-4)
    for ep in range(8):
        perm = torch.randperm(len(Xt)); tot = 0
        for i in range(0, len(Xt), 1024):
            b = perm[i:i + 1024]; loss = ((torch.tanh(model.actor.mu(model.actor.latent_pi(Xt[b]))) - Yt[b]) ** 2).mean(); opt.zero_grad(); loss.backward(); opt.step(); tot += loss.item() * len(b)
        print("warm-start fit epoch", ep + 1, "mse", tot / len(Xt), flush=True)
    with torch.no_grad(): e = (torch.tanh(model.actor.mu(model.actor.latent_pi(Xt))) * T(HALF) + T(MID) - T(D["Y"])).numpy()
    print("warm-start command error rms per channel (rotor rad/s x4, torque Nm x3):", np.round(np.sqrt((e ** 2).mean(0)), 4), "vs label std", np.round(P["ys"], 4), flush=True)
def main():
    ap = argparse.ArgumentParser(); ap.add_argument("tag"); ap.add_argument("--init", required=True, choices=["warm", "scratch"]); ap.add_argument("--seed", type=int, default=0); ap.add_argument("--envs", type=int, default=5); ap.add_argument("--steps", type=int, default=600000)
    ap.add_argument("--lr", type=float, default=1e-4); ap.add_argument("--ent-coef", default="1e-5"); ap.add_argument("--init-std", type=float, default=0.005); ap.add_argument("--burnin-beta", type=float, default=0.05); ap.add_argument("--burnin-min", type=int, default=20000); ap.add_argument("--burnin-max", type=int, default=100000)
    ap.add_argument("--bc", type=float, default=0.0, help="weight of the penalty pulling the actor mean toward C's (frozen copy) on replayed states"); ap.add_argument("--bc-end", type=float, default=0.0); ap.add_argument("--bc-decay-steps", type=int, default=300000)
    ap.add_argument("--actor-lr", type=float, default=0.0, help="if >0: actor learning rate after release, ramped up linearly over --actor-warmup steps"); ap.add_argument("--actor-every", type=int, default=1, help="take an actor step only every Nth call (delayed policy updates)"); ap.add_argument("--actor-warmup", type=int, default=100000)
    ap.add_argument("--degrade", type=float, default=0.0, help="learnability diagnostic: add +-DEGRADE to the pre-tanh mean of the warm-started actor (fixed random signs, the offset of the PPO diagnostic)"); ap.add_argument("--ckpt-every", type=int, default=50000); ap.add_argument("--device", default="cpu"); a = ap.parse_args()
    import torch; torch.set_num_threads(2)
    from stable_baselines3 import SAC as _SAC
    class SAC(_SAC):          # the library acts uniformly at random until learning_starts: random rotor commands crash the drone at once, so the policy (warm start or random init) acts from step 0
        def _sample_action(self, learning_starts, action_noise=None, n_envs=1): return super()._sample_action(0, action_noise, n_envs)
    from stable_baselines3.common.vec_env import SubprocVecEnv, VecMonitor
    from stable_baselines3.common.callbacks import BaseCallback
    from functools import partial
    out = os.path.join(HERE, "..", "results", "am3_rlC", a.tag); ck = os.path.join(out, "ckpt"); os.makedirs(ck, exist_ok=True); gamma = float(np.exp(-0.02 / 30.0)); state = dict(burnin_done=a.init == "scratch")
    venv = VecMonitor(SubprocVecEnv([partial(make_env, a.seed * 1000 + i) for i in range(a.envs)], start_method="spawn"), info_keywords=("success", "stage"))
    pk = dict(net_arch=dict(pi=[256, 256, 256], qf=[256, 256]), activation_fn=torch.nn.SiLU)
    model = SAC("MlpPolicy", venv, policy_kwargs=pk, learning_rate=a.lr, buffer_size=500000, learning_starts=2000 if a.init == "warm" else 10000, batch_size=256, tau=0.005, gamma=gamma, ent_coef=float(a.ent_coef) if a.init == "warm" else "auto", seed=a.seed, device=a.device, verbose=0)
    if a.init == "warm":
        warm_start(model, torch)
        if a.degrade: model.actor.mu.bias.data += torch.tensor(a.degrade * np.random.default_rng(99).choice([-1.0, 1.0], 7), dtype=torch.float32)
        model.actor.log_std.weight.data.zero_(); model.actor.log_std.bias.data.fill_(float(np.log(a.init_std)))
        _step = model.actor.optimizer.step
        if a.bc > 0:          # penalty ||tanh(mu(s)) - tanh(mu_C(s))||^2 on the replayed batch, weight decays linearly after release
            import copy; frozen = copy.deepcopy(model.actor); last = {}; _sample = model.replay_buffer.sample
            def sample(*x, **k): d = _sample(*x, **k); last["obs"] = d.observations; return d
            model.replay_buffer.sample = sample
            def bc_step(*x, **k):
                w = a.bc + (a.bc_end - a.bc) * min(1.0, (model.num_timesteps - state.get("t0", 0)) / a.bc_decay_steps); o = last["obs"]
                with torch.no_grad(): ref = torch.tanh(frozen.mu(frozen.latent_pi(o)))
                (w * ((torch.tanh(model.actor.mu(model.actor.latent_pi(o))) - ref) ** 2).sum(1).mean()).backward(); return _step(*x, **k)
            model.actor.optimizer.step = lambda *x, **k: bc_step(*x, **k) if state["burnin_done"] else None
        else:
            def plain_step(*x, **k):
                if not state["burnin_done"]: return None
                state["n"] = state.get("n", 0) + 1
                if state["n"] % a.actor_every: return None
                if a.actor_lr > 0:
                    for g in model.actor.optimizer.param_groups: g["lr"] = a.actor_lr * min(1.0, (model.num_timesteps - state["t0"]) / a.actor_warmup)
                return _step(*x, **k)
            model.actor.optimizer.step = plain_step
    json.dump(dict(vars(a), gamma=gamma, env="ocrl/am3_rl_control.py ControlEnv", reward="ordered2 terms", net=pk["net_arch"]), open(os.path.join(out, "config.json"), "w"), indent=1)
    class Log(BaseCallback):
        def __init__(self): super().__init__(); self.f = open(os.path.join(out, "episodes.csv"), "a"); self.t0 = time.time(); self.last = 0; self.ema = None; self.f.write("steps,kind,success,ep_return,ep_len,wall_s\n")
        def _on_step(self):
            if not state["burnin_done"]:
                v = self.model.logger.name_to_value.get("train/critic_loss")
                if v is not None: self.ema = float(v) if self.ema is None else 0.99 * self.ema + 0.01 * float(v)
                if self.num_timesteps % 10000 < self.training_env.num_envs: print("burn-in: steps", self.num_timesteps, "critic loss ema", self.ema, flush=True)
                if (self.num_timesteps >= a.burnin_min and self.ema is not None and self.ema < a.burnin_beta) or self.num_timesteps >= a.burnin_max: state["burnin_done"] = True; state["t0"] = self.num_timesteps; print("BURN-IN DONE at", self.num_timesteps, flush=True)
            for info in self.locals["infos"]:
                if "episode" in info: self.f.write(f"{self.num_timesteps},{int(info['stage'])},{int(info['success'])},{info['episode']['r']:.4f},{info['episode']['l']},{time.time() - self.t0:.0f}\n"); self.f.flush()
            if self.num_timesteps - self.last >= a.ckpt_every: self.last = self.num_timesteps; self.model.save(os.path.join(ck, "model.zip")); self.model.save(os.path.join(ck, f"model_{self.num_timesteps // 1000}k.zip"))
            return True
    model.learn(total_timesteps=a.steps, callback=Log()); model.save(os.path.join(ck, "model.zip")); venv.close(); open(os.path.join(out, "DONE"), "w").write("done\n"); print("done")
if __name__ == "__main__": main()
