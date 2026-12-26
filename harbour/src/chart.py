"""
Engrave the chart.

Everything drawn here is taken from the surveyed surface (work/bathy.npz),
the sea model's streams (work/run-record.npz) and the tidal constants
found from the gauge (work/constants.json). Nothing is sketched.
"""
import sys, os, json, math
import numpy as np
from scipy import ndimage as ndi
sys.path.insert(0, "src")
from geom import *

rng = np.random.default_rng(1893)
FONTS = os.path.abspath("fonts")

# tidal levels, metres about mean sea level (replaced by the analysis when it exists)
LEV = dict(CD=-2.35, MHWS=2.35, MHWN=1.15)
if os.path.exists("work/levels.json"):
    LEV.update(json.load(open("work/levels.json")))
CD, MHWS = LEV["CD"], LEV["MHWS"]

h, hf, B = load_surface()
inside, outside, reach = B["inside"], B["outside"], B["reach"]
A = B["A"]
water = h < MHWS
dland = ndi.distance_transform_edt(~water) * CELL        # metres from the high-water line, on land
dwater = ndi.distance_transform_edt(water) * CELL        # metres from the shore, on water
gyf, gxf = np.gradient(hf, CELL / UP)                    # slope components (m per m), refined grid

# rock: around the four dangers, and where an exposed foreshore is steep
DANGERS = {"carr": (521, 196), "sunk": (528, 203), "girdle": (506, 312), "skate": (549, 268)}
_yy, _xx = np.mgrid[0:h.shape[0], 0:h.shape[1]]
ROCK = np.zeros(h.shape)
for _n, (_cx, _cy) in DANGERS.items():
    ROCK[np.hypot(_xx - _cx, _yy - _cy) < 7.5] = 1.0
_gy, _gx = np.gradient(h, CELL)
_steep = ndi.gaussian_filter(np.hypot(_gx, _gy), 1.0)
ROCK[(outside) & (h > CD - 1.0) & (h < MHWS) & (_steep > 0.085)] = 1.0
ROCK = ndi.gaussian_filter(ROCK, 0.7)

layers = {}          # name -> list of svg fragments


def add(layer, frag):
    layers.setdefault(layer, []).append(frag)


def P(points, cls, close=False, extra=""):
    return f'<path class="{cls}" d="{path_d(points, close)}" {extra}/>'


def sample_f(field_f, x, y, order=1):
    scalar = np.ndim(x) == 0
    x = np.atleast_1d(np.asarray(x, float)); y = np.atleast_1d(np.asarray(y, float))
    i = (x / S + X0 + 0.5) * UP - 0.5; j = (y / S + Y0 + 0.5) * UP - 0.5
    out = ndi.map_coordinates(field_f, [j, i], order=order, mode="nearest")
    return float(out[0]) if scalar else out


# ------------------------------------------------------------------ coast and depth lines
def smooth_lines(level, n=1, tol=0.3, minlen=6.0):
    out = []
    for l in clip_lines(contours(hf, level), 40):
        if length(l) < minlen: continue
        out.append(simplify(chaikin(l, n), tol))
    return out


coast = smooth_lines(MHWS)
lowwater = smooth_lines(CD)
for l in coast: add("coast", P(l, "coast"))
for l in lowwater: add("lw", P(l, "lw"))
FATHOM_LINES = {1: "f1", 3: "f3", 5: "f5", 10: "f10"}
for fm, cls in FATHOM_LINES.items():
    for l in smooth_lines(CD - fm * FM, n=2, tol=0.4, minlen=30):
        add("fathom", P(l, cls))


# ------------------------------------------------------------------ hachures
def hachures(dz=5.0, spacing=4.4):
    widths = {}
    zmax = hf.max()
    lev = MHWS + dz
    nstroke = 0
    while lev < zmax:
        for l in clip_lines(contours(hf, lev), 30):
            if length(l) < 8: continue
            pts, tan = resample(l, spacing)
            if len(pts) == 0: continue
            pts = pts + tan * rng.uniform(-1.2, 1.2, (len(pts), 1))
            # fade inland
            dl = sample(dland, pts[:, 0], pts[:, 1])
            keep = rng.uniform(0, 1, len(pts)) < np.clip((3400.0 - dl) / 1500.0, 0, 1)
            tx, ty = to_sheet(363.0, 219.5)              # the town: the engraver leaves the ground clear
            keep &= ((pts[:, 0] - tx) / 125.0) ** 2 + ((pts[:, 1] - ty) / 62.0) ** 2 > 1.0
            pts = pts[keep]
            if len(pts) == 0: continue
            n = len(pts)
            pos = pts.copy()
            trail = [pos.copy()]
            alive = np.ones(n, bool)
            hz = np.full(n, lev)
            for k in range(60):
                gx = sample_f(gxf, pos[:, 0], pos[:, 1]); gy = sample_f(gyf, pos[:, 0], pos[:, 1])
                g = np.hypot(gx, gy)
                d = -np.stack([gx, gy], 1) / np.maximum(g, 1e-6)[:, None]
                step = 1.6
                newpos = pos + d * step * alive[:, None]
                hz = sample_f(hf, newpos[:, 0], newpos[:, 1])
                alive &= (hz > lev - dz * 0.86) & (g > 0.012)
                pos = np.where(alive[:, None], newpos, pos)
                trail.append(pos.copy())
                if not alive.any(): break
            trail = np.array(trail)                      # (steps, n, 2)
            # each stroke: from a little below the contour to where it stopped
            strokes = []
            for i in range(n):
                tr = trail[:, i, :]
                m = np.any(np.diff(tr, axis=0) != 0, axis=1)
                L = int(m.sum())
                if L < 3 or L >= 59: continue             # too short, or never got down: flat ground
                strokes.append(tr[1:L + 1])
            if not strokes: continue
            mids = np.array([t[len(t) // 2] for t in strokes])
            gxm = sample_f(gxf, mids[:, 0], mids[:, 1]); gym = sample_f(gyf, mids[:, 0], mids[:, 1])
            for tr, gx, gy in zip(strokes, gxm, gym):
                slope = math.hypot(gx, gy)
                if slope < 0.045: continue
                # light from the north-west: slopes facing south-east are drawn heavier
                facing = (-gx * 0.7071 + -gy * 0.7071) / max(slope, 1e-6)     # +1: the slope falls toward the NW
                wdt = (0.34 + 3.6 * min(slope, 0.6)) * (1.0 - 0.38 * facing)
                wdt = min(max(wdt, 0.3), 2.6)
                key = round(wdt * 5) / 5
                pts2 = np.vstack([tr[::2], tr[-1:]])
                widths.setdefault(key, []).append("M" + " ".join(f"{x:.1f},{y:.1f}" for x, y in pts2))
                nstroke += 1
        lev += dz
    for wdt, ds in sorted(widths.items()):
        add("hachure", f'<path class="hach" stroke-width="{wdt:.2f}" d="{"".join(ds)}"/>')
    return nstroke


# ------------------------------------------------------------------ foreshore
def foreshore():
    """Sand is dotted, mud is ruled with short strokes, saltings are tufted."""
    xs = np.arange(0, W, 1.0); ys = np.arange(0, H, 1.0)
    # sand: outside the throat (bay, bar, reach)
    def jitter_grid(dx, dy, brick=False):
        gx, gy = np.meshgrid(np.arange(dx / 2, W, dx), np.arange(dy / 2, H, dy))
        if brick: gx = gx + (np.arange(gx.shape[0])[:, None] % 2) * dx / 2
        gx = gx + rng.uniform(-dx * 0.38, dx * 0.38, gx.shape); gy = gy + rng.uniform(-dy * 0.38, dy * 0.38, gy.shape)
        return gx.ravel(), gy.ravel()
    seaside = (outside | reach).astype(float)
    # rock: the dangers, and steep exposed foreshore
    x, y = jitter_grid(9.0, 9.0)
    hh = sample_f(hf, x, y)
    isrock = (sample(ROCK, x, y) > 0.5)
    m = (hh > CD - 0.6) & (hh < MHWS - 0.1) & isrock
    d = []
    for a, b in zip(x[m], y[m]):
        t = rng.uniform(0, math.pi); L = rng.uniform(3.2, 5.5)
        d.append(f"M{a - L * math.cos(t):.1f},{b - L * math.sin(t):.1f}l{2 * L * math.cos(t):.1f},{2 * L * math.sin(t):.1f}")
        if rng.uniform() < 0.5:
            t += math.pi / 2 + rng.uniform(-0.4, 0.4); L *= 0.7
            d.append(f"M{a - L * math.cos(t):.1f},{b - L * math.sin(t):.1f}l{2 * L * math.cos(t):.1f},{2 * L * math.sin(t):.1f}")
    add("sand", '<path class="rock" d="' + "".join(d) + '"/>')
    # sand
    x, y = jitter_grid(6.5, 6.5)
    hh = sample_f(hf, x, y); zone = (sample(seaside, x, y) > 0.5) & (sample(ROCK, x, y) < 0.5)
    m = (hh > CD) & (hh < MHWS - 0.15) & zone
    add("sand", '<path class="sand" d="' + "".join(f"M{a:.1f},{b:.1f}h0" for a, b in zip(x[m], y[m])) + '"/>')
    # a thinner dotting on the shoals inside the one-fathom line, as the old charts have it
    x, y = jitter_grid(11, 11)
    hh = sample_f(hf, x, y); zone = (sample(seaside, x, y) > 0.5) & (sample(ROCK, x, y) < 0.5)
    m = (hh <= CD) & (hh > CD - FM) & zone
    add("sand", '<path class="sand2" d="' + "".join(f"M{a:.1f},{b:.1f}h0" for a, b in zip(x[m], y[m])) + '"/>')
    # mud
    x, y = jitter_grid(17, 8.5, brick=True)
    hh = sample_f(hf, x, y); zone = sample(inside.astype(float), x, y) > 0.5
    m = (hh > CD) & (hh < 1.25) & zone
    ln = rng.uniform(6, 11, m.sum())
    add("mud", '<path class="mud" d="' + "".join(f"M{a - l / 2:.1f},{b:.1f}h{l:.1f}" for a, b, l in zip(x[m], y[m], ln)) + '"/>')
    # saltings
    x, y = jitter_grid(22, 15, brick=True)
    hh = sample_f(hf, x, y); zone = sample(inside.astype(float), x, y) > 0.5
    m = (hh >= 1.25) & (hh < MHWS + 0.25) & zone
    d = []
    for a, b in zip(x[m], y[m]):
        d.append(f"M{a - 5:.1f},{b:.1f}h10M{a - 3:.1f},{b:.1f}l-1.5,-4.5M{a:.1f},{b:.1f}v-5.5M{a + 3:.1f},{b:.1f}l1.5,-4.5")
    add("mud", '<path class="marsh" d="' + "".join(d) + '"/>')



# ------------------------------------------------------------------ rivers
LAND = np.load("work/land-2.npz")
RCV = LAND["rcv"]


def rivers(thresh=1.6e6):
    ny, nx = h.shape
    onland = (h >= MHWS - 0.3)
    is_r = (onland & (A > thresh)).ravel()
    idx = np.flatnonzero(is_r)
    has_up = np.zeros(ny * nx, bool)
    for i in idx:
        r_ = RCV[i]
        if r_ != i and is_r[r_]: has_up[r_] = True
    heads = [i for i in idx if not has_up[i]]
    paths = []
    for hd in heads:
        p = [hd]; i = hd
        while True:
            r_ = RCV[i]
            if r_ == i: break
            p.append(r_)
            if not is_r[r_]: break
            i = r_
        paths.append(p)
    paths.sort(key=len, reverse=True)
    seen = np.zeros(ny * nx, bool)
    Af = A.ravel()
    out = []
    for p in paths:
        cut = len(p)
        for k, i in enumerate(p):
            if seen[i]: cut = k + 1; break
        p = p[:cut]
        for i in p: seen[i] = True
        if len(p) < 5: continue
        xy = np.array([(i % nx, i // nx) for i in p], float)
        sm = np.stack([ndi.gaussian_filter1d(xy[:, 0], 2.2, mode="nearest"), ndi.gaussian_filter1d(xy[:, 1], 2.2, mode="nearest")], 1)
        sm[-1] = xy[-1]
        X, Y = to_sheet(sm[:, 0], sm[:, 1])
        pts = np.stack([X, Y], 1)
        a_mean = float(np.mean(Af[p]))
        wdt = 0.7 + 1.5 * min(1.0, math.sqrt(a_mean / 6e7))
        out.append((pts, wdt, a_mean))
        add("river", f'<path class="river" stroke-width="{wdt:.2f}" d="{path_d(simplify(pts, 0.3))}"/>')
    return out


# ------------------------------------------------------------------ roads and the railway: least effort over the ground
from numba import njit
import heapq


@njit(cache=True)
def least_cost(cost_base, slope_x, slope_y, grade, sj, si, tj, ti):
    ny, nx = cost_base.shape
    D = np.full((ny, nx), np.inf); prev = np.full((ny, nx), -1, np.int64)
    heap = [(0.0, sj * nx + si)]; D[sj, si] = 0.0
    while len(heap) > 0:
        d, idx = heapq.heappop(heap)
        j = idx // nx; i = idx % nx
        if j == tj and i == ti: break
        if d > D[j, i]: continue
        for dj in (-1, 0, 1):
            for di in (-1, 0, 1):
                if dj == 0 and di == 0: continue
                jj = j + dj; ii = i + di
                if jj < 0 or jj >= ny or ii < 0 or ii >= nx: continue
                if not np.isfinite(cost_base[jj, ii]): continue
                L = 1.4142135 if (dj != 0 and di != 0) else 1.0
                # gradient along the direction of travel
                g = abs(slope_x[jj, ii] * di + slope_y[jj, ii] * dj) / L
                c = L * (cost_base[jj, ii] + (g / grade) ** 2)
                nd = d + c
                if nd < D[jj, ii]:
                    D[jj, ii] = nd; prev[jj, ii] = idx
                    heapq.heappush(heap, (nd, jj * nx + ii))
    path = [tj * nx + ti]
    while prev[path[-1] // nx, path[-1] % nx] >= 0:
        path.append(prev[path[-1] // nx, path[-1] % nx])
    return path


gy0, gx0 = np.gradient(ndi.gaussian_filter(h, 1.5), CELL)


def route(src, dst, grade, shore_love=0.0):
    base = np.where(h > MHWS + 0.6, 1.0, np.inf)
    base = base + shore_love * np.clip(dland / 600.0, 0, 2)       # roads like the shore; hills cost extra anyway
    p = least_cost(base, gx0, gy0, grade, src[1], src[0], dst[1], dst[0])
    nx = h.shape[1]
    xy = np.array([(i % nx, i // nx) for i in p[::-1]], float)
    sm = np.stack([ndi.gaussian_filter1d(xy[:, 0], 3.0, mode="nearest"), ndi.gaussian_filter1d(xy[:, 1], 3.0, mode="nearest")], 1)
    sm[0] = xy[0]; sm[-1] = xy[-1]
    X, Y = to_sheet(sm[:, 0], sm[:, 1])
    return np.stack([X, Y], 1)


ROUTES = {}


def culture():
    # the railway comes down the northern valley and round the basin shore to the town
    rail = route((232, 44), (353, 219), grade=0.022, shore_love=0.15)
    ROUTES["rail"] = rail
    add("works", P(simplify(rail, 0.4), "rail"))
    pts, tan = resample(rail, 15)
    d = "".join(f"M{p[0] - t[1] * 3.4:.1f},{p[1] + t[0] * 3.4:.1f}L{p[0] + t[1] * 3.4:.1f},{p[1] - t[0] * 3.4:.1f}" for p, t in zip(pts, tan))
    add("works", f'<path class="railtie" d="{d}"/>')
    # roads
    for name, (a_, b_, g_) in {"west": ((123, 208), (352, 221), 0.07), "ferry_s": ((340, 248), (404, 438), 0.08),
                               "ness": ((372, 219), (476, 166), 0.08), "north": ((372, 219), (420, 42), 0.08)}.items():
        r_ = route(a_, b_, grade=g_, shore_love=0.1)
        ROUTES[name] = r_
        add("works", P(simplify(r_, 0.4), "road_case")); add("works2", P(simplify(r_, 0.4), "road_fill"))

    # ---- the town: rows of houses stepping up from the quay
    def row(x0, x1, yshore, back, seed):
        r = np.random.default_rng(seed)
        x = x0
        out = []
        while x < x1:
            L = r.uniform(0.7, 1.9); dpt = r.uniform(0.38, 0.55)
            if r.uniform() < 0.86 and h[int(yshore(x) - back), int(x)] > MHWS + 0.8:
                X, Y = to_sheet(x, yshore(x) - back)
                ang = math.degrees(math.atan2(yshore(x + L) - yshore(x), L))
                out.append(f'<rect x="{X:.1f}" y="{Y:.1f}" width="{L * S:.1f}" height="{dpt * S:.1f}" transform="rotate({ang:.1f} {X:.1f} {Y:.1f})"/>')
            x += L + r.uniform(0.12, 0.5)
        return out
    def north_shore(x):
        # the high-water line on the north side of the reach, read off the survey
        col = h[200:232, int(round(x))]
        k = np.argmax(col < MHWS)
        return 200 + k - 0.5
    blocks = []
    for back, x0, x1, sd in ((1.1, 350.5, 373.5, 1), (2.2, 351, 374, 2), (3.4, 353, 372.5, 3), (4.6, 356, 371, 4), (5.9, 359, 369, 5)):
        blocks += row(x0, x1, north_shore, back, sd)
    # the far side of the ferry: a handful of houses
    def south_point(x):
        col = h[240:262, int(round(x))]
        k = np.argmax(col >= MHWS)
        return 240 + k + 0.5
    blocks += row(343.2, 349.0, lambda x: south_point(x) + 2.0, 0.0, 9)
    add("works", '<g class="house">' + "".join(blocks) + "</g>")

    # ---- quay, pier and dock
    q = np.array([to_sheet(x, north_shore(x) + 0.25) for x in np.arange(351.0, 374.1, 0.5)])
    add("works", P(q, "quay"))
    pier = np.array([to_sheet(363.3, 224.3), to_sheet(365.6, 230.6), to_sheet(368.4, 231.4)])
    add("works", P(pier, "pier"))
    dx0, dy0 = to_sheet(354.3, 223.0); dx1, dy1 = to_sheet(361.2, 226.4)
    add("works", f'<rect class="dock" x="{dx0:.1f}" y="{dy0:.1f}" width="{dx1 - dx0:.1f}" height="{dy1 - dy0:.1f}"/>')
    ex, ey = to_sheet(357.6, 226.4)
    add("works", f'<path class="dockgap" d="M{ex - 6:.1f},{ey:.1f}h12"/><path class="sill" d="M{ex - 6:.1f},{ey + 1.5:.1f}h12"/>')
    kx, ky = to_sheet(367.2, 213.6)
    add("marks", f'<path class="sym" d="M{kx:.1f},{ky - 11:.1f}v22M{kx - 7:.1f},{ky - 4:.1f}h14"/><circle class="symf" cx="{kx:.1f}" cy="{ky + 11:.1f}" r="2.6"/>')
    # the ferry
    fa = to_sheet(341.0, 223.4); fb = to_sheet(343.4, 245.6)
    add("works", f'<path class="ferry" d="M{fa[0]:.1f},{fa[1]:.1f}L{fb[0]:.1f},{fb[1]:.1f}"/>')


def light_symbol(x, y, big=True):
    r = 5.2 if big else 4.0
    star = []
    for k in range(10):
        a = math.pi * k / 5 - math.pi / 2
        rr = r * (1.9 if k % 2 == 0 else 0.8)
        star.append(f"{x + rr * math.cos(a):.1f},{y + rr * math.sin(a):.1f}")
    flare = f'<path class="flare" d="M{x:.1f},{y:.1f}l{30 if big else 22},-{9 if big else 7}a{11 if big else 8},{11 if big else 8} 0 0 1 0,{18 if big else 14}Z" transform="rotate(20 {x:.1f} {y:.1f})"/>'
    return flare + f'<polygon class="symf" points="{" ".join(star)}"/>'


def beacon(x, y, top="tri"):
    s_ = f'<path class="sym" d="M{x:.1f},{y:.1f}v-17M{x - 5:.1f},{y:.1f}h10"/>'
    if top == "tri":
        s_ += f'<path class="symf" d="M{x - 5.5:.1f},{y - 17:.1f}h11l-5.5,-10Z"/>'
    elif top == "ball":
        s_ += f'<circle class="symf" cx="{x:.1f}" cy="{y - 21:.1f}" r="4.5"/>'
    elif top == "cage":
        s_ += f'<rect class="symw" x="{x - 4.5:.1f}" y="{y - 26:.1f}" width="9" height="9"/>'
    return s_


def buoy(x, y, kind="can", fill="symf"):
    if kind == "can":
        return f'<path class="{fill}" d="M{x - 5:.1f},{y:.1f}l2,-11h8l2,11Z" transform="rotate(14 {x:.1f} {y:.1f})"/><circle class="symw" cx="{x + 1:.1f}" cy="{y + 2.5:.1f}" r="2.3"/>'
    return f'<path class="{fill}" d="M{x - 6:.1f},{y:.1f}l6.5,-14l6.5,14Z" transform="rotate(14 {x:.1f} {y:.1f})"/><circle class="symw" cx="{x + 1:.1f}" cy="{y + 2.5:.1f}" r="2.3"/>'


def anchor(x, y, sc=1.0):
    return (f'<g transform="translate({x:.1f},{y:.1f}) scale({sc})"><path class="sym2" d="M0,-17v32M-8,-10h16M-13,5c0,8 6,11 13,11c7,0 13,-3 13,-11M-13,5l-2.5,5M-13,5l4.5,3.5M13,5l2.5,5M13,5l-4.5,3.5"/>'
            f'<circle class="symw" cx="0" cy="-20" r="3.2"/></g>')


FAIRWAY_T = 261.0      # true bearing of the leading line, steering in


def marks():
    # Carlin Ness light
    x, y = to_sheet(478.0, 165.0); add("marks", light_symbol(x, y))
    # pier-head light
    x, y = to_sheet(368.4, 231.4); add("marks", light_symbol(x, y, big=False))
    # leading beacons on Ferry Point, and the line they give over the bar
    f = to_sheet(346.6, 250.3); r = to_sheet(339.6, 251.4)
    add("marks", beacon(f[0], f[1], "tri")); add("marks", beacon(r[0], r[1], "ball"))
    ang = math.radians(9.0)
    far = (f[0] + 1760 * math.cos(ang), f[1] - 1760 * math.sin(ang))
    add("marks", f'<path id="leadline" class="lead" d="M{f[0]:.1f},{f[1]:.1f}L{far[0]:.1f},{far[1]:.1f}"/>')
    # beacon on the Carr, and one on the Girdle
    x, y = to_sheet(521.0, 196.0); add("marks", beacon(x, y, "cage"))
    x, y = to_sheet(506.0, 312.0); add("marks", beacon(x, y, "ball"))
    # buoys: the fairway buoy outside the bar; one on each bank
    x, y = to_sheet(481.5, 229.2); add("marks", buoy(x, y, "cone", "symw"))
    x, y = to_sheet(461.0, 226.0); add("marks", buoy(x, y, "can", "symf"))
    x, y = to_sheet(458.5, 239.0); add("marks", buoy(x, y, "cone", "symf"))
    # anchorages
    x, y = to_sheet(503.0, 243.0); add("marks", anchor(x, y, 1.25))
    x, y = to_sheet(392.0, 238.0); add("marks", anchor(x, y, 0.9))



# ------------------------------------------------------------------ what is already on the copper (so figures do not collide)
OCC = np.zeros((H // 4 + 1, W // 4 + 1), bool)


def occupied(x, y, w, hgt):
    a0, a1 = int(max(0, (x - w / 2) // 4)), int(min(OCC.shape[1], (x + w / 2) // 4 + 1))
    b0, b1 = int(max(0, (y - hgt / 2) // 4)), int(min(OCC.shape[0], (y + hgt / 2) // 4 + 1))
    if a0 >= a1 or b0 >= b1: return True
    return bool(OCC[b0:b1, a0:a1].any())


def occupy(x, y, w, hgt):
    a0, a1 = int(max(0, (x - w / 2) // 4)), int(min(OCC.shape[1], (x + w / 2) // 4 + 1))
    b0, b1 = int(max(0, (y - hgt / 2) // 4)), int(min(OCC.shape[0], (y + hgt / 2) // 4 + 1))
    OCC[b0:b1, a0:a1] = True


def esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;")


def name(t, cx, cy, cls="land", size=30, rot=0.0, ls=0.0, anchor="middle", sheet=False, reserve=True):
    """A name at survey-cell position (cx, cy)."""
    x, y = (cx, cy) if sheet else to_sheet(cx, cy)
    tr = f' transform="rotate({rot:.1f} {x:.1f} {y:.1f})"' if rot else ""
    lsp = f' letter-spacing="{ls}"' if ls else ""
    add("names", f'<text class="{cls}" x="{x:.1f}" y="{y:.1f}" font-size="{size}" text-anchor="{anchor}"{lsp}{tr}>{esc(t)}</text>')
    if reserve:
        wdt = len(t) * (size * 0.47 + ls)
        if anchor == "start": xc = x + wdt / 2
        elif anchor == "end": xc = x - wdt / 2
        else: xc = x
        if abs(rot) > 30:
            occupy(xc if anchor == "middle" else x, y, size * 1.2, wdt)
        else:
            occupy(xc, y - size * 0.3, wdt, size * 1.15)


def name_on(t, pts, cls="water", size=28, ls=0.0, off="50%", dy=-6, pid=None):
    """A name set along a path (sheet px)."""
    pid = pid or f"np{len(layers.get('names', []))}"
    add("names", f'<path id="{pid}" class="ghost" d="{path_d(pts)}"/>'
                 f'<text class="{cls}" font-size="{size}" letter-spacing="{ls}" dy="{dy}"><textPath href="#{pid}" startOffset="{off}" text-anchor="middle">{esc(t)}</textPath></text>')
    q, _ = resample(pts, 12)
    L = length(pts); wdt = len(t) * (size * 0.47 + ls)
    for p in q:
        occupy(p[0], p[1], size * 1.1, size * 1.3)


def cells(*pts):
    return np.array([to_sheet(x, y) for x, y in pts])


def arc(cx, cy, r, a0, a1, n=40):
    """Arc about survey cell (cx, cy), radius r cells, from bearing a0 to a1 (degrees, 0 = east, + toward north)."""
    a = np.radians(np.linspace(a0, a1, n))
    return np.array([to_sheet(cx + r * np.cos(t), cy - r * np.sin(t)) for t in a])


def lettering():
    # ---- the sea
    name("NORTH   SEA", 594, 321, "sea", 84, ls=38)
    name("Morrow Roads", 512, 262, "water", 44, ls=3)
    name_on("MORROW  BAR", arc(418, 239, 66.5, -22, 34), "water", 31, ls=7, dy=0)
    name("North Bank", 449.5, 209.2, "water", 25); name("Partan", 457.5, 262.5, "water", 25); name("Sand", 457.5, 266.0, "water", 25)
    name("Harbour Reach", 393, 251.5, "water", 30, ls=2, rot=-7)
    name("Kirk Haven", 390.5, 206.0, "water", 22, rot=-90)
    name("The", 329.2, 229.6, "water", 21); name("Narrows", 329.2, 232.6, "water", 21)
    name("THE", 232, 196, "sea", 84, ls=40); name("BASIN", 262, 262, "sea", 84, ls=40)
    name("Mussel Scalps", 292, 208, "water", 26); name("Dries at Low Water", 245, 300, "water", 26, ls=2)
    name("Saltings", 172, 263, "water", 22); name("Saltings", 300, 388, "water", 22)
    def top(key, r=6):
        cx, cy = DANGERS[key]
        return float(h[cy - r:cy + r + 1, cx - r:cx + r + 1].max())
    name("The Carr", 524.5, 189.6, "water", 25, anchor="start")
    name(f"dries {int((top('carr') - CD) / FT)} ft.", 524.8, 192.0, "note", 19, anchor="start")
    w_, fr_ = frac_fathoms(CD - top("sunk", 3))
    name("Sunk Rk.", 530.6, 204.6, "water", 20, anchor="start"); name(f"{w_}{fr_} fm.", 530.8, 206.8, "note", 18, anchor="start")
    sx, sy = to_sheet(528, 203)
    add("marks", f'<path class="sym" d="M{sx - 7:.1f},{sy:.1f}h14M{sx:.1f},{sy - 7:.1f}v14"/>')
    name("The Girdle", 509.6, 316.0, "water", 25, anchor="start")
    name(f"dries {int((top('girdle') - CD) / FT)} ft.", 509.9, 318.4, "note", 19, anchor="start")
    name("Skate Shoal", 551, 261.6, "water", 24)
    # ---- rivers and burns
    name_on("Water of Morrow", cells((212, 436), (211, 420), (206, 408), (204, 398)), "water", 21, dy=-7)
    name_on("Burn of Sheen", cells((236, 44), (238, 58), (243, 72), (247, 86)), "water", 20, dy=-7)
    # ---- the land
    name("INVERMORROW", 362.5, 201.6, "town", 46, ls=5)
    name("Ferryton", 336.5, 262.0, "land", 24)
    name("Carlin Ness", 462.5, 157.0, "land", 32)
    # the ground under the light is read exactly as facts.py reads it, so the sheet and the Directions agree
    name("Lt. Fl. ev. half min.", 482.5, 159.5, "note", 21, anchor="start"); _le = int(round((float(ndi.map_coordinates(np.load("work/bathy.npz")["h"], [[165.0], [478.0]], order=1, mode="nearest")[0]) - MHWS) / FT + 56 - 4)); name(f"{_le} ft. vis. {int(1.15 * (math.sqrt(_le) + math.sqrt(15.0)))} m.", 482.5, 162.6, "note", 21, anchor="start")
    name("Scaur Pt.", 430.5, 202.0, "land", 24)
    name("Herrick Head", 455.0, 301.5, "land", 30)
    name("Ferry Pt.", 337.5, 256.4, "land", 20)
    name("Lt. F.", 370.2, 233.4, "note", 19, anchor="start")
    name("Bns.", 342.4, 247.2, "note", 18)
    name("Kirk", 369.6, 213.4, "note", 19, anchor="start")
    name("Sta.", 352.0, 216.0, "note", 19)
    name("Dock", 357.7, 225.3, "note", 16)
    name("Ferry", 344.5, 236.0, "note", 18, rot=84)


def spot_heights():
    hm = ndi.maximum_filter(h, size=37)
    pk = np.argwhere((h == hm) & (h > 18))
    named = {(408, 162): "Kirk Law", (354, 93): "Hill of Tarrel", (386, 41): None, (395, 372): "Law of Morrow", (350, 293): "Ferry Hill", (195, 63): "Sheen Hill"}
    for (y, x) in pk:
        if not (X0 + 4 < x < X1 - 4 and Y0 + 4 < y < Y1 - 4): continue
        ft = int(round((h[y, x] - MHWS) / FT))
        X, Y = to_sheet(x, y)
        if occupied(X, Y, 80, 40): continue
        add("names", f'<circle class="symf" cx="{X:.1f}" cy="{Y:.1f}" r="2.4"/>')
        name(str(ft), X + 7, Y + 7, "spot", 20, anchor="start", sheet=True)
        nm = named.get((int(x), int(y)))
        if nm: name(nm, X, Y - 16, "land", 26, sheet=True)


def frac_fathoms(d_m):
    """Depth below datum as the engraver writes it: whole fathoms, quarters under eleven. Always rounded down."""
    f = d_m / FM
    if f >= 11: return str(int(f)), ""
    q = math.floor(f * 4 + 1e-9)
    whole, part = divmod(q, 4)
    return (str(whole) if whole else ""), ["", "\u00bc", "\u00bd", "\u00be"][part]


BOTTOM = None       # set from the sea model: (speed field on the 40 m grid) -> nature of the bottom


def quality(x, y):
    if BOTTOM is None: return ""
    v = float(ndi.map_coordinates(BOTTOM, [[(y / S + Y0) / 2.0], [(x / S + X0) / 2.0]], order=1, mode="nearest")[0])
    r_ = rng.uniform()
    if v < 0.12: return "m"
    if v < 0.30: return "m" if r_ < 0.35 else ("s.m" if r_ < 0.6 else "s")
    if v < 0.65: return "s" if r_ < 0.7 else "s.sh"
    if v < 1.0: return "s.sh" if r_ < 0.4 else ("g" if r_ < 0.7 else "st")
    return "st" if r_ < 0.5 else "r"


def knots_q(ms):
    """A rate in knots and quarters, as engraved."""
    q = round(ms * 1.9438 * 4) / 4
    w_, fr = int(q), q - int(q)
    s_ = {0: "", 0.25: "\u00bc", 0.5: "\u00bd", 0.75: "\u00be"}[fr]
    return (str(w_) if w_ or not s_ else "") + s_


STREAM_STATIONS = [(340.5, 231.0, "narrows"), (378, 235.5, "reach"), (469, 230.5, "bar"), (514, 252, "roads"),
                   (300, 236, "basin"), (432, 236, "mouth")]
STREAMS = {}


def streams():
    """Tidal streams at springs, from the model: flood arrows feathered, ebb plain, with the rate in knots."""
    global BOTTOM
    if not os.path.exists("work/run-record.npz"): return
    r = np.load("work/run-record.npz")
    BOTTOM = ndi.gaussian_filter(r["vmax"], 1.0)
    su, sv, se, st = r["snap_u"], r["snap_v"], r["snap_eta"], r["snap_t"]
    for cx, cy, key in STREAM_STATIONS:
        j, i = int(round(cy / 2.0)), int(round(cx / 2.0))
        u = su[:, j - 1:j + 2, i - 1:i + 2].mean(axis=(1, 2)); v = sv[:, j - 1:j + 2, i - 1:i + 2].mean(axis=(1, 2))
        sp = np.hypot(u, v)
        # the flood is the stream that sets in toward the harbour (westward here), whatever the level is doing:
        # on the bar the ebb is still running hard out after the sea has begun to rise.
        inward = u < 0
        out = {}
        for nm, m in (("flood", inward), ("ebb", ~inward)):
            if not m.any(): continue
            k = np.where(m)[0][np.argmax(sp[m])]
            # direction the water goes to; row index grows southward, so v>0 is southward on the sheet
            out[nm] = (float(sp[k]), float(np.degrees(np.arctan2(u[k], -v[k])) % 360), float(st[k]))
        STREAMS[key] = out
        x, y = to_sheet(cx, cy)
        if "flood" not in out or "ebb" not in out: continue
        if max(out["flood"][0], out["ebb"][0]) < 0.13: continue
        # one fixed normal for the pair, so the two arrows and their rates sit on opposite sides of the station
        af = math.radians(out["flood"][1])
        nx_, ny_ = math.cos(af), math.sin(af)                # 90 degrees clockwise of the flood's set
        if ny_ > 0: nx_, ny_ = -nx_, -ny_                    # flood above, ebb below, on the sheet
        for nm, (rate, brg, tk) in out.items():
            L = 54 + 26 * min(rate, 2.5)
            sgn = 1 if nm == "flood" else -1
            a = math.radians(brg)
            dx_, dy_ = math.sin(a), -math.cos(a)
            px_, py_ = -dy_, dx_
            cxx, cyy = x + nx_ * 13 * sgn, y + ny_ * 13 * sgn
            x0_, y0_ = cxx - dx_ * L / 2, cyy - dy_ * L / 2
            x1_, y1_ = cxx + dx_ * L / 2, cyy + dy_ * L / 2
            d = f"M{x0_:.1f},{y0_:.1f}L{x1_:.1f},{y1_:.1f}"
            d += f"M{x1_ - dx_ * 15 + px_ * 5.5:.1f},{y1_ - dy_ * 15 + py_ * 5.5:.1f}L{x1_:.1f},{y1_:.1f}L{x1_ - dx_ * 15 - px_ * 5.5:.1f},{y1_ - dy_ * 15 - py_ * 5.5:.1f}"
            if nm == "flood":                                   # feathers on the tail
                for q in (4, 12, 20):
                    fx, fy = x0_ + dx_ * q, y0_ + dy_ * q
                    d += f"M{fx:.1f},{fy:.1f}l{(-dx_ * 9 + nx_ * 8):.1f},{(-dy_ * 9 + ny_ * 8):.1f}"
            add("streams", f'<path class="strm" d="{d}"/>')
            rot = (brg - 90) % 360
            if 90 < rot < 270: rot -= 180
            tx, ty = cxx + nx_ * (15 if sgn > 0 else -27) , cyy + ny_ * (15 if sgn > 0 else -27)
            add("streams", f'<text class="note" font-size="19" text-anchor="middle" x="{tx:.1f}" y="{ty:.1f}" transform="rotate({rot:.1f} {tx:.1f} {ty:.1f})">{knots_q(rate)} kn.</text>')
        occupy(x, y, 150, 120)
    json.dump(STREAMS, open("work/streams.json", "w"), indent=1)


def soundings():
    yy_, xx_ = np.mgrid[0:h.shape[0], 0:h.shape[1]]
    d0 = np.hypot(xx_ - 418, yy_ - 239) * CELL
    n_s = 0

    def put(x, y, force=False):
        nonlocal n_s
        hh = float(sample_f(hf, x, y))
        if hh >= MHWS - 0.2: return
        if hh > CD:                                   # dries: feet above datum, underlined
            ft = int(round((hh - CD) / FT))
            if ft < 1 or hh > MHWS - 1.0 or float(sample(dwater, x, y)) < 55: return
            t = str(ft); wdt = 10 * len(t) + 6
            if occupied(x, y, wdt + 10, 24): return
            occupy(x, y, wdt + 10, 24)
            add("soundings", f'<text class="dry" x="{x:.1f}" y="{y + 6:.1f}" font-size="17" text-anchor="middle">{t}</text>'
                             f'<path class="ul" d="M{x - wdt / 2 + 2:.1f},{y + 9.5:.1f}h{wdt - 4:.1f}"/>')
        else:
            w_, fr = frac_fathoms(CD - hh)
            if not w_ and not fr: fr = "\u00bc"
            wdt = 10 * len(w_) + (9 if fr else 0) + 4
            if occupied(x, y, wdt + 12, 26): return
            occupy(x, y, wdt + 12, 26)
            q = quality(x, y) if rng.uniform() < 0.16 else ""
            frag = f'<text class="snd" x="{x:.1f}" y="{y + 6:.1f}" font-size="18" text-anchor="middle">{w_}<tspan font-size="13" dy="-1">{fr}</tspan></text>'
            if q:
                frag += f'<text class="qual" x="{x:.1f}" y="{y + 20:.1f}" font-size="14" text-anchor="middle">{q}</text>'
                occupy(x, y + 16, 30, 16)
            add("soundings", frag)
        n_s += 1

    # lines of soundings: closer where it matters
    def grid(pitch, mask_fn, jit=0.28):
        gx, gy = np.meshgrid(np.arange(pitch / 2, W, pitch), np.arange(pitch / 2, H, pitch))
        gx = gx + rng.uniform(-pitch * jit, pitch * jit, gx.shape); gy = gy + rng.uniform(-pitch * jit, pitch * jit, gy.shape)
        gx, gy = gx.ravel(), gy.ravel()
        m = mask_fn(gx, gy)
        for x, y in zip(gx[m], gy[m]): put(x, y)

    near = lambda x, y: (sample((reach | (outside & (d0 < 1700))).astype(float), x, y) > 0.5)
    bay = lambda x, y: (sample((outside & (d0 >= 1700) & (d0 < 3300)).astype(float), x, y) > 0.5) | \
                       ((sample(outside.astype(float), x, y) > 0.5) & (sample(dwater, x, y) < 700) & ~near(x, y))
    off = lambda x, y: (sample(outside.astype(float), x, y) > 0.5) & ~near(x, y) & ~bay(x, y)
    # along the basin creeks first: they are the only water there at low tide
    creek = B["chan"]
    cy_, cx_ = np.nonzero(creek)
    sel = rng.permutation(len(cx_))
    for k in sel:
        X, Y = to_sheet(cx_[k], cy_[k])
        if 0 < X < W and 0 < Y < H and float(sample_f(hf, X, Y)) < CD - 0.3:
            put(X, Y)
    grid(60, near)
    grid(98, bay)
    grid(165, off)
    grid(200, lambda x, y: sample(inside.astype(float), x, y) > 0.5)
    return n_s


# ------------------------------------------------------------------ the border, the rose, the scales, the title
LAT0, LON0 = 57 + 41 / 60.0, -(0 + 34 / 60.0)       # the middle of the sheet. There is only sea there.
M_PER_MIN_LAT = 1852.0
M_PER_MIN_LON = 1852.0 * math.cos(math.radians(LAT0))
VARIATION = 21 + 10 / 60.0                           # degrees west, 1893


def dm(v, hemi):
    d = int(abs(v)); m = (abs(v) - d) * 60
    return d, m


VIEW_H = 425      # extra sheet height for the view under the frame


def coastal_view():
    import view
    frag, vw, az, sky = view.svg(h)
    VS = 1.42
    x0 = (W - vw * VS) / 2 + 300 - 300; y0 = H + 34 + 14 + 345
    f = [f'<g transform="translate({x0:.1f},{y0:.1f}) scale({VS})">', frag]
    labels = {"Carlin Ness Lt.": (478, 165), "Hill of Tarrel": (354, 93), "Kirk Law": (408, 162), "Scaur Pt.": (440, 205),
              "Bns. in line": (346.6, 250.3), "Herrick Head": (474, 308), "Law of Morrow": (395, 372)}
    items = []
    for nm, (cx, cy) in labels.items():
        bz, dist = view.bearing_of(cx, cy)
        items.append(((bz - view.AZ0) * view.PX_PER_DEG, nm))
    items.sort()
    placed = []                                   # (x0, x1, lift)
    for xx, nm in items:
        wd = len(nm) * 8.6 + 14
        i0, i1 = int(max(xx - wd / 2, 0)), int(min(xx + wd / 2, len(sky) - 1))
        lift = float(sky[i0:i1 + 1].max()) + 26
        while any(not (xx + wd / 2 < p0 or xx - wd / 2 > p1) and abs(lift - pl) < 22 for p0, p1, pl in placed):
            lift += 22
        placed.append((xx - wd / 2, xx + wd / 2, lift))
        top = -max(float(sky[max(0, int(xx) - 3):int(xx) + 4].max()), 3.0)
        f.append(f'<path class="vo" stroke-width="0.6" d="M{xx:.1f},{top - 5:.1f}V{-lift + 6:.1f}"/>')
        f.append(f'<text class="note" font-size="16.5" text-anchor="middle" x="{xx:.1f}" y="{-lift:.1f}">{esc(nm)}</text>')
    # the lighthouse itself: a small tower on the Ness
    bz, dist = view.bearing_of(478, 165); xx = (bz - view.AZ0) * view.PX_PER_DEG
    i = int(xx); base = -float(sky[i])
    f.append(f'<path class="symf" d="M{xx - 2.2:.1f},{base:.1f}l0.8,-13h2.8l0.8,13Z"/>')
    mb, _ = view.bearing_of(346.6, 250.3)
    f.append(f'<text class="ttl3" font-size="20" text-anchor="middle" x="{vw / 2:.1f}" y="62">'
             f'The Entrance, from a position on the line of the Beacons, 1\u00be miles outside the Bar: the Beacons in line bearing {quadrant(mb + VARIATION)}</text>')
    f.append("</g>")
    add("furniture", "".join(f))


def quadrant(mag):
    """A magnetic bearing as the pilot writes it: N. 78 deg. W."""
    b = mag % 360
    if b <= 90: return f"N. {b:.0f}\u00b0 E."
    if b <= 180: return f"S. {180 - b:.0f}\u00b0 E."
    if b <= 270: return f"S. {b - 180:.0f}\u00b0 W."
    return f"N. {360 - b:.0f}\u00b0 W."


def border():
    f = []
    g1, g2 = 18, 34          # inner graduation band, outer line
    f.append(f'<rect x="{-g1}" y="{-g1}" width="{W + 2 * g1}" height="{H + 2 * g1}" class="b1"/>')
    f.append(f'<rect x="{-g2}" y="{-g2}" width="{W + 2 * g2}" height="{H + 2 * g2}" class="b2"/>')
    f.append(f'<rect x="{-g2 - 14}" y="{-g2 - 14}" width="{W + 2 * g2 + 28}" height="{H + 2 * g2 + 28}" class="b3"/>')
    # latitude: tenths of a minute, alternately filled
    px_lat = M_PER_MIN_LAT * PX_PER_M; px_lon = M_PER_MIN_LON * PX_PER_M
    top_lat = LAT0 * 60 + (H / 2) / px_lat           # minutes
    k0 = math.ceil((top_lat - H / px_lat) * 10); k1 = math.floor(top_lat * 10)
    for k in range(k0 - 1, k1 + 1):
        ya = (top_lat - (k + 1) / 10) * px_lat; yb = (top_lat - k / 10) * px_lat
        ya, yb = max(0, ya), min(H, yb)
        if yb <= ya: continue
        if k % 2 == 0:
            for xs_ in (-g1, W + 1):
                f.append(f'<rect x="{xs_}" y="{ya:.1f}" width="{g1 - 1}" height="{yb - ya:.1f}" class="bar"/>')
        if k % 10 == 0:
            y_ = (top_lat - k / 10) * px_lat
            d_, m_ = divmod(k // 10, 60)
            for xs_, anc in ((-g2 - 26, "end"), (W + g2 + 26, "start")):
                f.append(f'<text class="grad" x="{xs_}" y="{y_ + 9:.1f}" text-anchor="{anc}" font-size="27">{d_}\u00b0 {m_:02d}\u2032 N.</text>')
            f.append(f'<path class="tick" d="M{-g2},{y_:.1f}h{g2}M{W},{y_:.1f}h{g2}"/>')
    # longitude (west, so it increases to the left)
    left_lon = -LON0 * 60 + (W / 2) / px_lon
    k0 = math.ceil((left_lon - W / px_lon) * 10); k1 = math.floor(left_lon * 10)
    for k in range(k0 - 1, k1 + 1):
        xa = (left_lon - (k + 1) / 10) * px_lon; xb = (left_lon - k / 10) * px_lon
        xa, xb = max(0, xa), min(W, xb)
        if xb <= xa: continue
        if k % 2 == 0:
            for ys_ in (-g1, H + 1):
                f.append(f'<rect x="{xa:.1f}" y="{ys_}" width="{xb - xa:.1f}" height="{g1 - 1}" class="bar"/>')
        if k % 10 == 0:
            x_ = (left_lon - k / 10) * px_lon
            d_, m_ = divmod(k // 10, 60)
            for ys_ in (-g2 - 24, H + g2 + 44):
                f.append(f'<text class="grad" x="{x_:.1f}" y="{ys_}" text-anchor="middle" font-size="27">{d_}\u00b0 {m_:02d}\u2032 W.</text>')
            f.append(f'<path class="tick" d="M{x_:.1f},{-g2}v{g2}M{x_:.1f},{H}v{g2}"/>')
    add("furniture", "".join(f))


def rose(cx, cy, R=300):
    x, y = to_sheet(cx, cy)
    f = [f'<g transform="translate({x:.1f},{y:.1f})">']
    f.append(f'<circle class="rz" r="{R}"/><circle class="rz" r="{R - 24}"/>')
    d = []
    for a in range(360):
        L = 24 if a % 10 == 0 else (16 if a % 5 == 0 else 9)
        t = math.radians(a); sx, sy = math.sin(t), -math.cos(t)
        d.append(f"M{(R - 24) * sx:.1f},{(R - 24) * sy:.1f}L{(R - 24 + L) * sx:.1f},{(R - 24 + L) * sy:.1f}")
    f.append(f'<path class="rt" d="{"".join(d)}"/>')
    for a in range(0, 360, 10):
        q = a % 180
        lab = q if q <= 90 else 180 - q
        t = math.radians(a); rr = R + 20
        if a % 90 == 0: continue
        f.append(f'<text class="rl" font-size="17" text-anchor="middle" transform="rotate({a}) translate(0,{-rr + 6})">{lab}</text>')
    # true north: a star
    f.append(f'<path class="symf" d="M0,{-R - 62}l7,22l22,0l-18,13l7,22l-18,-14l-18,14l7,-22l-18,-13l22,0Z"/>')
    f.append(f'<path class="rt" d="M0,{-R + 24}V{R - 24}M{-R + 24},0H{R - 24}"/>')
    # magnetic rose, turned to the west by the variation
    f.append(f'<g transform="rotate({-VARIATION:.2f})">')
    r2 = R - 70
    f.append(f'<circle class="rz" r="{r2}"/>')
    d = []
    for k in range(128):
        a = k * 360 / 128; t = math.radians(a); sx, sy = math.sin(t), -math.cos(t)
        L = 46 if k % 16 == 0 else (30 if k % 8 == 0 else (20 if k % 4 == 0 else 9))
        d.append(f"M{r2 * sx:.1f},{r2 * sy:.1f}L{(r2 - L) * sx:.1f},{(r2 - L) * sy:.1f}")
    f.append(f'<path class="rt" d="{"".join(d)}"/>')
    f.append(f'<path class="rt2" d="M0,{r2 - 50}V{-r2 - 26}"/><path class="symf" d="M0,{-r2 - 30}l-9,34l9,-9Z"/><path class="rt" d="M0,{-r2 - 30}l9,34l-9,-9"/>')
    rv = r2 - 62
    sx_ = rv * math.sin(math.radians(84)); sy_ = -rv * math.cos(math.radians(84))
    f.append(f'<path id="varp" class="ghost" d="M{-sx_:.1f},{sy_:.1f}A{rv},{rv} 0 0 1 {sx_:.1f},{sy_:.1f}"/>')
    f.append(f'<text class="rv" font-size="19"><textPath href="#varp" startOffset="50%" text-anchor="middle">Var.\u207f 21\u00b0 10\u2032 W. in 1893, decreasing 7\u2032 annually</textPath></text>')
    f.append('<text class="rv" font-size="20" text-anchor="middle" y="46">Magnetic</text>')
    f.append("</g></g>")
    add("marks", "".join(f))
    occupy(x, y - 20, 2 * R + 90, 2 * R + 130)


def scale_bar(cx, cy):
    """Five cables to the left of zero, one sea mile to the right; (cx, cy) is the zero."""
    x, y = to_sheet(cx, cy)
    mile = SEA_MILE * PX_PER_M; cab = mile / 10
    f = [f'<g transform="translate({x:.1f},{y:.1f})">']
    f.append(f'<text class="ttl3" font-size="25" text-anchor="middle" x="{(mile - 5 * cab) / 2:.1f}" y="-46">Scale of one Sea Mile, and of Cables</text>')
    f.append(f'<rect class="rz" x="{-5 * cab:.1f}" y="-12" width="{mile + 5 * cab:.1f}" height="12"/>')
    for k in range(5):
        f.append(f'<rect class="bar" x="{-5 * cab + k * cab:.1f}" y="{-12 if k % 2 == 0 else -6}" width="{cab:.1f}" height="6"/>')
    for k in range(4):
        f.append(f'<rect class="bar" x="{k * mile / 4:.1f}" y="{-6 if k % 2 == 0 else -12}" width="{mile / 4:.1f}" height="6"/>')
    for lab, xx_ in (("5", -5 * cab), ("0", 0), ("\u00bd", mile / 2), ("1", mile)):
        f.append(f'<text class="grad" font-size="20" text-anchor="middle" x="{xx_:.1f}" y="-19">{lab}</text>')
    f.append(f'<text class="rv" font-size="19" text-anchor="middle" x="{-2.5 * cab:.1f}" y="24">Cables</text>')
    f.append(f'<text class="rv" font-size="19" text-anchor="middle" x="{mile / 2:.1f}" y="24">Sea Mile</text>')
    f.append("</g>")
    add("marks", "".join(f))
    occupy(x + (mile - 5 * cab) / 2, y - 20, mile + 5 * cab + 120, 120)


TIDE_NOTE = dict(hwfc="\u2014", springs="\u2014", neaps="\u2014")
if os.path.exists("work/levels.json"):
    TIDE_NOTE.update({k: v for k, v in json.load(open("work/levels.json")).items() if k in TIDE_NOTE})


def title(cx, cy):
    x, y = to_sheet(cx, cy)
    L = [("ttl0", 30, 10, "NORTH SEA", 0),
         ("ttl3", 23, 0, "a coast that is not there", 34),
         ("ttl1", 112, 16, "INVERMORROW", 128),
         ("ttl2", 44, 10, "HARBOUR AND BASIN", 62),
         ("ttl0", 28, 7, "WITH THE BAR AND THE APPROACHES", 46),
         ("ttl3", 30, 0, "Surveyed in one evening, the 26th of December 2026,", 66),
         ("ttl3", 30, 0, "by a computer who has not seen the sea.", 38),
         ("rule", 0, 0, "", 34),
         ("ttl4", 23, 0, "Soundings in Fathoms, reduced to Low Water of Ordinary Spring Tides.", 38),
         ("ttl4", 23, 0, "Under-lined figures on the banks show, in Feet, how much they dry at that level.", 30),
         ("ttl4", 23, 0, "Heights in Feet above High Water Springs.  All Bearings are Magnetic.", 30),
         ("ttl4", 23, 0, "s. sand;  m. mud;  sh. shells;  g. gravel;  st. stones;  r. rock.", 30),
         ("rule", 0, 0, "", 30),
         ("ttl5", 27, 0, f"H. W. F. & C. at the Harbour Wall  {TIDE_NOTE['hwfc']}", 40),
         ("ttl5", 27, 0, f"Springs rise {TIDE_NOTE['springs']} ft.     Neaps rise {TIDE_NOTE['neaps']} ft.", 34),
         ("rule", 0, 0, "", 30),
         ("ttl6", 21, 0, "CAUTION. \u2014 There is no such harbour. The coast was grown by rule from rain and rock;", 36),
         ("ttl6", 21, 0, "the tide was run through it by calculation; and every figure on this sheet", 27),
         ("ttl6", 21, 0, "was measured from the result. Mariners will not find it.", 27),
         ]
    f = [f'<g transform="translate({x:.1f},{y:.1f})">']
    yy_ = 0
    for cls, size, ls, t, dy in L:
        yy_ += dy
        if cls == "rule":
            f.append(f'<path class="rt" d="M-150,{yy_ - 8}h300"/>')
        else:
            f.append(f'<text class="{cls}" font-size="{size}" letter-spacing="{ls}" text-anchor="middle" y="{yy_}">{esc(t)}</text>')
    f.append("</g>")
    add("marks", "".join(f))
    occupy(x, y + yy_ / 2 - 20, 1010, yy_ + 90)


STYLE = f"""
@font-face {{ font-family: 'OS'; src: url('file://{FONTS}/OldStandardTT-normal-400.ttf'); }}
@font-face {{ font-family: 'OS'; font-style: italic; src: url('file://{FONTS}/OldStandardTT-italic-400.ttf'); }}
@font-face {{ font-family: 'OS'; font-weight: bold; src: url('file://{FONTS}/OldStandardTT-normal-700.ttf'); }}
@font-face {{ font-family: 'PF'; src: url('file://{FONTS}/PlayfairDisplay-normal-400.ttf'); }}
@font-face {{ font-family: 'PF'; font-style: italic; src: url('file://{FONTS}/PlayfairDisplay-italic-400.ttf'); }}
@font-face {{ font-family: 'PF'; font-weight: bold; src: url('file://{FONTS}/PlayfairDisplay-normal-700.ttf'); }}
path {{ fill: none; stroke: #1a1814; stroke-linecap: round; stroke-linejoin: round; }}
text {{ font-family: 'OS', serif; fill: #1a1814; }}
.coast {{ stroke-width: 2.3; }}
.lw {{ stroke-width: 1.1; stroke-dasharray: 0.1 3.4; }}
.f1 {{ stroke-width: 1.3; stroke-dasharray: 0.1 5; }}
.f3 {{ stroke-width: 1.3; stroke-dasharray: 0.1 4 0.1 4 0.1 11; }}
.f5 {{ stroke-width: 0.9; stroke-dasharray: 9 6; stroke-linecap: butt; }}
.f10 {{ stroke-width: 0.9; stroke-dasharray: 14 5 0.1 5 0.1 5; }}
.hach {{ stroke-linecap: butt; stroke: #26221c; }}
.ghost {{ stroke: none !important; fill: none; }}
.rock {{ stroke-width: 0.9; }}
.sand {{ stroke-width: 1.5; }}
.sand2 {{ stroke-width: 1.15; }}
.mud {{ stroke-width: 0.75; }}
.marsh {{ stroke-width: 0.7; }}
.river {{ stroke: #1a1814; }}
.rail {{ stroke-width: 1.5; }}
.railtie {{ stroke-width: 1.0; stroke-linecap: butt; }}
.road_case {{ stroke-width: 4.6; }}
.road_fill {{ stroke-width: 2.6; stroke: #f3ecd9; }}
.house rect {{ fill: #1a1814; }}
.quay {{ stroke-width: 3.6; stroke-linecap: butt; stroke-linejoin: miter; }}
.pier {{ stroke-width: 4.2; stroke-linecap: butt; stroke-linejoin: miter; }}
.dock {{ fill: #f3ecd9; stroke: #1a1814; stroke-width: 2.2; }}
.dockgap {{ stroke: #f3ecd9; stroke-width: 6; stroke-linecap: butt; }}
.sill {{ stroke-width: 1.0; stroke-linecap: butt; stroke-dasharray: 2 1.5; }}
.ferry {{ stroke-width: 1.2; stroke-dasharray: 7 5; stroke-linecap: butt; }}
.sym {{ stroke-width: 1.7; }}
.sym2 {{ stroke-width: 2.0; }}
.strm {{ stroke-width: 1.5; fill: none; stroke: #1a1814; stroke-linecap: round; stroke-linejoin: round; }}
.symf {{ fill: #1a1814; stroke: none; }}
.symw {{ fill: #f3ecd9; stroke: #1a1814; stroke-width: 1.4; }}
.flare {{ fill: #e3a528; fill-opacity: 0.85; stroke: none; }}
.lead {{ stroke-width: 1.0; stroke-linecap: butt; }}
text {{ paint-order: stroke; stroke: #f3ecd9; stroke-width: 0; stroke-linejoin: round; }}
.sea {{ font-style: italic; fill: #2a2620; stroke-width: 7px; }}
.water {{ font-style: italic; stroke-width: 5px; }}
.land {{ stroke-width: 6px; }}
.town {{ stroke-width: 8px; }}
.note {{ font-style: italic; stroke-width: 4px; }}
.spot {{ stroke-width: 4px; }}
.snd {{ stroke-width: 3px; }}
.dry {{ stroke-width: 3px; }}
.qual {{ font-style: italic; stroke-width: 3px; }}
.ul {{ stroke-width: 1.0; stroke-linecap: butt; }}
.b1 {{ fill: none; stroke: #1a1814; stroke-width: 1.2; }}
.b2 {{ fill: none; stroke: #1a1814; stroke-width: 1.2; }}
.b3 {{ fill: none; stroke: #1a1814; stroke-width: 5; }}
rect.b1, rect.b2, rect.b3 {{ fill: none; }}
.bar {{ fill: #1a1814; stroke: none; }}
.tick {{ stroke-width: 1.2; stroke-linecap: butt; }}
.rz {{ fill: none; stroke: #1a1814; stroke-width: 1.1; }}
.rt {{ stroke-width: 1.0; stroke-linecap: butt; }}
.rt2 {{ stroke-width: 1.6; stroke-linecap: butt; }}
.rl, .rv {{ font-style: italic; }}
.vw {{ stroke-linecap: butt; }}
.vo {{ }}
.ttl0 {{ font-family: 'OS'; }}
.ttl1 {{ font-family: 'PF'; font-weight: bold; }}
.ttl2 {{ font-family: 'PF'; }}
.ttl3 {{ font-style: italic; }}
.ttl5 {{ font-family: 'OS'; }}
.ttl6 {{ font-style: italic; }}
"""

ORDER = ["sand", "mud", "hachure", "river", "fathom", "lw", "coast", "works", "works2", "marks", "soundings", "streams", "names", "furniture"]


def write(path="work/chart.svg", paper="#f3ecd9"):
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="{SHEET_W}" height="{SHEET_H + VIEW_H}" viewBox="0 0 {SHEET_W} {SHEET_H + VIEW_H}">',
           f"<defs><style>{STYLE}</style><clipPath id='frame'><rect x='0' y='0' width='{W}' height='{H}'/></clipPath></defs>",
           f'<rect width="{SHEET_W}" height="{SHEET_H + VIEW_H}" fill="{paper}"/>',
           f'<g transform="translate({MARGIN},{MARGIN})"><g clip-path="url(#frame)">']
    for name in ORDER:
        if name in layers and name != "furniture":
            out.append(f'<g id="{name}">' + "\n".join(layers[name]) + "</g>")
    out.append("</g>")
    out.append(f'<rect x="0" y="0" width="{W}" height="{H}" fill="none" stroke="#1a1814" stroke-width="2.5"/>')
    out.append("\n".join(layers.get("furniture", [])))
    out.append("</g></svg>")
    open(path, "w", encoding="utf8").write("\n".join(out))


if __name__ == "__main__":
    n = hachures()
    print("hachure strokes", n)
    foreshore()
    rivers()
    culture()
    marks()
    title(563, 62)
    rose(588, 372)
    scale_bar(534, 424)
    lettering()
    spot_heights()
    border()
    if os.environ.get("HARBOUR_FILM"):
        write("work/chart-film.svg")
        sys.exit()
    coastal_view()
    streams()
    print("soundings", soundings())
    write()
    print("svg bytes", os.path.getsize("work/chart.svg"))
