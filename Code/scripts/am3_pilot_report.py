"""Contact-focused SAC pilot report (user decision 7 Nov 2026).  Reads results/am3_rl/pilot_N.json, pilot_Dt.json and pilot_L_<tag>.json (am3_failure_validate.py output on config/am3_domain_mm_pilot_dev.json: 3 noise seeds + mismatch-free run per scenario).
Per controller and role (target = contact scenarios where N and D fail but an oracle schedule exists; retention = scenarios N passes and mismatch-free nominal scenarios): mean pass rate over noise seeds, mismatch-free pass, and paired difference to N and to tuned D with a 95% bootstrap interval over scenarios.
Usage: am3_pilot_report.py OUT.md"""
import sys, os, json, glob, numpy as np
R = os.path.join(os.path.dirname(__file__), "..", "results", "am3_rl"); rng = np.random.default_rng(0)
load = lambda n: {o["id"]: o for o in json.load(open(os.path.join(R, n + ".json")))}; roles = {s["id"]: s["role"] for s in json.load(open(os.path.join(os.path.dirname(__file__), "..", "config", "am3_domain_mm_pilot_dev.json")))["scenarios"]}
C = {"N": load("pilot_N"), "D_tuned": load("pilot_Dt")}; C.update({"L " + os.path.basename(f)[12:-5]: load(os.path.basename(f)[:-5]) for f in sorted(glob.glob(os.path.join(R, "pilot_L_*.json")))})
rate = lambda o: float(np.mean([r["ok"] for r in o["runs"] if not r["clean"]])); clean = lambda o: float(np.mean([r["ok"] for r in o["runs"] if r["clean"]]))
def row(name, X, ids, ref):
    ids = [i for i in ids if i in X and i in ref]; x = np.array([rate(X[i]) for i in ids]); b = np.array([rate(ref[i]) for i in ids]); d = x - b; bs = [rng.choice(d, len(d)).mean() for _ in range(2000)]
    return f"| {name} | {len(ids)} | {x.mean():.2f} | {np.mean([clean(X[i]) for i in ids]):.2f} | {d.mean():+.2f} | [{np.percentile(bs, 2.5):+.2f}, {np.percentile(bs, 97.5):+.2f}] |"
out = ["# Contact-focused SAC pilot: held-out development panel", ""]
for role in ("target", "retention"):
    ids = [i for i, r in roles.items() if r == role]; out += [f"## {role} ({len(ids)} scenarios)", "", "| controller | scenarios | pass rate (3 seeds) | mismatch-free pass | diff vs N | 95% CI |", "|---|---|---|---|---|---|"] + [row(n, X, ids, C["N"]) for n, X in C.items()]
    out += ["", "diff vs tuned D:", ""] + [row(n, X, ids, C["D_tuned"]) for n, X in C.items() if n.startswith("L")] + [""]
open(sys.argv[1], "w").write("\n".join(out)); print("\n".join(out))
