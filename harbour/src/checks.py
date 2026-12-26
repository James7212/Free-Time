"""
"It looks right" is where to be careful. Two checks on the sea that do not
depend on how it looks.

1. Water is conserved: the rate at which the basin's volume changes must equal
   the flow through the Narrows, at every moment.
2. The rate of the stream in the Narrows should be about what the tidal prism
   demands: the volume that must pass, over the time it has to pass in, through
   the section it has to pass through.
"""
import sys, json
import numpy as np
sys.path.insert(0, "src")

DX = 40.0


def main(f="work/run-record.npz"):
    r = np.load(f)
    st, se, su, zb = r["snap_t"], r["snap_eta"], r["snap_u"], r["zb"]
    d = np.maximum(se - zb[None], 0.0)
    out = dict(sections={})
    k = slice(2, -2)
    for ic, name, rows in ((170, "the narrows", slice(95, 140)), (185, "the reach", slice(95, 140)), (205, "near the mouth", slice(90, 150))):
        V = d[:, :, :ic].sum(axis=(1, 2)) * DX * DX                   # water west of the section
        Q = (su[:, rows, ic] * d[:, rows, ic]).sum(axis=1) * DX        # eastward flow through it, from cell-centred velocities
        dV = np.gradient(V, st * 3600.0)
        ratio = float(np.sum(-dV[k] * Q[k]) / np.sum(dV[k] ** 2)); corr = float(np.corrcoef(-dV[k], Q[k])[0, 1])
        out["sections"][name] = dict(flow_over_volume_change=ratio, correlation=corr)
        print(f"{name:15s} flow / (-dV/dt) = {ratio:.3f}   correlation {corr:.4f}")
        if ic == 170:
            area = d[:, rows, ic].sum(axis=1) * DX
            prism = float(V.max() - V.min())
            out.update(prism_m3=prism, peak_flow_model=float(np.abs(Q).max()), peak_flow_if_sinusoidal=float(np.pi * prism / (12.42 * 3600)),
                       mean_speed_at_peak=float(np.abs(Q).max() / area[np.argmax(np.abs(Q))]), basin_volume_low=float(V.min()), basin_volume_high=float(V.max()))
    for a, b in out.items():
        if a != "sections": print(f"{a:26s} {b:.4g}")
    json.dump(out, open("work/checks.json", "w"), indent=1)


if __name__ == "__main__":
    main(*sys.argv[1:])
