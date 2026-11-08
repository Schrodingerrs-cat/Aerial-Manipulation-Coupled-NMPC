"""RL engineering checks (user decision 7 Nov 2026), simulation, no training: (1) action -> correction mapping: slew limit D_RATE and bound D_MAX, ramp up and back to zero; (2) observation/action timing: the observation after each step carries the command that is applied in the
coming interval and the pending command (u_last, u_next) exactly as logged by the episode; (3) reset parity: same seed -> identical first observation, zero correction history, and independence of the first observation from the (hidden) mismatch; (4) termination semantics:
a deadline episode ends terminated (not truncated) at 2000 cycles, MAX_STEPS is not reached; (5) 'ordered' reward: failure termination adds the not-yet-flown cost.  Exits non-zero if a check fails.  Usage: am3_e12_rl_checks.py"""
import sys, os, json, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from ocrl.am3_rl import CorrectionEnv, U_SCALE, NOBS, T_MAX, MAX_STEPS, FAIL_COST_RATE, T_NORM
from ocrl.am3_nmpc import D_MAX, D_RATE
NOM = dict(id="nom", family="none", path="line", seed=5, gap0=0.06, dyz=[0.0, 0.0], mismatch={})
PAY = dict(NOM, id="pay", family="payload", mismatch=dict(payload=dict(kg=0.1, pos_hand_m=[0.0, 0.0, -0.02])))
bad = []
def check(name, ok, info=""): print(("PASS " if ok else "FAIL ") + name, info, flush=True); bad.append(name) if not ok else None
env = CorrectionEnv(seed=0, pool=[NOM], reward="ordered"); o, _ = env.reset(); ds = []
for k in range(40):
    a = np.zeros(2) if k < 10 or k >= 22 else np.array([1.0, -1.0]); o, r, te, tr, info = env.step(a); ds.append(np.array(env.ep.ctrl.d).copy())
D = np.array(ds); dd = np.abs(np.diff(D, axis=0))
check("slew limit respected", (dd <= D_RATE + 1e-9).all(), f"max per-cycle change {dd.max(0).round(4)} vs D_RATE {D_RATE}")
check("bound respected", (np.abs(D) <= D_MAX + 1e-9).all(), f"max |d| {np.abs(D).max(0).round(4)}"); check("ramps to the bound and back to zero", np.allclose(D[20], [0.5, -0.1], atol=1e-9) and np.allclose(D[-1], 0, atol=1e-9), f"d[20]={D[20].round(3)} d[-1]={D[-1].round(3)}")
print("d series (cycles 8..16):", D[8:17].round(3).tolist())
env = CorrectionEnv(seed=0, pool=[NOM], reward="ordered"); o, _ = env.reset(); ok = True; worst = 0.0
for k in range(30):
    o, r, te, tr, info = env.step(np.array([0.3, -0.3])); row = env.ep.rows[-1]; ul, un = o[42:49] * U_SCALE, o[49:56] * U_SCALE
    e1 = np.abs(ul - row["u_next"]).max(); e2 = np.abs(un - env.ep.u_pend).max(); worst = max(worst, e1, e2); ok &= e1 < 1e-3 and e2 < 1e-3
check("obs carries applied-next and pending commands", ok, f"max difference {worst:.2e} (commands in units of rotor speed / torque)")
check("obs dimension", o.shape == (NOBS,), str(o.shape))
e1 = CorrectionEnv(seed=3, pool=[NOM], reward="ordered"); e2 = CorrectionEnv(seed=3, pool=[NOM], reward="ordered"); o1, _ = e1.reset(); [e1.step(np.ones(2)) for _ in range(5)]; o1b, _ = e1.reset(); o2, _ = e2.reset()
check("reset parity (second episode == fresh env)", np.allclose(o1b, o2, atol=1e-9), f"max diff {np.abs(o1b - o2).max():.2e}"); check("correction history cleared at reset", np.allclose(o1b[56:58], 0) and np.allclose(o1b[-4:], 0) , str(o1b[56:58]))
e3 = CorrectionEnv(seed=3, pool=[PAY], reward="ordered"); o3, _ = e3.reset(); check("first observation independent of hidden mismatch", np.allclose(o3, o2, atol=1e-9), f"max diff {np.abs(o3 - o2).max():.2e}")
e4 = CorrectionEnv(seed=0, pool=[NOM], reward="ordered"); o, _ = e4.reset(); n = 0; term = trunc = False
while not (term or trunc): o, r, term, trunc, info = e4.step(np.array([0.0, 1.0])); n += 1       # constant +1 pitch moment: stalls to the 40 s deadline in the grid
check("deadline/failure is terminated, not truncated", term and not trunc and n <= MAX_STEPS, f"steps {n}, abort {e4.ep.abort}, success {info['success']}")
e5 = CorrectionEnv(seed=0, pool=[NOM], reward="ordered"); e6 = CorrectionEnv(seed=0, pool=[NOM], reward="shaped"); [x.reset() for x in (e5, e6)]; R5 = R6 = 0.0; t5 = t6 = False
while not t5: _, r, t5, _, i5 = e5.step(np.array([-1.0, 0.0])); R5 += r          # constant -1 force correction: early abort in the grid
while not t6: _, r, t6, _, i6 = e6.step(np.array([-1.0, 0.0])); R6 += r
extra = FAIL_COST_RATE * max(0.0, T_MAX - e5.ep.pl.d.time) / T_NORM
check("ordered = shaped + not-yet-flown cost on failure", abs((R6 - R5) - extra) < 1e-6 and not i5["success"], f"R_shaped {R6:.3f} R_ordered {R5:.3f} extra {extra:.3f} (abort {e5.ep.abort}, t {e5.ep.pl.d.time:.2f}s)")
print("FAILED:", bad); sys.exit(1 if bad else 0)
