"""Controller N (and its model ablation): the coupled NMPC of am3_nmpc on the common task.

Each 20 ms cycle:
  1. delay compensation: advance the measured state one period with the command still in force
  2. build the per-stage parameters (references, limits, weights) from the task
  3. solve the NMPC, warm-started from last cycle's plan shifted by one stage
  4. if the solve fails: retry from a cold start; if that fails too, hold the previous command
  5. apply the first input of the plan
coupling="decoupled" gives the NMPC model ablation (same costs, constraints, solver; only the predictor's base-arm coupling differs).
"""
import numpy as np
from ocrl.am3_pred import AMPred3, C, truth_kwargs
from ocrl.am3_nmpc import Formulation, AcadosNMPC, IpoptNMPC, NP, I_P, W, PH_W, default_params, NH
from ocrl.am3_task import BASE, CP

class NMPC:
    period = 0.02
    def __init__(self, coupling="full", N=10, h=0.02, nsub=4, solver="acados", rti=True, sqp_iters=30, name=None, payload=None, truth=None):
        self.name = name or ("N" if coupling == "full" else "N_decoupled"); self.N, self.h = N, h
        pred = AMPred3(coupling=coupling, **(truth_kwargs(truth) if truth else dict(payload=payload)))
        self.form = Formulation(pred, N=N, h=h, nsub=nsub)
        self.is_acados = solver == "acados"
        self.solver = AcadosNMPC(self.form, rti=rti, name=f"am3_{coupling}_N{N}" + ("_tm" if (payload or truth) else ""), sqp_iters=sqp_iters) if self.is_acados else IpoptNMPC(self.form)
        self.d = np.zeros(2)                                                  # correction channel, unused by N

    def reset(self, x0, u0, task):
        self.u_pend = np.asarray(u0, float).copy()                            # command currently in force
        self.Xg = np.tile(np.asarray(x0, float)[:, None], (1, self.N + 1))    # warm-start plan
        self.Ug = np.tile(self.u_pend[:, None], (1, self.N)); self.n_fail = 0
        if self.is_acados: self.solver.reset()

    def held(self, u): self.u_pend = np.asarray(u, float).copy()              # computed command missed its deadline; the previous one stays

    def params(self, task):
        refs = task.horizon(self.N + 1, self.h)[1:]; P = np.zeros((NP, self.N + 1))
        for j, r in enumerate(refs):
            p = default_params()
            p[I_P["pad"]] = r["p"]; p[I_P["vpad"]] = r["v"]; p[I_P["pB"]] = BASE; p[I_P["d"]] = self.d
            p[I_P["w"]] = W[PH_W[r["phase"]]]
            p[I_P["vcmax"]] = 0.04 if r["phase"] in ("approach", "recover", "position") else 0.5      # slow closing speed near the wall
            P[:, j] = p
        return P

    def compute(self, t, xm, Fm, task):
        xh = np.array(self.form.step(xm, self.u_pend)).ravel()                # 1
        P = self.params(task); Xg = self.Xg.copy(); Xg[:, 0] = xh             # 2
        r = self.solver.solve(xh, self.u_pend, P, Xg, self.Ug)                # 3
        info = dict(solve_s=r["solve_s"], status=r["status"], ok=r["ok"], slack=r.get("slack_max", 0.0), fallback=False, iters=r.get("iters", -1))
        if not r["ok"]:                                                       # 4
            self.n_fail += 1
            if self.is_acados: self.solver.reset()
            r = self.solver.solve(xh, self.u_pend, P, np.tile(xh[:, None], (1, self.N + 1)), np.tile(self.u_pend[:, None], (1, self.N)))
            info.update(retry=True, ok=r["ok"], status=r["status"])
        if r["ok"]:
            u = r["U"][:, 0]                                                  # 5
            self.Xg = np.c_[r["X"][:, 1:], r["X"][:, -1]]; self.Ug = np.c_[r["U"][:, 1:], r["U"][:, -1]]   # shift the plan by one stage
        else:
            u = self.u_pend.copy(); info["fallback"] = True
        self.u_pend = u.copy(); info["pad_pred_err"] = None; return u, info
