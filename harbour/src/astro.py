"""
The sky, as a tide computer of the 1890s would have had it: the mean
longitudes of the moon, the sun, the moon's perigee and the moon's node,
and from them the phase (V), the nodal correction (f, u) and the speed of
each harmonic constituent. Formulae after Darwin and Schureman.

Time is hours of Greenwich Mean Time from an epoch given as a datetime.
"""
import math
from datetime import datetime
import numpy as np

J1900 = datetime(1899, 12, 31, 12, 0, 0)       # 1900 January 0.5


def longitudes(dt):
    """Mean longitudes in degrees at a given instant: s (moon), h (sun), p (lunar perigee), N (node)."""
    d = (dt - J1900).total_seconds() / 86400.0
    T = d / 36525.0
    s = 270.434164 + 481267.8831417 * T - 0.0011333 * T * T
    h = 279.696678 + 36000.768925 * T + 0.0003025 * T * T
    p = 334.329556 + 4069.0340333 * T - 0.010325 * T * T
    N = 259.183275 - 1934.142008 * T + 0.002078 * T * T
    return s % 360, h % 360, p % 360, N % 360


# hourly rates, degrees
RS, RH, RP = 0.5490165, 0.0410686, 0.0046418

# name: (coefficients of [T(=15 deg/h), s, h, p], constant, nodal family, nodal power)
CONS = {
    "M2":  ((2, -2, 2, 0),   0, "M2", 1),
    "S2":  ((2, 0, 0, 0),    0, None, 0),
    "N2":  ((2, -3, 2, 1),   0, "M2", 1),
    "K2":  ((2, 0, 2, 0),    0, "K2", 1),
    "L2":  ((2, -1, 2, -1), 180, "M2", 1),
    "MU2": ((2, -4, 4, 0),   0, "M2", 2),      # also the shallow-water 2MS2
    "NU2": ((2, -3, 4, -1),  0, "M2", 1),
    "K1":  ((1, 0, 1, 0),   90, "K1", 1),
    "O1":  ((1, -2, 1, 0), 270, "O1", 1),
    "P1":  ((1, 0, -1, 0), 270, None, 0),
    "Q1":  ((1, -3, 1, 1), 270, "O1", 1),
    "M4":  ((4, -4, 4, 0),   0, "M2", 2),
    "MS4": ((4, -2, 2, 0),   0, "M2", 1),
    "MN4": ((4, -5, 4, 1),   0, "M2", 2),
    "M6":  ((6, -6, 6, 0),   0, "M2", 3),
    "2MS6": ((6, -4, 4, 0),  0, "M2", 2),
    "2MN6": ((6, -7, 6, 1),  0, "M2", 3),
    "M8":  ((8, -8, 8, 0),   0, "M2", 4),
    "MSF": ((0, 2, -2, 0),   0, "M2", 1),
    "MM":  ((0, 1, 0, -1),   0, None, 0),
}


def speed(name):
    c = CONS[name][0]
    return 15.0 * c[0] + RS * c[1] + RH * c[2] + RP * c[3]


def nodal(fam, N):
    """f and u (degrees) for a nodal family at node longitude N (degrees)."""
    n = math.radians(N)
    c1, c2, c3 = math.cos(n), math.cos(2 * n), math.cos(3 * n)
    s1, s2, s3 = math.sin(n), math.sin(2 * n), math.sin(3 * n)
    if fam == "M2":
        return 1.0004 - 0.0373 * c1 + 0.0002 * c2, -2.14 * s1
    if fam == "K2":
        return 1.0241 + 0.2863 * c1 + 0.0083 * c2 - 0.0015 * c3, -17.74 * s1 + 0.68 * s2 - 0.04 * s3
    if fam == "K1":
        return 1.0060 + 0.1150 * c1 - 0.0088 * c2 + 0.0006 * c3, -8.86 * s1 + 0.68 * s2 - 0.07 * s3
    if fam == "O1":
        return 1.0089 + 0.1871 * c1 - 0.0147 * c2 + 0.0014 * c3, 10.80 * s1 - 1.34 * s2 + 0.19 * s3
    return 1.0, 0.0


def argument(name, epoch, t_mid_hours=0.0):
    """(V0 at epoch in degrees, f, u) with f and u taken at epoch + t_mid_hours."""
    from datetime import timedelta
    coef, const, fam, power = CONS[name]
    s, h, p, N = longitudes(epoch)
    T0 = 15.0 * (epoch.hour + epoch.minute / 60.0 + epoch.second / 3600.0)
    V0 = (coef[0] * T0 + coef[1] * s + coef[2] * h + coef[3] * p + const) % 360.0
    _, _, _, Nm = longitudes(epoch + timedelta(hours=t_mid_hours))
    f, u = nodal(fam, Nm)
    return V0, f ** power if fam else 1.0, u * power if fam else 0.0


def synth(consts, epoch, t_hours, z0=0.0):
    """Height at times t_hours (array, hours after epoch) from {name: (H, g)}; f,u taken mid-series."""
    t = np.asarray(t_hours, dtype=float)
    mid = float(t.mean()) if t.size else 0.0
    out = np.full(t.shape, z0, dtype=float)
    for name, (H, g) in consts.items():
        V0, f, u = argument(name, epoch, mid)
        out += f * H * np.cos(np.radians(V0 + u + speed(name) * t - g))
    return out


if __name__ == "__main__":
    for n in CONS: print(f"{n:5s} {speed(n):11.7f}")
    # sanity: mean new moon (s == h) should fall close to the true new moon of 1900 Jan 1, 13:52 GMT
    s, h, p, N = longitudes(datetime(1900, 1, 1, 13, 52))
    print("elongation at the new moon of 1900 Jan 1:", (s - h + 180) % 360 - 180, "deg (true minus mean can reach ~6 deg)")
    s, h, p, N = longitudes(datetime(1893, 11, 8, 12, 57))     # new moon 1893 Nov 8 (almanac: 12:57 GMT)
    print("elongation at the new moon of 1893 Nov 8:", (s - h + 180) % 360 - 180)
