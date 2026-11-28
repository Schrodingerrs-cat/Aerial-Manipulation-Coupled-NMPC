"""Online motor-lag estimate of NDA (ocrl/am3_nmpc_adapt.py) over one writing episode per lag case (sentence 0, seed 0, lab noise): estimate at 2-100 % of the episode."""
import sys, numpy as np, am3_write_bench as B
from multiprocessing import Pool
def one(case):
    c = B.make("NDA"); mm = dict(B.CASES[case]) if case else None
    ep = B.WriteEpisode(c, B.SENTENCES[0], height=B.HEIGHT, v_write=B.SPEED, seed=0, mismatch=mm); ep.sens = B.LabSensors(0); ep.wall_limit = B.WALL_LIMIT_S; ep.run()
    L = 1 / np.array(c.r_log); n = len(L)
    return case, n, [round(float(L[int(f * (n - 1))]), 2) for f in (0.02, 0.05, 0.1, 0.25, 0.5, 0.75, 1.0)], round(float(np.median(L[n // 4:])), 2)
with Pool(4) as p:
    for r in p.map(one, [None, "motor_lag15", "motor_slow", "motor_lag3"]): print(r, flush=True)
