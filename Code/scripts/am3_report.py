"""N / D / L comparison on the fresh test list (config/am3_domain_mm_test.json).  Sets come from N's own validation (am3_failure_validate): failure set = class candidate or limit (N fails >= 2/3 seeds or hits an actuator limit), retention set = class pass.
Per controller: pass rate over the noise-seed runs of each set (mismatch runs only), paired difference to N and to D with a 95% bootstrap interval over scenarios, and the mismatch-free pass rate (L must not break the nominal case).
Usage: am3_report.py OUT_MD   (reads results/am3_rl/test_N.json, test_D.json, test_L_<tag>.json)"""
import sys, os, json, glob, numpy as np
R = os.path.join(os.path.dirname(__file__), "..", "results", "am3_rl"); rng = np.random.default_rng(0)
load = lambda n: {o["id"]: o for o in json.load(open(os.path.join(R, n + ".json")))}
N = load("test_N"); D = load("test_D"); L = {os.path.basename(f)[7:-5]: load(os.path.basename(f)[:-5]) for f in sorted(glob.glob(os.path.join(R, "test_L_*.json")))}
rate = lambda o: float(np.mean([r["ok"] for r in o["runs"] if not r["clean"]]))
clean = lambda o: float(np.mean([r["ok"] for r in o["runs"] if r["clean"]]))
fail = [i for i, o in N.items() if o["cls"] in ("candidate", "limit")]; keep = [i for i, o in N.items() if o["cls"] == "pass"]
def row(name, C, ids, ref):
    ids = [i for i in ids if i in C]
    if not ids: return f"| {name} | 0 | | | | |"
    x = np.array([rate(C[i]) for i in ids]); base = np.array([rate(ref[i]) for i in ids]); d = x - base; bs = [rng.choice(d, len(d)).mean() for _ in range(2000)]
    return f"| {name} | {len(ids)} | {x.mean():.2f} | {np.mean([clean(C[i]) for i in ids]):.2f} | {d.mean():+.2f} | [{np.percentile(bs, 2.5):+.2f}, {np.percentile(bs, 97.5):+.2f}] |"
out = ["# N / D / L on the fresh test list", "", f"Failure set: {len(fail)} scenarios (N class candidate/limit); retention set: {len(keep)} (N class pass). Families in failure set: " + str({f: sum(N[i]['family'] == f for i in fail) for f in sorted({N[i]['family'] for i in fail})}), ""]
for title, ids in (("Failure set", fail), ("Retention set", keep)):
    out += [f"## {title}", "", "| controller | scenarios | pass rate | mismatch-free pass | diff vs N | 95% CI |", "|---|---|---|---|---|---|", row("N", N, ids, N), row("D", D, ids, N)] + [row("L " + t, C, ids, N) for t, C in L.items()] + [""]
for f in sorted({N[i]["family"] for i in fail}):
    ids = [i for i in fail if N[i]["family"] == f]; out += [f"## Failure set, family {f}", "", "| controller | scenarios | pass rate | mismatch-free pass | diff vs N | 95% CI |", "|---|---|---|---|---|---|", row("N", N, ids, N), row("D", D, ids, N)] + [row("L " + t, C, ids, N) for t, C in L.items()] + [""]
out += ["## L minus D (failure set)", "", "| controller | scenarios | pass rate | mismatch-free pass | diff vs D | 95% CI |", "|---|---|---|---|---|---|"] + [row("L " + t, C, fail, D) for t, C in L.items()] + [""]
open(sys.argv[1], "w").write("\n".join(out)); print("\n".join(out))
