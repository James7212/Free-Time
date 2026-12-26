"""
The computer's work.

1. From a month of hourly heights read off the gauge, find the harmonic
   constants of the port (least squares on the hourly ordinates; K2 and P1
   inferred from S2 and K1 as a short record requires).
2. From the constants, predict the tide for any date.
3. Draw up the table: times and heights of high and low water.
"""
import sys, math, json
from datetime import datetime, timedelta
import numpy as np
sys.path.insert(0, "src")
import astro

# constituents that a month cannot separate from a neighbour are tied to it: (child, parent, amplitude ratio)
INFER = [("K2", "S2", 0.272), ("P1", "K1", 0.331)]


def analyse(t_hours, height, epoch, names, infer=INFER):
    """Least-squares harmonic analysis. Returns ({name: (H, g)}, Z0, residual)."""
    t = np.asarray(t_hours, float); y = np.asarray(height, float)
    mid = float(t.mean())
    cols = [np.ones_like(t)]
    for n in names:
        V0, f, u = astro.argument(n, epoch, mid)
        ph = np.radians(V0 + u + astro.speed(n) * t)
        c, s = f * np.cos(ph), f * np.sin(ph)
        for child, parent, ratio in infer:
            if parent == n:
                V0c, fc, uc = astro.argument(child, epoch, mid)
                phc = np.radians(V0c + uc + astro.speed(child) * t)
                c = c + ratio * fc * np.cos(phc); s = s + ratio * fc * np.sin(phc)
        cols += [c, s]
    Amat = np.stack(cols, 1)
    coef, *_ = np.linalg.lstsq(Amat, y, rcond=None)
    out = {}
    for k, n in enumerate(names):
        a, b = coef[1 + 2 * k], coef[2 + 2 * k]
        out[n] = (float(math.hypot(a, b)), float(math.degrees(math.atan2(b, a)) % 360))
    for child, parent, ratio in infer:
        if parent in out:
            out[child] = (out[parent][0] * ratio, out[parent][1])
    return out, float(coef[0]), y - Amat @ coef


def predict(consts, z0, epoch, t_hours):
    """Height at t_hours after epoch. Nodal factors follow the date, a month at a time."""
    t = np.asarray(t_hours, float)
    out = np.full(t.shape, z0)
    if t.size == 0: return out
    block = 24.0 * 30
    k0, k1 = int(math.floor(t.min() / block)), int(math.floor(t.max() / block))
    for k in range(k0, k1 + 1):
        m = (t >= k * block) & (t < (k + 1) * block)
        if not m.any(): continue
        for n, (H, g) in consts.items():
            V0, f, u = astro.argument(n, epoch, (k + 0.5) * block)
            out[m] += f * H * np.cos(np.radians(V0 + u + astro.speed(n) * t[m] - g))
    return out


def turning_points(t, y):
    """High and low waters of a series: [(t, height, 'H'|'L')], refined by a parabola through three points."""
    out = []
    for i in range(1, len(y) - 1):
        if (y[i] > y[i - 1] and y[i] >= y[i + 1]) or (y[i] < y[i - 1] and y[i] <= y[i + 1]):
            a, b, c = y[i - 1], y[i], y[i + 1]
            den = a - 2 * b + c
            off = 0.5 * (a - c) / den if den != 0 else 0.0
            tt = t[i] + off * (t[i + 1] - t[i])
            hh = b - 0.25 * (a - c) * off
            out.append((float(tt), float(hh), "H" if b > a else "L"))
    # merge any wobbles closer than two hours (keep the more extreme)
    merged = []
    for p in out:
        if merged and p[0] - merged[-1][0] < 2.0 and p[2] == merged[-1][2]:
            if (p[2] == "H" and p[1] > merged[-1][1]) or (p[2] == "L" and p[1] < merged[-1][1]): merged[-1] = p
        else:
            merged.append(p)
    return merged


def true_elongation(dt):
    """Moon's elongation from the sun in degrees, with the principal inequalities (good to about an hour of time)."""
    s, h, p, N = astro.longitudes(dt)
    d = (dt - astro.J1900).total_seconds() / 86400.0 / 36525.0
    p1 = 281.220833 + 1.719175 * d
    D = math.radians(s - h); Mm = math.radians(s - p); Ms = math.radians(h - p1)
    e = (s - h) + 6.289 * math.sin(Mm) - 1.274 * math.sin(Mm - 2 * D) + 0.658 * math.sin(2 * D) \
        + 0.214 * math.sin(2 * Mm) - 0.186 * math.sin(Ms) - 1.915 * math.sin(Ms) - 0.059 * math.sin(2 * Mm - 2 * D) \
        - 0.057 * math.sin(Mm - 2 * D + Ms) + 0.053 * math.sin(Mm + 2 * D) + 0.046 * math.sin(2 * D - Ms) \
        + 0.041 * math.sin(Mm - Ms) - 0.035 * math.sin(D) - 0.030 * math.sin(Mm + Ms)
    return e % 360.0


def moon_phases(start, days):
    """[(datetime, 0|1|2|3)] for new, first quarter, full, last quarter, within the span."""
    out = []
    step = timedelta(hours=1)
    t = start; prev = true_elongation(t)
    for k in range(int(days * 24)):
        t2 = t + step; cur = true_elongation(t2)
        for q, target in enumerate((0.0, 90.0, 180.0, 270.0)):
            a = (prev - target + 180) % 360 - 180; b = (cur - target + 180) % 360 - 180
            if a < 0 <= b and b - a < 10:
                frac = -a / (b - a)
                out.append((t + step * frac, q))
        t, prev = t2, cur
    return out


if __name__ == "__main__":
    # check the phases against a new moon I am sure of
    for when, q in moon_phases(datetime(1899, 12, 30), 4):
        print("phase", q, when, "(true new moon: 1900 Jan 1, 13:52 GMT)")
    # check the analysis on a tide whose constants are known: the open sea's own
    from sea import OCEAN
    epoch = datetime(1893, 11, 1)
    t = np.arange(48, 48 + 29 * 24, 1.0)
    y = astro.synth(OCEAN, epoch, t) + 0.3
    names = ["M2", "S2", "N2", "K1", "O1", "Q1", "M4", "MS4", "M6"]
    c, z0, res = analyse(t, y, epoch, names)
    print(f"Z0 {z0:.3f}   residual rms {res.std():.4f} m")
    for n in sorted(c, key=lambda n: -c[n][0]):
        tr = OCEAN.get(n)
        print(f"  {n:4s} H {c[n][0]:.3f} g {c[n][1]:6.1f}" + (f"    (sea: {tr[0]:.3f} {tr[1]:6.1f})" if tr else ""))
