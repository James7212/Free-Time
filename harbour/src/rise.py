"""
Raising the land.

The same month of sea, the same sky and the same weather, run through the harbour three times:
as surveyed, with the land 16 cm higher (forty winters at 4 mm a year), and with it a metre higher.
Because the sea outside is identical to the last decimal, every difference at the wall is the harbour's.

    python3 src/rise.py        (after run_sea.py rise 0.16 forty  and  run_sea.py rise 1.00 far)
"""
import sys, json, math
import numpy as np
sys.path.insert(0, "src")
import computer, figs
import reduce as R
from sea import DXM

FT, KN = 0.3048, 0.514444
NAMES = R.ELEVEN + ["L2"]
RUNS = [("as surveyed", "work/run-record.npz", 0.0), ("forty winters", "work/run-rise-forty.npz", 0.16),
        ("two hundred and fifty years", "work/run-rise-far.npz", 1.00)]


def tides(t, y):
    """High and low waters between the 3rd and the 31st, as arrays (t, h)."""
    m = (t >= 48) & (t <= 743)
    tp = computer.turning_points(t[m][::5], y[m][::5])            # five-minute ordinates are plenty
    H = np.array([(a, b) for a, b, c in tp if c == "H"]); L = np.array([(a, b) for a, b, c in tp if c == "L"])
    return H, L


def pair(A, B, tol=1.5):
    """Match turning points of two runs by time; returns indices into each."""
    ia, ib = [], []
    for i, (ta, _) in enumerate(A):
        j = int(np.argmin(np.abs(B[:, 0] - ta)))
        if abs(B[j, 0] - ta) < tol: ia.append(i); ib.append(j)
    return np.array(ia), np.array(ib)


def one(name, f, rise):
    r = np.load(f); names = [str(x) for x in r["names"]]; t = r["t"]
    wall = r["rec"][:, names.index("sill")]; roads = r["rec"][:, names.index("roads")]
    th, yh = R.hourly(t, wall, 48.0, 48.0 + 29 * 24)
    c, z0, res = computer.analyse(th, yh, R.EPOCH_REC, NAMES)
    H, L = tides(t, wall); Hs, Ls = tides(t, roads)
    # the spring tide of the 10th: prism above the narrows, flow, streams
    st, se, su, sv, zb = r["snap_t"], r["snap_eta"], r["snap_u"], r["snap_v"], r["zb"]
    d = np.maximum(se - zb[None], 0.0)
    V = d[:, :, :170].sum(axis=(1, 2)) * DXM * DXM
    Q = (su[:, 95:140, 170] * d[:, 95:140, 170]).sum(axis=1) * DXM
    j, i = 115, 170                                                  # mid-channel in the narrows
    sp = np.hypot(su[:, j - 1:j + 2, i - 1:i + 2].mean(axis=(1, 2)), sv[:, j - 1:j + 2, i - 1:i + 2].mean(axis=(1, 2)))
    uu = su[:, j - 1:j + 2, i - 1:i + 2].mean(axis=(1, 2))
    basin = slice(60, 200), slice(40, 170)
    wet = (d[:, basin[0], basin[1]] > 0.05) & (zb[basin] < 3.6 + rise)[None]
    return dict(name=name, rise=rise, t=t, wall=wall, roads=roads, consts=c, z0=z0, resid=float(res.std()), H=H, L=L, Hs=Hs, Ls=Ls,
                prism=float(V.max() - V.min()), peakQ=float(np.abs(Q).max()),
                flood_kn=float(sp[uu < 0].max() / KN), ebb_kn=float(sp[uu > 0].max() / KN),
                wet_hw=float(wet.sum(axis=(1, 2)).max() * DXM * DXM), wet_lw=float(wet.sum(axis=(1, 2)).min() * DXM * DXM),
                snap=(st, se, zb))


def main():
    runs = [one(*x) for x in RUNS if __import__("os").path.exists(x[1])]
    base = runs[0]
    out = []
    for q in runs:
        # high waters against the sea: the same tide in the two harbours
        ia, ib = pair(base["H"], q["H"]); dH = q["H"][ib, 1] - base["H"][ia, 1]; dtH = (q["H"][ib, 0] - base["H"][ia, 0]) * 60
        top = base["H"][ia, 1] >= np.quantile(base["H"][ia, 1], 2 / 3)          # the springs third
        ja, jb = pair(base["L"], q["L"]); dL = q["L"][jb, 1] - base["L"][ja, 1]; dtL = (q["L"][jb, 0] - base["L"][ja, 0]) * 60
        low = base["L"][ja, 1] <= np.quantile(base["L"][ja, 1], 1 / 3)
        # low water inside against low water in the roads, same run
        ka, kb = pair(q["L"], q["Ls"]); hold = q["L"][ka, 1] - q["Ls"][kb, 1]; lag = (q["L"][ka, 0] - q["Ls"][kb, 0]) * 60
        lows = q["Ls"][kb, 1] <= np.quantile(q["Ls"][kb, 1], 1 / 3)
        # what she would see: her 1893 figures laid on this water, the gauge fixed to the land
        m = (q["t"] >= 48) & (q["t"] <= 743)
        fig = computer.predict(base["consts"], base["z0"], R.EPOCH_REC, q["t"][m])
        diff = (q["wall"][m] - q["rise"]) - fig
        diff0 = base["wall"][m] - fig
        shape = (diff - diff.mean()) - (diff0 - diff0.mean())                   # what the changed harbour adds to the difference
        c = q["consts"]
        row = dict(name=q["name"], rise_m=q["rise"], Z0=q["z0"], dZ0_cm=(q["z0"] - base["z0"]) * 100,
                   M2=c["M2"], S2=c["S2"], N2=c["N2"], M4=c["M4"], M6=c["M6"], MS4=c["MS4"], L2=c["L2"],
                   hw_change_cm=float(dH.mean() * 100), hw_change_springs_cm=float(dH[top].mean() * 100), hw_later_min=float(dtH.mean()),
                   lw_change_cm=float(dL.mean() * 100), lw_change_springs_cm=float(dL[low].mean() * 100), lw_later_min=float(dtL[low].mean()),
                   lw_held_springs_cm=float(hold[lows].mean() * 100), lw_held_max_cm=float(hold.max() * 100), lw_lag_springs_min=float(lag[lows].mean()),
                   lw_held_neaps_cm=float(hold[~lows].mean() * 100),
                   prism_Mm3=q["prism"] / 1e6, peak_flow=q["peakQ"], narrows_flood_kn=q["flood_kn"], narrows_ebb_kn=q["ebb_kn"],
                   basin_wet_hw_km2=q["wet_hw"] / 1e6, basin_wet_lw_km2=q["wet_lw"] / 1e6,
                   she_reads_fall_cm=float(-(diff.mean() - diff0.mean()) * 100), shape_rms_cm=float(shape.std() * 100),
                   shape_max_cm=float(np.abs(shape).max() * 100), range_springs_m=float(np.mean(np.sort(q["H"][:, 1])[-8:]) - np.mean(np.sort(q["L"][:, 1])[:8])))
        out.append(row)
    for k in out[0]:
        if k == "name": print(f"{'':24s}" + "".join(f"{r['name'][:22]:>26s}" for r in out)); continue
        def fmt(v):
            if isinstance(v, (tuple, list)): return f"{v[0]:.3f} m {v[1]:5.1f} deg"
            return f"{v:.2f}"
        print(f"{k:24s}" + "".join(f"{fmt(r[k]):>26s}" for r in out))
    json.dump(out, open("work/rise.json", "w"), indent=1)

    # ---- a figure: one day of springs at the wall, in the three harbours, with the sea outside
    t = base["t"]; m = (t >= 216) & (t <= 242)
    styles = [dict(width=1.7), dict(width=1.2, dash="7 4"), dict(width=1.5, color="#8a8474")]
    series = [(t[m][::4] - 216, base["roads"][m][::4] / FT, dict(width=0.8, dash="1.5 4"))]
    for q, st in zip(runs, styles):
        series.append((q["t"][m][::4] - 216, q["wall"][m][::4] / FT, st))
    svg = figs.lineplot(series, (0, 26), (-9, 9), [(h, f"{h}h") for h in range(0, 27, 3)], [(v, f"{v:+d}" if v else "0") for v in range(-8, 9, 4)],
                        width=1500, height=500, ylabel="feet about the mean level of the sea", zero=0,
                        xlabel="10 November 1893 at the harbour wall: as surveyed (black), forty winters on (dashed), 250 years on (grey); the sea in the roads dotted")
    open("work/fig-rise.svg", "w").write(svg)
    # ---- and the basin at the top of that tide, three times: what is wet
    return out


if __name__ == "__main__":
    main()
