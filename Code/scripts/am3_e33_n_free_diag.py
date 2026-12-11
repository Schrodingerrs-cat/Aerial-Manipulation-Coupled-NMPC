"""Audit: why does N fail free-arm scenarios at larger start gap in the own-gap waypoint frame?  Solver statistics and base-error/tilt timeline of N on dev_07 (own frame)."""
import sys, os, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
from ocrl.am3_episode import Episode, initial_state
from ocrl.am3_eval import metrics
from ocrl.am3_task import BASE
from am3_run import make_ctrl, free_waypoints
s = [x for x in json.load(open(os.path.join(HERE, "..", "config", "am3_domain_dev.json")))["scenarios"] if x["id"] == "dev_07"][0]
wp, seg = free_waypoints(s["path"], s["gap0"]); ep = Episode(make_ctrl("N"), s["path"], seed=s["seed"], T_max=40.0, free_waypoints=wp, segment_s=seg, x0=initial_state(s["gap0"], (s["dyz"][0], 1.04 + s["dyz"][1]))).run(); m = metrics(ep)
print("solver", m["solver"]); R = ep.rows; t = np.array([r["t"] for r in R]); e = np.array([np.linalg.norm(r["x"][0:3] - BASE) for r in R]) * 1e3
for tt in (0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 8.0): k = int(np.argmin(abs(t - tt))); print(f"t={tt:4.1f} base_err {e[k]:7.1f} mm pad_err {np.linalg.norm(R[k]['pad'] - R[k]['ref']['p']) * 1e3:7.1f} mm status {R[k]['info'].get('status')} slack {R[k]['info'].get('slack', 0):.3f} fallback {R[k]['info'].get('fallback')} retry {R[k]['info'].get('retry')}")
print("first >5 mm:", t[np.argmax(e > 5)] if (e > 5).any() else None, "max", e.max(), "at", t[e.argmax()])
print("first wp displacement from start (mm):", np.round((np.array(wp[0]) - R[0]["pad"]) * 1e3, 1), "segment_s", seg)
