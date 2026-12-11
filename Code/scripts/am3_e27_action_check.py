"""Mean correction d=(F_n, tau) of a trained L policy in the clean and biased scenario (same noise seed), plus the evaluator verdict."""
import sys, os, json, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, os.path.dirname(__file__))
from am3_run import make_ctrl
from ocrl.am3_episode import Episode, initial_state
from ocrl.am3_eval import metrics, passes
from ocrl.am3_rl import CRIT
s = json.load(open(os.path.join(os.path.dirname(__file__), "..", "config", "am3_domain_imu_r1b.json")))["scenarios"][0]
for ck in sys.argv[1:]:
    for name, mm in (("clean", {}), ("bias-0.25", s["mismatch"])):
        c = make_ctrl("L:" + ck); D = []; f = c.compute
        def wrap(*a, _f=f, _c=c, **k): out = _f(*a, **k); D.append(np.array(_c.d, float).ravel()[:2]); return out
        c.compute = wrap
        ep = Episode(c, s["path"], seed=0, mismatch=mm, T_max=40.0, x0=initial_state(s["gap0"], (s["dyz"][0], 1.04 + s["dyz"][1]))).run(); m = metrics(ep); p = passes(m, CRIT); D = np.array(D)
        cf = m.get("contact_fraction", m.get("contact", {}))
        print(os.path.basename(os.path.dirname(os.path.dirname(ck))), name, "pass", bool(p["all"]), [k for k, v in p.items() if not v and k != "all"], "mean d", D.mean(0).round(3), "std", D.std(0).round(3), "contact", cf, flush=True)
