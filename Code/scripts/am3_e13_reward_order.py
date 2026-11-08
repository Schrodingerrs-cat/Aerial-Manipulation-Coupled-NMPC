"""Reward-ordering table from reward_grid.json (old shaped) and reward_grid_ordered.json: per scenario role, mean discounted shaped return (T_discount 30 s) by outcome class (success / early abort / deadline stall / other failure) and the checks (user decision 7 Nov):
success beats every failure; failing early is not cheaper than failing late (early abort <= deadline stall + tol).  Usage: am3_e13_reward_order.py"""
import sys, os, json, collections, numpy as np
R = os.path.join(os.path.dirname(__file__), "..", "results", "am3_rl")
def cls(r): return "success" if r["ok"] else ("deadline stall" if r["steps"] >= 1999 else "early end (abort/failsafe/task failure)")
for name in ("reward_grid.json", "reward_grid_ordered.json"):
    f = os.path.join(R, name)
    if not os.path.exists(f): continue
    d = json.load(open(f)); print("==", name); by = collections.defaultdict(list)
    for r in d: by[(r["role"], cls(r))].append(r["G_shaped_30"])
    for k in sorted(by): print("  ", k, "n", len(by[k]), "mean G30 %.2f" % np.mean(by[k]), "min %.2f max %.2f" % (min(by[k]), max(by[k])))
    for role in sorted({k[0] for k in by}):
        s = by.get((role, "success")); st = by.get((role, "deadline stall")); ea = by.get((role, "early end (abort/failsafe/task failure)"))
        if s and (st or ea): print(f"   {role}: success beats failures:", min(s) > max((st or []) + (ea or [])))
        if st and ea: print(f"   {role}: early end minus stall (mean) = {np.mean(ea) - np.mean(st):+.2f}  (>0 would mean failing early is cheaper)")
