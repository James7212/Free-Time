"""
One spring tide, moving. The chart without its soundings, and over it the
water where the model says the water is, every twenty minutes for a day:
the flats covering, the creeks holding the last of the ebb.
"""
import sys, os
from datetime import datetime, timedelta
import numpy as np
from scipy import ndimage as ndi
from PIL import Image, ImageDraw, ImageFont
Image.MAX_IMAGE_PIXELS = None
sys.path.insert(0, "src")

SC = 0.3                                  # film pixels per sheet pixel
CX0, CX1, CY0, CY1 = 170, 538, 118, 332   # the part of the survey shown (20 m cells)
FT = 0.3048


def main(step=1, out="tide.webp", gif=None):
    import json
    r = np.load("work/run-record.npz")
    st, se, zb = r["snap_t"], r["snap_eta"], r["zb"]
    names = list(r["names"]); sill = r["rec"][:, names.index("sill")]; tt = r["t"]
    lev = json.load(open("work/levels.json")); CD = lev["CD"]
    base = Image.open("work/chart-film.png").convert("RGB")
    k = base.width / 5800.0
    box = [int((300 + (CX0 - 120) * 10) * k), int((300 + (CY0 - 40) * 10) * k), int((300 + (CX1 - 120) * 10) * k), int((300 + (CY1 - 40) * 10) * k)]
    base = base.crop(box)
    Wp, Hp = base.size
    B = np.asarray(base).astype(np.float32)
    ink = np.array([26, 24, 20], np.float32)
    yy, xx = np.mgrid[0:Hp, 0:Wp]
    # film pixel -> 40 m grid index
    gi = (CX0 + xx / (10 * k)) / 2.0 - 0.5; gj = (CY0 + yy / (10 * k)) / 2.0 - 0.5
    lines = ((yy % 5) == 0)
    f1 = ImageFont.truetype("fonts/OldStandardTT-italic-400.ttf", 19); f2 = ImageFont.truetype("fonts/OldStandardTT-normal-400.ttf", 25)
    frames = []
    for n in range(0, len(st), step):
        depth = se[n] - zb
        depth[~np.isfinite(depth)] = -1
        d = ndi.map_coordinates(depth.astype(np.float32), [gj, gi], order=1, mode="nearest")
        wet = d > 0.06
        deep = np.clip(d / 6.0, 0, 1)
        a = np.where(wet, np.where(lines, 0.34 + 0.2 * deep, 0.035), 0.0)[..., None]
        img = B * (1 - a) + ink * a
        im = Image.fromarray(img.astype(np.uint8))
        dr = ImageDraw.Draw(im)
        when = datetime(1893, 11, 1) + timedelta(hours=float(st[n]))
        hgt = np.interp(st[n], tt, sill) - CD
        inch = int(round(hgt / FT * 12)); sgn = "\u2212" if inch < 0 else ""; inch = abs(inch)
        x0, y0 = Wp - 300, Hp - 96
        dr.rectangle([x0 - 14, y0 - 10, Wp - 14, Hp - 14], fill=(243, 236, 217), outline=(26, 24, 20))
        dr.text((x0, y0), f"{when.day} November 1893", font=f1, fill=(26, 24, 20))
        dr.text((x0, y0 + 24), f"{when.hour:2d}h {when.minute:02d}m", font=f2, fill=(26, 24, 20))
        dr.text((x0 + 118, y0 + 24), f"{sgn}{inch // 12} ft {inch % 12} in", font=f2, fill=(26, 24, 20))
        dr.text((x0, y0 + 56), "at the harbour wall, above the zero", font=ImageFont.truetype("fonts/OldStandardTT-italic-400.ttf", 15), fill=(26, 24, 20))
        frames.append(im)
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=95, loop=0, quality=58, method=4)
    print(out, os.path.getsize(out) // 1024, "kB", len(frames), "frames", frames[0].size)
    if gif:
        small = [f.resize((f.width * 2 // 3, f.height * 2 // 3), Image.LANCZOS).convert("P", palette=Image.ADAPTIVE, colors=16) for f in frames]
        small[0].save(gif, save_all=True, append_images=small[1:], duration=140, loop=0, optimize=True)
        print(gif, os.path.getsize(gif) // 1024, "kB")
    pick = [frames[k] for k in (2, 9, 15, 21, 28, 34)]             # six moments of one tide, for where a film will not play
    w, hgt_ = pick[0].size
    S = Image.new("RGB", (w * 3 + 20, hgt_ * 2 + 10), "white")
    for i, f in enumerate(pick): S.paste(f, ((i % 3) * (w + 10), (i // 3) * (hgt_ + 10)))
    S.resize((S.width // 2, S.height // 2), Image.LANCZOS).save("tide-strip.jpg", quality=88)
    return frames


if __name__ == "__main__":
    main()
