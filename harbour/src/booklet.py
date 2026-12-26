"""
The printed sheet: Tide Tables for the Harbour of Invermorrow, 1894,
with the constants they were computed from, the check against the water,
and directions for entering. Set as a small booklet (HTML -> PDF).
"""
import sys, os, json, math, calendar
from datetime import datetime, timedelta
import numpy as np
sys.path.insert(0, "src")
import astro, computer

FT = 0.3048
FONTS = os.path.abspath("fonts")
YEAR = 1894

WHAT = {
    "M2": "the moon, twice a day", "S2": "the sun, twice a day", "N2": "the moon when it is near",
    "K2": "the leaning of moon and sun together", "K1": "the leaning of moon and sun, once a day",
    "O1": "the moon\u2019s leaning, once a day", "P1": "the sun\u2019s leaning, once a day",
    "Q1": "the moon\u2019s distance, once a day", "L2": "the moon when it is near, the lesser part",
    "NU2": "the sun\u2019s disturbance of the moon\u2019s path", "MU2": "the same, and the shallows",
    "M4": "the moon\u2019s tide doubled by the shallows", "MS4": "moon and sun compounded by the shallows",
    "MN4": "the moon and its distance, compounded", "M6": "the moon\u2019s tide trebled by the shallows",
    "2MS6": "moon twice and sun once, compounded", "MSF": "the fortnight", "MM": "the month",
}


def _moon(q):
    c = '<circle cx="4" cy="4" r="3.2" fill="none" stroke="#1a1814" stroke-width="0.7"/>'
    if q == 0: c = '<circle cx="4" cy="4" r="3.5" fill="#1a1814"/>'
    if q == 1: c += '<path d="M4,0.8A3.2,3.2 0 0 1 4,7.2Z" fill="#1a1814"/>'
    if q == 3: c += '<path d="M4,0.8A3.2,3.2 0 0 0 4,7.2Z" fill="#1a1814"/>'
    return f'<svg class="moon" viewBox="0 0 8 8">{c}</svg>'


MOON = {q: _moon(q) for q in range(4)}


def ft_in(m):
    """Metres -> (feet, inches) to the nearest inch."""
    inches = int(round(m / FT * 12))
    sign = "-" if inches < 0 else ""
    f, i = divmod(abs(inches), 12)
    return sign, f, i


def year_tides(consts, z0, datum, year=YEAR):
    """All high and low waters of the year: [(datetime, height above datum in m, 'H'|'L')]."""
    epoch = datetime(year, 1, 1)
    days = 366 if calendar.isleap(year) else 365
    t = np.arange(-6.0, days * 24 + 6.0, 1.0 / 20.0)             # every three minutes
    y = computer.predict(consts, z0, epoch, t)
    tp = computer.turning_points(t, y)
    out = []
    for tt, hh, kind in tp:
        when = epoch + timedelta(hours=tt)
        if when.year == year:
            out.append((when + timedelta(seconds=30), hh - datum, kind))
    return out


def month_table(tides, phases, year, month):
    ndays = calendar.monthrange(year, month)[1]
    sym = MOON
    ph = {p[0].day: sym[p[1]] for p in phases if p[0].month == month and p[0].year == year}
    rows = []
    for d in range(1, ndays + 1):
        hw = [x for x in tides if x[2] == "H" and x[0].month == month and x[0].day == d]
        am = [x for x in hw if x[0].hour < 12]; pm = [x for x in hw if x[0].hour >= 12]
        def cell(lst):
            if not lst: return '<td class="t">\u2014</td><td class="h">\u2014</td>'
            w, hh, _ = lst[0]
            s, f, i = ft_in(hh)
            return f'<td class="t">{w.hour}<span class="sp"> </span>{w.minute:02d}</td><td class="h">{s}{f}<span class="sp"> </span>{i:>2d}</td>'
        dow = "MTWTFSS"[datetime(year, month, d).weekday()]
        dow = ["M", "Tu", "W", "Th", "F", "S", "<b>Su</b>"][datetime(year, month, d).weekday()]
        rows.append(f'<tr><td class="d">{d}</td><td class="w">{dow}</td><td class="p">{ph.get(d, "")}</td>{cell(am)}{cell(pm)}</tr>')
    name = calendar.month_name[month].upper()
    return (f'<table class="tt"><caption>{name}</caption>'
            '<thead><tr><th rowspan="2" colspan="3">Day</th><th colspan="2">Morning</th><th colspan="2">Afternoon</th></tr>'
            '<tr><th>h. m.</th><th>ft. in.</th><th>h. m.</th><th>ft. in.</th></tr></thead><tbody>'
            + "".join(rows) + "</tbody></table>")


CSS = f"""
@font-face {{ font-family: 'OS'; src: url('file://{FONTS}/OldStandardTT-normal-400.ttf'); }}
@font-face {{ font-family: 'OS'; font-style: italic; src: url('file://{FONTS}/OldStandardTT-italic-400.ttf'); }}
@font-face {{ font-family: 'OS'; font-weight: bold; src: url('file://{FONTS}/OldStandardTT-normal-700.ttf'); }}
@font-face {{ font-family: 'PF'; src: url('file://{FONTS}/PlayfairDisplay-normal-400.ttf'); }}
@font-face {{ font-family: 'PF'; font-weight: bold; src: url('file://{FONTS}/PlayfairDisplay-normal-700.ttf'); }}
@page {{ size: 148mm 210mm; margin: 0; }}
html, body {{ margin: 0; padding: 0; }}
body {{ font-family: 'OS', serif; color: #1a1814; font-size: 9.2pt; line-height: 1.32; }}
.page {{ width: 148mm; height: 210mm; box-sizing: border-box; padding: 15mm 15mm 14mm 15mm; background: #f6f0df; page-break-after: always; position: relative; overflow: hidden; }}
.folio {{ position: absolute; bottom: 8mm; left: 0; right: 0; text-align: center; font-size: 8pt; }}
.head {{ text-align: center; font-size: 8pt; letter-spacing: 0.18em; margin-bottom: 3mm; border-bottom: 0.3pt solid #1a1814; padding-bottom: 1.5mm; }}
h1 {{ font-family: 'PF'; font-weight: bold; font-size: 25pt; letter-spacing: 0.1em; text-align: center; margin: 3mm 0 1mm 0; }}
h2 {{ font-size: 11pt; letter-spacing: 0.22em; font-weight: normal; text-align: center; margin: 5mm 0 2.5mm 0; }}
h3 {{ font-size: 9.2pt; font-style: italic; font-weight: normal; margin: 3.2mm 0 0.6mm 0; }}
p {{ margin: 0 0 1.6mm 0; text-align: justify; hyphens: auto; text-indent: 1.2em; }}
p.first, h3 + p {{ text-indent: 0; }}
.c {{ text-align: center; text-indent: 0; }}
.sm {{ font-size: 8pt; }}
.it {{ font-style: italic; }}
.rule {{ width: 22mm; border-top: 0.4pt solid #1a1814; margin: 4mm auto; }}
.drule {{ width: 34mm; border-top: 1.4pt solid #1a1814; border-bottom: 0.4pt solid #1a1814; height: 0.8mm; margin: 5mm auto; }}
.two {{ display: flex; gap: 7mm; justify-content: center; align-items: flex-start; }}
table.tt {{ border-collapse: collapse; font-size: 8.9pt; line-height: 1.13; font-variant-numeric: tabular-nums lining-nums; }}
table.tt caption {{ font-size: 9.4pt; letter-spacing: 0.3em; padding-bottom: 1.2mm; }}
table.tt th {{ font-weight: normal; font-style: italic; font-size: 8pt; border-top: 0.5pt solid #1a1814; border-bottom: 0.3pt solid #1a1814; padding: 0.4mm 1.4mm; }}
table.tt td {{ padding: 0 1.3mm; text-align: right; white-space: pre; height: 3.75mm; vertical-align: baseline; }}
table.tt td.d {{ padding-left: 0.5mm; }}
table.tt td.w {{ text-align: left; font-size: 7.8pt; padding-left: 0.3mm; padding-right: 0.3mm; width: 4.6mm; }}
table.tt td.p {{ text-align: center; padding: 0 0.7mm 0 0; width: 2.4mm; }}
table.tt td.t {{ border-left: 0.3pt solid #1a1814; }}
table.tt tbody tr:last-child td {{ border-bottom: 0.5pt solid #1a1814; }}
table.tt tbody tr:nth-child(5n) td {{ height: 4.95mm; }}
.sp {{ display: inline-block; width: 0.42em; }}
svg.moon {{ width: 2.1mm; height: 2.1mm; vertical-align: -0.25mm; }}
table.k {{ border-collapse: collapse; margin: 2mm auto; font-size: 8.4pt; font-variant-numeric: tabular-nums lining-nums; }}
table.k th {{ font-weight: normal; font-style: italic; border-top: 0.5pt solid #1a1814; border-bottom: 0.3pt solid #1a1814; padding: 0.5mm 2mm; }}
table.k td {{ padding: 0.15mm 2mm; text-align: right; }}
table.k td.l {{ text-align: left; }}
table.k tr:last-child td {{ border-bottom: 0.5pt solid #1a1814; }}
.title-page {{ display: flex; flex-direction: column; justify-content: center; text-align: center; }}
.fig {{ text-align: center; margin: 2mm 0; }}
.fig svg {{ width: 100%; height: auto; }}
"""


def page(body, folio=None, head=None, cls=""):
    h = f'<div class="head">{head}</div>' if head else ""
    fo = f'<div class="folio">{folio}</div>' if folio else ""
    return f'<div class="page {cls}">{h}{body}{fo}</div>'


def tables_pages(consts, z0, datum, start_folio=5):
    tides = year_tides(consts, z0, datum)
    phases = computer.moon_phases(datetime(YEAR, 1, 1) - timedelta(days=1), 367)
    pages = []
    for k in range(0, 12, 2):
        body = '<div class="two">' + month_table(tides, phases, YEAR, k + 1) + month_table(tides, phases, YEAR, k + 2) + "</div>"
        body += (f'<p class="c sm it" style="margin-top:3mm">{MOON[0]} new moon &nbsp; {MOON[1]} first quarter &nbsp; {MOON[2]} full moon &nbsp; {MOON[3]} last quarter. '
                 'Greenwich Mean Time. Heights above the zero of the Harbour Gauge.</p>')
        pages.append(page(body, folio=start_folio + k // 2, head=f"INVERMORROW. \u2014 HIGH WATER, {YEAR}."))
    return pages, tides, phases


def build(html_body, out_html):
    doc = f'<!doctype html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body>{html_body}</body></html>'
    open(out_html, "w", encoding="utf8").write(doc)


def title_page():
    return page("""
<div style="height:16mm"></div>
<p class="c" style="letter-spacing:0.32em;font-size:10pt">TIDE TABLES</p>
<p class="c it sm" style="margin-top:2mm">for the</p>
<p class="c" style="letter-spacing:0.2em;font-size:10pt;margin-top:2mm">HARBOUR OF</p>
<h1>INVERMORROW</h1>
<p class="c it sm">for the year</p>
<p class="c" style="font-family:'PF';font-size:30pt;letter-spacing:0.08em;margin:1mm 0 0 0">1894</p>
<div class="drule"></div>
<p class="c" style="font-size:8.6pt;line-height:1.5">giving the Time and Height of every High Water<br>at the Harbour Wall<br>
<span class="it">with</span><br>the Constants from which they are computed,<br>a Comparison of the Predictions with the Water,<br><span class="it">and</span><br>Directions for entering the Harbour</p>
<div class="rule"></div>
<p class="c it" style="font-size:8.6pt;line-height:1.5">computed from one month\u2019s record of the harbour gauge<br>by a computer who has not seen the sea</p>
<div style="height:30mm"></div>
<p class="c sm" style="letter-spacing:0.12em">THERE IS NO SUCH HARBOUR. SEE THE NEXT PAGE.</p>
""", cls="title-page")


def constants_table(C, order):
    rows = []
    for n in order:
        c = C[n]
        sub = n.translate(str.maketrans("0123456789", "\u2080\u2081\u2082\u2083\u2084\u2085\u2086\u2087\u2088\u2089"))
        if n[0].isdigit(): sub = n[0] + n[1:].translate(str.maketrans("0123456789", "\u2080\u2081\u2082\u2083\u2084\u2085\u2086\u2087\u2088\u2089"))
        rows.append(f'<tr><td class="l">{sub}</td><td class="l it">{WHAT.get(n, "")}</td><td>{c["speed"]:.4f}</td><td>{c["H"] / FT:.3f}</td><td>{c["g"]:.1f}</td></tr>')
    return ('<table class="k"><thead><tr><th></th><th style="text-align:left">the pull it answers to</th><th>speed,<br>\u00b0 an hour</th><th>H,<br>feet</th><th>\u03ba,<br>degrees</th></tr></thead><tbody>'
            + "".join(rows) + "</tbody></table>")


def fig(path):
    s = open(path, encoding="utf8").read()
    return f'<div class="fig">{s}</div>'


if __name__ == "__main__":
    # a trial setting with the open sea's own constants, to look at the typography
    from sea import OCEAN
    pages, tides, phases = tables_pages(OCEAN, 0.0, -2.35)
    build(title_page() + pages[0], "work/trial.html")
    print(len(tides), "tides in the year;", len(phases), "phases")
