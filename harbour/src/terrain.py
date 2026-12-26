"""
Grow a coast.

A landscape-evolution model (stream-power incision + uplift + hillslope creep)
is run on a block of land that tilts down to the east. A band of hard rock
runs north-south near the coast; soft rock lies behind it. Rivers do the
rest: they open a lowland in the soft rock and saw a gap through the hard.
Then the sea is let in.

Units: metres, years. Grid: row 0 is north, column 0 is west.
"""
import sys, math, heapq
import numpy as np
from numba import njit

NX, NY, DX = 640, 480, 20.0


def fractal(shape, beta, rng):
    ny, nx = shape
    f = np.fft.fft2(rng.standard_normal(shape))
    ky = np.fft.fftfreq(ny)[:, None]; kx = np.fft.fftfreq(nx)[None, :]
    k = np.sqrt(kx * kx + ky * ky); k[0, 0] = 1.0
    f *= k ** (-beta / 2.0)
    f[0, 0] = 0
    out = np.real(np.fft.ifft2(f))
    return (out - out.mean()) / out.std()


@njit(cache=True)
def fill(z, outlet):
    """Priority-flood with a small gradient, so every cell drains to an outlet."""
    ny, nx = z.shape
    zf = np.full(z.shape, np.inf)
    done = np.zeros(z.shape, np.bool_)
    heap = [(0.0, 0)]; heap.pop()
    for j in range(ny):
        for i in range(nx):
            if outlet[j, i]:
                zf[j, i] = z[j, i]; done[j, i] = True
                heapq.heappush(heap, (z[j, i], j * nx + i))
    eps = 1e-3
    while len(heap) > 0:
        h, idx = heapq.heappop(heap)
        j = idx // nx; i = idx % nx
        for dj in (-1, 0, 1):
            for di in (-1, 0, 1):
                if dj == 0 and di == 0: continue
                jj = j + dj; ii = i + di
                if jj < 0 or jj >= ny or ii < 0 or ii >= nx: continue
                if done[jj, ii]: continue
                done[jj, ii] = True
                d = eps * (1.4142 if (dj != 0 and di != 0) else 1.0)
                v = max(z[jj, ii], h + d)
                zf[jj, ii] = v
                heapq.heappush(heap, (v, jj * nx + ii))
    return zf


@njit(cache=True)
def receivers(zf, outlet, dx):
    ny, nx = zf.shape
    rcv = np.empty(ny * nx, np.int64); dist = np.ones(ny * nx)
    for j in range(ny):
        for i in range(nx):
            idx = j * nx + i
            rcv[idx] = idx
            if outlet[j, i]: continue
            best = 0.0
            for dj in (-1, 0, 1):
                for di in (-1, 0, 1):
                    if dj == 0 and di == 0: continue
                    jj = j + dj; ii = i + di
                    if jj < 0 or jj >= ny or ii < 0 or ii >= nx: continue
                    L = dx * (1.4142135 if (dj != 0 and di != 0) else 1.0)
                    s = (zf[j, i] - zf[jj, ii]) / L
                    if s > best:
                        best = s; rcv[idx] = jj * nx + ii; dist[idx] = L
    return rcv, dist


@njit(cache=True)
def area(order, rcv, cell):
    A = np.full(rcv.shape[0], cell)
    for k in range(order.shape[0] - 1, -1, -1):
        i = order[k]
        r = rcv[i]
        if r != i: A[r] += A[i]
    return A


@njit(cache=True)
def incise(z, order, rcv, dist, A, K, m, dt):
    zz = z.ravel()
    KK = K.ravel()
    for k in range(order.shape[0]):
        i = order[k]; r = rcv[i]
        if r == i: continue
        f = KK[i] * A[i] ** m * dt / dist[i]
        zz[i] = (zz[i] + f * zz[r]) / (1.0 + f)


def route(z, outlet):
    zf = fill(z, outlet)
    rcv, dist = receivers(zf, outlet, DX)
    order = np.argsort(zf.ravel(), kind="stable")
    A = area(order, rcv, DX * DX)
    return zf, rcv, dist, order, A


def grow(seed, steps=260, verbose=True):
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[0:NY, 0:NX]
    xn = x / (NX - 1); yn = y / (NY - 1)

    # ---- rock: a hard band near the coast, soft ground behind it
    wob = fractal((NY, NX), 3.2, rng) * 0.035
    band_c = 0.60 + 0.045 * np.sin(2.2 * yn + rng.uniform(0, 6)) + wob
    hard = np.exp(-((xn - band_c) / 0.045) ** 2)
    # the soft lowland: an ellipse west of the band
    cy = 0.50 + rng.uniform(-0.04, 0.04)
    soft = np.exp(-(((xn - 0.40) / 0.17) ** 2 + ((yn - cy) / 0.27) ** 2) ** 1.5)
    K = 2.2e-5 * (1.0 + 3.0 * soft) * (1.0 - 0.72 * hard)
    K *= np.exp(0.25 * fractal((NY, NX), 2.5, rng))

    # ---- uplift: none at the sea's edge, most in the far hills
    U = 1.5e-4 * np.clip((0.80 - xn) / 0.45, 0, 1.3) ** 0.8
    U *= (1.0 + 1.2 * hard) * (1.0 - 0.85 * soft)
    U *= (1 + 0.20 * fractal((NY, NX), 3.0, rng))

    # ---- starting surface: a tilted plain, roughened, with a hint of a valley
    z = 40.0 * (1 - xn) + 6.0 * fractal((NY, NX), 2.6, rng)
    gy = cy + 0.07 * np.sin(5.0 * xn + rng.uniform(0, 6)) + 0.04 * np.sin(11 * xn + rng.uniform(0, 6))
    z -= 14.0 * np.exp(-((yn - gy) / 0.05) ** 2)
    z -= z.min() - 0.0
    outlet = np.zeros((NY, NX), np.bool_); outlet[:, -1] = True
    z[:, -1] = 0.0

    dt = 4000.0; m = 0.45; D = 0.012
    for it in range(steps):
        zf, rcv, dist, order, A = route(z, outlet)
        z += U * dt
        z[:, -1] = 0.0
        incise(z, order, rcv, dist, A, K, m, dt)
        # hillslope creep
        zp = np.pad(z, 1, mode="edge")
        lap = (zp[:-2, 1:-1] + zp[2:, 1:-1] + zp[1:-1, :-2] + zp[1:-1, 2:] - 4 * z) / DX ** 2
        z += D * dt * lap
        z[:, -1] = 0.0
        if verbose and it % 40 == 0:
            print(f"  step {it:3d}  max {z.max():6.1f}  mean {z.mean():6.1f}", flush=True)
    zf, rcv, dist, order, A = route(z, outlet)
    return dict(z=z, zf=zf, A=A.reshape(NY, NX), rcv=rcv, K=K, hard=hard, soft=soft)


def hillshade(z, dx=DX, az=315, alt=40, zfac=2.0):
    gy, gx = np.gradient(z * zfac, dx)
    slope = np.pi / 2 - np.arctan(np.hypot(gx, gy))
    aspect = np.arctan2(gy, -gx)   # row 0 is north
    azr = math.radians(360 - az + 90); altr = math.radians(alt)
    hs = np.sin(altr) * np.sin(slope) + np.cos(altr) * np.cos(slope) * np.cos(azr - aspect)
    return np.clip(hs, 0, 1)


def preview(z, sea, path, A=None):
    from PIL import Image
    hs = hillshade(z)
    land = z > sea
    img = np.zeros(z.shape + (3,))
    base = np.array([0.93, 0.90, 0.82])
    img[:] = base * (0.45 + 0.6 * hs[..., None])
    d = np.clip((sea - z) / 40.0, 0, 1)
    water = np.stack([0.80 - 0.5 * d, 0.88 - 0.4 * d, 0.92 - 0.25 * d], -1)
    img[~land] = water[~land]
    if A is not None:
        riv = (A > 2.5e6) & land
        img[riv] = [0.2, 0.35, 0.6]
    Image.fromarray((np.clip(img, 0, 1) * 255).astype(np.uint8)).save(path)


if __name__ == "__main__":
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    r = grow(seed)
    np.savez_compressed(f"work/land-{seed}.npz", **r)
    z=r["z"]; A=r["A"]
    # main stem: follow the biggest river up from the hard band
    j,i=np.unravel_index(np.argmax(np.where(np.arange(NX)[None,:]==int(0.5*NX),A,0)),A.shape)
    print("main stem at x=0.5: row",j,"A km2",A[j,i]/1e6,"z",z[j,i])
    for xi in range(60,NX,40):
        jj=np.argmax(A[:,xi]); print(f"   x={xi:3d} row={jj:3d} A={A[jj,xi]/1e6:6.1f} km2 z={z[jj,xi]:6.1f}")
    for sea in (22, 27):
        preview(r["z"], sea, f"work/land-{seed}-sea{sea}.png", r["A"])
    print("relief", r["z"].max())
