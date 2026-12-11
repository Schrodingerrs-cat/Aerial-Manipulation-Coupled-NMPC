"""PPO for direct control of the drone-arm system (7 actuator commands), same environment/reward as am3_rl_control_train.py.  The policy mean starts as an exact copy of the imitation controller C (the output layer maps C's
normalised output to action units, no squash); the value network is trained alone for --burnin steps (policy gradients zeroed) so that the first policy updates are not driven by an untrained critic; PPO's clip/target_kl bound each update.
Usage: am3_rl_control_ppo.py TAG [--steps 1000000 --seed 0 --burnin 200000] -> results/am3_rlC/TAG/{episodes.csv, config.json, ckpt/model.zip}"""
import sys, os, json, time, argparse, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
from am3_rl_control_train import make_env, C_MODEL
from ocrl.am3_rl_control import HALF
def warm_start(model, torch):
    from ocrl.am3_rl_control import MID, HALF
    P = dict(np.load(os.path.join(HERE, "..", C_MODEL))); T = lambda x: torch.tensor(x, dtype=torch.float32); pn = [m for m in model.policy.mlp_extractor.policy_net if isinstance(m, torch.nn.Linear)]
    for i, l in enumerate(pn): W = P[f"W{i}"].T.copy(); l.weight.data.zero_(); l.weight.data[:, :W.shape[1]] = T(W); l.bias.data = T(P[f"b{i}"])
    model.policy.action_net.weight.data = T((P["ys"] / HALF)[:, None] * P["W3"].T); model.policy.action_net.bias.data = T((P["ys"] * P["b3"] + P["ym"] - MID) / HALF)
def main():
    ap = argparse.ArgumentParser(); ap.add_argument("tag"); ap.add_argument("--seed", type=int, default=0); ap.add_argument("--envs", type=int, default=5); ap.add_argument("--steps", type=int, default=1000000)
    ap.add_argument("--lr", type=float, default=3e-5); ap.add_argument("--init-std", type=float, default=0.003); ap.add_argument("--bc", type=float, default=0.5, help="weight of the penalty on the mean-action change vs the imported policy, in units of (0.01 action units)^2; linearly relaxed to --bc-end over --bc-decay steps after release"); ap.add_argument("--bc-end", type=float, default=0.1); ap.add_argument("--bc-decay", type=int, default=500000); ap.add_argument("--target-kl", type=float, default=0.01, help="0 = no KL stop"); ap.add_argument("--degrade", type=float, default=0.0, help="learnability diagnostic: add +-DEGRADE (action units, fixed random signs) to the output bias of the imported policy; the optimum (the imported policy) is then known"); ap.add_argument("--stop-frac", type=float, default=0.5, help="stop when the rolling training success after release stays below this fraction of its value at release for 3 checks"); ap.add_argument("--burnin", type=int, default=200000); ap.add_argument("--ckpt-every", type=int, default=50000); a = ap.parse_args()
    import torch; torch.set_num_threads(2)
    from stable_baselines3 import PPO
    from stable_baselines3.common.vec_env import SubprocVecEnv, VecMonitor
    from stable_baselines3.common.callbacks import BaseCallback
    from functools import partial
    out = os.path.join(HERE, "..", "results", "am3_rlC", a.tag); ck = os.path.join(out, "ckpt"); os.makedirs(ck, exist_ok=True); gamma = float(np.exp(-0.02 / 30.0)); state = dict(diag=dict(n=0, bc_w=0.0, bc_loss=0.0, g_ppo=0.0, g_bc=0.0, cos=0.0, drift_rms_phys=None), released=False, t0=0, hist=[], best=-1.0, low=0, base=None, drift=0.0)
    venv = VecMonitor(SubprocVecEnv([partial(make_env, a.seed * 1000 + i) for i in range(a.envs)], start_method="spawn"), info_keywords=("success", "stage"))
    pk = dict(net_arch=dict(pi=[256, 256, 256], vf=[256, 256]), activation_fn=torch.nn.SiLU, log_std_init=float(np.log(a.init_std)))
    model = PPO("MlpPolicy", venv, policy_kwargs=pk, learning_rate=a.lr, n_steps=1024, batch_size=512, n_epochs=10, gamma=gamma, gae_lambda=0.95, clip_range=0.1, target_kl=(a.target_kl or None), ent_coef=0.0, seed=a.seed, device="cpu", verbose=0)
    warm_start(model, torch)
    if a.degrade: model.policy.action_net.bias.data += torch.tensor(a.degrade * np.random.default_rng(99).choice([-1.0, 1.0], 7), dtype=torch.float32)
    actor = [p for n, p in model.policy.named_parameters() if n.startswith(("mlp_extractor.policy_net", "action_net", "log_std"))]; _step = model.policy.optimizer.step
    import copy; frozen = copy.deepcopy(model.policy); last = {}; _get = model.rollout_buffer.get          # penalty ||mean(s) - mean_imported(s)||^2 / 0.01^2 on the minibatch just used for the PPO loss
    def get(bs=None):
        for d in _get(bs): last["obs"] = d.observations; yield d
    model.rollout_buffer.get = get
    mean = lambda pol, o: pol.action_net(pol.mlp_extractor.forward_actor(o))
    def add_bc():          # imitation-penalty gradient, added to the PPO+value gradient BEFORE SB3 clips the global norm, so the clip limits the update actually applied
        w = a.bc + (a.bc_end - a.bc) * min(1.0, (model.num_timesteps - state["t0"]) / a.bc_decay)
        with torch.no_grad(): ref = mean(frozen, last["obs"])
        d = mean(model.policy, last["obs"]) - ref; bc = w * ((d / 0.01) ** 2).mean(); gp = torch.cat([p.grad.flatten() if p.grad is not None else torch.zeros(p.numel()) for p in actor]); gb = torch.cat([(g if g is not None else torch.zeros_like(p)).flatten() for p, g in zip(actor, torch.autograd.grad(bc, actor, retain_graph=True, allow_unused=True))])
        bc.backward(); state["drift"] = float(d.abs().mean()); D = state["diag"]; D["n"] += 1; D["bc_w"] = w; D["bc_loss"] += float(bc); D["g_ppo"] += float(gp.norm()); D["g_bc"] += float(gb.norm()); D["drift_rms_phys"] = (d.detach() ** 2).mean(0).sqrt().mul(torch.tensor(HALF, dtype=torch.float32)).numpy().round(4).tolist()
        if gp.norm() > 0 and gb.norm() > 0: D["cos"] += float(gp @ gb / (gp.norm() * gb.norm()))
    _clip = torch.nn.utils.clip_grad_norm_
    def clip(params, max_norm, *x, **k):
        if state["released"]: add_bc()
        else:
            for p in actor: p.grad = None
        return _clip(params, max_norm, *x, **k)
    torch.nn.utils.clip_grad_norm_ = clip
    import hashlib; sha = lambda f: hashlib.sha256(open(os.path.join(HERE, "..", f), "rb").read()).hexdigest()
    json.dump(dict(vars(a), gamma=gamma, env="ocrl/am3_rl_control.py ControlEnv", algo="PPO", net=pk["net_arch"], sha256={f: sha(f) for f in ("ocrl/am3_rl_control.py", "scripts/am3_rl_control_ppo.py", "ocrl/am3_rl.py", C_MODEL)}), open(os.path.join(out, "config.json"), "w"), indent=1)
    class Log(BaseCallback):
        def __init__(self): super().__init__(); self.f = open(os.path.join(out, "episodes.csv"), "a"); self.t0 = time.time(); self.last = 0; self.chk = 0; self.f.write("steps,kind,success,ep_return,ep_len,wall_s,reason,released,cost_base,cost_pad,cost_loss,cost_force,cost_tilt,cost_reserve\n")
        def _on_rollout_start(self):          # PPO statistics of the previous update, plus the penalty diagnostics averaged over its minibatch steps
            v = self.model.logger.name_to_value; D = state["diag"]; n = max(D["n"], 1)
            if not hasattr(self, "tf"): self.tf = open(os.path.join(out, "train_log.csv"), "a"); self.tf.write("steps,released,approx_kl,clip_fraction,policy_gradient_loss,value_loss,explained_variance,std,bc_weight,bc_loss,grad_norm_ppo,grad_norm_bc,cos_ppo_bc,rms_mean_change_physical\n")
            if v: self.tf.write(f"{self.num_timesteps},{int(state['released'])},{v.get('train/approx_kl', 0):.5f},{v.get('train/clip_fraction', 0):.4f},{v.get('train/policy_gradient_loss', 0):.5f},{v.get('train/value_loss', 0):.4f},{v.get('train/explained_variance', 0):.3f},{v.get('train/std', 0):.5f},{D['bc_w']:.3f},{D['bc_loss'] / n:.5f},{D['g_ppo'] / n:.5f},{D['g_bc'] / n:.5f},{D['cos'] / n:.3f},\"{D['drift_rms_phys']}\"\n"); self.tf.flush()
            D.update(n=0, bc_loss=0.0, g_ppo=0.0, g_bc=0.0, cos=0.0)
        def _on_step(self):
            if not state["released"] and self.num_timesteps >= a.burnin: state["released"] = True; state["t0"] = self.num_timesteps; print("RELEASED at", self.num_timesteps, flush=True)
            for info in self.locals["infos"]:
                if "episode" in info:
                    state["hist"].append(int(info["success"])); c = [info.get("comp_" + k, 0.0) for k in ("base", "pad", "loss", "force", "tilt", "reserve")]
                    self.f.write(f"{self.num_timesteps},{int(info['stage'])},{int(info['success'])},{info['episode']['r']:.4f},{info['episode']['l']},{time.time() - self.t0:.0f},{info.get('reason', '')},{int(state['released'])},{','.join(f'{v:.3f}' for v in c)}\n"); self.f.flush()
            if self.num_timesteps - self.last >= a.ckpt_every: self.last = self.num_timesteps; self.model.save(os.path.join(ck, "model.zip")); self.model.save(os.path.join(ck, f"model_{self.num_timesteps // 1000}k.zip"))
            if self.num_timesteps - self.chk >= 20000 and len(state["hist"]) >= 200:          # rolling training success over the last 200 episodes; keep the best policy, stop on sustained collapse
                self.chk = self.num_timesteps; r = float(np.mean(state["hist"][-200:])); print(f"check {self.num_timesteps}: rolling success {r:.2f} drift {state['drift']:.4f}", flush=True)
                if state["released"]:
                    if state["base"] is None: state["base"] = r
                    if r >= state["best"]: state["best"] = r; self.model.save(os.path.join(ck, "model_best.zip"))
                    state["low"] = state["low"] + 1 if r < a.stop_frac * state["base"] else 0
                    if state["low"] >= 3: print("STOP: sustained collapse, best rolling success", state["best"], flush=True); return False
            return True
    model.learn(total_timesteps=a.steps, callback=Log()); model.save(os.path.join(ck, "model.zip")); venv.close(); open(os.path.join(out, "DONE"), "w").write("done\n"); print("done")
if __name__ == "__main__": main()
