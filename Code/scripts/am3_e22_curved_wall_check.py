"""Geometry check of the curved-wall plant (am3_plant.apply_mismatch wall_radius_m): for R and lateral pad position y, place the pad centre so that the analytic signed gap to the cylinder is -1 mm (indentation) and compare with MuJoCo:
distance between the pad and wall geoms, existence and direction of the pad-wall contact, contact normal against the analytic normal (from the cylinder axis to the pad centre).  Pass if |gap error| < 0.05 mm and the normal error < 0.5 deg.  Usage: am3_e22_curved_wall_check.py"""
import sys, os, numpy as np, mujoco
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from ocrl.am3_plant import AMPlant3, WALL_X, R_PAD
from ocrl.am3_pred import AMPred3
from ocrl.am3_ref import Equilibrium
from ocrl.am3_task import BASE
eq = Equilibrium(AMPred3(), BASE); bad = 0
print("R[m]  y[cm]  analytic_gap[mm]  mujoco_gap[mm]  err[mm]  contact  normal_angle_analytic[deg]  normal_angle_mujoco[deg]  err[deg]")
for R in (2.0, 1.0, 0.5, 0.3):
    for y in (0.0, 0.04, 0.08):
        xc = WALL_X + R; xt = xc - np.sqrt((R + R_PAD - 0.001) ** 2 - y ** 2); e = eq.solve([xt, y, 1.04], [0.0, 0.0, 0.0]); pl = AMPlant3(); pl.apply_mismatch(dict(wall_radius_m=R)); pl.set_state(e["x"]); m, d = pl.m, pl.d; mujoco.mj_forward(m, d)
        pad = pl.pad_pos(); rho = np.hypot(pad[0] - xc, pad[1] - 0.0); gap_a = rho - R - R_PAD; fromto = np.zeros(6); dist = mujoco.mj_geomDistance(m, d, pl.gpad, pl.gwall, 1.0, fromto)
        v = fromto[3:] - fromto[:3]; v = (v / np.linalg.norm(v)) * (-1.0 if dist < 0 else 1.0) if np.linalg.norm(v) > 1e-12 else np.zeros(3); n_a = np.array([xc - pad[0], -pad[1], 0.0]); n_a /= np.linalg.norm(n_a)          # unit normal from the pad towards the wall
        cont = [(m.geom(c.geom1).name, m.geom(c.geom2).name) for c in d.contact[:d.ncon] if {c.geom1, c.geom2} & {pl.gpad}]; cont = any(set(c) == {"pad", "wall"} for c in cont)
        ang_a = np.degrees(np.arctan2(n_a[1], n_a[0])); ang_m = np.degrees(np.arctan2(v[1], v[0])); err_g = 1e3 * (dist - gap_a); err_n = abs(ang_m - ang_a)
        ok = abs(err_g) < 0.05 and err_n < 0.5 and cont; bad += not ok
        print(f"{R:4.1f}  {100 * y:5.1f}  {1e3 * gap_a:+9.3f}  {1e3 * dist:+9.3f}  {err_g:+7.3f}  {str(cont):7s}  {ang_a:+8.2f}  {ang_m:+8.2f}  {err_n:6.2f}  {'OK' if ok else 'CHECK'}")
print("checks failing:", bad); sys.exit(1 if bad else 0)
