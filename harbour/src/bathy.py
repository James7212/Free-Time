"""
Let the sea in, and let it do what the sea does to a drowned valley:
fill the basin with mud to about half-tide, keep the creeks open,
scour the narrows, and throw up a bar outside.

Output heights are metres relative to mean sea level, positive up.
"""
import sys, heapq, math
import numpy as np
from numba import njit
from scipy import ndimage as ndi
sys.path.insert(0, "src")
from terrain import NX, NY, DX, fractal

SEED = 2
SEA = 29.0                 # how far the sea is let in, metres above the model's base level
BASIN_C = (250, 230)
HW = 2.6                   # a little above high water springs


@njit(cache=True)
def geodesic(passable, src_j, src_i, dx):
    ny, nx = passable.shape
    D = np.full(passable.shape, np.inf)
    heap = [(0.0, src_j * nx + src_i)]
    D[src_j, src_i] = 0.0
    while len(heap) > 0:
        d, idx = heapq.heappop(heap)
        j = idx // nx; i = idx % nx
        if d > D[j, i]: continue
        for dj in (-1, 0, 1):
            for di in (-1, 0, 1):
                if dj == 0 and di == 0: continue
                jj = j + dj; ii = i + di
                if jj < 0 or jj >= ny or ii < 0 or ii >= nx: continue
                if not passable[jj, ii]: continue
                nd = d + dx * (1.4142135 if (dj != 0 and di != 0) else 1.0)
                if nd < D[jj, ii]:
                    D[jj, ii] = nd
                    heapq.heappush(heap, (nd, jj * nx + ii))
    return D


THROAT = (340, 231)        # (col, row): where the basin empties into the harbour reach
MOUTH = (418, 239)         # where the reach opens to the bay


def creeks(inside, A, rcv, a_norm, rng, thresh=1.2e6):
    """Trace the drowned river courses inside the basin, smooth them, loosen them into meanders,
    and paint them back onto the grid. Returns the network coordinate (0..1) on creek cells, else 0."""
    ny, nx = inside.shape
    is_ch = (inside & (A > thresh)).ravel()
    idx_ch = np.flatnonzero(is_ch)
    has_up = np.zeros(ny * nx, bool)
    for i in idx_ch:
        r_ = rcv[i]
        if r_ != i and is_ch[r_]: has_up[r_] = True
    heads = [i for i in idx_ch if not has_up[i]]
    heads.sort(key=lambda i: -A.ravel()[i])
    # longest (largest) first, so trunks are traced whole and tributaries stop where they join
    seen = np.zeros(ny * nx, bool)
    lines = []
    order = sorted(heads, key=lambda i: A.ravel()[i])          # smallest heads first does not matter; trace all
    # trace each head down to the first already-seen cell
    paths = []
    for hd in heads:
        p = [hd]; i = hd
        while True:
            r_ = rcv[i]
            if r_ == i or not is_ch[r_]: break
            p.append(r_)
            i = r_
        paths.append(p)
    paths.sort(key=len, reverse=True)
    out = np.zeros((ny, nx))
    for p in paths:
        cut = len(p)
        for k, i in enumerate(p):
            if seen[i]: cut = k + 1; break
        p = p[:cut]
        for i in p: seen[i] = True
        if len(p) < 4: continue
        xy = np.array([(i % nx, i // nx) for i in p], float)
        av = a_norm.ravel()[p]
        # smooth the staircase
        sm = np.stack([ndi.gaussian_filter1d(xy[:, 0], 5, mode="nearest"), ndi.gaussian_filter1d(xy[:, 1], 5, mode="nearest")], 1)
        sm[0] = xy[0]; sm[-1] = xy[-1]
        seg = np.diff(sm, axis=0); L = np.hypot(seg[:, 0], seg[:, 1]) + 1e-9
        sdist = np.concatenate([[0], np.cumsum(L)])
        tan = np.gradient(sm, axis=0); tan /= np.hypot(tan[:, 0], tan[:, 1])[:, None] + 1e-9
        nrm = np.stack([-tan[:, 1], tan[:, 0]], 1)
        wcell = (22.0 + 95.0 * av) / DX                       # creek half-width in cells
        lam = 11.0 * (wcell + 1.0)                            # meander wavelength
        ph = rng.uniform(0, 6.28); ph2 = rng.uniform(0, 6.28)
        phase = np.cumsum(np.concatenate([[0], L]) / lam) * 2 * np.pi
        amp = 1.4 * (wcell + 0.6) * np.minimum(1.0, np.minimum(sdist, sdist[-1] - sdist) / 12.0)
        off = amp * (np.sin(phase + ph) + 0.45 * np.sin(0.53 * phase + ph2))
        mp = sm + nrm * off[:, None]
        # paint, densely
        for k in range(len(mp) - 1):
            n = int(max(2, 3 * np.hypot(*(mp[k + 1] - mp[k]))))
            for t in np.linspace(0, 1, n, endpoint=False):
                x_, y_ = mp[k] * (1 - t) + mp[k + 1] * t
                ix, iy = int(round(x_)), int(round(y_))
                if 0 <= ix < nx and 0 <= iy < ny and inside[iy, ix]:
                    out[iy, ix] = max(out[iy, ix], av[k], 1e-3)
    return out


def cut_column(wet, col, row):
    """Close the water along one meridian, through the run of wet cells containing `row`."""
    a = row
    while a > 0 and wet[a - 1, col]: a -= 1
    b = row
    while b < wet.shape[0] - 1 and wet[b + 1, col]: b += 1
    out = wet.copy(); out[a:b + 1, col] = False
    return out


def build():
    r = np.load(f"work/land-{SEED}.npz")
    z = r["z"]; A = r["A"]
    rng = np.random.default_rng(77)
    h0 = z - SEA
    wet = h0 < HW
    cut = cut_column(cut_column(wet, *THROAT), *MOUTH)
    lab, n = ndi.label(cut)
    inside = lab == lab[BASIN_C[1], BASIN_C[0]]
    reach = lab == lab[236, 380]
    outside = wet & ~inside & ~reach
    reach = wet & ~inside & ~outside
    Dt = geodesic(wet, THROAT[1], THROAT[0], DX)       # distance through water from the throat
    Dm = geodesic(wet, MOUTH[1], MOUTH[0], DX)         # ... and from the mouth
    Din = np.where(inside, Dt, 0.0)
    dshore = ndi.distance_transform_edt(wet) * DX

    h = h0.copy()

    # ---- the open sea: soften the drowned valleys under sand
    hs = ndi.gaussian_filter(h0, 5.0); hs2 = ndi.gaussian_filter(h0, 11.0)
    w = np.clip(-h0 / 8.0, 0, 1) * 0.75
    w2 = np.clip((-h0 - 10.0) / 8.0, 0, 1) * 0.8                 # deep water: smoother still
    hsea = h0 * (1 - w) + hs * w
    hsea = hsea * (1 - w2) + hs2 * w2
    h[outside] = hsea[outside]

    # ---- the basin: mud to about half-tide, creeks kept open along the old rivers
    a_norm = np.sqrt(np.clip(A / 8.0e7, 0, 1))                  # 0..1 along the network
    chan_a = creeks(inside, A, r["rcv"], a_norm, rng)           # the old courses, loosened into meanders
    chan = chan_a > 0
    depth_c = 0.6 + 6.5 * chan_a                                # creek depth below MSL
    width_c = 22.0 + 95.0 * chan_a
    dist, (ij, ii) = ndi.distance_transform_edt(~chan, return_indices=True)
    dist *= DX
    dc = depth_c[ij, ii]; wc = width_c[ij, ii]
    far = np.clip(Din / 3200.0, 0, 1)
    flat = -1.1 + 2.3 * far + 0.35 * fractal((NY, NX), 3.0, rng)    # flats rise away from the throat
    flat += 1.0 * np.exp(-dshore / 120.0)                           # and toward the shore: saltings
    g = np.exp(-(dist / wc) ** 2)
    fill = np.minimum(-dc * g + flat * (1 - g), flat)
    hb = np.maximum(h0, fill)
    trough = -np.minimum(11.5, 0.3 + dshore / 16.0) + 0.3 * fractal((NY, NX), 3.0, rng)
    t = np.clip(Din / 500.0, 0, 1) ** 1.5                           # ease in from the scoured throat
    hb = np.maximum(h0, hb * t + trough * (1 - t))
    h[inside] = hb[inside]

    # ---- the harbour reach: a scoured trough with shelving sides
    h[reach] = np.maximum(h0, trough)[reach]

    # ---- outside the mouth: the channel shoals seaward to the bar, an arc of sand thrown up
    #      where the ebb loses its way. Nothing about it is quite regular.
    yy, xx = np.mgrid[0:NY, 0:NX]
    ex = (xx - MOUTH[0]) * DX; ey = (yy - MOUTH[1]) * DX
    d0 = np.hypot(ex, ey)
    theta = np.degrees(np.arctan2(-ey, ex))                       # 0 = east, positive toward north
    lump = fractal((NY, NX), 3.4, rng)
    d = d0 * (1.0 + 0.10 * lump) * (1.0 + 0.0022 * theta)         # the arc is nearer on the south side
    d = np.where(outside, d, np.inf)
    R = 1020.0
    fair = 9.0                                                    # the fairway crosses the bar a little north of east
    off = np.abs(theta - fair)
    crest = -(2.35 + 1.37) + 2.9 * (1 - np.exp(-(off / 24.0) ** 2))       # 4 1/2 ft at datum in the fairway; banks either side
    crest += 2.2 * np.exp(-dshore / 150.0) + 0.30 * fractal((NY, NX), 3.0, rng)
    seaward = np.maximum(d - R, 0.0); landward = np.maximum(R - d, 0.0)
    ridge = crest - 7.5 * (1 - np.exp(-(seaward / 230.0) ** 2)) - 0.016 * seaward \
                  - (7.0 - 2.6 * (1 - np.exp(-(off / 30.0) ** 2))) * (1 - np.exp(-(landward / 300.0) ** 2))
    h = np.where(outside, np.maximum(h, ridge), h)

    # ---- the sea does not keep seams: ease the bed where the rules change, and lightly everywhere
    def wet_blur(f, sg):
        return ndi.gaussian_filter(np.where(wet, f, 0.0), sg) / np.maximum(ndi.gaussian_filter(wet.astype(float), sg), 1e-6)
    hsm = wet_blur(h, 3.0)
    for (cx, cy), half in ((MOUTH, 16), (THROAT, 9)):
        wgt = np.exp(-((xx - cx) / half) ** 2) * (np.abs(yy - cy) < 60)
        h = np.where(wet & (h < 0.5), h * (1 - wgt) + hsm * wgt, h)
    under = wet & (h < -1.0) & ~inside
    h = np.where(under, wet_blur(h, 1.2), h)

    # ---- a few dangers: lumps of the hard band standing out of the sand
    for (cx, cy, top, sg, el, ang) in [(521, 196, 1.1, 2.2, 1.7, 0.5), (528, 203, -3.3, 1.6, 1.3, 1.2),
                                       (506, 312, 1.5, 2.2, 2.0, 2.3), (549, 268, -5.4, 3.0, 1.5, 0.2)]:
        ca, sa = math.cos(ang), math.sin(ang)
        u = (xx - cx) * ca + (yy - cy) * sa; v = -(xx - cx) * sa + (yy - cy) * ca
        rr = np.sqrt((u / el) ** 2 + v ** 2) / sg
        rock = top - 2.2 * rr ** 1.5 * (1 + 0.45 * lump) - 0.8 * (lump - lump[cy, cx])
        h = np.where(outside & (rr < 4), np.maximum(h, rock), h)
    h = np.where(wet, h, h0)
    return dict(h=h, inside=inside, outside=outside, reach=reach, Dm=Dm, Dt=Dt, A=A, dshore=dshore, chan=chan)


def preview(h, path, scale=2):
    from PIL import Image
    from terrain import hillshade
    hs = hillshade(np.maximum(h, 0) )
    img = np.zeros(h.shape + (3,))
    img[:] = np.array([0.93, 0.90, 0.82]) * (0.5 + 0.55 * hs[..., None])
    CD = -2.35
    d = CD - h                 # depth below datum
    bands = [(-99, 0, (0.80, 0.74, 0.55)),   # dries
             (0, 1.83, (0.72, 0.86, 0.90)), (1.83, 5.5, (0.62, 0.80, 0.90)), (5.5, 9.1, (0.52, 0.72, 0.88)),
             (9.1, 18.3, (0.42, 0.62, 0.84)), (18.3, 99, (0.32, 0.50, 0.78))]
    for lo, hi, c in bands:
        m = (h < 2.35) & (d >= lo) & (d < hi)
        img[m] = c
    im = Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8))
    im.resize((h.shape[1] * scale, h.shape[0] * scale), Image.LANCZOS).save(path)


if __name__ == "__main__":
    r = build()
    np.savez_compressed("work/bathy.npz", **r)
    preview(r["h"], "work/bathy.png")
    h = r["h"]
    print("basin area km2 below HW:", (r["inside"]).sum() * DX * DX / 1e6,
          " below MSL:", (r["inside"] & (h < 0)).sum() * DX * DX / 1e6,
          " below datum:", (r["inside"] & (h < -2.35)).sum() * DX * DX / 1e6)
