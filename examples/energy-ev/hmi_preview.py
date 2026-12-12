#!/usr/bin/env python3
"""Local preview of the eHMI pages of hmi.py: renders the page XML that pxhmi writes to PNG with made-up values,
and checks it: text wider than its box (clipped by the tool), texts drawn over each other, objects off the page.

    python3 hmi_preview.py [outdir] [page ...]      # default outdir: img/preview
    STYLE=2 python3 hmi_preview.py                  # the look 2 of hmi.py (file names end in _style2)

Scenarios: "day" (noon, PV export, nothing shed) and "evening" (peak hour, four stages shed, alarms); the car park
also "day_pop3" / "evening_pop8" with the charger pop-up of bay 3 / bay 8 open. Values that a scenario does not set are 0. The renderer
knows rectangles, ellipses, lines / polygons, texts, buttons, charts (a frame), fill thresholds, grow bars and
visible= expressions; fonts are Arial where the system has it (else DejaVu or Pillow's own), close to the browser's."""
import os, re, sys
import xml.etree.ElementTree as ET
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "scripts"))
import importlib.util                                    # noqa: E402

XSI = "{http://www.w3.org/2001/XMLSchema-instance}type"
FONTS = {400: ["/System/Library/Fonts/Supplemental/Arial.ttf", "C:/Windows/Fonts/arial.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"],
         700: ["/System/Library/Fonts/Supplemental/Arial Bold.ttf", "C:/Windows/Fonts/arialbd.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]}
_fc = {}


def font(size, weight):
    k = (round(size), 700 if weight >= 600 else 400)
    if k not in _fc:
        for f in FONTS[k[1]]:                           # macOS, Windows, Linux; else Pillow's built-in font
            if os.path.exists(f):
                _fc[k] = ImageFont.truetype(f, k[0])
                break
        else:
            _fc[k] = ImageFont.load_default(k[0])
    return _fc[k]


def col(c):
    c = c.lstrip("#")
    return (int(c[2:4], 16), int(c[4:6], 16), int(c[6:8], 16), int(c[0:2], 16))


# charger values per scenario: (ST, I, NPH, KWH, DEPH, CLS, ALC, ALF, RISK, OFFER)
DAY = [(2, 15.8, 3, 12.4, 5.5, 1, 0, 0, 0, 16), (2, 9.6, 3, 6.1, 2.0, 1, 0, 0, 0, 10), (2, 7.2, 1, 3.3, 8.0, 2, 0, 0, 0, 8),
       (3, 0.0, 0, 21.7, -1, 2, 0, 0, 0, 0), (0, 0.0, 0, 0.0, -1, 2, 0, 0, 0, 0), (4, 0.0, 0, 38.2, 1.2, 2, 0, 0, 0, 0),
       (1, 0.0, 0, 0.0, 10.5, 2, 0, 0, 0, 0), (2, 6.0, 3, 4.8, 3.2, 2, 0, 0, 1, 6), (0, 0.0, 0, 0.0, -1, 2, 0, 0, 0, 0),
       (5, 0.0, 0, 2.1, 4.0, 3, 0, 1, 0, 0), (2, 11.3, 3, 17.9, 7.4, 3, 0, 0, 0, 12), (0, 0.0, 0, 0.0, -1, 3, 0, 0, 0, 0)]
EVE = [(2, 6.0, 3, 28.4, 13.0, 1, 0, 0, 0, 6), (2, 6.0, 3, 19.6, 12.5, 1, 0, 0, 0, 6), (3, 0.0, 0, 9.3, 14.0, 2, 0, 0, 0, 0),
       (3, 0.0, 0, 21.7, -1, 2, 0, 0, 0, 0), (2, 6.0, 1, 11.0, 2.5, 2, 0, 0, 1, 6), (4, 0.0, 0, 38.2, 9.2, 2, 0, 0, 0, 0),
       (6, 6.0, 3, 7.7, 15.0, 2, 1, 0, 0, 6), (2, 6.0, 3, 24.8, 1.4, 2, 0, 0, 1, 6), (1, 0.0, 0, 0.0, 12.0, 2, 0, 0, 0, 0),
       (5, 0.0, 0, 2.1, 4.0, 3, 0, 1, 0, 0), (3, 0.0, 0, 17.9, 7.4, 3, 0, 0, 0, 0), (0, 0.0, 0, 0.0, -1, 3, 0, 0, 0, 0)]
TODAY = [4.1, 3.8, 3.5, 3.2, 3.4, 4.0, 6.5, 11.0, 14.2, 12.0, 9.5, 8.0, 7.2, 6.8, 7.0, 8.5, 11.5, 16.0, 19.5, 18.0,
         13.0, 9.0, 6.0, 4.8]
TOMOR = [3.9, 3.1, 2.4, 2.2, 2.6, 3.3, 7.0, 12.5, 15.0, 12.8, 10.0, 8.6, 7.5, -0.5, -1.2, 0.8, 10.5, 17.5, 21.0, 19.0,
         14.0, 9.5, 6.2, 5.0]


def pclass(prices):
    out = []
    for h, x in enumerate(prices):
        n = sum(1 for y in prices if y < x)
        out.append(1 if n < 6 else (2 if n >= 18 else 0))
    return out


def scenario(name):
    """day: noon, PV export, nothing shed; evening: 18:xx, peak shedding, alarms, tomorrow's prices known.
    A suffix _pop3 / _pop8 opens the pop-up of that charger."""
    eve = name.startswith("evening")
    v = {"WARP": 10 if eve else 1, "HOUR": 18 if eve else 12, "MINU": 42 if eve else 5, "DAYN": 3,
         "AL_N": 3 if eve else 1, "FSEL": 0, "STRAT": 1 if eve else 0, "MC_OK": 1, "MC_ALM": 0,
         "S_PVKW": 0.0 if eve else 52.3, "S_BLDKW": 96.4 if eve else 31.8, "S_EVKW": 26.1 if eve else 14.2,
         "S_HVACKW": 41.2 if eve else 14.3, "S_LIGHTKW": 28.9 if eve else 9.5, "S_KITKW": 18.1 if eve else 4.6,
         "S_LIFTKW": 6.2 if eve else 1.4, "S_UNMKW": 2.0, "S_HWKW": 0.0 if eve else 18.0, "S_EHKW": 15.0 if eve else 0.0,
         "S_VENTKW": 10.0 if eve else 15.0, "S_HWON": 0 if eve else 1, "S_EHON1": 1 if eve else 0, "S_EHON2": 0,
         "S_EHON3": 0, "S_VENTSB": 1 if eve else 0, "S_TANKT": 58 if eve else 66,
         "PV_SURPLUS": 0.0 if eve else 11.4, "MAIN1": 196 if eve else 21, "MAIN2": 181 if eve else 12,
         "MAIN3": 229 if eve else 8, "ISET": 225, "FUSE": 250,
         "FL_GRID": 2 if eve else 1, "FL_PV": -1 if eve else 3, "FL_BLD": 0, "FL_EV": 1,
         "SP_PNOW": 19.5 if eve else 7.2, "SP_COSTNOW": 26.0 if eve else 13.7, "SP_EXPNOW": 19.2 if eve else 6.9,
         "SP_SIGNAL": 2 if eve else 0, "SP_RANK": 24 if eve else 11, "SP_PMIN": 3.2, "SP_PMAX": 19.5,
         "SP_NKNOWN": 30 if eve else 12, "SP_ALMINV": 0, "SP_ALMTOM": 0, "PRICE_SRC": 1,
         "PK_FC": 124.6 if eve else 58.2, "PK_LIM": 120, "PK_FCPCT": 103.8 if eve else 48.5,
         "PK_EKWH": 87.1 if eve else 5.0, "PK_P1M": 122.4 if eve else 60.4, "PK_TREMM": 17.9 if eve else 54.9,
         "PK_STEP": 4 if eve else 0, "PK_SHEDT": 38 if eve else 0, "PK_RESTT": 0, "PK_FROZEN": 0,
         "PK_ALMNR": 1 if eve else 0, "PK_SHEDS": 23, "PK_RESTS": 19, "PK_LASTKWH": 118.2 if eve else 61.0,
         "PK_MAXKWH": 121.4,
         "KP_CONSD": 1342 if eve else 512, "KP_COSTDE": 214.37 if eve else 61.80, "KP_IMPD": 1104 if eve else 318,
         "KP_EXPD": 41 if eve else 33, "KP_SCD": 88 if eve else 84, "KP_SSD": 21 if eve else 38,
         "KP_PVD": 276 if eve else 227, "KP_IMPM": 31450, "KP_COSTME": 4870, "KP_CO2D": 88 if eve else 25,
         "KP_PEAK": 121.4, "KP_PEAKD": 2, "KP_PEAKH": 17, "KP_PEAKMI": 0, "KP_TOP1": 121.4, "KP_TOP2": 119.8,
         "KP_TOP3": 117.6, "LM_A1": 18.4 if eve else 96.0, "LM_A2": 33.0 if eve else 104.0,
         "LM_A3": 6.0 if eve else 99.0, "LM_NCHG": 5 if eve else 5, "LM_NPAUSED": 2 if eve else 1,
         "SC_NRISK": 2 if eve else 1, "LM_IMBALM": 0}
    v["S_IMPKW"] = round(v["S_BLDKW"] + v["S_EVKW"] - v["S_PVKW"], 1)
    prices = TODAY + (TOMOR if eve else [0] * 24)
    pc = pclass(TODAY) + pclass(TOMOR)
    for h in range(48):
        known = h < 24 or eve
        v["PR%d" % h], v["KN%d" % h], v["PC%d" % h] = prices[h], int(known), pc[h] if known else 0
        v["PL%d" % h] = 0.0
    for h, kwh in ([(2, 30), (3, 44), (4, 38), (13, 22), (14, 26), (26, 40), (27, 52), (28, 35), (37, 60), (38, 48)]
                   if eve else [(12, 18), (13, 22), (14, 26), (15, 10), (2, 30), (3, 44), (4, 38)]):
        v["PL%d" % h] = kwh
    for h in (17, 18) if eve else ():
        v["SH%d" % h] = 1
    st = [0, 1, 1, 4, 4, 5, 5] if eve else [0, 0, 0, 5, 5, 5, 0]
    kw = [0, 4.6, 18, 15, 15, 0, 10] if eve else [0, 2.1, 18, 15, 15, 0, 10]
    tm = [0, 3.2, 2.1, 0, 6.5, 0, 0]
    for k in range(7):
        v.update({"PK_ST%d" % (k + 1): st[k], "PK_KW%d" % (k + 1): kw[k], "PK_TM%d" % (k + 1): tm[k]})
    if eve:
        v.update({"PK_ST2": 2, "PK_TM2": 0, "PK_ST3": 3, "PK_TM3": 17.9})
        v.update({"PK_ST3": 2, "PK_TM3": 41.5, "PK_ST4": 1, "PK_TM4": 2.1})
    for i, row in enumerate(EVE if eve else DAY, 1):
        st_, i_, nph, kwh, deph, cls, alc, alf, risk, off = row
        X = "CH%02d" % i
        v.update({X + "_ST": st_, X + "_I": i_, X + "_NPH": nph, X + "_KWH": kwh, X + "_DEPH": deph, X + "_CLS": cls,
                  X + "_ALC": alc, X + "_ALF": alf, X + "_RISK": risk, X + "_OFFER": off})
        for k in (1, 2, 3):
            v[X + "_G%d" % k] = i_ if (nph == 3 or (nph == 1 and k == 1 + i % 3)) else 0.0
    sel = int(name.split("_pop")[1]) if "_pop" in name else 0
    if sel:
        X = "CH%02d" % sel
        v["FSEL"] = sel
        p = {"ST": v[X + "_ST"], "OFFER": v[X + "_OFFER"], "ALLOC": v[X + "_OFFER"], "CAP": 16.0 if sel != 8 else 6.0,
             "I": v[X + "_I"], "G1": v[X + "_G1"], "G2": v[X + "_G2"], "G3": v[X + "_G3"], "NPH": v[X + "_NPH"],
             "SINGLE": int(v[X + "_NPH"] == 1), "KWH": v[X + "_KWH"], "SOC": 46 if sel == 3 else 81,
             "SCOSTE": 0.52 if sel == 3 else 4.87, "PLANCE": 1.95 if sel == 3 else 0.0, "NPAUSE": 0 if sel == 3 else 2,
             "PAUSE": 0, "SMODE": 2 if sel == 3 else 3, "RISK": v[X + "_RISK"], "ALC": v[X + "_ALC"],
             "ALF": v[X + "_ALF"], "PVACT": 1 if sel == 3 else 0, "DEPH": v[X + "_DEPH"],
             "DEPHR": 20 if sel == 3 else 20, "DEPMI": 5 if sel == 3 else 6, "DEPTOM": 0,
             "REQKWH": 30 if sel == 3 else 0, "CLS": v[X + "_CLS"], "PVMODE": 2 if sel == 3 else 0}
        v.update({"P_" + k: x for k, x in p.items()})
        plan = {12: 7.4, 13: 7.4, 14: 7.4, 15: 4.1, 26: 0} if sel == 3 else {18: 4.1, 19: 4.1}
        for h in range(48):
            v["P_PL%d" % h] = plan.get(h, 0.0)
    return v


SCEN = {"Park": ["day", "day_pop3", "evening_pop8", "evening"]}


TOK = re.compile(r"\s*(M\.\w+|\d+\.\d*|\d+|AND|OR|NOT|<>|<=|>=|=|<|>|\(|\)|\+|-|\*|/)")


def ev(expr, vals):
    out, pos = [], 0
    expr = expr.strip()
    while pos < len(expr):
        m = TOK.match(expr, pos)
        if not m:
            raise ValueError("cannot parse %r at %d" % (expr, pos))
        t = m.group(1)
        pos = m.end()
        out.append({"AND": " and ", "OR": " or ", "NOT": " not ", "=": "==", "<>": "!="}.get(t, t) if not t.startswith("M.")
                   else "V(%r)" % t[2:])
    return eval("".join(out), {"V": lambda n: vals.get(n, 0)})


def fmt(x, f):
    if f and f.startswith("fixed"):
        return "%.*f" % (int(f[5:]), float(x))
    return str(int(x)) if isinstance(x, (int, float)) and float(x) == int(x) else str(x)


def render(page, vals, path, report):
    root = ET.fromstring(page.xml("x"))
    W, H = page.width, page.height
    img = Image.new("RGB", (W, H), col(page.fill)[:3])   # RGB + an RGBA pen = blending
    d = ImageDraw.Draw(img, "RGBA")
    texts = []
    for o in root.iter("HmiObject"):
        typ, oid = o.get(XSI), o.get("ID")
        dyn = {x.get(XSI): x for x in o.findall("Dynamic")}
        if "VisibilityDynamic" in dyn and not ev(dyn["VisibilityDynamic"].find("Expression/ExpressionLine").text, vals):
            continue
        loc = o.find("Location")
        x, y = float(loc.find("X").text), float(loc.find("Y").text)
        size = o.find("Size")
        w, h = (float(size.find("Width").text), float(size.find("Height").text)) if size is not None else (0, 0)
        fill = o.find("Fill").get("Color") if o.find("Fill") is not None else "#00FFFFFF"
        if "FillDynamic" in dyn:
            fd = dyn["FillDynamic"]
            val = float(ev(fd.find("Expression/ExpressionLine").text, vals))
            for row in fd.findall("ThresholdData/FillDynamicThresholdData"):
                if val >= float(row.find("Threshold").text):
                    fill = row.find("Value").get("Color")
        if "ScaleDynamic" in dyn:
            sd = dyn["ScaleDynamic"]
            lo, hi = float(sd.get("LowRange")), float(sd.get("HighRange"))
            f = max(0.0, min(1.0, (float(ev(sd.find("Expression/ExpressionLine").text, vals)) - lo) / (hi - lo)))
            if sd.find("StartScale/X").text == "0":
                w = w * f
            else:
                y, h = y + h * (1 - f), h * f
        if x < -1 or y < -1 or x + w > W + 1 or y + h > H + 1:
            report.append("off page: %s %s at %g,%g %gx%g" % (typ, oid, x, y, w, h))
        lc, lw = o.get("LineColor", "#00000000"), float(o.get("LineWidth", "0"))
        if typ == "Rectangle" and col(fill)[3] == 255 and w > 0 and h > 0:   # an opaque rect hides texts under it
            texts = [t for t in texts if not (t[0] >= x - 1 and t[2] <= x + w + 1 and t[1] >= y - 1 and t[3] <= y + h + 1)]
        if typ == "Rectangle" or typ == "Button":
            rad = float(o.find("CornerRadii/Width").text) if o.find("CornerRadii") is not None else 0
            if w > 0 and h > 0:
                d.rounded_rectangle([x, y, x + w, y + h], radius=min(rad, w / 2, h / 2), fill=col(fill),
                                    outline=col(lc) if lw > 0 else None, width=max(1, round(lw)) if lw > 0 else 0)
        elif typ == "Ellipse":
            d.ellipse([x, y, x + w, y + h], fill=col(fill), outline=col(lc) if lw > 0 else None, width=max(1, round(lw)))
        elif typ == "Line":
            sp = o.find("SubPaths")
            pts = [(x + float(sp.find("Start/X").text), y + float(sp.find("Start/Y").text))]
            pts += [(x + float(sg.find("End/X").text), y + float(sg.find("End/Y").text)) for sg in sp.findall("Segments")]
            if sp.get("IsClosed") == "true":
                d.polygon(pts, fill=col(fill), outline=col(lc))
            else:
                d.line(pts, fill=col(lc), width=max(1, round(lw)))
        elif typ == "HmiChart":
            d.rectangle([x, y, x + w, y + h], fill=(255, 255, 255, 255), outline=col(lc))
            d.text((x + 10, y + 10), "chart: " + o.find("DataLoggerSessionRef/InstanceName").text, fill=(120, 120, 120, 255),
                   font=font(14, 400))
        if typ in ("HmiText", "Button"):
            text = o.get("Text")
            if "TextDynamic" in dyn:
                td = dyn["TextDynamic"]
                text = fmt(ev(td.find("Expression/ExpressionLine").text, vals), td.get("Format"))
            if not text.strip():
                continue
            fs, fw = float(o.get("FontSize")), int(o.get("FontWeight"))
            fnt = font(fs, fw)
            tw = d.textlength(text, font=fnt)
            al = o.get("HorizontalTextAlignment")
            tx = x + (w - tw) / 2 if al == "Center" or typ == "Button" else (x + w - tw if al == "Right" else x)
            ty = y + (h - fs * 1.15) / 2 if typ == "Button" else y
            if tw > w - 1:
                report.append("clipped: %r size %g needs %.0f px, box %.0f (%s at %g,%g)" % (text, fs, tw, w, oid, x, y))
            if h < fs * 1.1:
                report.append("box low: %r size %g in %g px (%s)" % (text, fs, h, oid))
            vis_w = min(tw, w)
            tx = max(tx, x) if al != "Right" else max(tx, x)
            d.text((tx, ty), text, fill=col(o.get("FontColor")), font=fnt)
            if typ == "HmiText":
                texts.append((tx, ty + fs * 0.15, tx + vis_w, ty + fs * 1.1, text, oid))
    for i, a in enumerate(texts):                       # text over text
        for b in texts[i + 1:]:
            if a[0] < b[2] - 1 and b[0] < a[2] - 1 and a[1] < b[3] - 1 and b[1] < a[3] - 1:
                report.append("overlap: %r (%s) and %r (%s)" % (a[4], a[5], b[4], b[5]))
    img.convert("RGB").save(path)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "img", "preview")
    only = sys.argv[2:]
    os.makedirs(out, exist_ok=True)
    style = os.environ.get("STYLE")                  # STYLE=2 python3 hmi_preview.py: the look 2 of hmi.py
    src = open(os.path.join(HERE, "hmi.py")).read()
    if style:
        src = re.sub(r"^STYLE = \d", "STYLE = " + style, src, flags=re.M)
    mod = type(sys)("hmi_pages")
    mod.__file__ = os.path.join(HERE, "hmi.py")
    exec(compile(src, mod.__file__, "exec"), mod.__dict__)
    total = 0
    for page in mod.pages():
        if only and page.name not in only:
            continue
        for sc in SCEN.get(page.name, ["day", "evening"]):
            rep = []
            path = os.path.join(out, "%s_%s%s.png" % (page.name, sc, "_style%s" % style if style else ""))
            render(page, scenario(sc), path, rep)
            rep = sorted(set(rep))
            total += len(rep)
            print("%-6s %-13s %5d objects  %s" % (page.name, sc, len(page.objects), path))
            for r in rep:
                print("    " + r)
    print("%d finding(s)" % total)


if __name__ == "__main__":
    main()
