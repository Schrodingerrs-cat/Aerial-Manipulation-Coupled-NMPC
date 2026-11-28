"""Online wall-stiffness estimate of NDAW (ocrl/am3_nmpc_adapt.py) over one writing episode per wall case (sentence 0, seed 0, lab noise):
estimate at 10-100 % of the episode, median after 50 %."""
import numpy as np, am3_write_bench as B
from multiprocessing import Pool
def one(case):
    c = B.make("NDAW"); mm = dict(B.CASES[case]) if case else None
    ep = B.WriteEpisode(c, B.SENTENCES[0], height=B.HEIGHT, v_write=B.SPEED, seed=0, mismatch=mm); ep.sens = B.LabSensors(0); ep.wall_limit = B.WALL_LIMIT_S; ep.run()
    S = np.array(c.s_log); n = len(S)
    return case, [round(float(S[int(f * (n - 1))]), 2) for f in (0.1, 0.25, 0.5, 0.75, 1.0)], round(float(np.median(S[n // 2:])), 2)
if __name__ == "__main__":
    with Pool(4) as p:
        for r in p.map(one, [None, "wall_soft", "wall_stiff", "wall_k02"]): print(r, flush=True)
