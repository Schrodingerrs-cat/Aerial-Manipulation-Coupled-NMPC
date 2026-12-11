"""Manifest of every learned-policy run directory under results/am3_rl (stdlib only): path, algorithm/reward from config.json, steps, last-100 training success and episode-length stats from episodes.csv, size and sha256 of ckpt/model.zip, and a one-line note.
Nothing is moved or deleted; the manifest records what exists so old policies/critics can be reused (e.g. warm starts) without guesswork.  Usage: python3 am3_archive_models.py -> results/am3_rl/ARCHIVE_MANIFEST.json"""
import os, sys, json, csv, hashlib, glob
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results", "am3_rl"); out = []
NOTES = {"_archive_2480224": "p4 runs (pool v4, near-zero start), copied at cancellation 6 Nov; models load", "_archive_pilot_v1": "pilot 1 (ordered reward, 250k steps): stalled to deadline, |a|~0.5-0.66 on nominal line",
         "_archive_pilot_v2": "pilot 2 (critic-first, actor frozen 100k, 600k steps): training 20-60% success, held-out 0%", "_aborted_gated_pool_p3": "aborted runs on the 1-target gated pool"}
def sha(p): h = hashlib.sha256(); f = open(p, "rb"); [h.update(c) for c in iter(lambda: f.read(1 << 20), b"")]; return h.hexdigest()
for model in sorted(glob.glob(os.path.join(R, "**", "model.zip"), recursive=True)):
    ck = os.path.dirname(model); run = os.path.dirname(ck) if os.path.basename(ck) == "ckpt" else ck; rel = os.path.relpath(run, R); e = dict(run=rel, model=os.path.relpath(model, R), bytes=os.path.getsize(model), sha256=sha(model))
    for name in ("state.json",):
        f = os.path.join(ck, name)
        if os.path.exists(f):
            try: e["steps"] = json.load(open(f)).get("steps")
            except Exception: pass
    for cand in (os.path.join(run, "config.json"), os.path.join(os.path.dirname(run), "config.json")):
        if os.path.exists(cand):
            try: c = json.load(open(cand)); e.update({k: c.get(k) for k in ("algo", "reward", "curriculum", "seed", "pool", "tdiscount", "lr", "warmup") if k in c})
            except Exception: pass
            break
    f = os.path.join(run, "episodes.csv")
    if os.path.exists(f):
        try:
            rows = list(csv.DictReader(open(f))); s = [int(r["success"]) for r in rows]; L = [int(r["ep_len"]) for r in rows]; e["episodes"] = len(rows); e["success_last100"] = round(sum(s[-100:]) / max(1, len(s[-100:])), 3); e["frac_len2000_last100"] = round(sum(l >= 2000 for l in L[-100:]) / max(1, len(L[-100:])), 3)
        except Exception: pass
    for k, v in NOTES.items():
        if k in rel: e["note"] = v
    e["replay_buffer"] = os.path.exists(os.path.join(ck, "replay.pkl")); out.append(e)
json.dump(dict(note="Archive manifest; nothing moved or deleted. Observation size 65, action 2 (force along wall normal, pitch moment), SB3 MlpPolicy 2x128.", models=out), open(os.path.join(R, "ARCHIVE_MANIFEST.json"), "w"), indent=1); print(len(out), "models listed ->", os.path.join(R, "ARCHIVE_MANIFEST.json"))
for e in out: print(f"{e['run']:55s} {str(e.get('algo')):4s} {str(e.get('reward')):8s} steps {str(e.get('steps')):>8s} eps {str(e.get('episodes')):>5s} succ100 {str(e.get('success_last100')):>6s} stall100 {str(e.get('frac_len2000_last100')):>6s} {e['bytes'] // 1024} KB")
