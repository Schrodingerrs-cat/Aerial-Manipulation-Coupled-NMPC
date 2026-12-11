"""RL audit: paired update-size test.  From the imported policy (critic-only burn-in, Adam statistics warm, penalty added before clipping) run K PPO iterations with actor learning rate LR_ACTOR (0 = zero-update control), identical start parameters/seeds across runs.
Per iteration: optimizer steps taken, post-update KL on the batch, PPO surrogate and imitation-penalty loss before/after, actor-mean change since the imported policy (physical units).  Saves results/am3_rlC/upd_TAG/model.zip for closed-loop evaluation.
Usage: am3_rl_audit_update.py TAG LR_ACTOR [ITERS]"""
import sys, os, copy, numpy as np, torch
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
from am3_rl_audit_optim import build, collect, install, BC_W
from ocrl.am3_rl_control import HALF
tag, lr_a = sys.argv[1], float(sys.argv[2]); iters = int(sys.argv[3]) if len(sys.argv) > 3 else 20
m, env, actor, cb = build(True); frozen = copy.deepcopy(m.policy); mean = lambda pol, o: pol.action_net(pol.mlp_extractor.forward_actor(o))
for _ in range(3):          # critic-only burn-in
    collect(m, cb); rec, undo = install(m, actor, frozen, "B", dict(released=False, warm=True, diag=False)); m.train(); undo()
print("iter steps  KL_after  surrogate_after  penalty_before->after  rms_mean_change_since_import_physical", flush=True)
for it in range(iters):
    collect(m, cb); rb = m.rollout_buffer; O = torch.as_tensor(rb.observations.reshape(-1, rb.observations.shape[-1]))
    with torch.no_grad(): ref = mean(frozen, O); pen = lambda: float(BC_W * (((mean(m.policy, O) - ref) / 0.01) ** 2).mean()); pen0 = pen()
    if it == 0:          # identity of the first update's starting state: rollout, actor, critic, Adam moments (hashes must agree across runs)
        import hashlib; H = lambda ts: hashlib.sha256(b"".join(t.detach().cpu().numpy().tobytes() for t in ts)).hexdigest()[:12]; opt = m.policy.optimizer
        print("first update start: rollout", H([torch.as_tensor(rb.observations), torch.as_tensor(rb.actions), torch.as_tensor(rb.advantages)]), "actor", H(actor), "critic", H([p for p in m.policy.parameters() if all(p is not a for a in actor)]), "adam", H([v for st_ in opt.state.values() for v in st_.values() if torch.is_tensor(v)]), flush=True)
    rec, undo = install(m, actor, frozen, "B", dict(released=True, warm=True, diag=True, lr_actor=lr_a)); np.random.seed(it); torch.manual_seed(it); m.train(); undo()
    if it == 0: print("learning rates used at the optimizer step (critic group, actor group):", rec["lrs"][:3], flush=True)
    with torch.no_grad():
        O = torch.as_tensor(rb.observations.reshape(-1, rb.observations.shape[-1])); ref = mean(frozen, O); pen = lambda: float(BC_W * (((mean(m.policy, O) - ref) / 0.01) ** 2).mean()); A = torch.as_tensor(rb.actions.reshape(-1, rb.actions.shape[-1])); lp0 = torch.as_tensor(rb.log_probs.reshape(-1)); adv = torch.as_tensor(rb.advantages.reshape(-1)); adv = (adv - adv.mean()) / (adv.std() + 1e-8)
        _, lp, _ = m.policy.evaluate_actions(O, A); r = torch.exp(lp - lp0); kl = float(((r - 1) - torch.log(r)).mean()); sur = float(-torch.min(adv * r, adv * torch.clamp(r, 0.9, 1.1)).mean()); sh = ((mean(m.policy, O) - ref) * torch.tensor(HALF, dtype=torch.float32)).pow(2).mean(0).sqrt().numpy()
        print(f"{it:3d} {rec['steps']:3d}  {kl:.4f}  {sur:+.4f}  {pen0:.4f}->{pen():.4f}  rotors {np.round(sh[:4], 2).tolist()} rad/s torques {np.round(sh[4:], 4).tolist()} Nm", flush=True)
out = os.path.join(HERE, "..", "results", "am3_rlC", f"upd_{tag}"); os.makedirs(out, exist_ok=True); m.save(os.path.join(out, "model.zip")); print("saved", out, flush=True)
