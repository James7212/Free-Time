"""
The view from seaward.

Old charts carry a small engraved profile of the coast as a ship sees it on
the approach, so the stranger can recognise the place. This one is computed:
a line of sight is run out from the ship's position along each bearing, and
the land's outline is whatever those lines strike.
"""
import sys, math
import numpy as np
from scipy import ndimage as ndi
sys.path.insert(0, "src")
from geom import CELL, FT

EYE = (606.0, 209.3)        # survey cell of the observer: on the leading line, outside the Roads
EYE_H = 4.0                 # metres above the water
AZ0, AZ1 = 208.0, 338.0     # true bearings spanned, left to right
PX_PER_DEG = 23.0
VEX = 2.6                   # vertical exaggeration, as the engravers allowed themselves


def build(h, sea_level=0.0, rng=None):
    rng = rng or np.random.default_rng(5)
    n = int((AZ1 - AZ0) * PX_PER_DEG)
    az = AZ0 + (np.arange(n) + 0.5) / PX_PER_DEG
    dists = np.arange(6.0, 520.0, 0.5)                      # cells
    th = np.radians(az)
    # positions: east = sin(az), north = cos(az); row increases southward
    X = EYE[0] + np.outer(dists, np.sin(th)); Y = EYE[1] - np.outer(dists, np.cos(th))
    hh = ndi.map_coordinates(h, [Y, X], order=1, mode="constant", cval=-99.0)
    land = hh > sea_level + 2.3
    ang = np.degrees(np.arctan2(np.where(land, hh, sea_level) - sea_level - EYE_H, dists[:, None] * CELL))
    ang = np.where(land, ang, -9.0)
    run = np.maximum.accumulate(ang, axis=0)                # skyline so far, going outward
    vis = land & (ang >= run - 1e-9)
    # nested outlines: the skyline of everything nearer than d, for a ladder of d
    bands = [60, 90, 120, 150, 180, 215, 250, 290, 340, 400, 519]
    outlines = []
    prev = np.full(n, -9.0)
    for b in bands:
        k = np.searchsorted(dists, b)
        sky = run[k - 1]
        show = sky > np.maximum(prev, -0.02) + 0.012
        outlines.append((b, sky.copy(), show))
        prev = np.maximum(prev, sky)
    return az, dists, ang, run, vis, outlines, hh


def bearing_of(cx, cy):
    de = (cx - EYE[0]); dn = -(cy - EYE[1])
    return math.degrees(math.atan2(de, dn)) % 360, math.hypot(de, dn) * CELL


def svg(h, width_note=True):
    az, dists, ang, run, vis, outlines, hh = build(h)
    n = len(az)
    W_ = n; base = 0.0
    yscale = PX_PER_DEG * VEX
    rng = np.random.default_rng(11)
    f = []
    # tone: short vertical strokes on the visible land, darker when near and when steep to the eye
    d = {0.6: [], 0.9: [], 1.3: []}
    for i in range(0, n, 3):
        col_vis = np.nonzero(vis[:, i])[0]
        if len(col_vis) == 0: continue
        a_col = ang[col_vis, i]; d_col = dists[col_vis]
        # walk up the column in steps of screen height
        y_prev = None
        k = 0
        while k < len(col_vis):
            y0 = a_col[k] * yscale
            # stroke length depends on distance: near ground is drawn with longer, heavier strokes
            near = 1.0 - min(1.0, (d_col[k] - 60) / 380.0)
            L = 3.0 + 7.0 * near
            if rng.uniform() < 0.30 + 0.55 * near:
                wdt = 1.3 if near > 0.7 else (0.9 if near > 0.35 else 0.6)
                x = i + rng.uniform(-1, 1)
                d[wdt].append(f"M{x:.1f},{-y0:.1f}v{min(L * 0.8, max(y0 - 0.5, 0.5)):.1f}")
            # advance until the screen height has risen by about L + gap
            target = y0 + L + 2.5 + 5.0 * (1 - near)
            k2 = k + 1
            while k2 < len(col_vis) and a_col[k2] * yscale < target: k2 += 1
            k = k2
    for wdt, ds in d.items():
        f.append(f'<path class="vw" stroke-width="{wdt}" d="{"".join(ds)}"/>')
    # outlines
    for b, sky, show in outlines:
        near = 1.0 - min(1.0, (b - 60) / 420.0)
        wdt = 0.8 + 1.3 * near
        seg = []
        for i in range(n):
            if show[i]: seg.append((i, -sky[i] * yscale))
            else:
                if len(seg) > 3: f.append(f'<path class="vo" stroke-width="{wdt:.2f}" d="M' + " ".join(f"{x:.1f},{y:.1f}" for x, y in seg) + '"/>')
                seg = []
        if len(seg) > 3: f.append(f'<path class="vo" stroke-width="{wdt:.2f}" d="M' + " ".join(f"{x:.1f},{y:.1f}" for x, y in seg) + '"/>')
    # the sea
    f.append(f'<path class="vo" stroke-width="1.4" d="M-30,0H{W_ + 30}"/>')
    for k in range(5):
        y = 7 + 7 * k
        dd = "".join(f"M{x + rng.uniform(-20, 20):.1f},{y}h{rng.uniform(30, 120):.1f}" for x in range(0, W_, 190 - 22 * k))
        f.append(f'<path class="vo" stroke-width="0.6" d="{dd}"/>')
    sky_all = np.maximum.reduce([o[1] for o in outlines])
    return "".join(f), W_, az, sky_all * yscale


if __name__ == "__main__":
    b = np.load("work/bathy.npz"); h = b["h"]
    frag, W_, az, sky = svg(h)
    for nm, (cx, cy) in {"Carlin Ness Lt.": (478, 165), "Hill of Tarrel": (354, 93), "Kirk Law": (408, 162), "Scaur Pt.": (440, 205),
                         "Beacons": (346.6, 250.3), "Herrick Head": (474, 308), "Law of Morrow": (395, 372), "Ferry Hill": (350, 293), "The Carr": (521, 196), "summit N": (386, 41)}.items():
        bz, dist = bearing_of(cx, cy)
        print(f"{nm:16s} bears {bz:6.1f} T   {dist / 1852:.2f} miles   x = {(bz - AZ0) * PX_PER_DEG:.0f}")
    print("width", W_, "max height px", sky.max())
    open("work/view.svg", "w").write(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W_ + 100}" height="360" viewBox="-50 -280 {W_ + 100} 360"><style>path{{fill:none;stroke:#1a1814;stroke-linecap:round}}</style><rect x="-50" y="-280" width="{W_ + 100}" height="360" fill="#f3ecd9"/>{frag}</svg>')
