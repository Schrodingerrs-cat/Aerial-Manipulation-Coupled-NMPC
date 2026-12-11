"""RL audit: ordering/alignment of the PPO buffer used by the update-size metrics.  After a rollout (and after the buffer has been flattened by one train() call with the actor frozen) check that observations, actions, old log-probs, values, advantages and returns refer to the same samples.  Usage: am3_rl_audit_align.py TAG"""
import sys, os, copy, numpy as np, torch
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
from am3_rl_audit_optim import build, collect, install
m, env, actor, cb = build(True); frozen = copy.deepcopy(m.policy)
for _ in range(2): collect(m, cb); rec, undo = install(m, actor, frozen, "B", dict(released=False, warm=True, diag=False)); m.train(); undo()
collect(m, cb); rb = m.rollout_buffer; T = lambda a: torch.as_tensor(a)
def check(name):
    O = T(rb.observations.reshape(-1, rb.observations.shape[-1])); A = T(rb.actions.reshape(-1, rb.actions.shape[-1])); lp0 = T(rb.log_probs.reshape(-1)); val = T(rb.values.reshape(-1)); adv = T(rb.advantages.reshape(-1)); ret = T(rb.returns.reshape(-1))
    with torch.no_grad(): v, lp, _ = m.policy.evaluate_actions(O, A)
    print(f"{name}: samples {len(O)} | max|log_prob recomputed - stored| {float((lp - lp0).abs().max()):.2e} | max|value recomputed - stored| {float((v.flatten() - val).abs().max()):.2e} | max|(returns - values) - advantages| {float((ret - val - adv).abs().max()):.2e}", flush=True)
check("after rollout, before train() (arrays shaped steps x envs)")
rec, undo = install(m, actor, frozen, "B", dict(released=False, warm=True, diag=False)); m.train(); undo()
check("after train() (arrays flattened env-major by SB3)")
