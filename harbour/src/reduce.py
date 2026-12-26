"""
The reduction.

The harbour office sends the gauge's record for November 1893. The computer
reads off the hourly heights, finds the constants, looks at what the
constants leave unexplained, draws up the table for 1894, and then, when the
record for a fortnight of January comes back, lays her figures beside the
water.
"""
import sys, json, math
from datetime import datetime, timedelta
import numpy as np
sys.path.insert(0, "src")
import astro, computer, figs

FT = 0.3048
EPOCH_REC = datetime(1893, 11, 1)
EPOCH_VER = datetime(1894, 1, 13)
ELEVEN = ["M2", "S2", "N2", "K1", "O1", "Q1", "M4", "MS4", "M6"]      # + K2 and P1 by inference = eleven columns


def hourly(t, y, t0, t1):
    """The hourly ordinates, as read off the trace: one height on each hour from t0 to t1."""
    th = np.arange(t0, t1 + 1e-9, 1.0)
    return th, np.interp(th, t, y)


def spectrum(t, r, speeds):
    """Amplitude of a sinusoid of each trial speed (deg/hour) fitted to the residual."""
    out = []
    for s in speeds:
        ph = np.radians(s * t)
        a = 2 * np.mean(r * np.cos(ph)); b = 2 * np.mean(r * np.sin(ph))
        out.append(math.hypot(a, b))
    return np.array(out)


def levels(consts, z0, year=1894):
    """Mean high and low water of springs and neaps over a year of predictions; and the establishment."""
    epoch = datetime(year, 1, 1)
    t = np.arange(0, 365 * 24.0, 1 / 20.0)
    y = computer.predict(consts, z0, epoch, t)
    tp = computer.turning_points(t, y)
    ph = computer.moon_phases(epoch, 365)
    hw = np.array([(a, b) for a, b, k in tp if k == "H"]); lw = np.array([(a, b) for a, b, k in tp if k == "L"])
    sp_h, sp_l, np_h, np_l, est = [], [], [], [], []
    for when, q in ph:
        th = (when - epoch).total_seconds() / 3600.0
        if th < 24 or th > 365 * 24 - 24 * 6: continue
        m = (hw[:, 0] > th) & (hw[:, 0] < th + 24 * 5.5); ml = (lw[:, 0] > th) & (lw[:, 0] < th + 24 * 5.5)
        if q in (0, 2):
            sp_h.append(np.sort(hw[m, 1])[-2:].mean()); sp_l.append(np.sort(lw[ml, 1])[:2].mean())
            # the establishment: high water after the moon's transit on the day of full and change.
            # mean moon's hour angle  T + h - s  (T from midnight, +180); transit when it is 0 mod 180
            s, h, p, N = astro.longitudes(when)
            ha = (15.0 * (when.hour + when.minute / 60.0) + 180.0 + h - s) % 180.0
            t_transit = th + (180.0 - ha) / (15.0 - astro.RS + astro.RH) if ha > 1e-6 else th
            if t_transit - th > 6.2: t_transit -= 180.0 / (15.0 - astro.RS + astro.RH)
            nxt = hw[hw[:, 0] > t_transit][0, 0]
            est.append(nxt - t_transit)
        else:
            np_h.append(np.sort(hw[m, 1])[:2].mean()); np_l.append(np.sort(lw[ml, 1])[-2:].mean())
    return dict(MHWS=float(np.mean(sp_h)), MLWS=float(np.mean(sp_l)), MHWN=float(np.mean(np_h)), MLWN=float(np.mean(np_l)),
                HWFC=float(np.mean(est)), HAT=float(hw[:, 1].max()), LAT=float(lw[:, 1].min()))


def roman_hm(hours):
    h = int(hours); m = int(round((hours - h) * 60))
    if m == 60: h, m = h + 1, 0
    R = ["0", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"]
    return f"{R[h]}h. {m:02d}m."


def half_feet(m):
    v = round(m / FT * 2) / 2
    return (f"{int(v)}\u00bd" if v % 1 else f"{int(v)}")


def main(recf="work/run-record.npz", verf="work/run-verify.npz", outdir="work"):
    rec = np.load(recf); names = list(rec["names"])
    t = rec["t"]; sill = rec["rec"][:, names.index("sill")]
    th, yh = hourly(t, sill, 48.0, 48.0 + 29 * 24)
    print(f"{len(yh)} hourly ordinates, {EPOCH_REC + timedelta(hours=48):%d %b %Y} to {EPOCH_REC + timedelta(hours=48 + 29 * 24):%d %b %Y}")

    # ---- first reduction: the eleven columns
    c11, z11, r11 = computer.analyse(th, yh, EPOCH_REC, ELEVEN)
    print(f"eleven columns: Z0 {z11:+.3f} m, residual rms {r11.std() * 100:.1f} cm")
    # ---- what is left? search the residual for anything periodic
    speeds = np.arange(0.5, 120.0, 0.05)
    amp = spectrum(th - th.mean(), r11 - r11.mean(), speeds)
    known = {n: astro.speed(n) for n in astro.CONS}
    peaks = []
    for i in range(2, len(speeds) - 2):
        if amp[i] > amp[i - 1] and amp[i] >= amp[i + 1] and amp[i] > 0.012:
            near = min(known, key=lambda n: abs(known[n] - speeds[i]))
            peaks.append((float(amp[i]), float(speeds[i]), near, float(known[near] - speeds[i])))
    peaks.sort(reverse=True)
    print("what the eleven leave behind (amplitude m, speed deg/h, nearest known constituent):")
    for a, s, n, dsp in peaks[:10]:
        print(f"   {a:.3f}  {s:7.2f}  {n:5s} ({dsp:+.2f})")

    # ---- the twelfth column: the largest thing left that a month can separate from its neighbours
    cands = [n for n in ("MU2", "L2", "MN4", "2MS6", "2MN6", "MSF", "M8") ]
    best = None
    for n in cands:
        c, z, r = computer.analyse(th, yh, EPOCH_REC, ELEVEN + [n])
        print(f"   with {n:5s}: residual rms {r.std() * 100:.2f} cm   (H {c[n][0]:.3f} m)")
        if best is None or r.std() < best[3].std(): best = (n, c, z, r)
    twelfth, consts, z0, res = best
    print(f"the twelfth column is {twelfth}; residual rms now {res.std() * 100:.1f} cm")

    lev = levels(consts, z0)
    datum = lev["MLWS"]
    print("levels about the gauge's mean level:", {k: round(v, 3) for k, v in lev.items()})
    print(f"datum (low water of ordinary springs) {datum:+.3f} m;  springs rise {(lev['MHWS'] - datum) / FT:.2f} ft, neaps rise {(lev['MHWN'] - datum) / FT:.2f} ft")
    print(f"H.W.F.&C. {roman_hm(lev['HWFC'])}")

    if verf == "none":
        json.dump(dict(constants={n: dict(H=consts[n][0], g=consts[n][1], speed=astro.speed(n)) for n in consts}, twelfth=twelfth, Z0=z0, levels=lev, datum=datum),
                  open(outdir + "/constants-november.json", "w"), indent=1)
        print("constants written; the January record has not been opened.")
        return
    # ---- the check: a fortnight of January 1894
    ver = np.load(verf); vn = list(ver["names"])
    tv = ver["t"]; yv = ver["rec"][:, vn.index("sill")]
    m = tv >= 48.0
    tv, yv = tv[m], yv[m]
    pv = computer.predict(consts, z0, EPOCH_VER, tv)
    dres = yv - pv
    tp_sea = computer.turning_points(tv, yv); tp_tab = computer.turning_points(tv, pv)
    dts, dhs = [], []
    for a, b, k in tp_tab:
        if k != "H": continue
        near = min((x for x in tp_sea if x[2] == "H"), key=lambda x: abs(x[0] - a))
        if abs(near[0] - a) < 3: dts.append((near[0] - a) * 60); dhs.append(near[1] - b)
    dts, dhs = np.array(dts), np.array(dhs)
    print(f"January check: {len(dts)} high waters. time: mean {dts.mean():+.1f} min, sd {dts.std():.1f}, worst {np.abs(dts).max():.0f} min")
    print(f"               height: mean {dhs.mean() * 100:+.1f} cm, sd {dhs.std() * 100:.1f} cm, worst {np.abs(dhs).max() * 100:.0f} cm;  whole curve rms {dres.std() * 100:.1f} cm, mean {dres.mean() * 100:+.1f} cm")

    from scipy import ndimage as ndi
    slow = ndi.uniform_filter1d(dres, 25 * 60, mode="nearest"); fast = dres - slow
    rn = sill[t >= 48] - computer.predict(consts, z0, EPOCH_REC, t[t >= 48])
    slow_n = ndi.uniform_filter1d(rn, 25 * 60, mode="nearest")
    lts, lhs = [], []
    for a, b, k in tp_tab:
        if k != "L": continue
        near = min((x for x in tp_sea if x[2] == "L"), key=lambda x: abs(x[0] - a))
        if abs(near[0] - a) < 3: lts.append((near[0] - a) * 60); lhs.append((near[1] - b, b))
    lhs = np.array(lhs); lts = np.array(lts)
    low = lhs[lhs[:, 1] < datum + 0.45]                      # the low waters predicted to fall within a foot and a half of the zero
    # post hoc, and to be reported only as such: nu2 inferred from N2 as theory allows
    cp, zp, _ = computer.analyse(th, yh, EPOCH_REC, ELEVEN + [twelfth], computer.INFER + [("NU2", "N2", 0.194)])
    pp = computer.predict(cp, zp, EPOCH_VER, tv)
    tpp = computer.turning_points(tv, pp); e2 = []; t2 = []
    for a, b, k in tpp:
        if k != "H": continue
        near = min((x for x in tp_sea if x[2] == "H"), key=lambda x: abs(x[0] - a))
        if abs(near[0] - a) < 3: e2.append(near[1] - b); t2.append((near[0] - a) * 60)
    extra = dict(split=dict(fast=float(fast.std()), slow=float(slow.std()), slow_min=float(slow.min()), slow_max=float(slow.max()),
                            nov_slow_min=float(slow_n.min()), nov_slow_max=float(slow_n.max()), nov_fast=float((rn - slow_n).std())),
                 low_waters=dict(n=int(len(lts)), dt_mean=float(lts.mean()), dt_sd=float(lts.std()), dh_mean=float(lhs[:, 0].mean()), dh_sd=float(lhs[:, 0].std()),
                                 n_lowest=int(len(low)), lowest_dh_mean=float(low[:, 0].mean()) if len(low) else 0.0, lowest_dh_max=float(low[:, 0].max()) if len(low) else 0.0),
                 age_hours=float(((consts["S2"][1] - consts["M2"][1]) % 360) / (30.0 - astro.speed("M2"))),
                 posthoc=dict(what="nu2 inferred from N2 at 0.194", dh_sd=float(np.std(e2)), dt_sd=float(np.std(t2)), N2=cp["N2"]))
    print("low waters:", extra["low_waters"]); print("post hoc:", extra["posthoc"]); print("age of the tide, hours:", round(extra["age_hours"], 1))
    out = dict(extra=extra, constants={n: dict(H=consts[n][0], g=consts[n][1], speed=astro.speed(n)) for n in consts},
               eleven={n: dict(H=c11[n][0], g=c11[n][1]) for n in c11},
               twelfth=twelfth, Z0=z0, levels=lev, datum=datum,
               rms_eleven=float(r11.std()), rms_twelve=float(res.std()),
               peaks=peaks[:10],
               check=dict(n=int(len(dts)), dt_mean=float(dts.mean()), dt_sd=float(dts.std()), dt_worst=float(np.abs(dts).max()),
                          dh_mean=float(dhs.mean()), dh_sd=float(dhs.std()), dh_worst=float(np.abs(dhs).max()),
                          rms=float(dres.std()), mean=float(dres.mean())))
    json.dump(out, open(outdir + "/constants.json", "w"), indent=1)
    json.dump(dict(CD=datum, MHWS=lev["MHWS"], MHWN=lev["MHWN"], hwfc=roman_hm(lev["HWFC"]),
                   springs=half_feet(lev["MHWS"] - datum), neaps=half_feet(lev["MHWN"] - datum)), open(outdir + "/levels.json", "w"))

    # ---- figures
    SUB = str.maketrans("0123456789", "\u2080\u2081\u2082\u2083\u2084\u2085\u2086\u2087\u2088\u2089")
    GREEK = {"MU2": "\u03bc2", "NU2": "\u03bd2", "L2": "L2", "MM": "the weather", "MSF": ""}
    def symb(n):
        n = GREEK.get(n, n)
        return (n[0] + n[1:].translate(SUB)) if n[:1].isdigit() else n.translate(SUB)
    dd = lambda hrs: hrs / 24.0
    Wd = 1000; mg = (78, 14, 16, 66)
    top = float(np.ceil(max((sill.max() - datum) / FT, (yv.max() - datum) / FT) / 5) * 5)
    xt = [(d, str(d + 1) if d < 30 else str(d - 29)) for d in range(2, 32, 2)]
    f1 = figs.lineplot([(dd(t[::6]), (sill[::6] - datum) / FT, dict(width=1.0))], (2, 31), (-4, top),
                       xt, [(v, str(v)) for v in range(0, int(top) + 1, 5)], ylabel="feet above the zero", width=Wd, height=330, margins=mg,
                       xlabel="November 1893, and the 1st of December", zero=0)
    open(outdir + "/fig-record.svg", "w").write(f1)
    ai = amp / FT * 12
    ymax = float(np.ceil(ai.max() * 1.15))
    f2 = figs.lineplot([(speeds, ai, dict(width=1.1))], (0, 120), (0, ymax),
                       [(v, f"{v}\u00b0") for v in range(0, 121, 15)], [(v, str(v)) for v in range(0, int(ymax) + 1, 1 if ymax <= 5 else 2)],
                       ylabel="inches", xlabel="speed, degrees an hour", width=Wd, height=330, margins=mg,
                       notes=[(s_ + (-1.2 if (s_ > 5 and any(0 < p2[1] - s_ < 4 for p2 in peaks[:5])) else 1.6), a_ / FT * 12 - 0.02 * ymax, symb(n_),
                               "end" if (s_ > 5 and any(0 < p2[1] - s_ < 4 for p2 in peaks[:5])) else "start")
                              for k, (a_, s_, n_, dsp) in enumerate(peaks[:5]) if abs(dsp) < 0.15 and a_ > 0.02])
    open(outdir + "/fig-residual.svg", "w").write(f2)
    xt = [(d, str(13 + d)) for d in range(2, 18)]
    f3 = figs.lineplot([(dd(tv[::4]), (yv[::4] - datum) / FT, dict(width=3.0, color="#b3a688")),
                        (dd(tv[::4]), (pv[::4] - datum) / FT, dict(width=0.9))], (2, 17), (-4, top),
                       xt, [(v, str(v)) for v in range(0, int(top) + 1, 5)], ylabel="feet above the zero", width=Wd, height=290, margins=mg,
                       xlabel="January 1894: the figures in black, laid on the water in grey", zero=0)
    open(outdir + "/fig-check.svg", "w").write(f3)
    lim = float(np.ceil(np.abs(dres).max() / FT * 12 / 6) * 6)
    f4 = figs.lineplot([(dd(tv[::4]), dres[::4] / FT * 12, dict(width=1.0))], (2, 17), (-lim, lim),
                       xt, [(v, f"{v:+d}" if v else "0") for v in range(-int(lim), int(lim) + 1, 6 if lim <= 18 else 12)], ylabel="inches", width=Wd, height=235, margins=mg,
                       xlabel="January 1894: the water less the figures", zero=0)
    open(outdir + "/fig-check-diff.svg", "w").write(f4)
    return out


if __name__ == "__main__":
    main(*sys.argv[1:])
