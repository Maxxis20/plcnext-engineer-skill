#!/usr/bin/env python3
"""Local preview of the eHMI pages of hmi.py: renders the page XML that pxhmi writes to PNG with made-up values,
and checks it: text wider than its box (clipped by the tool), texts drawn over each other, objects off the page,
page expressions with operators the pages may not use, objects per page, and every M.<NAME> the pages use against
the program's variables (gen.py's declarations, flagged EHMI; NEEDS of hmi.py listed apart).

    python3 hmi_preview.py [outdir] [page ...]      # default outdir: img/preview; all three STYLEs of hmi.py
    STYLE=2 python3 hmi_preview.py                  # one look only

Scenarios: "night" (Tuesday 05:40, snowing, outlets heating, ramp melting, garage zone 1 at stage 2 with its fan
running, two budget steps shed) and "evening" (Thursday 18:20, sauna in its slot, laundry in use, a gas alarm in
zone 2, four steps shed); the site plan also "night_pop3" / "evening_pop17" with the outlet pop-up of place 3 / 17
open, and "night_ph" with the other fan blade phase. Values a scenario does not set are 0. Also writes
site-versions.png: the site plan of the three looks side by side. The renderer knows rectangles, ellipses,
lines / polygons, texts, buttons, fill thresholds, grow bars and visible= expressions; fonts are Arial where the
system has it (else DejaVu or Pillow's own), close to the browser's."""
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


# ------------------------------------------------------------------------------------------------ scenarios
# per place: (ST, HEAT, PLUG, TODEP) for the night (05:40) and the evening (18:20)
NIGHT_PL = [(2, 1, 1, 80), (1, 0, 1, 140), (2, 1, 1, 50), (0, 0, 0, -1), (3, 0, 1, 65), (2, 1, 1, 35),
            (9, 1, 1, 10), (0, 0, 1, -1), (1, 0, 1, 170), (4, 1, 1, 200), (8, 0, 0, -1), (2, 1, 1, 95),
            (6, 0, 1, 60), (2, 1, 1, 25), (0, 0, 0, -1), (1, 0, 1, 230), (5, 1, 1, 40), (3, 0, 1, 55),
            (2, 1, 1, 70), (0, 0, 0, -1), (7, 0, 1, 20), (1, 0, 1, 300), (2, 1, 1, 45), (0, 0, 1, -1)]
EVE_PL = [(0, 0, 0, -1)] * 9 + [(4, 1, 1, 1260), (0, 0, 1, -1), (1, 0, 1, 900), (0, 0, 0, -1), (0, 0, 0, -1),
                                (1, 0, 1, 840), (0, 0, 0, -1), (5, 1, 1, 1000), (0, 0, 0, -1), (0, 0, 0, -1),
                                (0, 0, 1, -1), (0, 0, 0, -1), (8, 0, 0, -1), (0, 0, 0, -1), (0, 0, 0, -1)]
TR = [78.2, 77.9, 79.1, 80.4, 79.8, 76.0, 69.5, 61.2, 52.0, 42.8, 33.1, 25.0, 21.0]


def scenario(name):
    eve = name.startswith("evening")
    v = {"WARP": 10 if eve else 60, "CLK_H": 18 if eve else 5, "CLK_MI": 20 if eve else 40, "CLK_DOW": 3 if eve else 1,
         "CLK_D": 17 if eve else 15, "CLK_MO": 12, "AL_N": 2 if eve else 1, "NT_N": 1 if eve else 3,
         "OSEL": 0, "GAR_PH": 0 if name.endswith("_ph") else 1, "LUX_DARK": 1,
         "WX_TOUT": -4.5 if eve else -12.3, "WX_FALL": 0.0 if eve else 1.2, "WX_SNOWING": 0 if eve else 1,
         "WX_RAIN": 0, "WX_CLOUD": 0.4 if eve else 1.0, "WX_LUX": 0.3 if eve else 1.8, "SUN_RH": 9, "SUN_RM": 21,
         "SUN_SH": 15, "SUN_SM": 12, "P01_LEAD": 1.0 if eve else 1.6, "ST_PEFF": 2 if eve else 0,
         "ST_STALE": 0 if eve else 1,
         # lighting
         "LT_YARDA_LVL": 100 if eve else 30, "LT_YARDB_LVL": 100 if eve else 30, "LT_PATH_LVL": 100 if eve else 30,
         "LT_FACADE_LVL": 100, "LT_GARENT_LVL": 100, "LT_STAIRA_LVL": 100 if eve else 10,
         "LT_STAIRB_LVL": 10, "LT_STAIRC_LVL": 0 if eve else 100, "LT_PATH_ALM": 1 if eve else 0,
         "LUX_FLT": 0,
         # snow
         "SN_RAMP_STEP": 3 if eve else 2, "SN_ENTR_STEP": 0 if eve else 2, "SN_RAMP_STEPS": 1240 if eve else 3150,
         "SN_ENTR_STEPS": 7600 if eve else 2900, "SN_RAMP_KW": 9.0 if eve else 9.0, "SN_ENTR_KW": 0.0 if eve else 6.0,
         "SN_RAMP_AFTER": 39.3, "SN_ENTR_AFTER": 0,
         # garage
         "Z1_STG": 1 if eve else 2, "Z2_STG": 2 if eve else 0, "Z1_SPD": 50 if eve else 100, "Z2_SPD": 100 if eve else 0,
         "Z1_CO": 21 if eve else 58, "Z2_CO": 92 if eve else 4, "Z1_ALMG": 0, "Z2_ALMG": 1 if eve else 0,
         "Z1_ALMF": 0, "Z2_ALMF": 0, "GAR_LAMP": 1 if eve else 0, "Z1_STGS": 412 if eve else 1880,
         "Z2_STGS": 95 if eve else 5400, "Z1_WHY": 2 if eve else 1, "Z2_WHY": 1 if eve else 0,
         # sauna
         "SA_T": 79.4 if eve else 21.0, "SA_SET": 80, "SA_STEP": 2 if eve else 0, "SA_STEPS": 1210 if eve else 39000,
         "SA_HEAT": 1 if eve else 0, "SA_DOOR": 0, "SA_STH": 16 if eve else 17, "SA_STM": 10, "SA_APTS": 1 if eve else 0,
         "SA_APTN": 7 if eve else 0, "SA_ALM": 0, "SA_NOTE": 0, "SA_CAUSE": 0,
         # laundry, drying
         "LA_STEP": 2 if eve else 0, "LA_STEPS": 4800 if eve else 30000, "LA_SLOT": 3 if eve else -1,
         "LA_APTS": 3 if eve else 0, "LA_APTN": 5 if eve else 0, "LA_SAPTS": 3 if eve else 0, "LA_SAPTN": 5 if eve else 0,
         "LA_SWH": 1830 if eve else 0, "LA_LAPTS": 2, "LA_LAPTN": 8, "LA_LWH": 2410,
         "LA_EN1": 1 if eve else 0, "LA_EN2": 1 if eve else 0, "LA_EN3": 1 if eve else 0, "LA_EN4": 1 if eve else 0,
         "LA_RUN1": 1 if eve else 0, "LA_RUN3": 1 if eve else 0, "LA_LEFT1": 34, "LA_LEFT3": 12,
         "DR_STEP": 1 if eve else 3, "DR_STEPS": 4800 if eve else 2700, "DR_RH": 57 if eve else 48,
         "DR_FAN": 1, "DR_HEAT": 1 if eve else 0, "DR_HUMID": 1,
         # site budget
         "ST_PMAX": 120, "ST_L": 4 if eve else 2, "ST_STEPS": 140 if eve else 610, "ST_OVER": 0,
         "ST_OVERS": 6 if eve else 0, "ST_FITS": 0 if eve else 12, "ST_ALM": 0,
         "ST_PSNOW": 9.0 if eve else 24.0, "ST_POUT": 4.4 if eve else 17.6, "ST_PSA": 0.0, "ST_PDRY": 0.0,
         "ST_PEV": 0.0 if eve else 0.0,
         "GRP_KW": 4.4 if eve else 17.6, "GRP_LIM": 18.0, "GRP_NWAIT": 0 if eve else 3,
         "OUT_NHEAT": 2 if eve else 11, "OUT_NPLUG": 6 if eve else 19, "BSEL": 0}
    if eve:                                              # four steps shed: EV paused, drying and sauna off
        v.update({"ST_PEV": 0.0, "ST_PSA": 0.0, "ST_PDRY": 0.0, "ST_POUT": 16.8, "GRP_KW": 16.8, "SN_RAMP_KW": 18.0,
                  "ST_PSNOW": 18.0})
    base = 92.5 if eve else 41.5
    v["ST_FLEX"] = sum(v[k] for k in ("ST_PSNOW", "ST_POUT", "ST_PSA", "ST_PDRY", "ST_PEV"))
    v["ST_PSITE"] = round(base + v["ST_FLEX"], 1)
    for k in range(13):
        v["SA_TR%d" % k] = TR[k] if eve else 21.0
    for i, (st, heat, plug, todep) in enumerate(EVE_PL if eve else NIGHT_PL, 1):
        X = "P%02d_" % i
        v.update({X + "ST": st, X + "HEAT": heat, X + "PLUG": plug, X + "TODEP": todep})
    # booking table, as bookings.json would give it, plus a few
    import json
    bk = json.load(open(os.path.join(HERE, "bookings.json")))
    days = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
    site = json.load(open(os.path.join(HERE, "site.json")))
    for d in range(6):
        for h in range(17, 22):
            a = bk["sauna"][days[d]].get(str(h))
            v["SB_%d_%dS" % (d, h)], v["SB_%d_%dN" % (d, h)] = ("ABC".index(a[0]) + 1, int(a[1:])) if a else (0, 0)
    for d in range(7):
        for j, h in enumerate(site["laundry"]["slot_h"]):
            a = bk["laundry"][days[d]].get(str(h))
            v["LB_%d_%dS" % (d, j)], v["LB_%d_%dN" % (d, j)] = ("ABC".index(a[0]) + 1, int(a[1:])) if a else (0, 0)
    if eve:
        v.update({"BSEL": 20, "BSELS": v["SB_3_21S"], "BSELN": v["SB_3_21N"]})
    sel = int(name.split("_pop")[1]) if "_pop" in name else 0
    if sel:
        v["OSEL"] = sel
        st, heat, plug, todep = (EVE_PL if eve else NIGHT_PL)[sel - 1]
        p = {"NUM": sel, "APTS": 2 if sel == 3 else 1, "APTN": 8 if sel == 3 else 7, "METER": 1 if sel == 3 else 2,
             "HASCAB": 1 if sel == 3 else 0, "ST": st, "HEAT": heat, "PLUG": plug, "TODEP": todep,
             "I": 2.4 if sel == 3 else 0.0, "KW": 0.55 if heat else 0.0, "LEAD": 1.6 if not eve else 1.0,
             "ETHIS": 41.7 if sel == 3 else 12.3, "ELAST": 58.2 if sel == 3 else 30.9, "EST": 0 if sel == 3 else 1,
             "NOLOAD": 0 if sel == 3 else 1, "MAXN": 0, "OVL": 0, "MAN": 0, "EN": 1, "CABEN": 1, "CAB": 0,
             "OOH": 6, "OOM": 45, "OON": 0 if sel == 3 else 1, "OOTOM": 0,
             "DEPH": 7 if sel == 3 else 8, "DEPM": 0 if sel == 3 else 15, "DEPN": 0 if todep >= 0 else 1,
             "ONH": 5 if sel == 3 else 6, "ONM": 24 if sel == 3 else 15}
        deps = [(7, 0, 0), (7, 0, 0), (7, 0, 0), (7, 30, 0), (6, 45, 0), (0, 0, 1), (0, 0, 1)] if sel == 3 else \
               [(8, 15, 0), (0, 0, 1), (8, 15, 0), (8, 15, 0), (12, 0, 0), (10, 30, 0), (0, 0, 1)]
        for k, (h, m, n) in enumerate(deps):
            p.update({"D%dH" % k: h, "D%dM" % k: m, "D%dN" % k: n})
        v.update({"P_" + k: x for k, x in p.items()})
    return v


SCEN = {"Site": ["night", "evening", "night_pop3", "evening_pop17", "night_ph"]}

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


# ------------------------------------------------------------------------------------------------ checks
def program_vars():
    """{NAME: type} of gen.py's MAIN declarations flagged EHMI (generated in memory: src/ is not touched)"""
    spec = importlib.util.spec_from_file_location("yard_gen", os.path.join(HERE, "gen.py"))
    gen = importlib.util.module_from_spec(spec)
    argv, sys.argv = sys.argv, [sys.argv[0]]
    try:
        spec.loader.exec_module(gen)
        text = gen.main_vars()
    finally:
        sys.argv = argv
    out = {}
    for m in re.finditer(r"^\s+(\w+) : (\w+)[^;\n]*\{ EHMI \};", text, re.M):
        out[m.group(1)] = m.group(2)
    return out


def file_vars():
    path = os.path.join(HERE, "src", "MAIN", "Variables.var")
    if not os.path.exists(path):
        return None
    return {m.group(1) for m in re.finditer(r"^\s+(\w+) : \w+[^;\n]*\{ EHMI \};", open(path).read(), re.M)}


def needs_names(mod):
    names = set()
    for line in mod.NEEDS.splitlines():
        m = re.match(r"\s*([A-Z0-9_, ]+?)\s*:\s*(BOOL|INT|REAL|DINT)\s*;", line)
        if m:
            names |= {n.strip() for n in m.group(1).split(",")}
    return names


def used_names(page):
    xml = page.xml("x")
    names = set(re.findall(r"\bM\.(\w+)", xml))
    names |= set(re.findall(r"<Name>M</Name><Suffix>\.(\w+)</Suffix>", xml))
    return names, re.findall(r"<ExpressionLine>(.*?)</ExpressionLine>", xml)


def load(style):
    src = open(os.path.join(HERE, "hmi.py")).read()
    src = re.sub(r"^STYLE = \d", "STYLE = %d" % style, src, flags=re.M)
    mod = type(sys)("hmi_pages_%d" % style)
    mod.__file__ = os.path.join(HERE, "hmi.py")
    exec(compile(src, mod.__file__, "exec"), mod.__dict__)
    return mod


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "img", "preview")
    only = sys.argv[2:]
    os.makedirs(out, exist_ok=True)
    styles = [int(os.environ["STYLE"])] if os.environ.get("STYLE") else [1, 2, 3]
    pvars, fvars = program_vars(), file_vars()
    total, site_imgs = 0, {}
    for style in styles:
        mod = load(style)
        needs = needs_names(mod)
        for page in mod.pages():
            if only and page.name not in only:
                continue
            if style != 1 and page.name != "Site" and len(styles) > 1:
                scen = ["night"]                         # the other pages: one look check per style is enough
            else:
                scen = SCEN.get(page.name, ["night", "evening"])
            names, exprs = used_names(page)
            rep = []
            for n in sorted(names):
                if n not in pvars:
                    rep.append(("needs (in NEEDS): " if n in needs else "MISSING in gen.py: ") + n)
                elif fvars is not None and n not in fvars:
                    rep.append("not in src/MAIN/Variables.var yet (run gen.py): " + n)
            for e in exprs:
                if BAD_OPS.search(e.replace("&lt;", "<").replace("&gt;", ">")):
                    rep.append("operator not allowed in a page expression: " + e)
            if len(page.objects) > MAX_OBJECTS:
                rep.append("%d objects (over %d)" % (len(page.objects), MAX_OBJECTS))
            for sc in scen:
                r = []
                path = os.path.join(out, "%s_%s_style%d.png" % (page.name, sc, style))
                img = render(page, scenario(sc), path, r)
                if page.name == "Site" and sc == "night":
                    site_imgs[style] = img
                rep += r
                print("style %d  %-10s %-14s %4d objects  %s" % (style, page.name, sc, len(page.objects), path))
            rep = sorted(set(rep))
            findings = [r for r in rep if not r.startswith("needs (in NEEDS)")]
            total += len(findings)
            for r in rep:
                print("    " + r)
    if len(site_imgs) > 1:
        sc = 0.5
        tw, th = int(1280 * sc), int(800 * sc)
        pad, head = 24, 44
        sheet = Image.new("RGB", (pad + len(site_imgs) * (tw + pad), th + head + pad), (230, 234, 238))
        d = ImageDraw.Draw(sheet)
        for k, (style, img) in enumerate(sorted(site_imgs.items())):
            x = pad + k * (tw + pad)
            sheet.paste(img.resize((tw, th), Image.LANCZOS), (x, head))
            d.text((x, 10), "%d  %s" % (style, {1: "plan on a card", 2: "full-bleed plan, side cards",
                                                3: "night theme"}[style]), fill=(30, 37, 43), font=font(20, 700))
        path = os.path.join(out, "site-versions.png")
        sheet.save(path)
        print("side by side: %s" % path)
    print("%d finding(s)" % total)


if __name__ == "__main__":
    main()
