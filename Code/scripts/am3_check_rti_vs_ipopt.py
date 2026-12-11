"""How far is one real-time-iteration step from the converged optimum?  Runs controller N closed loop (acados SQP-RTI, exactly as in the gate) and, on every `--every`-th cycle, solves the SAME problem
(same measured state, pending command, stage parameters and warm start) with IPOPT to convergence.  The IPOPT result never reaches the plant.  Both plans are scored with one common cost: the first-input sequence is rolled
out through the predictor and charged the residual cost plus the optimal slack penalty, so the numbers are comparable.  Also scores the unsolved warm start (previous plan shifted by one stage) as the "no solve" reference.
Usage: am3_check_rti_vs_ipopt.py TAG [PATH=line] [--every 10] [--tmax 40] [--seed 0]  ->  results/am3_rti_vs_ipopt/TAG/{samples.json,summary.json}"""
import sys, os, json, argparse, numpy as np, casadi as ca
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, ".."))
from ocrl.am3_ctrl_n import NMPC
from ocrl.am3_episode import Episode, initial_state
from ocrl.am3_nmpc import IpoptNMPC, RHO

def plan_cost(form, x0, u_prev, P, U):
    """Cost of an input sequence U (7 x N): roll out the model from x0, residual cost + RHO*(s^2+s) with the smallest feasible slack s = max(h, 0)."""
    x, cost = np.asarray(x0, float), 0.0
    for j in range(form.N + 1):
        if j < form.N:
            r = np.array(form.res(x, U[:, j], u_prev if j == 0 else U[:, j - 1], P[:, j])).ravel()
        else:
            r = np.array(form.res_e(x, P[:, j])).ravel()
        s = np.maximum(np.array(form.hcon(x, P[:, j])).ravel(), 0.0); cost += float(r @ r + RHO * (s @ s + s.sum()))
        if j < form.N: x = np.array(form.step_d(x, U[:, j], P[11:13, j])).ravel()
    return cost

class Probe(NMPC):
    def __init__(self, every):
        super().__init__(); self.ip = IpoptNMPC(self.form); self.every, self.k, self.samples = every, 0, []
    def compute(self, t, xm, Fm, task):
        form, N = self.form, self.N; xh = np.array(form.step(xm, self.u_pend)).ravel(); P = self.params(task); Xg = self.Xg.copy(); Xg[:, 0] = xh; Ug, up = self.Ug.copy(), self.u_pend.copy()
        phase = task.horizon(N + 1, self.h)[1]["phase"]; sample = self.k % self.every == 0; self.k += 1
        if sample: ip = self.ip.solve(xh, up, P, Xg, Ug)                                  # converged reference from the identical starting point
        u, info = super().compute(t, xm, Fm, task)
        if sample and ip["ok"] and info["ok"]:
            U_rti = np.c_[u, self.Ug[:, :N - 1]]                                          # acados plan: applied input + the shifted rest stored by NMPC.compute
            J_ip, J_rti, J_warm = (plan_cost(form, xh, up, P, Uu) for Uu in (ip["U"], U_rti, Ug))
            self.samples.append(dict(t=float(t), phase=phase, J_ipopt=J_ip, J_rti=J_rti, J_warm=J_warm, ipopt_status=ip["status"], ipopt_iters=ip["iters"], ipopt_s=ip["solve_s"], rti_s=info["solve_s"],
                                     du_rotor_max=float(np.abs(u[:4] - ip["U"][:4, 0]).max()), du_torque_max=float(np.abs(u[4:] - ip["U"][4:, 0]).max())))
        return u, info

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("tag"); ap.add_argument("path", nargs="?", default="line"); ap.add_argument("--every", type=int, default=10); ap.add_argument("--tmax", type=float, default=40.0); ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(); c = Probe(a.every); ep = Episode(c, a.path, seed=a.seed, T_max=a.tmax, x0=initial_state(0.06, (0.0, 1.04)), wall_limit_s=1e6); ep.run(); S = c.samples
    out = os.path.join(HERE, "..", "results", "am3_rti_vs_ipopt", a.tag); os.makedirs(out, exist_ok=True); json.dump(S, open(os.path.join(out, "samples.json"), "w"), indent=0)
    q = lambda v, p: float(np.percentile(v, p)); summ = dict(command=" ".join(sys.argv), n_samples=len(S), episode_abort=str(getattr(ep, "abort", None)))
    for name, sel in [("all", S)] + [(ph, [s for s in S if s["phase"] == ph]) for ph in sorted({s["phase"] for s in S})]:
        if not sel: continue
        gap = np.array([(s["J_rti"] - s["J_ipopt"]) / max(abs(s["J_ipopt"]), 1.0) for s in sel]); wg = np.array([(s["J_warm"] - s["J_ipopt"]) / max(abs(s["J_ipopt"]), 1.0) for s in sel])
        summ[name] = dict(n=len(sel), rti_gap_rel=dict(median=q(gap, 50), p90=q(gap, 90), max=float(gap.max())), warm_gap_rel=dict(median=q(wg, 50), p90=q(wg, 90), max=float(wg.max())),
                          du_rotor_max_rad_s=dict(median=q([s["du_rotor_max"] for s in sel], 50), p90=q([s["du_rotor_max"] for s in sel], 90), max=max(s["du_rotor_max"] for s in sel)),
                          du_torque_max_Nm=dict(median=q([s["du_torque_max"] for s in sel], 50), p90=q([s["du_torque_max"] for s in sel], 90), max=max(s["du_torque_max"] for s in sel)),
                          ipopt_s_median=q([s["ipopt_s"] for s in sel], 50), rti_s_median=q([s["rti_s"] for s in sel], 50))
    json.dump(summ, open(os.path.join(out, "summary.json"), "w"), indent=1); print(json.dumps(summ, indent=1))
