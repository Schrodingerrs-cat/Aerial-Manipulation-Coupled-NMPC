"""Sensorless contact (2026-12-08, user request): no force sensor at the pen.  The wall push is estimated from the robot's own response.
VirtualForce replaces Episode.sens: the state measurement is the wrapped sensor's (same noise), the returned "force" is an estimate, so the
task state machine and every controller (observer, force loop, stiffness estimate, policy input) run on it unchanged.  The true force is still logged (rows F).

Estimate: generalized-momentum observer on the model WITHOUT the wall,  p = M nu,  r' = K (tau_ext - r),  so r -> J_C^T f_C + everything else the model lacks.
The wall part is read out by least squares on the contact direction j = J_C^T n:   F = j^T W (r - r0) / (j^T W j).
  W  = which channels are trusted: 'all' (base force, body moment, joints), 'joint' (the three arm joint torques only), 'base' (base force and moment only)
  r0 = residual in free flight (pad more than G_FREE from the wall), a slow average frozen near the wall: removes payload / thrust / steady wind.  baseline=False: r0 = 0.
kind='model': no observer at all, the predictor's contact law on the measured pad position (needs the wall position and stiffness to be right)."""
import numpy as np
from ocrl.am3_pred import AMPred3

G_FREE = 0.005          # m: farther than this from the wall the residual is known to hold no wall force
TAU_0 = 0.3             # s: averaging time of the free-flight residual
W_CH = dict(all=np.ones(9), joint=np.r_[np.zeros(6), np.ones(3)], base=np.r_[np.ones(6), np.zeros(3)])
VARIANTS = dict(mo_all=dict(ch="all"), mo_joint=dict(ch="joint"), mo_base=dict(ch="base"), mo_joint_nob=dict(ch="joint", baseline=False), mo_all_nob=dict(ch="all", baseline=False),
                mo_joint_k10=dict(ch="joint", K=10.0), mo_joint_k60=dict(ch="joint", K=60.0), model=dict(kind="model"))


class VirtualForce:
    def __init__(self, sens, ep, kind="mo", ch="joint", K=30.0, baseline=True):
        self.sens, self.ep, self.kind, self.W, self.K, self.baseline = sens, ep, kind, W_CH[ch], K, baseline; self.pr = AMPred3(); self.S = None; self.r = np.zeros(9); self.r0 = np.zeros(9); self.log = []          # sens, ep = None for estimate() alone (RL training env)

    def tau_model(self, xm, u):
        """Generalized force the wall-free model expects: rotors + joint torques (with joint damping) - velocity terms - gravity."""
        pr = self.pr; tj = np.r_[np.zeros(6), np.asarray(u[4:7]) - np.array(pr.D).ravel() * xm[16:19]]
        return np.array(pr.tau_rot_f(xm)).ravel() + tj - np.array(pr.bias_f(xm)).ravel() - np.array(pr.grav_f(xm)).ravel()

    def measure(self, x, F, t=0.0):
        xm, _ = self.sens.measure(x, F, t); ep = self.ep; task = ep.task; free = None
        u = ep.u_app if hasattr(ep, "u_app") else ep.rows[-1]["u_next"] if ep.rows else ep.u0          # the command that acted over the period that just ended (the controller's own, known)
        if hasattr(task, "x_off"):                                 # blind wall (BlindWriteTask): the controller's frame is anchored on the wall it believes in / has felt
            xm[0] -= task.x_off; self.xm_last = xm; gap = float(self.pr.contact_f(xm, np.zeros(7), np.zeros(2))[0])
            free = task.phase == "hover" or (task.anchored and task.phase == "travel")          # free air is known only at the start and, after a touch, while the pen is held back from the felt wall (never while reaching for it)
        Fh = self.estimate(xm, u, t, free); self.log.append((t, F, Fh)); return xm, Fh

    def estimate(self, xm, u, t, free=None):
        pr = self.pr; gap = float(pr.contact_f(xm, np.zeros(7), np.zeros(2))[0]); free = gap > G_FREE if free is None else free
        if self.kind == "model": return float(pr.contact_f(xm, np.zeros(7), np.zeros(2))[2])
        nu = np.r_[xm[7:13], xm[16:19]]; M = np.array(pr.M_f(xm)); pm = M @ nu; f = self.tau_model(xm, u)
        if self.S is None: self.S = dict(p0=pm, I=np.zeros(9), f=f, M=M, nu=nu, t=t)
        else:
            S = self.S; dt = t - S["t"]; S["I"] = S["I"] + (0.5 * (f + S["f"]) + self.r) * dt + (M - S["M"]) @ (0.5 * (nu + S["nu"])); S.update(f=f, M=M, nu=nu, t=t)
            self.r = self.K * (pm - S["p0"] - S["I"])
            if self.baseline and free: self.r0 = self.r0 + min(1.0, dt / TAU_0) * (self.r - self.r0)
        j = np.array(pr.JC_f(xm)[0]).T @ np.array([-1.0, 0, 0]); return float(j @ (self.W * (self.r - self.r0)) / (j @ (self.W * j)))


# ---- Blind wall (2026-12-08, user request): the wall is not where the controller thinks; it is found by touch -------------------------------------------------
from ocrl.am3_write import WriteTask
SEARCH_MAX = 0.05       # m: how far past the expected wall the pen searches before giving up
G_SEARCH = 0.003        # m: the pen stops this far before the believed wall and the belief slides forward from there.  It must not enter the wall of the controller's own model
                        # without a real wall behind it: NMPC then pushes against a force that is not there and the pen shoots forward (20 mm in 0.1 s, 4.6 N impact; found 2026-12-08)
V_SEARCH = 0.005        # m/s: search speed past the expected wall (slow: the touch is felt ~0.1 s late)


class BlindWriteTask(WriteTask):
    """WriteTask whose wall position is a belief.  x_off = believed wall shift; VirtualForce subtracts it from the measured x, so the task and the controller keep
    working in their own frame with the wall at its nominal place.  Approach reaches the believed wall without a touch -> the belief moves forward at V_SEARCH
    (the pen searches; the last G_SEARCH before any wall is always done this way).  A touch is felt -> the belief is set so that the pen sits on the surface (depth = felt force / model stiffness)."""
    trace = None         # set to a list to log every (real) advance
    vf = None            # the episode's VirtualForce (class attribute: the task is deep-copied for the horizon preview; one episode at a time per process)

    def advance(self, dt, F_meas, gap_meas, nominal=False):
        ph0 = self.phase; super().advance(dt, F_meas, gap_meas, nominal)
        if nominal: return
        if ph0 in ("approach", "recover") and self.phase in ("settle", "settle_resume"):
            depth = max(F_meas, 0.0) / self.k_wall; d = gap_meas + depth; self.x_off -= d; self.vf.xm_last[0] += d          # this cycle's measurement moves to the new frame too
            self.anchored = True; self.searched = 0.0; self.gap_settle0 = self.gap_ref = -depth; self.touches.append((self.t, self.x_off))
        elif self.phase == "approach" and self.gap_ref <= G_SEARCH:
            self.gap_ref = G_SEARCH; self.x_off += V_SEARCH * dt; self.searched += V_SEARCH * dt
            if self.searched > SEARCH_MAX: self.failed = "no contact acquired (blind search)"
        if self.trace is not None: self.trace.append((self.t, self.phase, self.i, self.gap_ref, gap_meas, self.x_off, F_meas, self.contact))


from ocrl.am3_takeoff import TakeoffWriteTask


class TakeoffBlindTask(TakeoffWriteTask, BlindWriteTask):
    """Take-off from the stand (ground, takeoff, unfold), then the blind search and writing: TakeoffWriteTask handles its own phases and passes the rest to BlindWriteTask."""


def move_wall(pl, offset):
    """Shift the simulator's wall along x.  MuJoCo keeps a bounding-volume tree of the static geoms built at compile time; with the wall moved it would still look for
    contacts at the old place (a nearer wall was felt only at the old surface: found 2026-12-08), so the tree is switched off for this plant (pairs are then tested directly)."""
    import mujoco
    pl.m.geom_pos[pl.gwall, 0] += offset; pl.m.opt.disableflags |= mujoco.mjtDisableBit.mjDSBL_MIDPHASE


def blind(ep, offset):
    """Move the real wall by `offset` (m, + = farther) without telling anyone, and make the episode's WriteTask a BlindWriteTask.  Needs ep.sens = VirtualForce."""
    t = ep.task; t.__class__ = TakeoffBlindTask if isinstance(t, TakeoffWriteTask) else BlindWriteTask; BlindWriteTask.vf = ep.sens; t.x_off, t.anchored, t.searched, t.touches, t.k_wall = 0.0, False, 0.0, [], float(ep.kin.k)
    move_wall(ep.pl, offset); ep.wall_offset = offset
