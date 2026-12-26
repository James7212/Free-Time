"""Shared geometry for the chart: the surveyed surface, the sheet, contours, paths."""
import math
import numpy as np
from scipy import ndimage as ndi
import contourpy

FT = 0.3048
FM = 1.8288
CELL = 20.0                # metres per cell of the surveyed grid
UP = 2                     # the surface is refined this much before contouring
S = 10.0                   # sheet pixels per survey cell  (so 0.5 px per metre)
X0, X1, Y0, Y1 = 120, 640, 40, 440     # the window of the survey shown on the sheet (cells)
MARGIN = 300
W = int((X1 - X0) * S); H = int((Y1 - Y0) * S)
SHEET_W = W + 2 * MARGIN; SHEET_H = H + 2 * MARGIN
PX_PER_M = S / CELL
SEA_MILE = 1852.0


def load_surface():
    b = np.load("work/bathy.npz")
    h = b["h"]
    hf = ndi.zoom(h, UP, order=3)
    return h, hf, b


def to_sheet(i, j):
    """Survey cell coordinates (col, row; fractional allowed) -> sheet px (within the chart frame)."""
    return (np.asarray(i) - X0) * S, (np.asarray(j) - Y0) * S


def contours(hf, level):
    ny, nx = hf.shape
    # cell centres of the refined grid in survey-cell coordinates
    xs = (np.arange(nx) + 0.5) / UP - 0.5
    ys = (np.arange(ny) + 0.5) / UP - 0.5
    cg = contourpy.contour_generator(x=(xs - X0) * S, y=(ys - Y0) * S, z=hf, name="serial")
    return [np.asarray(l) for l in cg.lines(level)]


def chaikin(p, n=1):
    closed = np.allclose(p[0], p[-1])
    for _ in range(n):
        if closed:
            q = 0.75 * p[:-1] + 0.25 * p[1:]; r = 0.25 * p[:-1] + 0.75 * p[1:]
            out = np.empty((2 * len(q), 2)); out[0::2] = q; out[1::2] = r
            p = np.vstack([out, out[:1]])
        else:
            q = 0.75 * p[:-1] + 0.25 * p[1:]; r = 0.25 * p[:-1] + 0.75 * p[1:]
            out = np.empty((2 * len(q), 2)); out[0::2] = q; out[1::2] = r
            p = np.vstack([p[:1], out, p[-1:]])
    return p


def simplify(p, tol=0.35):
    """Radial + perpendicular-distance thinning (cheap Douglas-Peucker)."""
    if len(p) < 3: return p
    keep = np.zeros(len(p), bool); keep[0] = keep[-1] = True
    stack = [(0, len(p) - 1)]
    while stack:
        a, b = stack.pop()
        if b <= a + 1: continue
        seg = p[b] - p[a]; L = math.hypot(*seg)
        pts = p[a + 1:b] - p[a]
        if L < 1e-9: d = np.hypot(pts[:, 0], pts[:, 1])
        else: d = np.abs(pts[:, 0] * seg[1] - pts[:, 1] * seg[0]) / L
        k = int(np.argmax(d))
        if d[k] > tol:
            k += a + 1; keep[k] = True
            stack.append((a, k)); stack.append((k, b))
    return p[keep]


def clip_lines(lines, margin=0.0):
    """Drop lines wholly outside the frame (the SVG clip path does the trimming)."""
    out = []
    for l in lines:
        if l[:, 0].max() < -margin or l[:, 0].min() > W + margin or l[:, 1].max() < -margin or l[:, 1].min() > H + margin:
            continue
        out.append(l)
    return out


def path_d(p, close=False):
    s = "M" + " ".join(f"{x:.1f},{y:.1f}" for x, y in p)
    return s + ("Z" if close else "")


def length(p):
    return float(np.hypot(*np.diff(p, axis=0).T).sum())


def resample(p, step):
    """Points every `step` px along polyline p, with tangents."""
    seg = np.diff(p, axis=0); L = np.hypot(seg[:, 0], seg[:, 1]); cum = np.concatenate([[0], np.cumsum(L)])
    if cum[-1] < step: return np.empty((0, 2)), np.empty((0, 2))
    s = np.arange(step / 2, cum[-1], step)
    k = np.clip(np.searchsorted(cum, s) - 1, 0, len(L) - 1)
    t = (s - cum[k]) / np.maximum(L[k], 1e-9)
    pts = p[k] + seg[k] * t[:, None]
    tan = seg[k] / np.maximum(L[k], 1e-9)[:, None]
    return pts, tan


def sample(field, x, y):
    """Bilinear sample of a survey-grid field at sheet px coordinates."""
    scalar = np.ndim(x) == 0
    x = np.atleast_1d(np.asarray(x, float)); y = np.atleast_1d(np.asarray(y, float))
    out = ndi.map_coordinates(np.asarray(field, float), [y / S + Y0, x / S + X0], order=1, mode="nearest")
    return float(out[0]) if scalar else out
