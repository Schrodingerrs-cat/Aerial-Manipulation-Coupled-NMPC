"""Training pool v2 from failure validation (CLAUDE.md, 'Controller Failure Cases').  Targets: scenarios where N fails reproducibly (class 'candidate', or 'limit' = actuator limit reached, cause undecided) and the classical corrector D does not pass them either.  Feasibility is shown by the oracle grid passing.
Retention: N-pass scenarios (validated 'pass' plus the disturbance families, which N passed in all sampled cases), at least as many as targets (minimum 60), so L is also judged on not degrading N.
Excluded (with reason recorded in the file): implementation, marginal, and failures that D resolves (D passing also shows feasibility).  A target must also be representable: the oracle grid (am3_oracle_span.py) finds a constant two-channel correction within D_MAX that makes N pass; otherwise the scenario is outside the correction span and excluded (no learner with these channels can be expected to fix it).
ORACLE_JSON "-" skips this gate (it left 1 target of 128 failures on the first try: constant corrections cannot fix path-tracking error, so the gate was dropped; span_ok is then not recorded).
Usage: am3_build_pool.py N_JSON D_JSON ORACLE_JSON|- OUT.json"""
import sys, os, json, collections, numpy as np
R = os.path.join(os.path.dirname(__file__), "..", "results", "am3_rl"); C = os.path.join(os.path.dirname(__file__), "..", "config")
nj, dj, oj, out = sys.argv[1:5]; OR = collections.defaultdict(bool)          # oj "-": no representability gate
for x in (json.load(open(os.path.join(R, oj + ".json"))) if oj != "-" else []): OR[x["id"]] |= x["ok"]
N = {o["id"]: o for o in json.load(open(os.path.join(R, nj + ".json")))}; D = {o["id"]: o for o in json.load(open(os.path.join(R, dj + ".json")))} if dj != "-" else {}
sc = json.load(open(os.path.join(C, "am3_domain_mm_train.json")))["scenarios"]; tgt, ret, exc = [], [], {}
for s in sc:
    o = N.get(s["id"]); c = o["cls"] if o else "not_validated_disturbance"
    if c in ("pass", "not_validated_disturbance"): ret.append(dict(s, role="retention"))
    elif c in ("candidate", "limit"):
        if D.get(s["id"], {}).get("cls") == "pass": exc[s["id"]] = "failure resolved by D"
        elif oj != "-" and not OR[s["id"]]: exc[s["id"]] = "outside two-channel span (oracle)"
        else: tgt.append(dict(s, role="target", d_class=D.get(s["id"], {}).get("cls", "not_run"), span_ok=bool(OR[s["id"]]) if oj != "-" else None))
    else: exc[s["id"]] = c
rng = np.random.default_rng(0); keep = [ret[i] for i in sorted(rng.permutation(len(ret))[:max(len(tgt), 60)])]
cnt = lambda L: dict(collections.Counter(s["family"] for s in L))
json.dump(dict(note="pool v2 from failure validation", targets=cnt(tgt), retention=cnt(keep), excluded=dict(collections.Counter(exc.values())), excluded_ids=exc, scenarios=tgt + keep), open(os.path.join(C, out), "w"), indent=1)
print("targets", cnt(tgt), "retention", cnt(keep), "excluded", dict(collections.Counter(exc.values())))
