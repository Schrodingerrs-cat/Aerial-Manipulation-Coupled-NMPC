"""Contact-focused SAC pilot pool (user decision 7 Nov 2026).  Targets: contact scenarios where N fails (failure_validation), D fails (failure_validation_D) and the task-aware bounded oracle (e10) found a correction that passes full acceptance on all three noise seeds.
Retention: contact-family scenarios N passes (failure_validation class 'pass') plus nominal mismatch-free line/circle/rounded_triangle scenarios, so that damage to existing performance is measured.  Targets are split by id parity into train and development (the development half is never trained on).
Usage: am3_build_pilot_pool.py E10_TAG[,E10_TAG...] -> config/am3_domain_mm_pilot_train.json, am3_domain_mm_pilot_dev.json"""
import sys, os, json, numpy as np
R = os.path.join(os.path.dirname(__file__), "..", "results", "am3_rl"); C = os.path.join(os.path.dirname(__file__), "..", "config")
sc = {s["id"]: s for s in json.load(open(os.path.join(C, "am3_domain_mm_train.json")))["scenarios"]}; V = {o["id"]: o for o in json.load(open(os.path.join(R, "failure_validation.json")))}; win = []
for tag in sys.argv[1].split(","):
    for r in json.load(open(os.path.join(R, f"e10_{tag}.json")))["results"]:
        if r["family"] == "contact" and r["best_n_pass"] == 3: win.append(r["id"])
win = sorted(set(win)); ret = [i for i, o in V.items() if o["family"] == "contact" and o["cls"] == "pass"]; rng = np.random.default_rng(0)
nominal = [dict(id=f"nominal_{p}_{k}", family="nominal", path=p, seed=9000 + 10 * j + k, gap0=0.06, dyz=[0.0, 0.0], mismatch={}) for j, p in enumerate(("line", "circle", "rounded_triangle")) for k in range(4)]
tr_t = [i for n, i in enumerate(win) if n % 2 == 0]; dv_t = [i for n, i in enumerate(win) if n % 2 == 1]; tr_r = [i for n, i in enumerate(sorted(ret)) if n % 2 == 0]; dv_r = [i for n, i in enumerate(sorted(ret)) if n % 2 == 1]
mk = lambda ids, role: [dict(sc[i], role=role) for i in ids]
train = mk(tr_t, "target") + mk(tr_r, "retention") + [dict(s, role="retention") for s in nominal[::2]]; dev = mk(dv_t, "target") + mk(dv_r, "retention") + [dict(s, role="retention") for s in nominal[1::2]]
for name, S in (("train", train), ("dev", dev)): json.dump(dict(name=f"mm_pilot_{name}", note="contact-focused SAC pilot pool; see scripts/am3_build_pilot_pool.py", scenarios=S), open(os.path.join(C, f"am3_domain_mm_pilot_{name}.json"), "w"), indent=1)
print("oracle winners", len(win), "train targets", len(tr_t), "dev targets", len(dv_t), "| retention train", len(tr_r) + len(nominal[::2]), "dev", len(dv_r) + len(nominal[1::2])); print("train targets:", tr_t); print("dev targets:", dv_t)
