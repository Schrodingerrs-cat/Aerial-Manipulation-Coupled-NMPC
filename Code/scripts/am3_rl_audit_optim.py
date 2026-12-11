"""RL audit of the PPO update on a saved batch.  After a short critic-only burn-in the same policy/optimizer snapshot and the same rollout are used for each variant of one PPO train() call, released (actor updates on, imitation penalty on):
  A  penalty gradient added AFTER SB3's gradient clipping (what rlc_ppo2/ppo3 did)     B  penalty added BEFORE clipping, so the clip limits the combined gradient (patch of torch.nn.utils.clip_grad_norm_)
  cold = actor gradients dropped during burn-in (Adam statistics of the actor empty at release)     warm = actor gradients computed during burn-in with actor lr 0 (Adam statistics populated)
Per variant: optimizer steps taken before SB3's KL stop, per-minibatch KL before each step, global gradient norm at step time (max), actor mean-action change on the batch observations (rms, physical units).  Also checks that diagnostics on/off give identical parameters.
Usage: am3_rl_audit_optim.py TAG MODEL.npz"""
import sys, os, copy, numpy as np, torch
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
from functools import partial
from stable_baselines3 import PPO
from stable_baselines3.common.vec_env import DummyVecEnv
from am3_rl_control_ppo import warm_start
from am3_rl_control_train import make_env
from ocrl.am3_rl_control import HALF
LR, BC_W, STD = 3e-5, 0.5, 0.003
def build(warm):
    torch.manual_seed(0); np.random.seed(0); env = DummyVecEnv([partial(make_env, i) for i in range(2)]); gamma = float(np.exp(-0.02 / 30.0))
    m = PPO("MlpPolicy", env, policy_kwargs=dict(net_arch=dict(pi=[256, 256, 256], vf=[256, 256]), activation_fn=torch.nn.SiLU, log_std_init=float(np.log(STD))), learning_rate=LR, n_steps=int(os.environ.get("OCRL_NSTEPS", "1024")), batch_size=512, n_epochs=10, gamma=gamma, gae_lambda=0.95, clip_range=0.1, target_kl=0.01, ent_coef=0.0, seed=0, device="cpu", verbose=0)
    warm_start(m, torch); names = [n for n, _ in m.policy.named_parameters()]; actor = [p for n, p in m.policy.named_parameters() if n.startswith(("mlp_extractor.policy_net", "action_net", "log_std"))]
    if warm:          # split the optimizer into a critic group and an actor group (so the actor lr can be 0 during burn-in while its Adam statistics fill)
        opt = m.policy.optimizer; g0 = opt.param_groups[0]; ids = {id(p) for p in actor}; rest = [p for p in g0["params"] if id(p) not in ids]; g0["params"] = rest; opt.add_param_group({**{k: v for k, v in g0.items() if k != "params"}, "params": actor})
    m._current_progress_remaining = 1.0; _, cb = m._setup_learn(10 ** 6, None); cb.on_training_start(locals(), globals()); return m, env, actor, cb
def collect(m, cb): assert m.collect_rollouts(m.env, cb, m.rollout_buffer, n_rollout_steps=m.n_steps)
def install(m, actor, frozen, variant, st):
    opt = m.policy.optimizer; _step = opt.step; last = {}; _get = m.rollout_buffer.get; mean = lambda pol, o: pol.action_net(pol.mlp_extractor.forward_actor(o)); rec = dict(kl=[], gnorm=[], steps=0, lrs=[]); orig_clip = torch.nn.utils.clip_grad_norm_
    def get(bs=None):
        for d in _get(bs): last["d"] = d; yield d
    m.rollout_buffer.get = get
    def add_bc():
        o = last["d"].observations
        with torch.no_grad(): ref = mean(frozen, o)
        bc = BC_W * (((mean(m.policy, o) - ref) / 0.01) ** 2).mean()
        if st["diag"]:          # separate gradients for reporting only (autograd.grad does not touch .grad)
            gp = torch.cat([(p.grad if p.grad is not None else torch.zeros_like(p)).flatten().clone() for p in actor]); gb = torch.cat([(g if g is not None else torch.zeros_like(p)).flatten() for p, g in zip(actor, torch.autograd.grad(bc, actor, retain_graph=True, allow_unused=True))]); rec.setdefault("ratio", []).append(float(gb.norm() / max(gp.norm(), 1e-12)))
        bc.backward()
    def clip(params, max_norm, *a, **k):
        if st["released"] and variant == "B": add_bc()
        return orig_clip(params, max_norm, *a, **k)
    torch.nn.utils.clip_grad_norm_ = clip
    def step(*x, **k):
        d = last["d"]
        with torch.no_grad(): _, lp, _ = m.policy.evaluate_actions(d.observations, d.actions.long() if False else d.actions); r = torch.exp(lp - d.old_log_prob); rec["kl"].append(float(((r - 1) - torch.log(r)).mean()))
        if not st["released"]:
            if st["warm"]:
                for g in opt.param_groups[1:]: g["lr"] = 0.0
            else:
                for p in actor: p.grad = None
        else:
            if variant == "A": add_bc()
            if st["warm"]:
                for gi, g in enumerate(opt.param_groups): g["lr"] = LR if gi == 0 else st.get("lr_actor", LR)
        rec["lrs"].append([g["lr"] for g in opt.param_groups]); rec["gnorm"].append(float(torch.sqrt(sum((p.grad ** 2).sum() for p in m.policy.parameters() if p.grad is not None)))); rec["steps"] += 1; return _step(*x, **k)
    opt.step = step
    def undo(): opt.step = _step; m.rollout_buffer.get = _get; torch.nn.utils.clip_grad_norm_ = orig_clip
    return rec, undo
def run_variant(m, actor, frozen, snap, variant, warm, diag, iters=1, cb=None):
    m.policy.load_state_dict(copy.deepcopy(snap[0])); m.policy.optimizer.load_state_dict(copy.deepcopy(snap[1])); st = dict(released=True, warm=warm, diag=diag); np.random.seed(1); torch.manual_seed(1); log = []
    O = torch.as_tensor(m.rollout_buffer.observations.reshape(-1, m.rollout_buffer.observations.shape[-1])); mean = lambda o: m.policy.action_net(m.policy.mlp_extractor.forward_actor(o))
    with torch.no_grad(): a0 = mean(O).clone()
    for _ in range(iters):          # fresh on-policy rollout each iteration (the same batch would stop at once: its old log-probs belong to the previous policy); from the second iteration on the policy differs from the imported one, so the penalty gradient is non-zero
        if cb is not None: collect(m, cb)
        rec, undo = install(m, actor, frozen, variant, st); m.train(); undo()
        with torch.no_grad(): d = (mean(O) - a0) * torch.tensor(HALF, dtype=torch.float32)
        log.append((rec, d.pow(2).mean(0).sqrt().numpy()))
    return log, [p.detach().clone() for p in m.policy.parameters()]
if __name__ == "__main__":
    out = {}
    for warm in (False, True):
        m, env, actor, cb = build(warm); frozen = copy.deepcopy(m.policy)
        for _ in range(3):          # critic-only burn-in cycles
            collect(m, cb); st = dict(released=False, warm=warm, diag=False); rec, undo = install(m, actor, frozen, "A", st); m.train(); undo()
        collect(m, cb); snap = (copy.deepcopy(m.policy.state_dict()), copy.deepcopy(m.policy.optimizer.state_dict()))
        for variant in ("A", "B"):
            log, P = run_variant(m, actor, frozen, snap, variant, warm, True, iters=6, cb=cb); out[(warm, variant)] = P
            print(f"== {'warm' if warm else 'cold'} Adam, penalty {'AFTER' if variant == 'A' else 'BEFORE'} clipping (6 PPO iterations, fresh rollout each; rollouts differ between variants because the environments continue)")
            for k, (rec, sh) in enumerate(log): print(f"  iter {k}: optimizer steps {rec['steps']}, first-minibatch KL {rec['kl'][0] if rec['kl'] else float('nan'):.3f}, max global grad norm {max(rec['gnorm'] or [0]):.2f} (clip 0.5), penalty/PPO grad ratio {np.round((rec.get('ratio') or [0])[-1], 1)}, cumulative rms actor-mean change rotors {np.round(sh[:4], 2).tolist()} rad/s torques {np.round(sh[4:], 4).tolist()} Nm", flush=True)
