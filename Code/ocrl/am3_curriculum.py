"""Staged training scenarios for the learned correction (Next_phase handoff, 'Curriculum stages').  Stage 0: nominal line; 1: line, mismatch magnitude x0.4; 2: all paths, x0.7; 3: the full training pool (config/am3_domain_mm_train.json).
Mismatch magnitudes shrink toward the nominal plant by a factor; each episode keeps RETAIN probability of an earlier stage's task.  Every stage includes the free approach and the release."""
import numpy as np
from ocrl.am3_mismatch import FAM, PATHS, sample_scenario

SCALE = (0.0, 0.4, 0.7, 1.0); RETAIN = 0.2; N_STAGES = len(SCALE)

def scale_mismatch(mm, s):
    if s == 0 or not mm: return {}
    out = {}
    for k, v in mm.items():
        if k == "payload": out[k] = dict(v, kg=round(v["kg"] * s, 4))
        elif k == "disturbance": out[k] = [dict(d, amp=round(d["amp"] * s, 4)) for d in v]
        else: out[k] = round(1.0 + (v - 1.0) * s, 4)
    return out

def sample_stage(rng, stage, pool):
    """One scenario dict for training stage `stage` (0..3); `pool` is the stage-3 scenario list."""
    if stage > 0 and rng.random() < RETAIN: stage = int(rng.integers(0, stage))
    if stage == N_STAGES - 1: return dict(pool[int(rng.integers(0, len(pool)))], stage=stage)
    fams = sorted({x["family"] for x in pool})          # only mismatch families present in the (validated) pool
    sc = sample_scenario(rng, int(rng.integers(0, 10 ** 6)), f"stage{stage}", int(rng.integers(1, 2 ** 30)), fam=fams[int(rng.integers(0, len(fams)))])
    sc["path"] = "line" if stage < 2 else PATHS[int(rng.integers(0, len(PATHS)))]; sc["mismatch"] = scale_mismatch(sc["mismatch"], SCALE[stage]); sc["stage"] = stage; return sc
