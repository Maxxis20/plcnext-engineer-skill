#!/usr/bin/env python3
"""Local preview of the operator page of hmi.py with the values of a real offline run: the program's own ST runs in
offline/stsim.py (loop A tuned: in Relay, and at the Result), the page is rendered to PNG from the XML pxhmi
writes, and checked: text wider than its box, texts over each other, objects off the page, every M.<NAME> against
src/MAIN/Variables.var (run gen.py first). Writes img/preview/<state>_style<n>.png and img/popup-versions.png
(the three layouts side by side, in Relay and at the Result).

    python3 hmi_preview.py [style ...]          default: 1 2 3
The renderer is the one of the yard example (rectangles, ellipses, lines, texts, buttons, fill thresholds, grow
bars, visible= expressions); close to the browser, not equal: the last look is pxe.sh hmi."""
import importlib.util, os, re, sys
import xml.etree.ElementTree as ET
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "scripts"))

XSI = "{http://www.w3.org/2001/XMLSchema-instance}type"
FONTS = {400: ["/System/Library/Fonts/Supplemental/Arial.ttf", "C:/Windows/Fonts/arial.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"],
         700: ["/System/Library/Fonts/Supplemental/Arial Bold.ttf", "C:/Windows/Fonts/arialbd.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]}
_fc = {}
MAX_OBJECTS = 900


def font(size, weight):
    k = (round(size), 700 if weight >= 600 else 400)
    if k not in _fc:
        for f in FONTS[k[1]]:
            if os.path.exists(f):
                _fc[k] = ImageFont.truetype(f, k[0])
                break
        else:
            _fc[k] = ImageFont.load_default(k[0])
    return _fc[k]


def col(c):
    c = c.lstrip("#")
    return (int(c[2:4], 16), int(c[4:6], 16), int(c[6:8], 16), int(c[0:2], 16))


# ------------------------------------------------------------------------------------------------ render
TOK = re.compile(r"\s*(M\.\w+|\d+\.\d*|\d+|AND|OR|NOT|<>|<=|>=|=|<|>|\(|\)|\+|-|\*|/)")
BAD_OPS = re.compile(r"[*/]|\bMOD\b|\b[A-Z_]+\(")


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
    img = Image.new("RGB", (W, H), col(page.fill)[:3])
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
        if typ == "Line":
            sp = o.find("SubPaths")
            pts = [(x + float(sp.find("Start/X").text), y + float(sp.find("Start/Y").text))]
            pts += [(x + float(sg.find("End/X").text), y + float(sg.find("End/Y").text)) for sg in sp.findall("Segments")]
            xs, ys = [q[0] for q in pts], [q[1] for q in pts]
            if min(xs) < -1 or min(ys) < -1 or max(xs) > W + 1 or max(ys) > H + 1:
                report.append("off page: %s %s" % (typ, oid))
        elif x < -1 or y < -1 or x + w > W + 1 or y + h > H + 1:
            report.append("off page: %s %s at %g,%g %gx%g" % (typ, oid, x, y, w, h))
        lc, lw = o.get("LineColor", "#00000000"), float(o.get("LineWidth", "0"))
        if typ == "Rectangle" and col(fill)[3] == 255 and w > 0 and h > 0:     # an opaque rect hides what is under it
            kept = []
            for t in texts:
                if t[1] >= y - 1 and t[3] <= y + h + 1 and t[0] < x + w and t[2] > x:
                    a, b = t[0], t[2]
                    if x <= a + 1:
                        a = x + w                                      # the left part is covered
                    if x + w >= b - 1:
                        b = x                                          # the right part is covered
                    if b - a <= 1:
                        continue                                       # all of it is covered
                    if a == t[0] or b == t[2]:                         # (a rect over the middle: kept as it is)
                        t = (a, t[1], b, t[3]) + t[4:]
                kept.append(t)
            texts = kept
        if typ == "Rectangle" or typ == "Button":
            rad = float(o.find("CornerRadii/Width").text) if o.find("CornerRadii") is not None else 0
            if w > 0 and h > 0:
                d.rounded_rectangle([x, y, x + w, y + h], radius=min(rad, w / 2, h / 2), fill=col(fill),
                                    outline=col(lc) if lw > 0 else None, width=max(1, round(lw)) if lw > 0 else 0)
        elif typ == "Ellipse":
            d.ellipse([x, y, x + w, y + h], fill=col(fill), outline=col(lc) if lw > 0 else None, width=max(1, round(lw)))
        elif typ == "Line":
            if sp.get("IsClosed") == "true":
                d.polygon(pts, fill=col(fill), outline=col(lc) if lw > 0 else None)
            else:
                d.line(pts, fill=col(lc), width=max(1, round(lw)))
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
            tx = max(tx, x)
            d.text((tx, ty), text, fill=col(o.get("FontColor")), font=fnt)
            if typ == "HmiText":
                texts.append((tx, ty + fs * 0.15, tx + vis_w, ty + fs * 1.1, text, oid))
    for i, a in enumerate(texts):
        for b in texts[i + 1:]:
            if a[0] < b[2] - 1 and b[0] < a[2] - 1 and a[1] < b[3] - 1 and b[1] < a[3] - 1:
                report.append("overlap: %r (%s) and %r (%s)" % (a[4], a[5], b[4], b[5]))
    img.save(path)
    return img




# ------------------------------------------------------------------------------------------------ scenarios
def ehmi_names():
    path = os.path.join(HERE, "src", "MAIN", "Variables.var")
    return [m.group(1) for m in re.finditer(r"^\s+(\w+) : \w+[^;\n]*\{ EHMI \};", open(path).read(), re.M)]


def snapshot(prog, names):
    out = {}
    for n in names:
        v = prog.v(n)
        out[n] = (1 if v else 0) if isinstance(v, bool) else v
    return out


def scenarios():
    """a real offline run: B tuned and applied, then loop A's pop-up open and A under test"""
    sys.path.insert(0, os.path.join(HERE, "offline"))
    from stsim import load
    prog = load(os.path.join(HERE, "src"), "MAIN")
    names = ehmi_names()

    def run(s):
        for _ in range(int(s * 10)):
            prog.run()
    run(300)
    prog.set(B_CMD=1)
    while prog.v("B_STEP") not in (4, 9):
        run(1)
    run(5)
    prog.set(B_CMD=3)
    run(20)
    prog.set(R_LOAD=51.0)                           # R near its output limit: a refused start for the log
    run(400)
    prog.set(R_CMD=1)
    run(2)
    prog.set(R_LOAD=100.0)
    run(1)                                          # loop A's pop-up page: QA_*
    prog.set(QA_ASK=True)
    run(1)
    ask = snapshot(prog, names)
    prog.set(QA_ASK=False)
    prog.set(QA_CMD=1)
    while not (prog.v("A_STEP") == 3 and prog.v("A_CYC") >= 2):
        run(1)
    run(12)
    relay = snapshot(prog, names)
    while prog.v("A_STEP") not in (4, 9):
        run(1)
    run(3)
    result = snapshot(prog, names)
    prog.set(QA_CMD=3)
    run(2)
    applied = snapshot(prog, names)
    prog.set(QA_CMD=1)
    while not (prog.v("A_STEP") == 3 and prog.v("A_CYC") >= 1):
        run(1)
    prog.set(QA_CMD=2)
    run(2)
    aborted = snapshot(prog, names)
    return {"ask": ask, "relay": relay, "result": result, "applied": applied, "aborted": aborted}


def main():
    styles = [int(a) for a in sys.argv[1:]] or [1, 2, 3]
    out = os.path.join(HERE, "img", "preview")
    os.makedirs(out, exist_ok=True)
    sc = scenarios()
    known = set(ehmi_names())
    imgs = {}
    for style in styles:
        src = open(os.path.join(HERE, "hmi.py")).read()
        src = re.sub(r"^STYLE = \d", "STYLE = %d" % style, src, flags=re.M)
        mod = type(sys)("hmi_style_%d" % style)
        mod.__file__ = os.path.join(HERE, "hmi.py")
        exec(compile(src, mod.__file__, "exec"), mod.__dict__)
        allp = mod.pages()
        page = allp[1]                               # loop A's pop-up page
        xml = "".join(p.xml("x") for p in allp)
        rep = ["not a program variable (EHMI): " + n for n in sorted(set(re.findall(r"\bM\.(\w+)", xml))) if n not in known]
        for state in (("relay", "result") if style != 3 else ("ask", "relay", "result", "applied", "aborted")):
            vals = dict(sc[state])
            if style == 2:
                vals["QA_TAB"] = 3 if state == "relay" else 2
            r = []
            path = os.path.join(out, "%s_style%d.png" % (state, style))
            imgs[(style, state)] = render(page, vals, path, r)
            rep += r
            print("style %d %-6s %4d objects  %s" % (style, state, len(page.objects), path))
        for x in sorted(set(rep)):
            print("    " + x)
    if len(styles) > 1:
        scale, pad, head = 0.6, 20, 46
        tw, th = int(1280 * scale), int(800 * scale)
        sheet = Image.new("RGB", (pad + len(styles) * (tw + pad), 2 * (th + head) + pad), (226, 230, 234))
        d = ImageDraw.Draw(sheet)
        names = {1: "one tall card", 2: "tabs Values / Tuner / Trend", 3: "values left, trend right"}
        for i, style in enumerate(styles):
            for j, state in enumerate(("relay", "result")):
                x, y = pad + i * (tw + pad), j * (th + head) + head
                sheet.paste(imgs[(style, state)].resize((tw, th), Image.LANCZOS), (x, y))
                extra = "" if style != 2 else ("  (tab Trend)" if state == "relay" else "  (tab Tuner)")
                d.text((x, y - 34), "%d  %s  ·  %s%s" % (style, names[style], "in Relay (measured cycle 1 of 3)" if state == "relay"
                       else "Result with proposal", extra), fill=(30, 37, 43), font=font(20, 700))
        path = os.path.join(HERE, "img", "popup-versions.png")
        sheet.save(path)
        print("side by side: " + path)


if __name__ == "__main__":
    main()
