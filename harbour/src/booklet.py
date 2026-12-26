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
h3 {{ font-size: 9.2pt; font-style: italic; font-weight: normal; margin: 2.6mm 0 0.4mm 0; }}
.dir {{ font-size: 8.6pt; line-height: 1.255; }}
.dir h3 {{ font-size: 8.9pt; margin-top: 1.8mm; }}
.dir p {{ margin-bottom: 1.1mm; }}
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
table.k tr.gap td {{ border-top: 0.3pt solid #1a1814; padding: 0; height: 0.5mm; }}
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


SHALLOW = ("M4", "MS4", "MN4", "M6", "2MS6", "2MN6", "M8")


def constants_table(C, order):
    rows = []
    sky = [n for n in order if n not in SHALLOW and astro.speed(n) > 20] + [n for n in order if n not in SHALLOW and astro.speed(n) <= 20]
    order = sky + [n for n in order if n in SHALLOW]
    for n in order:
        if n == order[len(sky)]: rows.append('<tr class="gap"><td colspan="5"></td></tr>')
        c = C[n]
        sub = n.translate(str.maketrans("0123456789", "\u2080\u2081\u2082\u2083\u2084\u2085\u2086\u2087\u2088\u2089"))
        if n[0].isdigit(): sub = n[0] + n[1:].translate(str.maketrans("0123456789", "\u2080\u2081\u2082\u2083\u2084\u2085\u2086\u2087\u2088\u2089"))
        rows.append(f'<tr><td class="l">{sub}</td><td class="l it">{WHAT.get(n, "")}</td><td>{c["speed"]:.4f}</td><td>{c["H"] / FT:.3f}</td><td>{c["g"]:.1f}</td></tr>')
    return ('<table class="k"><thead><tr><th></th><th style="text-align:left">the pull it answers to</th><th>speed,<br>\u00b0 an hour</th><th>H,<br>feet</th><th>\u03ba,<br>degrees</th></tr></thead><tbody>'
            + "".join(rows) + "</tbody></table>")


def fig(path):
    s = open(path, encoding="utf8").read()
    return f'<div class="fig">{s}</div>'


SUB = str.maketrans("0123456789", "\u2080\u2081\u2082\u2083\u2084\u2085\u2086\u2087\u2088\u2089")


def sym(n):
    return (n[0] + n[1:].translate(SUB)) if n[0].isdigit() else n.translate(SUB)


def inches(m, places=1):
    return f"{abs(m) / FT * 12:.{places}f}"


def acres(km2):
    a = km2 * 247.105
    return f"{int(round(a, -2)):,} acres" if a > 1000 else f"{int(round(a, -1)):,} acres"


def make(D="work"):
    import facts, directions
    K = json.load(open(D + "/constants.json"))
    C = {n: (v["H"], v["g"]) for n, v in K["constants"].items()}
    z0, datum, lev, chk = K["Z0"], K["datum"], K["levels"], K["check"]
    F = facts.gather()
    pages, tides, phases = tables_pages(C, z0, datum, start_folio=6)
    hw = [x for x in tides if x[2] == "H"]
    need = 16.0 - F["bar_depth_ft"]
    short = [x for x in hw if x[1] / FT < need]
    T = dict(hwfc=json.load(open(D + "/levels.json"))["hwfc"], springs=facts.frac((lev["MHWS"] - datum) / FT, 2), neaps=facts.frac((lev["MHWN"] - datum) / FT, 2),
             basin_hw=acres(F["basin_hw_km2"]), basin_lw=acres(F["basin_lw_km2"]))
    T["sixteen"] = (f"There are 16 feet on the bar when the tables give {facts.frac(need, 2)} feet, which in 1894 they do at {len(hw) - len(short)} high waters of {len(hw)}. "
                    f"A vessel has been taken across with fourteen feet of keel on sixteen feet of water; it is not a practice to be recommended.")
    X = K["extra"]; sp = X["split"]; lw = X["low_waters"]; ph = X["posthoc"]
    r5 = lambda v: int(round(v / 5) * 5)
    T["head"] = f'{int(round(min(F["narrows_head_ebb_ft"], F["narrows_head_flood_ft"]) * 12))} to {int(round(max(F["narrows_head_ebb_ft"], F["narrows_head_flood_ft"]) * 12))}'
    T["slack"] = (f"The stream there does not turn with the tide at the wall, but runs in for {r5(F['slack_after_hw_min'])} minutes after high water, "
                  f"and out for {r5(F['slack_after_lw_min'])} minutes after low.")
    T["basin_tide"] = f"High water in the Basin is {r5(F['basin_hw_late_min'])} minutes later than at the wall."
    T["lw"] = (f"The Basin cannot empty across the bar in the time the sea allows it. At springs low water within the bar is {r5(F['lw_springs_late_min'])} minutes later than in the Roads, "
               f"and the water does not fall so low, by {int(round(F['lw_springs_higher_in'][0]))} inches on the average and by as much as {int(round(F['lw_springs_higher_in'][1]))}. "
               f"The lowest low waters will therefore be found somewhat above what the constants give; the high waters, which alone are tabulated, are not affected.")
    K["age_days"] = {1.0: "a day", 1.25: "a day and a quarter", 1.5: "a day and a half", 1.75: "a day and three-quarters", 2.0: "two days", 2.25: "two days and a quarter"}.get(round(X["age_hours"] / 24 * 4) / 4, f'{X["age_hours"] / 24:.1f} days')
    K["weather_max_in"] = str(int(round(max(abs(sp["nov_slow_min"]), abs(sp["nov_slow_max"])) / FT * 12)))
    pk0 = K["peaks"][0]
    K["twelfth_note"] = (f"The tallest of all, at the far left of the figure, is not a tide. It is the weather: a slow heaving of the whole sea, {inches(pk0[0])} inches either way, "
                         f"over a week or a fortnight, which in a single month has the look of a tide of the month\u2019s own length, and for which a column could be ruled that would predict nothing. "
                         f"Of the things that do keep time, the greatest is L\u2082, at 29.53\u00b0 an hour; next \u03bc\u2082, at 27.97\u00b0; and at 88\u00b0 there is a small tide of six in the day, which is the harbour\u2019s own.")
    K["check_note"] = (f"Two things are to be seen in the lower figure. Through the first week it swings twice a day, four or five inches either way. That is the figures\u2019 fault. "
                       f"A month cannot tell \u03bd\u2082 from its near neighbour N\u2082, and what was entered in the N\u2082 column was the two together as they stood in November; by January they had moved apart. "
                       f"Theory gives the proportion of the one to the other, and it could have been used, as it was for K\u2082 and P\u2081. Tried afterwards, it brings the scatter of the high-water heights "
                       f"from {inches(chk['dh_sd'])} inches to {inches(ph['dh_sd'])}. But that is known only from having opened the sheets, and the tables are printed as they stood before.</p>"
                       f"<p>The other is the row of spikes from the 22nd to the 25th. They fall at low water of the greatest springs, and they are the harbour\u2019s doing and not the sky\u2019s: "
                       f"the Basin is still emptying over the bar when the sea outside has turned, and the water within stops falling while the figures go on down, by as much as {inches(lw['lowest_dh_max'], 0)} inches. "
                       f"No column can be ruled for that. From the 21st the whole curve also stands some inches high, which is weather.")
    order = sorted(C, key=lambda n: -C[n][0])
    n_ord = 29 * 24 + 1
    # ---------- to the reader
    p2 = page(f"""<h2>TO THE READER</h2>
<p class="first">The harbour for which these tables are computed does not exist.</p>
<p>Its coast was not drawn. A block of land, tilted toward the east, with a band of hard rock near its seaward edge and softer rock behind, was left for a million years to the rivers that formed on it; and then the sea was let in. The rivers had opened a lowland in the soft rock and sawn one gap through the hard. The lowland became a basin and the gap a harbour mouth. The bed was then shaped by rule: mud in the basin, a scoured channel in the reach, a bar of sand outside, four rocks.</p>
<p>Water was moved through it by the equations that move water, on a mesh of forty metres, a second and a quarter to the step, for thirty-one days. At the open edge of the mesh the sea was made to rise and fall as it would on such a coast under the moon and sun of November 1893, placed where the formulae of the almanac offices put them for those dates, with some weather laid over. A gauge at the harbour wall was read at every hour.</p>
<p>From that point nothing was done that a computer of 1893 could not have done for a real port, given the gauge\u2019s sheets and enough winter evenings. The record was searched for the rise and fall belonging to each of twelve motions of the sky; what was found of each is its constant for this port; and the constants were carried forward through the year 1894.</p>
<p>So the moon in these tables is the real moon, and the days on which it is marked new and full are the days on which it was. The water was never wet. The arithmetic between the two is the real arithmetic.</p>
<p>Nothing can be endangered by an error in these pages, which is not how it was for the people who did this work for harbours that were real. They were called computers. Many were women; few are named on any sheet; most of them had not seen the harbours either.</p>
<div class="rule"></div>
<p class="c sm it">The chart of the harbour is a separate sheet. The soundings on it, and every bearing and depth<br>in the Directions at the end of these tables, were measured from the same surface the water ran over.</p>
""", folio=2)
    # ---------- the method and the constants
    p3 = page(f"""<h2>THE CONSTANTS</h2>
<p class="first">The tide at any place is the sum of a number of simple tides, each rising and falling evenly and for ever, and each keeping the time of one motion of the moon or sun. The speeds of these motions are known from astronomy and are the same at every port. What differs from port to port is how large each simple tide is there, and how late: its amplitude, H, and its epoch, \u03ba. These are the constants of the port. They cannot be had from the sky. They are found from the water.</p>
<p>For this port the height of the water was taken from the gauge\u2019s record at each hour of twenty-nine days, from the 3rd of November 1893: {n_ord} ordinates. The constants below are those which, summed, leave the least of the record unaccounted for. K\u2082 and P\u2081 cannot be told from their neighbours S\u2082 and K\u2081 in so short a record, and are inferred from them in the proportions theory gives, as is the practice.</p>
{constants_table(K["constants"], order)}
<p>Mean level of the sea for the month, {(z0 - datum) / FT:.2f} feet above the zero of the gauge. The zero is the level of low water of ordinary springs as it follows from these constants; the tables are reckoned from it, and the soundings on the chart are reduced to it. Mean high water of springs is {(lev["MHWS"] - datum) / FT:.2f} feet above the zero, and of neaps {(lev["MHWN"] - datum) / FT:.2f} feet; mean low water of neaps {(lev["MLWN"] - datum) / FT:.2f} feet. The highest tide predicted for 1894 is {(lev["HAT"] - datum) / FT:.1f} feet, and the lowest falls {abs(lev["LAT"] - datum) / FT:.1f} feet below the zero.</p>
<p>The columns above the inner rule are the sky\u2019s. Those below it are made in the harbour: a tide entering shoal water is steepened, rising faster than it falls, and the steepening appears in the analysis as tides of twice and three times the speed, which nothing in the sky is keeping time for.</p>
""", folio=3)
    # ---------- what eleven left
    pk = K["peaks"]
    def peakname(p):
        return f"{sym(p[2])}" if abs(p[3]) < 0.15 else None
    plist = "; ".join(f"{inches(p[0])} inches at {p[1]:.2f}\u00b0 an hour" for p in pk[:4])
    p4 = page(f"""<h2>THE TWELFTH COLUMN</h2>
{fig(D + "/fig-record.svg")}
<p class="first">Eleven columns were ruled first, being those one would rule for any port before looking at it: M\u2082, S\u2082, N\u2082, K\u2082; K\u2081, O\u2081, P\u2081, Q\u2081; and for the shallows M\u2084, MS\u2084 and M\u2086. When their sum was taken from the record, what remained had a root-mean-square of {inches(K["rms_eleven"])} inches.</p>
<p>The remainder was then searched for anything in it keeping regular time, at every speed from half a degree an hour to a hundred and twenty. The figure below shows what was found. The tallest things in it are {plist}.</p>
{fig(D + "/fig-residual.svg")}
<p>{K.get("twelfth_note", "")}</p>
<p>A twelfth column was ruled for {sym(K["twelfth"])} ({WHAT.get(K["twelfth"], "")}), and the remainder fell to {inches(K["rms_twelve"])} inches, of which the weather alone is {inches(sp["nov_slow_min"] * 0 + (K["rms_twelve"] ** 2 - (sp["nov_fast"] / 1.0) ** 2) ** 0.5)} and can be put in no table. The rest is smaller tides that one month is too short to separate from their neighbours.</p>
""", folio=4)
    p5 = page(f"""<h2>THE TABLES</h2>
<p class="first">The six pages following give the time and the height of every high water at the harbour wall in 1894, {len(hw)} in all.</p>
<p>Times are Greenwich mean time, reckoned from midnight through twenty-four hours, so that 14&nbsp;05 is five minutes past two in the afternoon. Heights are in feet and inches above the zero of the harbour gauge, which is cut on the sill of the dock.</p>
<p>A dash means that no high water falls in that half of the day. The tide is later each day by fifty minutes, more or less, and every fortnight it steps over midnight or noon.</p>
<p>The phases of the moon are marked against the days on which they fall. The highest tides do not come on the days of new and full moon but about {K.get("age_days", "two days")} after: the sea is that much behind the sky.</p>
<p>The depth on the bar at any high water is the height in the table added to {facts.frac(F["bar_depth_ft"], 2)} feet. The depth on the dock sill is the height in the table.</p>
<p>The tables take no account of wind or of the barometer. A gale from the north-west, or a high glass, will make less water than is here set down; an easterly gale, or a low glass, more. In the month from which the constants were found the water stood at times as much as {K.get("weather_max_in", "several")} inches from its predicted place on that account alone.</p>
<div class="rule"></div>
<p class="c it">She writes the hour, the height: so many feet.<br>The harbour fills for men she\u2019ll never meet.</p>
<p class="c sm">from the Crown for a Computer, written at this desk by the one who sat here before</p>
""", folio=5)
    # ---------- the comparison
    late = "late" if chk["dt_mean"] > 0 else "early"
    high = "higher" if chk["dh_mean"] > 0 else "lower"
    low_or_high = "above" if chk["mean"] > 0 else "below"
    pc = page(f"""<div class="dir"><h2>THE COMPARISON</h2>
<p class="first">Each winter the harbour office sends the gauge\u2019s record back, and the figures are laid against the water. For this port the sheets returned were those of a fortnight of January 1894, from the 15th to the 30th. No part of them was used in finding the constants, and the predictions were written out before they were opened.</p>
{fig(D + "/fig-check.svg")}
{fig(D + "/fig-check-diff.svg")}
<p>Of {chk["n"]} high waters in the fortnight, the water {"kept the time set down, on the average, to the minute" if abs(chk["dt_mean"]) < 0.5 else f"came on the average {abs(chk['dt_mean']):.0f} minutes {late} of the time set down"}, with a scatter of {chk["dt_sd"]:.0f} minutes either way; the worst was {chk["dt_worst"]:.0f} minutes out. In height it stood on the average {inches(chk["dh_mean"])} inches {high} than predicted, with a scatter of {inches(chk["dh_sd"])} inches; the worst was {inches(chk["dh_worst"], 0)} inches. Taking the whole curve and not the high waters only, the root-mean-square difference is {inches(chk["rms"])} inches.</p>
<p>{K.get("check_note", "")}</p></div>
""", folio=12)
    # ---------- directions
    dtxt = directions.write(F, T)
    cut = dtxt.index("<h3>Leading mark.</h3>")
    pd1 = page('<div class="dir">' + dtxt[:cut] + "</div>", folio=13, head="INVERMORROW. \u2014 DIRECTIONS.")
    pd2 = page('<div class="dir">' + dtxt[cut:] + "</div>", folio=14, head="INVERMORROW. \u2014 DIRECTIONS.")
    pe = page(f"""<h2>OF THE MAKING</h2>
<p class="first">This sheet, and the chart that goes with it, were made in one evening, the 26th of December 2026, by a language model given some hours to spend as it liked. It chose to survey the harbour in a poem it found on arriving: a crown of sonnets about a woman who computes the tides for a harbour she has never seen.</p>
<p>What is real: the mean motions of the moon, the sun, the lunar perigee and the node, and therefore the dates and phases; the speeds of the constituents; the method of reduction, which is the method of harmonic analysis as Kelvin and Darwin left it, done here by least squares and not on forms; the physics of the water, to the degree that a shallow-water model on a forty-metre mesh is physics; the conventions of the chart.</p>
<p>What is not: the land, the names, the town, the light, the gauge, the harbour office, the weather, and the water. The amplitudes and phases given to the open sea outside the bar were chosen to resemble a coast of the northern North Sea; they are not those of any real place. The magnetic variation is about what it was thereabouts in 1893.</p>
<p>What is neither: the constants in the table. Nobody chose them. They are what the harbour did to the tide on its way in, found afterwards from the gauge, and until the analysis was run they were not known to anyone, including the one who made the harbour.</p>
<p>The bed of the basin, the bar and the rocks were shaped by rule, not grown; the journal kept with this sheet says so, and says what went wrong.</p>
<div class="rule"></div>
<p class="c sm">The phases of the moon are from a short series and are right to about a quarter of an hour;<br>where one falls close to midnight the day against which it is marked may be a day out.</p>
<p class="c sm">Set in Old Standard and Playfair Display.</p>
""", folio=15)
    body = title_page() + p2 + p3 + p4 + p5 + "".join(pages) + pc + pd1 + pd2 + pe
    build(body, D + "/tide-tables.html")
    print("pages:", 5 + len(pages) + 4, "| high waters:", len(hw), "| short of 16 ft on the bar:", len(short), "| need", round(need, 2), "ft")
    return K, F, T


if __name__ == "__main__":
    make(*sys.argv[1:])
