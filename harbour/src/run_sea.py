"""Two runs of the sea: the month the gauge recorded, and a later fortnight nobody has analysed."""
import sys, time
from datetime import datetime
import numpy as np
sys.path.insert(0, "src")
from sea import Sea, GAUGES

which = sys.argv[1]
if which == "record":
    epoch, hours, seed = datetime(1893, 11, 1), 31 * 24.0, 1893
    snaps = []
    sea = Sea(epoch); sea.set_weather(hours, seed)
    t, rec = sea.run(hours, list(GAUGES.values()), snap=(216.0, 242.0, 1.0 / 3.0, snaps), track_from=(216.0, 242.0))
    np.savez_compressed("work/run-record.npz", t=t, rec=rec, names=list(GAUGES), vmax=np.sqrt(sea.vmax),
                        snap_t=np.array([s[0] for s in snaps]), snap_eta=np.array([s[1] for s in snaps]),
                        snap_u=np.array([s[2] for s in snaps]), snap_v=np.array([s[3] for s in snaps]), zb=sea.zb)
else:
    epoch, hours, seed = datetime(1894, 1, 13), 17 * 24.0, 1894
    sea = Sea(epoch); sea.set_weather(hours, seed)
    t, rec = sea.run(hours, list(GAUGES.values()))
    np.savez_compressed("work/run-verify.npz", t=t, rec=rec, names=list(GAUGES))
print("done", which)
