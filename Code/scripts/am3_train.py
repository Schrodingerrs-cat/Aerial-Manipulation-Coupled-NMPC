"""Train the learned correction L with SAC or PPO (one cell of the algorithm x reward x curriculum design).  Same environment, observation, action and physical limits for every cell.
Usage: am3_train.py TAG --algo sac|ppo --reward sparse|shaped --curriculum 0|1 --seed S [--envs 5 --steps 1000000 --tdiscount 30]  -> results/am3_rl/TAG/{config.json, episodes.csv, train.csv, ckpt/}
Re-running the same command resumes from ckpt/ (model, SAC replay buffer, curriculum state, step counter).  Curriculum: stage s -> s+1 when the success rate over the last PROMO_WINDOW stage episodes is >= PROMO_RATE at two consecutive checks."""
import sys, os, json, time, argparse, pickle, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, ".."))
PROMO_WINDOW, PROMO_RATE, PROMO_CHECK_EVERY = 50, 0.8, 25
def make_env(seed, reward, stage, pool_file, noise_aug=False):
    from ocrl.am3_rl import CorrectionEnv
    pool = json.load(open(os.path.join(HERE, "..", "config", pool_file)))["scenarios"]; return CorrectionEnv(seed=seed, pool=pool, reward=reward, stage=stage, noise_aug=noise_aug)
def main():
    ap = argparse.ArgumentParser(); ap.add_argument("tag"); ap.add_argument("--algo", required=True, choices=["sac", "ppo"]); ap.add_argument("--reward", required=True, choices=["sparse", "shaped", "ordered", "ordered2"]); ap.add_argument("--curriculum", type=int, required=True)
    ap.add_argument("--seed", type=int, default=0); ap.add_argument("--pool", default="am3_domain_mm_train.json"); ap.add_argument("--noise-aug", action="store_true"); ap.add_argument("--warmup", type=int, default=0); ap.add_argument("--warm-std", type=float, default=0.2); ap.add_argument("--lr", type=float, default=3e-4); ap.add_argument("--zero-init", action="store_true"); ap.add_argument("--init-from", default=""); ap.add_argument("--persist-noise", type=float, default=0.0); ap.add_argument("--init-std", type=float, default=0.0); ap.add_argument("--burnin-beta", type=float, default=0.0); ap.add_argument("--burnin-min", type=int, default=20000); ap.add_argument("--burnin-max", type=int, default=100000); ap.add_argument("--ent-coef", default="auto_0.01"); ap.add_argument("--envs", type=int, default=5); ap.add_argument("--steps", type=int, default=1000000); ap.add_argument("--tdiscount", type=float, default=30.0); ap.add_argument("--ckpt-every", type=int, default=50000); ap.add_argument("--device", default="cpu"); a = ap.parse_args()
    import torch; torch.set_num_threads(1)
    from stable_baselines3 import SAC, PPO
    from stable_baselines3.common.vec_env import SubprocVecEnv, VecMonitor
    from stable_baselines3.common.callbacks import BaseCallback
    from functools import partial
    out = os.path.join(HERE, "..", "results", "am3_rl", a.tag); ck = os.path.join(out, "ckpt"); os.makedirs(ck, exist_ok=True); gamma = float(np.exp(-0.02 / a.tdiscount)); state = dict(stage=0 if a.curriculum else None, steps=0, eps_in_stage=[], good_checks=0)
    if os.path.exists(os.path.join(ck, "state.json")): state = json.load(open(os.path.join(ck, "state.json")))
    venv = VecMonitor(SubprocVecEnv([partial(make_env, a.seed * 1000 + i, a.reward, state["stage"], a.pool, a.noise_aug) for i in range(a.envs)], start_method="spawn"), info_keywords=("success", "stage"))
    kw = dict(seed=a.seed, verbose=0, device=a.device, gamma=gamma, policy_kwargs=dict(net_arch=[128, 128], **({} if a.algo == "sac" else dict(log_std_init=-2.0))))
    from stable_baselines3.common.noise import ActionNoise
    class EpisodeOffsetNoise(ActionNoise):          # exploration offset constant over an episode (the correction is a persistent offset; i.i.d. per-step noise averages out and carries no signal); SB3 stores the noisy action in the replay buffer
        def __init__(self, sigma): super().__init__(); self.sigma = sigma; self.reset()
        def reset(self): self.offset = np.random.normal(0.0, self.sigma, 2)
        def __call__(self): return self.offset
    Algo = SAC if a.algo == "sac" else PPO; hp = dict(learning_rate=a.lr, buffer_size=500000, learning_starts=500, batch_size=256, tau=0.005, train_freq=1, gradient_steps=1, ent_coef=(a.ent_coef if a.ent_coef.startswith("auto") else float(a.ent_coef)), target_entropy=-4.0) if a.algo == "sac" else dict(learning_rate=3e-4, n_steps=1024, batch_size=256, n_epochs=10, gae_lambda=0.95, ent_coef=0.0)
    if os.path.exists(os.path.join(ck, "model.zip")):
        model = Algo.load(os.path.join(ck, "model.zip"), env=venv, device=a.device)
        if a.algo == "sac": model.load_replay_buffer(os.path.join(ck, "replay.pkl"))
        torch.set_rng_state(pickle.load(open(os.path.join(ck, "rng.pkl"), "rb"))); print("resumed at", state["steps"], "stage", state["stage"], flush=True)
    else:
        model = Algo("MlpPolicy", venv, **kw, **hp)
        if a.algo == "sac":          # start at action 0 (= N); zero-init: last layer exactly zero (Residual Policy Learning); exploration std init_std if given, else warm_std during a warm-up/burn-in, else exp(-3)
            if a.init_from: model.actor.load_state_dict(SAC.load(a.init_from, device="cpu").actor.state_dict())          # warm start from a cloned actor (its mean is kept; only the exploration std is reset below)
            elif a.zero_init: model.actor.mu.weight.data.zero_(); model.actor.mu.bias.data.zero_()
            else: model.actor.mu.weight.data *= 0.01
            model.actor.log_std.bias.data.fill_(float(np.log(a.init_std)) if a.init_std > 0 else float(np.log(a.warm_std)) if (a.warmup or a.burnin_beta) else -3.0)          # start at action 0 (= N) with small exploration noise: reward grid shows noise sigma 1 fails even the nominal task
    if a.persist_noise > 0 and a.algo == "sac": model.action_noise = EpisodeOffsetNoise(a.persist_noise)
    if (a.warmup or a.burnin_beta) and a.algo == "sac":          # critic-first: the actor optimiser does not step during `warmup` env steps, or (burn-in) until the critic loss average is below burnin_beta (between burnin_min and burnin_max steps)
        _step = model.actor.optimizer.step; actor_on = lambda: (model.num_timesteps >= a.warmup) if a.warmup else bool(state.get("burnin_done")); model.actor.optimizer.step = lambda *x, **k: _step(*x, **k) if actor_on() else None
    json.dump(dict(vars(a), gamma=gamma, hp=hp, net_arch=[128, 128], obs="ocrl/am3_rl.py build_obs", reward_def="ocrl/am3_rl.py CorrectionEnv.step"), open(os.path.join(out, "config.json"), "w"), indent=1)
    class Log(BaseCallback):
        def __init__(self): super().__init__(); self.f = open(os.path.join(out, "episodes.csv"), "a"); self.g = open(os.path.join(out, "train.csv"), "a"); self.t0 = time.time(); self.last = state["steps"]; self.ema = None
        def _on_training_start(self):
            if self.f.tell() == 0: self.f.write("steps,stage,success,ep_return,ep_len,wall_s,comps,ma0,ma1\n")
        def _on_step(self):
            state["steps"] = self.model.num_timesteps
            if a.burnin_beta and not state.get("burnin_done"):
                v = self.model.logger.name_to_value.get("train/critic_loss")
                if v is not None: self.ema = float(v) if self.ema is None else 0.99 * self.ema + 0.01 * float(v)
                if self.num_timesteps % 10000 < self.training_env.num_envs: print("burn-in: steps", self.num_timesteps, "critic loss ema", self.ema, flush=True)
                if (self.num_timesteps >= a.burnin_min and self.ema is not None and self.ema < a.burnin_beta) or self.num_timesteps >= a.burnin_max: state["burnin_done"] = True; print("BURN-IN DONE at", self.num_timesteps, "critic loss ema", self.ema, flush=True)
            for info in self.locals["infos"]:
                if "episode" not in info: continue
                s = info["success"]; comps = "|".join(f"{k[5:]}={float(v):.4f}" for k, v in info.items() if k.startswith("comp_"))
                self.f.write(f"{self.num_timesteps},{int(info['stage'])},{int(s)},{info['episode']['r']:.4f},{info['episode']['l']},{time.time() - self.t0:.0f},{comps},{float(info.get('ma0', float('nan'))):.4f},{float(info.get('ma1', float('nan'))):.4f}\n"); self.f.flush()
                if state["stage"] is not None: self.promote(s)
            if self.num_timesteps - self.last >= a.ckpt_every: self.last = self.num_timesteps; self.save()
            return True
        def promote(self, s):
            from ocrl.am3_curriculum import N_STAGES
            h = state["eps_in_stage"]; h.append(float(s))
            if len(h) >= PROMO_WINDOW and len(h) % PROMO_CHECK_EVERY == 0:
                state["good_checks"] = state["good_checks"] + 1 if np.mean(h[-PROMO_WINDOW:]) >= PROMO_RATE else 0
                if state["good_checks"] >= 2 and state["stage"] < N_STAGES - 1:
                    state["stage"] += 1; state["eps_in_stage"] = []; state["good_checks"] = 0; self.training_env.env_method("set_stage", state["stage"]); print("stage ->", state["stage"], "at", self.num_timesteps, flush=True)
                    self.g.write(f"# stage {state['stage']} at step {self.num_timesteps}\n")
        def save(self):
            v = {k: float(x) for k, x in self.model.logger.name_to_value.items() if k.startswith("train/")}; self.g.write(f"{self.num_timesteps},{json.dumps(v)}\n"); self.g.flush()
            self.model.save(os.path.join(ck, "model_tmp.zip")); os.replace(os.path.join(ck, "model_tmp.zip"), os.path.join(ck, "model.zip"))
            if a.algo == "sac": self.model.save_replay_buffer(os.path.join(ck, "replay.pkl"))
            pickle.dump(torch.get_rng_state(), open(os.path.join(ck, "rng.pkl"), "wb")); json.dump(state, open(os.path.join(ck, "state.json"), "w"))
    cb = Log(); model.learn(total_timesteps=max(a.steps - state["steps"], 0), callback=cb, reset_num_timesteps=False); cb.save(); venv.close(); open(os.path.join(out, "DONE"), "w").write(f"{state['steps']}\n"); print("done", state["steps"])
if __name__ == "__main__": main()
