"""
The sea.

Depth-averaged shallow-water equations on the surveyed bed, with flooding
and drying, driven at the open boundary by the tide of the real sky
(astro.py) for real dates. This is the thing the harbour office's gauge
measures and the computer never sees.

Grid: 40 m. Heights in metres about mean sea level.
"""
import sys, time, math
from datetime import datetime, timedelta
import numpy as np
from numba import njit, prange
sys.path.insert(0, "src")
import astro

G = 9.81
DXM = 40.0
DT = 1.25
MANNING = 0.026
HMIN = 0.05

# The tide as it arrives from the open sea (amplitude m, phase lag g in degrees on Greenwich arguments).
OCEAN = {
    "M2": (1.75, 55.0), "S2": (0.60, 95.0), "N2": (0.35, 33.0), "K2": (0.163, 95.0),
    "K1": (0.11, 175.0), "O1": (0.12, 25.0), "P1": (0.036, 175.0), "Q1": (0.04, 335.0),
    # smaller things the open sea also carries, which the computer's columns may or may not include
    "L2": (0.05, 75.0), "NU2": (0.068, 30.0), "MU2": (0.045, 80.0),
    "M4": (0.035, 140.0), "MS4": (0.020, 190.0),
}


def load_bed():
    b = np.load("work/bathy.npz")
    h = b["h"]
    ny, nx = h.shape
    zb = h.reshape(ny // 2, 2, nx // 2, 2).mean(axis=(1, 3))
    return zb


@njit(parallel=True, cache=True, fastmath=True)
def step_chunk(zb, active, openb, eta, u, v, un, vn, bc, dt, dx, n2, gauges, rec_every, rec, rec0, vmax, track):
    ny, nx = zb.shape
    nsteps = bc.shape[0]
    for it in range(nsteps):
        e_bc = bc[it]
        for j in prange(ny):
            for i in range(nx):
                if openb[j, i]:
                    eta[j, i] = e_bc
        # ---- momentum, x faces
        for j in prange(ny):
            for i in range(1, nx):
                if not (active[j, i - 1] and active[j, i]):
                    un[j, i] = 0.0; continue
                eL = eta[j, i - 1]; eR = eta[j, i]
                zf = max(zb[j, i - 1], zb[j, i])
                hf = max(eL, eR) - zf
                if hf <= HMIN:
                    un[j, i] = 0.0; continue
                uc = u[j, i]
                vc = 0.25 * (v[j, i - 1] + v[j, i] + v[j + 1, i - 1] + v[j + 1, i])
                if uc > 0: dudx = (uc - u[j, i - 1]) / dx
                else:      dudx = (u[j, i + 1] - uc) / dx
                if vc > 0: dudy = (uc - u[j - 1, i]) / dx if j > 0 else 0.0
                else:      dudy = (u[j + 1, i] - uc) / dx if j < ny - 1 else 0.0
                adv = uc * dudx + vc * dudy
                sp = math.sqrt(uc * uc + vc * vc)
                val = (uc - dt * (G * (eR - eL) / dx + adv)) / (1.0 + dt * G * n2 * sp / hf ** 1.3333333)
                lim = 1.2 * math.sqrt(G * hf)
                if val > lim: val = lim
                elif val < -lim: val = -lim
                un[j, i] = val
        # ---- momentum, y faces
        for j in prange(1, ny):
            for i in range(nx):
                if not (active[j - 1, i] and active[j, i]):
                    vn[j, i] = 0.0; continue
                eL = eta[j - 1, i]; eR = eta[j, i]
                zf = max(zb[j - 1, i], zb[j, i])
                hf = max(eL, eR) - zf
                if hf <= HMIN:
                    vn[j, i] = 0.0; continue
                vc = v[j, i]
                uc = 0.25 * (u[j - 1, i] + u[j, i] + u[j - 1, i + 1] + u[j, i + 1])
                if vc > 0: dvdy = (vc - v[j - 1, i]) / dx
                else:      dvdy = (v[j + 1, i] - vc) / dx
                if uc > 0: dvdx = (vc - v[j, i - 1]) / dx if i > 0 else 0.0
                else:      dvdx = (v[j, i + 1] - vc) / dx if i < nx - 1 else 0.0
                adv = uc * dvdx + vc * dvdy
                sp = math.sqrt(uc * uc + vc * vc)
                val = (vc - dt * (G * (eR - eL) / dx + adv)) / (1.0 + dt * G * n2 * sp / hf ** 1.3333333)
                lim = 1.2 * math.sqrt(G * hf)
                if val > lim: val = lim
                elif val < -lim: val = -lim
                vn[j, i] = val
        # ---- continuity
        for j in prange(ny):
            for i in range(nx):
                if not active[j, i] or openb[j, i]:
                    continue
                # west face i, east face i+1, north face j, south face j+1
                q = 0.0
                a = un[j, i]
                if a != 0.0:
                    up = eta[j, i - 1] if a > 0 else eta[j, i]
                    q += a * max(0.0, up - max(zb[j, i - 1], zb[j, i]))
                a = un[j, i + 1]
                if a != 0.0:
                    up = eta[j, i] if a > 0 else eta[j, i + 1]
                    q -= a * max(0.0, up - max(zb[j, i], zb[j, i + 1]))
                a = vn[j, i]
                if a != 0.0:
                    up = eta[j - 1, i] if a > 0 else eta[j, i]
                    q += a * max(0.0, up - max(zb[j - 1, i], zb[j, i]))
                a = vn[j + 1, i]
                if a != 0.0:
                    up = eta[j, i] if a > 0 else eta[j + 1, i]
                    q -= a * max(0.0, up - max(zb[j, i], zb[j + 1, i]))
                e = eta[j, i] + dt * q / dx
                if e < zb[j, i]: e = zb[j, i]
                eta[j, i] = e
        for j in prange(ny):
            for i in range(nx + 1):
                u[j, i] = un[j, i]
        for j in prange(ny + 1):
            for i in range(nx):
                v[j, i] = vn[j, i]
        if track:
            for j in prange(ny):
                for i in range(nx):
                    if active[j, i]:
                        uu = 0.5 * (u[j, i] + u[j, i + 1]); vv = 0.5 * (v[j, i] + v[j + 1, i])
                        s = uu * uu + vv * vv
                        if s > vmax[j, i]: vmax[j, i] = s
        if (rec0 + it) % rec_every == 0:
            k = (rec0 + it) // rec_every
            for g in range(gauges.shape[0]):
                rec[k, g] = eta[gauges[g, 0], gauges[g, 1]]


class Sea:
    def __init__(self, epoch, ocean=OCEAN):
        self.epoch = epoch
        self.zb = load_bed()
        ny, nx = self.zb.shape
        self.active = self.zb < 3.6
        ob = np.zeros((ny, nx), np.bool_)
        ob[:, -1] = self.zb[:, -1] < -5; ob[0, :] = self.zb[0, :] < -5; ob[-1, :] = self.zb[-1, :] < -5
        self.openb = ob
        self.eta = np.maximum(self.zb, 0.0); self.eta[~self.active] = self.zb[~self.active]
        self.u = np.zeros((ny, nx + 1)); self.v = np.zeros((ny + 1, nx))
        self.un = np.zeros_like(self.u); self.vn = np.zeros_like(self.v)
        self.vmax = np.zeros((ny, nx))
        self.ocean = ocean
        self.step = 0
        self.weather = None          # (hours, metres): the part of the sea the sky does not explain

    def set_weather(self, hours, seed, sd=0.07, tau=40.0):
        """Slow random set-up and set-down of the whole sea by wind and pressure."""
        rng = np.random.default_rng(seed)
        n = int(hours) + 2
        a = math.exp(-1.0 / tau)
        w = np.zeros(n); e = rng.standard_normal(n) * sd * math.sqrt(1 - a * a)
        w[0] = rng.standard_normal() * sd
        for k in range(1, n): w[k] = a * w[k - 1] + e[k]
        self.weather = (np.arange(n, dtype=float), w)

    def boundary(self, t_hours):
        # nodal factors are taken at the instant, a month at a time is plenty
        e = astro.synth(self.ocean, self.epoch, t_hours)
        if self.weather is not None:
            e = e + np.interp(t_hours, self.weather[0], self.weather[1])
        return e

    def run(self, hours, gauges, rec_every=48, chunk=960, snap=None, track_from=None, quiet=False):
        """Run; return (t_hours, record[n, ngauges]). snap = (t0, t1, every_hours, list) collects fields."""
        nsteps = int(round(hours * 3600 / DT))
        g = np.array(gauges, dtype=np.int64)
        nrec = nsteps // rec_every + 1
        rec = np.zeros((nrec, len(gauges)))
        t0 = time.time(); next_snap = snap[0] if snap else None
        mid = hours / 2
        done = 0
        while done < nsteps:
            n = min(chunk, nsteps - done)
            th = (self.step + np.arange(n)) * DT / 3600.0
            bc = self.boundary(th)
            ramp = np.clip(th / 12.0, 0, 1)
            bc = bc * ramp
            track = track_from is not None and track_from[0] <= th[0] < track_from[1]
            step_chunk(self.zb, self.active, self.openb, self.eta, self.u, self.v, self.un, self.vn, bc,
                       DT, DXM, MANNING ** 2, g, rec_every, rec, done, self.vmax, track)
            done += n; self.step += n
            tnow = self.step * DT / 3600.0
            if snap and next_snap is not None and tnow >= next_snap and tnow <= snap[1] + 1e-6:
                uc = 0.5 * (self.u[:, :-1] + self.u[:, 1:]); vc = 0.5 * (self.v[:-1, :] + self.v[1:, :])
                snap[3].append((tnow, self.eta.astype(np.float32).copy(), uc.astype(np.float32), vc.astype(np.float32)))
                next_snap += snap[2]
            if not quiet and (done // chunk) % 200 == 0:
                print(f"  t = {tnow / 24:6.2f} d   {time.time() - t0:6.0f} s   eta range {self.eta[self.active].min():.2f}..{self.eta[self.active].max():.2f}", flush=True)
        t = np.arange(nrec) * rec_every * DT / 3600.0 + (self.step - nsteps) * DT / 3600.0
        return t, rec


# gauge positions on the 40 m grid: (row, col)
GAUGES = {
    "sill":   (112, 193),    # the harbour, by the town
    "roads":  (118, 262),    # the anchorage outside the bar
    "throat": (116, 170),
    "basin":  (150, 118),    # far up the basin channel
    "sea":    (120, 310),
}

if __name__ == "__main__":
    zb = load_bed()
    for k, (j, i) in GAUGES.items():
        print(k, (j, i), "bed", round(zb[j, i], 2))
    sea = Sea(datetime(1893, 11, 1))
    snaps = []
    t0 = time.time()
    t, rec = sea.run(30.0, list(GAUGES.values()), snap=(12.0, 30.0, 1.0, snaps))
    print("30 h in", time.time() - t0, "s")
    np.savez_compressed("work/test-run.npz", t=t, rec=rec)
    # a quick look: surface at a few instants
    from PIL import Image
    for (tn, eta, uc, vc) in snaps[::3]:
        d = eta - zb
        img = np.zeros(zb.shape + (3,)); img[:] = (0.85, 0.82, 0.75)
        wet = (d > 0.06) & (zb < 3.6)
        sp = np.hypot(uc, vc)
        img[wet] = np.stack([0.3 + 0.7 * np.clip(sp / 1.5, 0, 1), 0.55 + 0.2 * np.clip(sp / 1.5, 0, 1), 0.85 - 0.5 * np.clip(sp / 1.5, 0, 1)], -1)[wet]
        img[(zb < 2.6) & ~wet] = (0.75, 0.68, 0.5)
        Image.fromarray((img * 255).astype(np.uint8)).resize((640, 480)).save(f"work/test-{tn:05.1f}.png")
    i0 = np.searchsorted(t, 12)
    for g, name in enumerate(GAUGES):
        print(f"{name:7s} min {rec[i0:, g].min():6.2f} max {rec[i0:, g].max():6.2f}")
    print("max speed anywhere m/s", max(np.hypot(s[2], s[3]).max() for s in snaps))
