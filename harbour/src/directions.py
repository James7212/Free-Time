"""
Sailing Directions for Invermorrow, in the manner of a North Sea Pilot of the
1890s. The sentences are mine; every number in them comes from facts.py.
"""
import sys, math
sys.path.insert(0, "src")
from facts import *


def cables(m, q=4):
    v = m / CABLE
    return frac(v, q)


def miles(m, q=4):
    return frac(m / MILE, q)


def fm(v): return frac(v, 4)


def ftw(v): return str(int(math.floor(v + 1e-6)))        # depths are given to the foot below, never above


def plural(s, word):
    return f"{s} {word}" + ("" if s in ("1", "\u00bc", "\u00bd", "\u00be") else "s")


def mb(true, to=1): return quadrant(mag(true), to)


def write(F, T):
    """F: facts. T: tidal particulars dict(hwfc, springs_ft, neaps_ft, n_hw, n_short, need_ft, ...)."""
    lev = F["levels"]
    S = F.get("streams", {})
    def rate(key, which):
        v = S.get(key, {}).get(which)
        return frac(v[0] * 1.9438, 4) if v else "\u2014"
    def sets(key, which):
        v = S.get(key, {}).get(which)
        return point(mag(v[1])) if v else "\u2014"
    la, lo = F["pier_pos"]; lla, llo = F["light_pos"]
    carr, sunk, girdle, skate = F["carr"], F["sunk"], F["girdle"], F["skate"]
    o = []
    A = o.append
    A('<h2>DIRECTIONS</h2>')
    A(f'<p class="first"><b>Invermorrow</b> is the outlet of the Water of Morrow, which, behind the coast ridge, spreads into a tidal basin '
      f'and reaches the sea through a single gap in the ridge, {cables(F["narrows_width_m"])} cables wide, named the Narrows. Seaward of the Narrows, '
      f'for {cables(F["reach_len_m"])} cables, the Harbour Reach lies between high shores, with from {fm(F["reach_min_fm"])} to {fm(F["reach_max_fm"])} fathoms '
      f'in mid-channel at low water of ordinary springs; the town stands on its northern side. The pier-head is in '
      f'Lat. {la[0]}\u00b0 {la[1]}\u2032 {la[2]:02d}\u2033 N., Long. {lo[0]}\u00b0 {lo[1]}\u2032 {lo[2]:02d}\u2033 W. '
      f'All bearings in these directions are magnetic, the variation being 21\u00b0 10\u2032 W. in 1893; depths are those of low water of ordinary springs, '
      f'which is the zero of the harbour gauge.</p>')
    A(f'<h3>Aspect.</h3><p>The land northward of the entrance is a ridge of even outline, falling eastward to <b>Carlin Ness</b>, a low point of rock. '
      f'Hill of Tarrel, {F["tarrel_ft"]} feet, {miles(F["tarrel_from_light"][1], 2)} miles {point(mag(F["tarrel_from_light"][0]))} of the Ness, is the highest land in sight from the offing. Southward of the entrance '
      f'the shore is lower as far as Herrick Head, behind which Law of Morrow rises to {F["law_ft"]} feet. The entrance does not open until it bears '
      f'westward, and a stranger will know it sooner by the lighthouse than by the land. A view is given on the chart.</p>')
    A(f'<h3>Light.</h3><p>On Carlin Ness, in Lat. {lla[0]}\u00b0 {lla[1]}\u2032 {lla[2]:02d}\u2033 N., Long. {llo[0]}\u00b0 {llo[1]}\u2032 {llo[2]:02d}\u2033 W., a tower '
      f'{F["light_tower_ft"]} feet high shows a white light, flashing every half minute, at {F["light_elev_ft"]} feet above high water, visible {F["light_vis_mi"]} miles. '
      f'A small fixed light is shown from the pier-head while there are 10 feet on the bar.</p>')
    A(f'<h3>Dangers.</h3><p><b>The Carr</b>, a ledge about {cables(carr["extent_m"], 2)} cable in extent which dries {ftw(carr["top_ft"])} feet, '
      f'lies {mb(carr["from_light"][0])}, {cables(carr["from_light"][1])} cables from Carlin Ness lighthouse, and carries a beacon. '
      f'<b>Sunk Rock</b>, with {ftw(-sunk["top_ft"])} feet on it, lies {cables(bearing(P["carr"], P["sunk"])[1], 2)} cable {point(mag(bearing(P["carr"], P["sunk"])[0]))} of the Carr and is not marked; '
      f'it is {cables(sunk["off_line_m"])} cables {sunk["side"]} of the line of the leading beacons. There is no passage for strangers between these rocks and the Ness. '
      f'The spire of the Kirk in line with Scaur Point, {mb(F["kirk_scaur_carr"][0])}, leads upon the Carr; the spire kept well open southward of the point leads southward of both.</p>')
    A(f'<p><b>The Girdle</b>, which dries {ftw(girdle["top_ft"])} feet and has a beacon, lies {mb(girdle["from_light"][0])}, {miles(girdle["from_light"][1])} miles from the lighthouse, '
      f'off Herrick Head, and is well clear of a vessel bound in. <b>Skate Shoal</b>, a patch of {fm(-skate["top_ft"] * FT / FM)} fathoms, lies {cables(skate["off_line_m"])} cables southward of the line of the beacons, '
      f'{miles(skate["from_bar"][1])} mile{"s" if skate["from_bar"][1] / MILE > 1.12 else ""} outside the bar; the sea breaks on it in easterly gales at low water.</p>'.replace("the sea breaks on it in easterly gales at low water.", "it should be given a berth at low water."))
    A(f'<h3>The Bar.</h3><p>The sands thrown up off the entrance form a bar, the crest of which is {cables(F["bar_from_pier"][1])} cables eastward of the pier-head '
      f'and {cables(F["bar_from_light"][1])} cables {point(mag(F["bar_from_light"][0]))} of the lighthouse. On the line of the beacons there are {frac(F["bar_depth_ft"], 2)} feet at low water of ordinary springs, '
      f'and less than 2 fathoms for {cables(F["bar_length_m"], 2)} cables. The best water is a swatch about {cables(F["fair_width_m"], 2)} cables wide between the North Bank and Partan Sand, '
      f'both of which dry. A black buoy lies in {fm(F["buoy_fm"])} fathoms outside the bar, close northward of the line.</p>')
    A(f'<h3>Leading mark.</h3><p>Two beacons on the south shore of the Reach, {int(round(F["beacons_apart_m"] / 0.9144 / 10) * 10)} yards apart, the rear one on the higher ground, '
      f'in line bearing {mb(F["lead_true"])}, lead over the bar in the best water and up to the heads.</p>')
    A(f'<h3>Tides.</h3><p>It is high water at the harbour wall, on full and change, at {T["hwfc"]}; ordinary springs rise {T["springs"]} feet, neaps {T["neaps"]} feet. '
      f'The depth on the bar at high water is the height given in the tables added to {frac(F["bar_depth_ft"], 2)} feet. {T["sixteen"]}</p>')
    if S:
        A(f'<p>In the Roads the streams are weak, less than a quarter of a knot. On the bar at springs the flood sets {sets("bar", "flood")} at {rate("bar", "flood")} knots, and the ebb {sets("bar", "ebb")} at {rate("bar", "ebb")}, '
          f'the ebb being much the stronger and running until the sea outside has begun to rise. In the Reach the streams follow the channel, {rate("reach", "flood")} knots on the flood and {rate("reach", "ebb")} on the ebb; '
          f'in the Narrows they attain {rate("narrows", "flood")} and {rate("narrows", "ebb")} knots, with a fall of the surface through the gap of {T["head"]} inches. {T.get("slack", "")}</p>')
        A(f'<p>{T.get("lw", "")}</p>')
    A(f'<h3>To enter.</h3><p>From the northward, pass a full mile eastward of Carlin Ness, and do not haul in for the land until the beacons are coming into line. '
      f'From the southward, pass {cables(F["south_off_girdle"], 2)} cables outside the Girdle beacon and bring the lighthouse to bear {mb(F["south_brg"])}; steer for it on that bearing, '
      f'which leads {cables(F["south_off_skate"], 2)} cables westward of Skate Shoal, until the beacons are in line. '
      f'Then, with water enough, steer for them, {mb(F["lead_true"])}; this leads {cables(sunk["off_line_m"])} cables southward of Sunk Rock, close southward of the fairway buoy, and across the bar. '
      f'Keep the mark on until within the heads, where the shores are steep-to; then keep mid-channel.</p>')
    A(f'<h3>Anchorage.</h3><p>Vessels waiting for water anchor in <b>Morrow Roads</b>, in {fm(F["roads_fm"])} fathoms, sand, with the lighthouse bearing {mb(F["roads_light"][0])}, '
      f'distant {cables(F["roads_light"][1])} cables, and the beacons a little open. The Roads are open from north, round by east, to south-east, and should be left on the first sign of wind from that quarter '
      f'if the bar cannot be taken. Within, there is anchorage in <b>Kirk Haven</b>, abreast the town, in {fm(F["haven_fm"])} fathoms, with the pier-head bearing {mb(F["haven_pier"][0])}, '
      f'{cables(F["haven_pier"][1])} cables. There are {ftw(F["quay_ft"])} feet alongside the quay at low water. The sill of the dock is at the zero of the gauge, so that the height in the tables is the depth upon it.</p>')
    A(f'<h3>The Basin.</h3><p>Above the Narrows the Basin covers {T["basin_hw"]} at high water of springs and dries at low water, except in the creeks, to {T["basin_lw"]}. '
      f'{T.get("basin_tide", "")} It is used only by boats, with local knowledge, on the flood.</p>')
    return "\n".join(o)


if __name__ == "__main__":
    F = gather()
    T = dict(hwfc="\u2014", springs="15\u00bd", neaps="11\u00bd", sixteen="", basin_hw="5,200 acres", basin_lw="350 acres")
    import re
    print(re.sub(r"<[^>]+>", "", write(F, T)))
