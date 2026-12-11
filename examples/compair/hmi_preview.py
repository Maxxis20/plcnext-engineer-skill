#!/usr/bin/env python3
"""Local preview of the eHMI pages of hmi.py (compressed air station): renders the page XML that pxhmi writes to
PNG with made-up values, and checks it: text wider than its box (clipped by the tool), texts drawn over each other,
objects off the page, and page variables that the generated program MAIN does not have.

    python3 hmi_preview.py [outdir] [page ...]               # default outdir: ./preview (not part of the example)
    COMPAIR_DATA=compressors-4.json python3 hmi_preview.py   # the pages for four machines

Two scenarios per page: "day" (mid-shift, C1 + C3 loaded, nothing special, no faceplate) and "busy" (faceplate of
the trim machine open, C2 in fault, alarms, a dryer changeover, the bypass armed, a hall isolated, a hall leak test
running). Values that a scenario does not set are 0. The renderer knows rectangles, ellipses, lines / polygons,
texts, buttons, charts (a frame), fill thresholds, grow bars and visible= expressions; fonts are Arial where the
system has it (else DejaVu or Pillow's own), close to the browser's.

The name check reads src/MAIN/Variables.var: every M.<name> on a page must be a variable there flagged { EHMI }
(or an OutputPort of a trend session). It runs for the default data file only: the generated MAIN is the one of
compressors.json, so the fourth machine's names of compressors-4.json are not in it."""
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


def scenario(busy, hmi):
    """made-up values; hmi = the loaded hmi.py (its machines, halls, selection table)"""
    v = {"WARP": 60 if busy else 1, "CLK_H": 10, "CLK_M": 25, "WDAY": 2, "DAYNO": 9, "ANIM": 1, "BLINK": 0,
         "NA_UNACK": 5 if busy else 0, "NA_ALL": 7 if busy else 0, "NA_P1": 1 if busy else 0, "AP_ALL": 1 if busy else 0,
         "SUM_Q": 165.0, "SUM_UNL": 9.1 if busy else 0.0, "SUM_PWR": 66.0,
         "PT01_Pv": 652.3, "PT02_Pv": 628.4, "FT01_Pv": 158.2, "DEW_Pv": 8.6 if busy else 3.4,
         "M_Sp": 650.0 if not busy else 636.0, "M_PPred": 648.1, "M_DpDt": -0.12, "M_Dem": 161.5, "M_Base": 85.0,
         "M_Ctl": 3 if busy else 0, "M_Prod": 1, "M_Ilk": int(busy), "M_UpAt": 210.0, "M_DnAt": 120.0, "M_UpT": 4.0,
         "M_DnT": 0.0, "M_PwrStep": 3 if busy else 0, "M_PwrTime": 12.0, "M_PwrCond": 3 if busy else 0, "M_PwrRel": 1,
         "EN_Pwr": 70.2, "EN_SpecNow": 7.45 if busy else 6.82, "EN_PAvg": 66.4, "EN_SpecDay": 6.97, "EN_SpecPrev": 7.12,
         "EN_KwhDay": 512.0, "EN_KwhPrev": 1350.0, "EN_M3Day": 4410.0, "EN_M3Prev": 11800.0, "EN_KwhUnlDay": 22.4,
         "EN_KwhUnlPrev": 61.0, "EN_HrsUnlDay": 1.75, "EN_CostDay": 76.8, "EN_CostMon": 2470.0, "EN_HeatKw": 49.8,
         "EN_HeatKwhDay": 384.0, "EN_HeatEur": 23.04, "EN_KwhTot": 5123.0, "EN_M3Tot": 44100.0, "EN_SpecTot": 6.97,
         "EN_KwhUnlTot": 210.0, "BE_KwhTot": 5498.0, "BE_M3Tot": 44150.0, "BE_SpecTot": 7.47, "BE_KwhUnlTot": 545.0,
         "DPF1_Pv": 41.0 if busy else 12.3, "DPF2_Pv": 8.1, "TR_DpClean": 4.1, "TR_Cost1": 1240.0 if busy else 166.0,
         "TR_Cost2": 82.0, "TR_Duty": 1, "TR_ChStep": 2 if busy else 0, "TR_ChCond": 2 if busy else 0, "TR_ChTime": 123.0,
         "TR_ChCause": 1 if busy else 0, "TR_NChg": 4, "TR_EvChgT": 0.0, "TR_BypArm": int(busy), "TR_BypOk": 0,
         "TR_NBypRef": 1, "TR_DewPeak": 9.2, "TR_AlmDew": 0, "TR_AlmNoDry": 0,
         "D1_Mode": 2, "D2_Mode": 2, "D1_Running": 1, "D2_Running": int(busy), "D1_RunHrs": 6120.0, "D2_RunHrs": 5980.0,
         "D1_Starts": 51, "D2_Starts": 47, "DV1_Opened": 1, "DV2_Opened": int(busy), "DV2_Closed": int(not busy),
         "BV_Opened": int(busy), "BV_Closed": int(not busy),
         "LK_Median4": 35.2, "LK_AlmThr": 40.5, "LK_LeakNow": 37.1, "LK_LeakOk": int(not busy), "LK_FlowAvg": 36.8,
         "LK_FlowStd": 1.9, "LK_NSamp": 342, "LK_LeakPct": 14.8, "LK_NWeeks": 6 if busy else 12,
         "LK_AlmLeak": int(busy), "LK_MainLeak": 10.4, "LK_TStep": 4 if busy else 0, "LK_TTime": 48.0,
         "LK_TCond": 5 if busy else 1, "LK_THall": 2 if busy else 0, "LK_TIlk": 2 if busy else 1,
         "LK_TEnd": 2 if busy else 1, "LK_NTest": 3, "LK_AbortT": 3.2,
         "DSB": 21}
    for k in range(1, 13):
        v["LK_W%d" % k] = 44.0 if (busy and k == 1) else 33.5 + (k * 7 % 5)
        v["LK_WP%d" % k] = 14.0 + (k * 3 % 4)
    for h in hmi.HALLS:
        i = h["id"]
        v.update({"PH%d_Pv" % i: 618.0 + i, "N_Dem%d" % i: [72.0, 55.0, 31.0, 20.0][i - 1], "ZV%d_Opened" % i: 1,
                  "TR_HallOk%d" % i: 1, "TR_IsoEn%d" % i: int(h["isolate_on_wet"]),
                  "LK_HLeak%d" % i: [12.1, 17.9, 5.2, 4.0][i - 1], "LK_HDay%d" % i: 5})
    if busy:
        last = hmi.HALLS[-1]["id"]
        v.update({"TR_HallOk%d" % last: 0, "ZV%d_Opened" % last: 0, "LK_HDay%d" % last: -1,
                  "UAP0": 1, "UAP2": 2, "UAP2%d" % last: 2, "UAP31": 3, "UAP3": 3, "UAP43": 3, "TR_AlmDrain3": 1})
    trim = hmi.TRIM["id"]
    for c in hmi.COMPS:
        i = c["id"]
        st = 3 if i in (1, trim) else (4 if (busy and i == 2) else (2 if i == 4 else 0))
        v.update({"C%d_State" % i: st, "C%d_Loaded" % i: int(st == 3), "C%dW_Pwr" % i: {3: 33.4, 2: 9.1}.get(st, 0.0),
                  "C%d_HrsLoad" % i: 1000.0 + 123 * i, "C%d_HrsUnl" % i: 210.5, "C%d_HrsRun" % i: 1333.5 + 123 * i,
                  "C%d_StartsHr" % i: 1, "C%d_StartsTot" % i: 412, "C%d_KwhDay" % i: 180.0 + i,
                  "C%d_KwhUnlDay" % i: 7.5, "C%d_KwhPrev" % i: 420.0})
        if st == 3:
            v["M_ReqLoad%d" % hmi.KPOS[i]] = 1
    v.update({"C%dW_Spd" % trim: 62.0, "C%dW_Pwr" % trim: 32.6})
    # pressure trail and the demand / supply buckets
    for n in range(1, 21):
        v["TRL%d" % n] = 650.0 + 14.0 * __import__("math").sin(n / 3.0) - (25.0 if (busy and 4 < n < 9) else 0.0)
    rows = sorted(hmi.ROWS, key=lambda r: r[1])
    order = hmi.DS_ORDER
    for b in range(1, 49):
        hr = (b - 1) / 2.0
        dem = 35.0 if hr < 6 else (35.0 + [200, 120, 320, 150, 260, 240][min(5, int((hr - 6) / 2.5))])
        if b > v["DSB"]:
            continue
        row = next((r for r in rows if r[1] + hmi.TRIM["q_per_pct"] * 100 >= dem), rows[-1])
        fixed = row[0].split("+")[:-1]
        base = sum(c["fad"] for c in order if c["tag"] in fixed)
        cum = 0.0
        for k, c in enumerate(order, start=1):
            cum += (c["fad"] if c["tag"] in fixed else 0.0) if not c["vsd"] else max(0.0, dem + 6 - base)
            v["DS%d_%d" % (k, b)] = cum
        v["DSD%d" % b] = dem
    if busy:
        v.update({"FSEL": trim})
        qc = {"Vsd": 1, "State": 3, "Mode": 2, "Step": 3, "StepTime": 845.0, "StepCond": 7, "Avail": 1, "Pwr": 32.6,
              "TOut": 101.4, "SpdFb": 62.0, "OpSpd": 50.0, "HrsLoad": 8123.0, "HrsUnl": 412.0, "HrsRun": 8535.0,
              "StartsHr": 3, "MaxStarts": 10, "StartWait": 0.0, "RunOnLeft": 0.0, "SvcLeft": 1465.0, "CycHr": 0,
              "KwhDay": 245.0, "AlmTempW": 1, "AlmWarn": 1, "FaultCode": 0}
        v.update({"QC_" + k: x for k, x in qc.items()})
        rowsl = [(1, 0, 2), (2, 2, 14), (2, 20 + hmi.HALLS[-1]["id"], 22), (2, 0, 11), (3, trim, 16), (3, 31, 25),
                 (3, 0, 12), (3, 43, 26)]
        for r, (pr, s, k) in enumerate(rowsl, start=1):
            v.update({"SL%dN" % r: r, "SL%dPR" % r: pr, "SL%dS" % r: s, "SL%dK" % r: k,
                      "SL%dH" % r: 9, "SL%dM" % r: 3 * r, "SL%dU" % r: int(r % 2), "SL%dA" % r: int(r != 3)})
    return v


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


def page_names(page):
    """every M.<name> a page reads or writes"""
    x = page.xml("x")
    return set(re.findall(r"\bM\.(\w+)", x)) | set(re.findall(r"<Name>M</Name><Suffix>\.(\w+)</Suffix>", x))


def program_names():
    """variables of the generated MAIN the pages may use: flagged { EHMI }, or an OutputPort (trend sessions)"""
    out = set()
    for line in open(os.path.join(HERE, "src", "MAIN", "Variables.var")):
        m = re.match(r"\s*(\w+)\s*:[^;]*\{[^}]*(EHMI|OutputPort)", line)
        if m:
            out.add(m.group(1))
    return out


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "preview")
    only = sys.argv[2:]
    data = os.environ.get("COMPAIR_DATA", "compressors.json")
    os.makedirs(out, exist_ok=True)
    src = open(os.path.join(HERE, "hmi.py")).read()
    mod = type(sys)("hmi_pages")
    mod.__file__ = os.path.join(HERE, "hmi.py")
    exec(compile(src, mod.__file__, "exec"), mod.__dict__)
    total, used = 0, set()
    tag = "" if data == "compressors.json" else "_" + os.path.splitext(data)[0]
    for page in mod.pages():
        used |= page_names(page)
        if only and page.name not in only:
            continue
        for sc in ("day", "busy"):
            rep = []
            path = os.path.join(out, "%s_%s%s.png" % (page.name, sc, tag))
            render(page, scenario(sc == "busy", mod), path, rep)
            rep = sorted(set(rep))
            total += len(rep)
            print("%-9s %-5s %5d objects  %s" % (page.name, sc, len(page.objects), path))
            for r in rep:
                print("    " + r)
    if data == "compressors.json":
        missing = sorted(used - program_names())
        print("names on the pages: %d; not in MAIN as EHMI / OutputPort: %s" % (len(used), ", ".join(missing) or "none"))
        total += len(missing)
    else:
        print("name check skipped: MAIN is generated from compressors.json, not %s" % data)
    print("%d finding(s)" % total)


if __name__ == "__main__":
    main()
