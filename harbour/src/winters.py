"""
Sonnets IV and V: "the water's not quite here, where she has put it - it's a
shade too low, and lower each winter."  How many winters before she could know?

Each winter one fortnight of the gauge's record comes back, and she has the mean
of (water - figures) for that fortnight. The land rises r mm a year; the weather
moves the fortnight's mean about by a few centimetres. She fits a line through
the winters she has. The question is when the slope of that line first stands
clear of its own uncertainty, and stays clear.
"""
import sys, json
import numpy as np
sys.path.insert(0, "src")
import figs

rng = np.random.default_rng(1894)


def fortnight_sd(sd=0.07, tau=40.0, days=15, n=4000):
    """Scatter of a fortnight's mean level under the weather used in the sea model (AR(1), hourly)."""
    a = np.exp(-1.0 / tau); m = []
    for _ in range(n):
        x = np.empty(days * 24); x[0] = rng.normal(0, sd)
        e = rng.normal(0, sd * np.sqrt(1 - a * a), days * 24)
        for k in range(1, len(x)): x[k] = a * x[k - 1] + e[k]
        m.append(x.mean())
    return float(np.std(m))


def career(r_mm, sd_m, n_max=80, k_sigma=3.0, hold=3):
    """Winters until the fitted fall of the water is k_sigma clear of zero for `hold` winters running. None if never."""
    y = -r_mm * 1e-3 * np.arange(n_max) + rng.normal(0, sd_m, n_max)
    run = 0
    for n in range(5, n_max + 1):
        t = np.arange(n) - (n - 1) / 2.0
        b = (t * y[:n]).sum() / (t * t).sum()
        res = y[:n] - y[:n].mean() - b * t
        se = np.sqrt((res ** 2).sum() / (n - 2) / (t * t).sum())
        run = run + 1 if b < -k_sigma * se else 0
        if run >= hold: return n, y
    return None, y


def main():
    sd_model = fortnight_sd()
    out = dict(fortnight_sd_model_cm=sd_model * 100, cases=[])
    print(f"a fortnight's mean, under the sea model's weather, wanders by {sd_model * 100:.1f} cm (1 sd)")
    for sd_m, label in ((np.hypot(sd_model, 0.01), "the model's weather"), (0.06, "a rougher sea, 6 cm")):
        for r in (1.0, 2.0, 4.0, 8.0):
            ns = [career(r, sd_m)[0] for _ in range(4000)]
            got = np.array([n for n in ns if n is not None])
            q = np.percentile(got, [10, 50, 90]) if len(got) else [np.nan] * 3
            never = 1 - len(got) / len(ns)
            print(f"  {label:22s} land rising {r:3.0f} mm/yr: median {q[1]:4.0f} winters (10%: {q[0]:.0f}, 90%: {q[2]:.0f}); not within 80 winters: {never * 100:.0f}%")
            out["cases"].append(dict(weather=label, sd_cm=sd_m * 100, r=r, p10=float(q[0]), p50=float(q[1]), p90=float(q[2]), never=never))
    # one working life drawn out: 4 mm a year, the model's weather
    global rng
    rng = np.random.default_rng(7)
    n, y = career(4.0, np.hypot(sd_model, 0.01), n_max=40)
    yrs = 1894 + np.arange(40)
    t = np.arange(n) - (n - 1) / 2.0; b = (t * y[:n]).sum() / (t * t).sum(); a0 = y[:n].mean()
    fit_y = a0 + b * (np.arange(40) - (n - 1) / 2.0)
    f = figs.lineplot([(yrs[:n], y[:n] / 0.0254, dict(dots=True, r=4.2)), (yrs[n:], y[n:] / 0.0254, dict(dots=True, r=4.2, fill="#f6f0df")),
                       (yrs, fit_y / 0.0254, dict(width=1.1, dash="7 5"))],
                      (1893, 1934), (-9, 4), [(v, str(v)) for v in range(1895, 1935, 5)], [(v, f"{v:+d}" if v else "0") for v in range(-8, 5, 2)],
                      ylabel="inches", xlabel="winter", height=470, zero=0,
                      title=f"The water less her figures, one fortnight each winter. Land rising 4 mm a year. She can be sure in {1894 + n - 1}.")
    open("work/fig-winters.svg", "w").write(f)
    out["example"] = dict(r=4.0, sure_in=int(1894 + n - 1), winters=int(n), slope_mm=float(-b * 1000))
    json.dump(out, open("work/winters.json", "w"), indent=1)
    print("example career: sure after", n, "winters; fitted", round(-b * 1000, 2), "mm/yr")


if __name__ == "__main__":
    main()
