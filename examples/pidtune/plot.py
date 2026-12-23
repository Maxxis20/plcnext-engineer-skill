#!/usr/bin/env python3
"""A trend picture with Pillow only: PV and set value (left axis, in `unit`), output (right axis, %), one or more
panels side by side, all drawn the same way. plot(path, panels, ylo, yhi, unit) with panels = [{"title": str,
"t": [...], "pv": [...], "sp": [...], "out": [...], "note": str (lines split on newline)}]. step_trace() puts the
set value from before the step at t = 0, so every panel shows its step from the same start."""
from PIL import Image, ImageDraw, ImageFont

W, H, M = 620, 400, 56
COL = {"pv": (31, 95, 208), "sp": (30, 142, 62), "out": (242, 157, 12)}


def font(size):
    for f in ("/System/Library/Fonts/Supplemental/Arial.ttf", "/Library/Fonts/Arial.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    return ImageFont.load_default()


def step_trace(tr, ref, offset=0.0):
    """a recorded step trace, the set value before the step = ref: values minus offset, and a first point at t = 0
    with the set value still at ref (the trace's first sample comes a little after the write; the PV cannot have
    moved in that time: it holds the first sample's PV and output)"""
    t = list(tr["t"])
    pv, sp, out = list(tr["pv"]), list(tr["sp"]), list(tr["out"])
    t0 = t[0]
    t = [x - t0 for x in t]
    t, pv, sp, out = [0.0] + t, [pv[0]] + pv, [ref] + sp, [out[0]] + out
    return {"t": t, "pv": [v - offset for v in pv], "sp": [v - offset for v in sp], "out": out}


def panel(d, x0, p, ylo, yhi, olo=0.0, ohi=100.0, unit="%"):
    f12, f15 = font(12), font(15)
    L, R, T, B = x0 + M, x0 + W - M, 46, H - 46
    d.rectangle([L, T, R, B], outline=(200, 205, 210), fill=(255, 255, 255))
    t = p["t"]
    t0, t1 = 0.0, max(t[-1], 1.0)

    def X(v):
        return L + (v - t0) / (t1 - t0) * (R - L)

    def Y(v, lo, hi):
        return B - (min(max(v, lo), hi) - lo) / (hi - lo) * (B - T)
    n = next((n for n in (4, 5, 8, 10, 6) if abs((yhi - ylo) / n - round((yhi - ylo) / n)) < 1e-9), 5)
    for i in range(n + 1):                            # left: whole-number steps where the range allows
        yv = ylo + (yhi - ylo) * i / n
        y = Y(yv, ylo, yhi)
        d.line([L, y, R, y], fill=(235, 237, 240))
        d.text((L - 8, y), "%g" % round(yv, 1), font=f12, fill=(80, 84, 90), anchor="rm")
    for i in range(6):                                # right: output 0, 20 .. 100
        ov = olo + (ohi - olo) * i / 5
        d.text((R + 8, Y(ov, olo, ohi)), "%g" % round(ov, 1), font=f12, fill=COL["out"], anchor="lm")
    step = 60 if (t1 - t0) <= 900 else 300
    k = 0
    while t0 + k <= t1:                              # seconds from the first sample
        d.line([X(t0 + k), B, X(t0 + k), B + 4], fill=(120, 120, 120))
        d.text((X(t0 + k), B + 6), "%d" % k, font=f12, fill=(80, 84, 90), anchor="ma")
        k += step
    d.text(((L + R) / 2, B + 22), "s", font=f12, fill=(80, 84, 90), anchor="ma")
    for key, lo, hi in (("out", olo, ohi), ("sp", ylo, yhi), ("pv", ylo, yhi)):
        pts = [(X(a), Y(b, lo, hi)) for a, b in zip(t, p[key])]
        if len(pts) > 1:
            d.line(pts, fill=COL[key], width=2)
    d.text((x0 + 14, 4), p["title"], font=f15, fill=(43, 47, 51))
    for i, line in enumerate((p.get("note") or "").split("\n")):
        if line:
            d.text((L + 8, T + 6 + 16 * i), line, font=f12, fill=(43, 47, 51))
    lx = L                                            # legend above the panel: never on a trace
    for key, lab in (("pv", "PV, " + unit), ("sp", "set value, " + unit), ("out", "output, % (right)")):
        d.line([lx, 32, lx + 18, 32], fill=COL[key], width=3)
        d.text((lx + 22, 32), lab, font=f12, fill=(43, 47, 51), anchor="lm")
        lx += 40 + int(d.textlength(lab, font=f12))


def plot(path, panels, ylo=None, yhi=None, unit="%"):
    img = Image.new("RGB", (W * len(panels), H), (243, 244, 246))
    d = ImageDraw.Draw(img)
    allv = [v for p in panels for k in ("pv", "sp") for v in p[k]]
    lo = ylo if ylo is not None else min(allv) - 1
    hi = yhi if yhi is not None else max(allv) + 1
    if min(allv) < lo or max(allv) > hi:
        raise ValueError("plot: values %.2f..%.2f outside the axis %.2f..%.2f: nothing may be cut off"
                         % (min(allv), max(allv), lo, hi))
    for i, p in enumerate(panels):
        panel(d, i * W, p, lo, hi, unit=unit)
    img.save(path)
    return path
