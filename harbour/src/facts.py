"""
Everything the Sailing Directions say is measured here first, from the same
surface the chart was engraved from. Nothing in the directions is written
from imagination except the adjectives.
"""
import sys, os, json, math
import numpy as np
from scipy import ndimage as ndi
sys.path.insert(0, "src")

FT, FM, MILE, CABLE = 0.3048, 1.8288, 1852.0, 185.2
CELL = 20.0
VARIATION = 21 + 10 / 60.0
LAT0, LON0W = 57 * 60 + 41.0, 34.0                # minutes; centre of the sheet
X0, X1, Y0, Y1 = 120, 640, 40, 440

P = dict(light=(478, 165), pier=(368.4, 231.4), front=(346.6, 250.3), rear=(339.6, 251.4), kirk=(367.2, 213.6),
         carr=(521, 196), sunk=(528, 203), girdle=(506, 312), skate=(549, 268), roads=(503, 243), haven=(392, 238),
         mouth=(418, 239), throat=(340, 231), scaur=(440, 205), herrick=(474, 308), buoy=(481.5, 229.2),
         sill=(361.2, 224.7), quay=(364, 228.6))


def load():
    b = np.load("work/bathy.npz")
    lev = dict(CD=-2.35, MHWS=2.35, MHWN=1.15)
    if os.path.exists("work/levels.json"): lev.update(json.load(open("work/levels.json")))
    return b["h"], lev


def at(h, x, y, order=1):
    return float(ndi.map_coordinates(h, [[y], [x]], order=order, mode="nearest")[0])


def bearing(a, b):
    """True bearing and distance (m) from a to b, in survey cells (row index grows southward)."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    return math.degrees(math.atan2(dx, -dy)) % 360, math.hypot(dx, dy) * CELL


def mag(true): return (true + VARIATION) % 360


def quadrant(b, to=1):
    b = b % 360
    r = lambda v: int(round(v / to) * to)
    if b <= 90: return f"N. {r(b)}\u00b0 E."
    if b <= 180: return f"S. {r(180 - b)}\u00b0 E."
    if b <= 270: return f"S. {r(b - 180)}\u00b0 W."
    return f"N. {r(360 - b)}\u00b0 W."


POINTS = ["N.", "N. by E.", "N.N.E.", "N.E. by N.", "N.E.", "N.E. by E.", "E.N.E.", "E. by N.", "E.", "E. by S.", "E.S.E.", "S.E. by E.",
          "S.E.", "S.E. by S.", "S.S.E.", "S. by E.", "S.", "S. by W.", "S.S.W.", "S.W. by S.", "S.W.", "S.W. by W.", "W.S.W.", "W. by S.",
          "W.", "W. by N.", "W.N.W.", "N.W. by W.", "N.W.", "N.W. by N.", "N.N.W.", "N. by W."]


def point(b):
    """Nearest point of the compass (of thirty-two)."""
    return POINTS[int(round((b % 360) / 11.25)) % 32]


def latlon(x, y):
    lat = LAT0 + (((Y0 + Y1) / 2) - y) * CELL / MILE
    lon = LON0W + (((X0 + X1) / 2) - x) * CELL / (MILE * math.cos(math.radians(LAT0 / 60)))
    f = lambda m: (int(m // 60), int(m % 60), int(round((m % 1) * 60)))
    return f(lat), f(lon)


def frac(v, q=4):
    """A quantity in quarters, as printed."""
    v = round(v * q) / q
    w, fr = int(v), v - int(v)
    s = {0: "", 0.25: "\u00bc", 0.5: "\u00bd", 0.75: "\u00be"}.get(round(fr, 2), "")
    return (str(w) if (w or not s) else "") + s


def visible(h, eye, eye_h, target, target_h, CD):
    """Line of sight over the land, from a height above the sea to a height above the ground at target."""
    n = int(math.hypot(target[0] - eye[0], target[1] - eye[1]) * 2)
    z0 = eye_h; z1 = at(h, *target) + target_h
    for k in range(1, n):
        f = k / n
        x, y = eye[0] + (target[0] - eye[0]) * f, eye[1] + (target[1] - eye[1]) * f
        if at(h, x, y) > z0 + (z1 - z0) * f + 0.5 and f < 0.985: return False
    return True


def gather():
    h, lev = load()
    CD = lev["CD"]
    F = dict(levels=lev)
    dep = lambda x, y: (CD - at(h, x, y))            # depth below datum, m
    # ---- the leading line, outward from the front beacon
    lt, _ = bearing(P["front"], P["rear"])           # true bearing of the rear beacon from the front = the course in
    F["lead_true"] = lt; F["lead_mag"] = mag(lt)
    out = (lt + 180) % 360
    ux, uy = math.sin(math.radians(out)), -math.cos(math.radians(out))
    prof = []
    for s in np.arange(0, 6200, 10.0):
        x, y = P["front"][0] + ux * s / CELL, P["front"][1] + uy * s / CELL
        if x > 636: break
        prof.append((s, x, y, dep(x, y)))
    prof = np.array(prof)
    mouth_s = (P["mouth"][0] - P["front"][0]) / ux * CELL
    seg = prof[(prof[:, 0] > mouth_s + 300) & (prof[:, 0] < mouth_s + 2000)]
    k = np.argmin(seg[:, 3])
    F["bar_depth_ft"] = seg[k, 3] / FT
    F["bar_xy"] = (float(seg[k, 1]), float(seg[k, 2]))
    b_, d_ = bearing(P["pier"], F["bar_xy"]); F["bar_from_pier"] = (b_, d_)
    b_, d_ = bearing(P["light"], F["bar_xy"]); F["bar_from_light"] = (b_, d_)
    # length of the bar along the line: where less than 2 fathoms at datum
    sh = seg[seg[:, 3] < 2 * FM]
    F["bar_length_m"] = float(sh[-1, 0] - sh[0, 0]) if len(sh) else 0.0
    F["bar_outer_xy"] = (float(sh[-1, 1]), float(sh[-1, 2])) if len(sh) else None
    # width of the fairway at the crest: across the line, water deeper than (crest - 1 ft)... take within 2 ft of the best water
    px, py = -uy, ux
    best = seg[k, 3]
    wdt = 0
    for sgn in (1, -1):
        for q in np.arange(0, 800, 5.0):
            if dep(seg[k, 1] + sgn * px * q / CELL, seg[k, 2] + sgn * py * q / CELL) < best - 2 * FT: break
        F["fair_" + ("s" if sgn * py > 0 else "n")] = float(q)
        wdt += q
    F["fair_width_m"] = float(wdt)
    # ---- depths: the roads, the reach, the narrows, the haven, the quay
    for nm in ("roads", "haven", "buoy"):
        F[nm + "_fm"] = dep(*P[nm]) / FM
    # mid-channel line of the reach: deepest water in each column from the narrows to the mouth
    mid = []
    for x in range(342, 418):
        col = h[215:262, x]; j = int(np.argmin(col))
        mid.append((x, 215 + j, (CD - col[j])))
    mid = np.array(mid)
    F["reach_min_fm"], F["reach_max_fm"] = float(mid[:, 2].min() / FM), float(mid[:, 2].max() / FM)
    F["reach_len_m"] = (418 - 340) * CELL
    wet = (h < lev["MHWS"])
    def width_at(x, y0=200, y1=270):
        col = wet[y0:y1, x]; yc = int(round(mid[min(max(x - 342, 0), len(mid) - 1), 1])) - y0
        a = yc
        while a > 0 and col[a - 1]: a -= 1
        b = yc
        while b < len(col) - 1 and col[b + 1]: b += 1
        return (b - a + 1) * CELL
    F["narrows_width_m"] = min(width_at(x) for x in range(336, 346))
    F["mouth_width_m"] = width_at(417)
    F["reach_width_m"] = float(np.median([width_at(x) for x in range(350, 410)]))
    F["narrows_fm"] = float(min(mid[0:6, 2]) / FM)
    F["quay_ft"] = dep(P["quay"][0], P["quay"][1] + 1.5) / FT
    # ---- dangers
    for nm in ("carr", "sunk", "girdle", "skate"):
        cx, cy = P[nm]
        win = h[int(cy) - 6:int(cy) + 7, int(cx) - 6:int(cx) + 7]
        top = float(h[int(cy) - 3:int(cy) + 4, int(cx) - 3:int(cx) + 4].max())
        F[nm] = dict(top_ft=(top - CD) / FT, from_light=bearing(P["light"], P[nm]), from_bar=bearing(F["bar_xy"], P[nm]))
        # distance of the danger from the leading line
        dx, dy = cx - P["front"][0], cy - P["front"][1]
        F[nm]["off_line_m"] = abs(dx * px + dy * py) * CELL
        F[nm]["side"] = "northward" if (dx * px + dy * py) * py < 0 else "southward"
        # extent: how far around the top the ground is within 6 ft below datum
        lab, _n = ndi.label(win > CD - 1.83)
        F[nm]["extent_m"] = float(np.sqrt((lab == lab[6, 6]).sum()) * CELL) if lab[6, 6] else 0.0
    # ---- marks
    F["light_ground_ft"] = (at(h, *P["light"]) - lev["MHWS"]) / FT
    F["light_tower_ft"] = 56
    F["light_elev_ft"] = int(round(F["light_ground_ft"] + F["light_tower_ft"] - 4))        # the lantern, not the vane
    F["light_vis_mi"] = int(1.15 * (math.sqrt(F["light_elev_ft"]) + math.sqrt(15.0)))
    F["light_pos"] = latlon(*P["light"]); F["pier_pos"] = latlon(*P["pier"])
    F["beacons_apart_m"] = bearing(P["front"], P["rear"])[1]
    F["front_ground_ft"] = (at(h, *P["front"]) - lev["MHWS"]) / FT; F["rear_ground_ft"] = (at(h, *P["rear"]) - lev["MHWS"]) / FT
    F["roads_light"] = bearing(P["roads"], P["light"]); F["roads_front"] = bearing(P["roads"], P["front"])
    F["roads_pier"] = bearing(P["roads"], P["pier"])
    F["haven_pier"] = bearing(P["haven"], P["pier"]); F["haven_kirk"] = bearing(P["haven"], P["kirk"])
    F["kirk_ground_ft"] = (at(h, *P["kirk"]) - lev["MHWS"]) / FT
    # is the kirk seen from seaward? from the roads, from the bar, from a point S.E. of the Carr
    for nm, eye in (("roads", P["roads"]), ("bar", F["bar_xy"]), ("carr_se", (535, 215))):
        F["kirk_seen_" + nm] = visible(h, eye, 4.0, P["kirk"], 24.0, CD)
        F["beacons_seen_" + nm] = visible(h, eye, 4.0, P["front"], 9.0, CD) and visible(h, eye, 4.0, P["rear"], 14.0, CD)
    F["kirk_scaur_carr"] = (bearing(P["carr"], P["kirk"])[0], bearing(P["carr"], P["scaur"])[0])
    F["carlin_herrick"] = bearing(P["light"], P["herrick"])
    F["mouth_from_light"] = bearing(P["light"], P["mouth"])
    F["tarrel_from_light"] = bearing(P["light"], (354, 93)); F["law_from_herrick"] = bearing(P["herrick"], (395, 372))
    # heights of the hills as the chart gives them: the summit cell, in feet above high water springs
    F["tarrel_ft"] = int(round((h[93, 354] - lev["MHWS"]) / FT)); F["law_ft"] = int(round((h[372, 395] - lev["MHWS"]) / FT))
    # the track in from the southward: steering for the lighthouse, to meet the leading line outside the buoy
    xr = 505.0; yr = P["front"][1] + (xr - P["front"][0]) / ux * uy
    F["south_meet"] = (xr, yr); F["south_brg"] = bearing((xr, yr), P["light"])[0]
    tx, ty = P["light"][0] - xr, P["light"][1] - yr; tl = math.hypot(tx, ty); tx, ty = tx / tl, ty / tl
    for nm in ("girdle", "skate"):
        F["south_off_" + nm] = abs((P[nm][0] - xr) * (-ty) + (P[nm][1] - yr) * tx) * CELL
    # ---- the basin
    inside = np.zeros_like(h, bool); inside[:, :340] = True
    F["basin_hw_km2"] = float(((h < lev["MHWS"]) & inside).sum() * CELL * CELL / 1e6)
    F["basin_lw_km2"] = float(((h < CD) & inside).sum() * CELL * CELL / 1e6)
    if os.path.exists("work/streams.json"): F["streams"] = json.load(open("work/streams.json"))
    if os.path.exists("work/run-record.npz"):
        # how long the stream in the Narrows runs on after high and low water at the wall
        r = np.load("work/run-record.npz"); names = list(r["names"])
        st, su = r["snap_t"], r["snap_u"]
        j, i = int(round(P["throat"][1] / 2)), int(round(P["throat"][0] / 2))
        u = su[:, j - 1:j + 2, i - 1:i + 2].mean(axis=(1, 2))               # eastward = ebbing
        sl = [(st[k] + (st[k + 1] - st[k]) * u[k] / (u[k] - u[k + 1]), "ebb begins" if u[k + 1] > u[k] else "flood begins")
              for k in range(len(u) - 1) if u[k] * u[k + 1] < 0]
        import computer
        m = (r["t"] > st[0] - 8) & (r["t"] < st[-1] + 2)
        tp = computer.turning_points(r["t"][m], r["rec"][m, names.index("sill")])
        lag = {"H": [], "L": []}
        for ts, what in sl:
            kind = "H" if what == "ebb begins" else "L"
            prev = [a for a, b, c in tp if c == kind and a <= ts + 0.5]
            if prev: lag[kind].append((ts - prev[-1]) * 60)
        F["slack_after_hw_min"] = float(np.mean(lag["H"])) if lag["H"] else None
        F["slack_after_lw_min"] = float(np.mean(lag["L"])) if lag["L"] else None
        # the fall of the surface through the Narrows: a channel cell just inside against one just outside, both always wet
        se, zb = r["snap_eta"], r["zb"]
        def chan(i0, j0):
            sub = zb[j0 - 4:j0 + 5, i0]; jj = j0 - 4 + int(np.argmin(sub)); return jj, i0
        ji, ii = chan(162, 116); jo, io = chan(178, 117)
        head = se[:, ji, ii] - se[:, jo, io]
        F["narrows_head_ebb_ft"] = float(head.max() / FT); F["narrows_head_flood_ft"] = float(-head.min() / FT)
        F["narrows_head_cells_depth"] = (float((se[:, ji, ii] - zb[ji, ii]).min()), float((se[:, jo, io] - zb[jo, io]).min()))
        # high water in the basin against high water at the wall (the basin gauge dries, so take the highest reading near each)
        tb, yb = r["t"], r["rec"][:, names.index("basin")]
        lagb = []
        for a_, b_, c_ in tp:
            if c_ != "H": continue
            w = (tb > a_ - 2.5) & (tb < a_ + 2.5)
            lagb.append((tb[w][np.argmax(yb[w])] - a_) * 60)
        F["basin_hw_late_min"] = float(np.mean(lagb))
        # low water within the bar against low water in the roads, over the whole month, at springs
        mm = r["t"] > 48
        ts_ = computer.turning_points(r["t"][mm], r["rec"][mm, names.index("sill")]); to_ = computer.turning_points(r["t"][mm], r["rec"][mm, names.index("roads")])
        dl, dh = [], []
        for a_, b_, c_ in to_:
            if c_ != "L" or b_ > -1.9: continue
            near = min((x for x in ts_ if x[2] == "L"), key=lambda x: abs(x[0] - a_))
            dl.append((near[0] - a_) * 60); dh.append(near[1] - b_)
        F["lw_springs_late_min"] = float(np.mean(dl)); F["lw_springs_higher_in"] = (float(np.mean(dh) / FT * 12), float(np.max(dh) / FT * 12)); F["lw_springs_n"] = len(dl)
        dh2 = [min((x for x in ts_ if x[2] == "H"), key=lambda x: abs(x[0] - a_))[0] - a_ for a_, b_, c_ in to_ if c_ == "H"]
        dh2 = [q for q in dh2 if abs(q) < 1.5]
        F["hw_late_min"] = float(np.mean(dh2) * 60)
    return F


if __name__ == "__main__":
    F = gather()
    for k, v in F.items():
        print(f"{k:18s}", v)
