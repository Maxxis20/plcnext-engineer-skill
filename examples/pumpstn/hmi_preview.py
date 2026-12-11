#!/usr/bin/env python3
"""Local preview of the eHMI pages of hmi.py: renders the page XML that pxhmi writes to PNG with made-up values,
and checks it: text wider than its box (clipped by the tool), texts drawn over each other, objects off the page.

    python3 hmi_preview.py [outdir] [page ...]      # default outdir: ./preview (not part of the example)

Two scenarios per page: "normal" (one pump running, nothing special) and "busy" (banners, faceplate open, floats
lifted, overflow, a stale station, a full alarm list). Values that a scenario does not set are 0. The renderer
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


def scenario(busy):
    v = {"WARP": 60 if busy else 1, "CLK_H": 7, "CLK_M": 5, "DAYNO": 3, "ANIM": 1, "BLINK": 0,
         "N_UNACK": 5 if busy else 0, "N_ALM": 8 if busy else 0, "N_P1": 2 if busy else 0}
    for s in (1, 2, 3):
        S = "S%d" % s
        lvl = [1.45, 0.92, 2.25][s - 1] if busy else [1.12, 0.85, 0.95][s - 1]
        v.update({S + "LT_Pv": lvl, S + "W_Flow": 34.2, S + "W_Press": 182.0, S + "_State": [4, 3, 5][s - 1] if busy else 1,
                  S + "_Lead": 2, S + "P1_State": 0, S + "P2_State": 1, S + "P3_State": 2 if busy else 3,
                  S + "P2_Running": 1, S + "W_SpdFb2": 78.3, S + "W_SpdFb1": 0, S + "W_LoFloat": 1, S + "W_HiFloat": int(busy),
                  S + "W_Mains": 1, S + "W_GenReady": 0, S + "W_Supply": 0 if busy else 1, S + "_QInEst": 18.4,
                  S + "_NRun": 1, S + "_NWant": 2, S + "_M3Day": 812, S + "_SpecE": 0.142, S + "LIC_Sp": 0.9,
                  S + "LIC_OpSp": 0.9, S + "LIC_Out": 78.3, S + "_NMin": 61.2, S + "_SpdReq": 78.3, S + "LIC_Mode": 2,
                  S + "LIC_Trk": int(busy), S + "_PwrStep": 3 if busy else 0, S + "_PwrTime": 23, S + "_PwrCond": 4 if busy else 1,
                  S + "_PdStep": 2 if busy else 0, S + "_PdTime": 61, S + "_PdCond": 3 if busy else 1, S + "_Phase": 5 if busy else 2,
                  S + "_PhaseTime": 412, S + "_NAllow": 3, S + "_AP": 1 if busy else 0, S + "_AU": int(busy),
                  S + "_LStop": 0.6, S + "_LStart1": 1.2, S + "_LStart2": 1.5, S + "_LStart3": 1.8, S + "_LHigh": 2.1,
                  S + "_Storm": int(busy), S + "_Backup": int(busy), S + "_Hold": int(busy), S + "_LtFault": int(busy),
                  S + "W_OvfSens": int(busy), S + "_Ovf": int(busy), S + "_OvfDur": 612, S + "_OvfVol": 41.7,
                  S + "_OvN": 2 if busy else 0, S + "_Ov1Day": 2, S + "_Ov1Start": 7260, S + "_Ov1End": 9020,
                  S + "_Ov1Dur": 1760, S + "_Ov1Vol": 112.4, S + "_Ov1Flag": 0, S + "_Ov2Day": 1, S + "_Ov2Start": 86000,
                  S + "_Ov2End": 86399, S + "_Ov2Dur": 399, S + "_Ov2Vol": 8.2, S + "_Ov2Flag": 1,
                  S + "_M3Prev": 1934, S + "_KwhDay": 115.2, S + "_KwhPrev": 270.9, S + "_SpecEPrev": 0.1401,
                  S + "_InDay": 801, S + "_InPrev": 1920,
                  S + "T_R1": lvl, S + "T_R2": 34.2 if s != 2 or busy else 0.0, S + "T_R3": 182, S + "T_R4": [4, 3, 1][s - 1] if busy else 1,
                  S + "T_R5": [12, 1, 3][s - 1] if busy else 1, S + "T_R6": [65, 128, 1][s - 1] if busy else 0, S + "_OvAP": [1, 3, 2][s - 1] if busy else 0,
                  S + "_OvHold": int(busy and s == 2),
                  S + "T_R7": 812, S + "T_R8": 115, S + "T_Age": 245 if (busy and s == 3) else 12,
                  S + "T_Stale": int(busy and s == 3)})
        for q in (1, 2, 3):
            v.update({"%sP%d_RunHrs" % (S, q): 1234.5, "%sP%d_Starts" % (S, q): 10234, "%sP%d_StartsDay" % (S, q): 14,
                      "%sP%d_StartsHr" % (S, q): 3, "%sP%d_M3Day" % (S, q): 401})
    if busy:
        v.update({"FSEL_S": 1, "FSEL_P": 2, "FSEL": 2})
        qp = {"Vsd": 1, "State": 4, "FaultCode": 12, "SealWarn": 1, "DryRun": 1, "StartLim": 1, "ThLock": 1, "Blocked": 1,
              "CapAlm": 1, "Mode": 2, "OpSpd": 100, "SpdFb": 78.3, "Cur": 21.7, "Pwr": 11.9, "RunHrs": 12345.6,
              "StartsHr": 10, "MaxStarts": 10, "StartsDay": 114, "Starts": 123456, "CurRel": 104, "M3Day": 2345,
              "CapRel": 81, "CapN": 25, "CapAvg": 28.1, "CapBase": 34.7, "CapLast": 27.0, "RagCnt": 2, "RagTot": 17,
              "SeqTime": 12, "SeqStep": 3, "SeqCond": 4, "RestWait": 0, "ThWait": 845, "DryWait": 600, "StartWait": 1234,
              "ThTrips": 2, "DryCnt": 1}
        for k in range(1, 11):
            qp["C%d" % k] = 34.7 - k * 0.8
        v.update({"QP_" + k: x for k, x in qp.items()})
        texts = [(1, 1, 0, 1), (1, 2, 0, 2), (1, 1, 0, 3), (2, 1, 2, 6), (2, 2, 0, 10), (2, 1, 0, 12), (3, 2, 3, 14), (3, 3, 0, 18)]
        for r, (pr, s, p, k) in enumerate(texts, start=1):
            v.update({"SL%dN" % r: r, "SL%dPR" % r: pr, "SL%dS" % r: s, "SL%dP" % r: p, "SL%dK" % r: k,
                      "SL%dH" % r: 7, "SL%dM" % r: r, "SL%dU" % r: int(r % 2), "SL%dA" % r: int(r != 3)})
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


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "preview")
    only = sys.argv[2:]
    os.makedirs(out, exist_ok=True)
    style = os.environ.get("STYLE")                  # STYLE=2 python3 hmi_preview.py: every page in look 2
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
        for sc in ("normal", "busy"):
            rep = []
            path = os.path.join(out, "%s_%s.png" % (page.name, sc))
            render(page, scenario(sc == "busy"), path, rep)
            rep = sorted(set(rep))
            total += len(rep)
            print("%-9s %-6s %4d objects  %s" % (page.name, sc, len(page.objects), path))
            for r in rep:
                print("    " + r)
    print("%d finding(s)" % total)


if __name__ == "__main__":
    main()
