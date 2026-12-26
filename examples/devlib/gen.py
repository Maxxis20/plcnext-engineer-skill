#!/usr/bin/env python3
"""Device library demo for a PLCnext controller: reads devices.json and writes the program MAIN (one instance of
LibMotor / LibValve / LibAnalog / LibPid per entry, the plant model FB_TANK, one set of scalar program variables per
device so the page and REST can reach them, the alarm list, the shared faceplate copies) and program.json.

    python3 gen.py

Adding a device = one entry in devices.json, then gen.py and build / open / write. The four device types
(src/Lib*) and the plant model (src/FB_TANK) are written by hand and are the same for every instance.

Naming: every pin of every device is a program variable <TAG>_<Pin> flagged { EHMI } (instance M). A bound input
is assigned from its binding each cycle; an unbound one is free: the page or a test writes it. The faceplate shows
the selected device (M.FSEL) through copies Q<letter>_<Pin> (letter M motor, V valve, A analog, P controller); see
README, "Faceplate", for the weakness of that pattern (one selection per controller, not per browser)."""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROGRAM, INSTANCE = "MAIN", "M"

# type: page letter, type number (FSELT), execution order (measurements first, controllers last)
TYPES = {"LibAnalog": ("A", 3, 0), "LibValve": ("V", 2, 1), "LibMotor": ("M", 1, 2), "LibPid": ("P", 4, 3),
         "LibTotal": ("Q", 7, 0), "LibValvePos": ("Z", 6, 1), "LibMotorVsd": ("S", 5, 2)}   # stage 5
PLANT_TYPE = "FB_TANK"

# alarms per type: (kind, condition over the device's program variables, priority 3 high / 2 medium / 1 low, text)
ALARMS = {
    "LibMotor": [("trip", "{t}_Tripped", 3, "safety trip"),
                 ("mf1", "{t}_Fault AND ({t}_FaultCode = 1)", 3, "no run feedback after start"),
                 ("mf2", "{t}_Fault AND ({t}_FaultCode = 2)", 3, "run feedback after stop"),
                 ("mf3", "{t}_Fault AND ({t}_FaultCode = 3)", 3, "run feedback lost"),
                 ("mf4", "{t}_Fault AND ({t}_FaultCode = 4)", 3, "overload relay"),
                 ("mnt", "{t}_MaintDue", 1, "maintenance due")],
    "LibValve": [("vf1", "{t}_Fault AND ({t}_FaultCode = 1)", 3, "did not open"),
                 ("vf2", "{t}_Fault AND ({t}_FaultCode = 2)", 3, "did not close"),
                 ("vf3", "{t}_Fault AND ({t}_FaultCode = 3)", 3, "both limit switches"),
                 ("vf4", "{t}_Fault AND ({t}_FaultCode = 4)", 3, "left its end position")],
    "LibAnalog": [("hh", "{t}_AlmHH", 3, "high-high"), ("ll", "{t}_AlmLL", 3, "low-low"),
                  ("bad", "{t}_AlmBad", 3, "signal bad"), ("h", "{t}_AlmH", 2, "high"), ("l", "{t}_AlmL", 2, "low")],
    "LibPid": [("dev", "{t}_AlmDev", 2, "deviation")],
    "LibValvePos": [("zf1", "{t}_Fault AND ({t}_FaultCode = 1)", 3, "position deviation"),
                    ("zf2", "{t}_Fault AND ({t}_FaultCode = 2)", 3, "position feedback out of range")],
    "LibTotal": [("qbad", "{t}_FlowBad AND NOT {t}_Sim", 2, "flow input bad (total uncertain)")],
}
# the VSD motor: the motor's alarm kinds (one kind = one text in the strip, see kinds()) plus its faults 5 and 6
ALARMS["LibMotorVsd"] = (ALARMS["LibMotor"][:5]
                         + [("mf5", "{t}_Fault AND ({t}_FaultCode = 5)", 3, "drive fault"),
                            ("mf6", "{t}_Fault AND ({t}_FaultCode = 6)", 3, "speed deviation")]
                         + ALARMS["LibMotor"][5:])
# faceplate values the operator may change (written back to the selected device); everything else is shown only
EDIT = {"LibMotor": ["FbTime", "FbLoss", "MaxStarts", "StartWin", "MaintHrs", "MaintStarts", "Sim"],
        "LibValve": ["TravTime", "Sim"],
        "LibAnalog": ["LimHH", "LimH", "LimL", "LimLL", "Hyst", "DlyHL", "DlyHHLL", "FiltT", "Supp", "Sim", "SimVal"],
        "LibPid": ["OpSp", "OpOut", "Ti", "Td", "DevLim", "SpRate", "Sim"],
        "LibMotorVsd": ["FbTime", "FbLoss", "MaxStarts", "StartWin", "MaintHrs", "MaintStarts", "Sim", "OpSpd", "SpdMin",
                        "SpdMax", "RampUp", "RampDn", "RampStop", "SpdDevLim", "SpdDevTime", "AtSpdBand"],
        "LibValvePos": ["OpPos", "DevLim", "DevTime", "OpenLim", "CloseLim", "PosRate", "SimLag", "Sim"],
        "LibTotal": ["Run", "TimeBase", "Cutoff", "BadMode", "SubstVal", "Preset", "PulseQty", "Sim", "SimFlow"]}
# kept over a stop / warm start of the program: the operator's mode and what an operator sets on a faceplate
RETAINED = {t: ["OpMode"] + [n for n in e if n != "Sim"] for t, e in EDIT.items()}
RETAINED["LibPid"] += ["Kp"]
RETAINED["LibAnalog"] = [n for n in RETAINED["LibAnalog"] if n not in ("OpMode", "SimVal")]
RETAINED["LibTotal"] = [n for n in RETAINED["LibTotal"] if n not in ("OpMode", "SimFlow")]
# faceplate commands (M.FCMD, written by the page, applied to the selected device, then cleared)
CMD = {1: "OpStart", 2: "OpStop", 3: "OpReset", 4: "OpAck", 5: "OpSvcDone", 6: "OpOpen", 7: "OpClose"}
NSLOT = 6                                            # alarm strip rows
TREND = {"LibAnalog": [("PV", "Pv")], "LibPid": [("PV", "PvUsed"), ("SP", "Sp"), ("OUT", "Out")]}
KEYWORDS = {"not": "NOT", "and": "AND", "or": "OR", "xor": "XOR", "true": "TRUE", "false": "FALSE"}


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # guards.py beside this file, from any folder
import guards                                                     # noqa: E402

GINIT = {}                            # program variable -> its initial value (start value of its guard)
RAWHOOK, FCMOTOR = "LT01", "P01"      # A4b: the transmitter whose Raw the test spoils, the pump interlocked on its Bad


def gpars(cfg):
    """the REAL parameters of every device a client may write, as program variables, in order (tests A4c)"""
    out = []
    for d in cfg["devices"]:
        bind = d.get("bind", {})
        for sec, name, ty, _ in pins(d["type"]):
            if (sec in ("VAR_INPUT", "VAR_IN_OUT") and ty == "REAL" and name != "TS" and name not in bind
                    and name not in guards.SPEC.get(d["type"], {}).get("signals", ())):
                out.append("%s_%s" % (d["tag"], name))
    return out


SIGS = ["TA1_Raw", "TP1_Pv", "TQ1_Flow", "TS1_SpdFb", "TZ1_PosFb"]   # free signal inputs of the test devices


def hooked(cfg):
    """what T_NANSET numbers: the parameters, then the test devices' signals (kept no number until written again)"""
    return gpars(cfg) + SIGS


def pins(typ):
    """[(section, name, type, default)] of a POU, from its Variables.var (VAR_INPUT / VAR_IN_OUT / VAR_OUTPUT)"""
    out, sec = [], None
    for line in open(os.path.join(HERE, "src", typ, "Variables.var")):
        s = line.split("(*")[0].strip()
        if s.startswith("VAR"):
            sec = s.split()[0]
            continue
        if s.startswith("END_VAR"):
            sec = None
            continue
        m = re.match(r"(\w+)\s*:\s*([\w\[\]]+)\s*(?::=\s*([^;{]+?))?\s*(?:\{[^}]*\})?\s*;", s)
        if m and sec in ("VAR_INPUT", "VAR_IN_OUT", "VAR_OUTPUT"):
            out.append((sec, m.group(1), m.group(2), (m.group(3) or "").strip()))
    return out


def lit(typ, v):
    if typ == "BOOL":
        if isinstance(v, str):
            return v.upper()
        return "TRUE" if v else "FALSE"
    if typ in ("INT", "DINT"):
        return str(int(v))
    if typ == "REAL":
        s = repr(float(v))
        return s if "e" not in s else "%.9f" % float(v)
    if typ.startswith("STRING"):
        return "'%s'" % str(v).replace("'", "").replace("$", "")
    raise ValueError(typ)


def zero(typ):
    return {"BOOL": "FALSE", "INT": "0", "DINT": "0", "REAL": "0.0"}.get(typ, "''")


def load():
    cfg = json.load(open(os.path.join(HERE, "devices.json")))
    devs = cfg["devices"]
    tags = [d["tag"] for d in devs] + [cfg["plant"]["tag"]]
    if len(set(t.upper() for t in tags)) != len(tags):
        sys.exit("devices.json: a tag is used twice (tags are compared without case)")
    for d in devs:
        if d["type"] not in TYPES:
            sys.exit("%s: unknown type %s" % (d["tag"], d["type"]))
        if not re.match(r"^[A-Za-z][A-Za-z0-9]{0,7}$", d["tag"]):
            sys.exit("%s: a tag is a letter and up to 7 letters or digits" % d["tag"])
    # execution order: measurements, valves, motors, controllers; inside a type the order of the file
    order = sorted(range(len(devs)), key=lambda i: (TYPES[devs[i]["type"]][2], i))
    cfg["ordered"] = [devs[i] for i in order]
    for k, d in enumerate(devs, start=1):            # page number of a device = its place in the file
        d["k"] = k
    return cfg


def kinds():
    """global alarm kinds: [(kind, priority, text)], the page draws one text per kind"""
    out, seen = [], set()
    for typ in ("LibMotor", "LibValve", "LibAnalog", "LibPid", "LibMotorVsd", "LibValvePos", "LibTotal"):
        for kind, _, prio, text in ALARMS[typ]:
            if kind not in seen:                     # LibMotorVsd shares the motor's kinds: once each, numbers unchanged
                seen.add(kind)
                out.append((kind, prio, text))
    return out


def alarms(cfg):
    """[(n, device, kind number, priority, condition)] in the order of the file"""
    kn = {k[0]: i for i, k in enumerate(kinds(), start=1)}
    out, n = [], 0
    for d in cfg["devices"]:
        for kind, cond, prio, _ in ALARMS[d["type"]]:
            n += 1
            out.append((n, d, kn[kind], prio, cond.format(t=d["tag"])))
    return out


def expr(cfg, text, who):
    """binding text -> ST: TAG.Pin -> TAG_Pin, keywords upper case; references are checked"""
    known = {d["tag"]: d["type"] for d in cfg["devices"]}
    known[cfg["plant"]["tag"]] = PLANT_TYPE
    allp = {t: {p[1] for p in pins(ty)} for t, ty in known.items()}

    def ref(m):
        tag, pin = m.group(1), m.group(2)
        if tag not in known or pin not in allp[tag]:
            sys.exit("%s: binding refers to %s.%s, which does not exist" % (who, tag, pin))
        return "%s_%s" % (tag, pin)
    s = re.sub(r"\b([A-Za-z]\w*)\.([A-Za-z]\w*)\b", ref, text)
    s = re.sub(r"\b(not|and|or|xor|true|false)\b", lambda m: KEYWORDS[m.group(1)], s)
    for w in re.findall(r"\b[A-Za-z_]\w*\b", s):
        if w not in KEYWORDS.values() and not re.match(r"^[A-Za-z]\w*_\w+$", w) and w not in ("RUN", "SupplyOk"):
            sys.exit("%s: unknown name %r in binding %r" % (who, w, text))
    return s


def program(cfg):
    V, C = [], []
    v, c = V.append, C.append
    devs, plant = cfg["ordered"], cfg["plant"]
    al = alarms(cfg)

    v("VAR")
    v("    (* --- cycle, page, demo plant --- *)")
    v("    TS : REAL := %s;  (* cycle of the task this program runs in, s, from the task's interval in program.json: every block\n          integrates and delays with it. Not on the page, not writable from outside *)" % lit("REAL", cfg["cycle_ms"] / 1000.0))
    v("    UPMS : DINT { EHMI };  (* ms counted with TS since the start: the time base of the test samples *)")
    v("    RUN : BOOL { EHMI };  (* plant run *)")
    v("    SupplyOk : BOOL := TRUE { EHMI };  (* feed supply available *)")
    v("    (* --- test stopwatch: cycles from a start condition to its delayed output (SW_SEL: 1 TA1 limit H, 2 TM1 feedback, 3 TV1 travel, 4 TM1 process interlock to off, 5 TV1 interlock to the fail position) --- *)")
    v("    SW_SEL : INT { EHMI };\n    SW_ARM : BOOL { EHMI };\n    SW_N : DINT { EHMI };\n    SW_DONE : BOOL { EHMI };")
    v("    xSwA : BOOL;\n    xSwB : BOOL;\n    xSwAold : BOOL;\n    xSwRun : BOOL;")
    v("    (* --- number tests (A4b, A4c): a NaN, an infinity or 3E38 as a field bus or OPC UA client could write it (REST")
    v("       cannot); T_NANSET = n puts T_NANK (1 NaN, 2 +infinity, 3 -infinity, 4 3E38) into parameter n of gen.hooked(), pulse --- *)")
    v("    T_NANSET : INT { EHMI };\n    T_NANK : INT := 1 { EHMI };\n    T_NEG : REAL := -1.0 { EHMI };  (* the NaN is SQRT of this *)")
    v("    T_BIG : REAL := 10.0 { EHMI };  (* infinity is 1E38 x this *)\n    T_NANV : REAL;")
    v("    T_PINV : REAL;  (* the value T_PINSET puts into the pin *)\n    T_PINS : REAL;  (* MAIN's own number of that pin, put back after the call *)")
    v("    FC_DONE : BOOL;  (* the first call after a start is over (not retained) *)")
    v("    FC_%s_BAD : BOOL { EHMI };  (* %s Bad in the first call after a start (A4b) *)" % (RAWHOOK, RAWHOOK))
    v("    FC_%s_OUT : BOOL { EHMI };  (* %s run command in the first call after a start *)" % (FCMOTOR, FCMOTOR))
    v("    BLINK : BOOL { EHMI };  (* 1 Hz flashing of unacknowledged alarms *)")
    v("    ANIM : INT { EHMI };  (* flow marks, three phases *)")
    v("    ANIM_T : REAL;")
    v("    BLINK_T : REAL;")
    v("    LVL_SHOW : REAL { EHMI };  (* tank fill on the page, 0..100 *)")
    v("    FLOW_IN : BOOL { EHMI };\n    FLOW_OUT : BOOL { EHMI };")
    v("    (* --- shared faceplate: selected device, tab, command --- *)")
    v("    FSEL : INT { EHMI };  (* device shown (its place in devices.json), 0 = none *)")
    v("    FSELT : INT { EHMI };  (* its type: 1 motor, 2 valve, 3 analog, 4 controller, 5 VSD motor, 6 positioning valve, 7 totaliser *)")
    v("    FTAB : INT { EHMI };  (* faceplate tab *)")
    v("    FCMD : INT { EHMI };  (* command from the faceplate: 1 start, 2 stop, 3 reset, 4 ack, 5 service done, 6 open, 7 close, 10..13 mode *)")
    v("    ACK_ALL : BOOL { EHMI };  (* acknowledge every alarm *)")
    v("    POP_LOCK : REAL { EHMI };  (* s: no write-back just after the selection changed *)")
    v("    FSEL_OLD : INT;\n    ACKD : INT;\n    iK : INT;\n    xLoad : BOOL;\n    xWr : BOOL;\n    xAckAll : BOOL;")
    v("    N_ALM : INT { EHMI };  (* active alarms *)\n    N_UNACK : INT { EHMI };")
    for s in range(1, NSLOT + 1):
        v("    SL%dD : INT { EHMI };\n    SL%dK : INT { EHMI };\n    SL%dP : INT { EHMI };\n    SL%dU : BOOL { EHMI };\n    SL%dA : BOOL { EHMI };"
          % (s, s, s, s, s))
    v("    (* --- alarm list: AL<n> active, AU<n> not acknowledged (n: see README, alarm table) --- *)")
    for n, d, kn, prio, cond in al:
        v("    AL%d : BOOL { EHMI };\n    AU%d : BOOL { EHMI };" % (n, n))

    ret = []

    def devvars(d, typ):
        par, bind = d.get("par", {}), d.get("bind", {})
        t = d["tag"]
        v("    (* --- %s %s: %s --- *)" % (t, typ, d.get("desc", "")))
        v("    fb%s : %s;" % (t, typ))
        for sec, name, ty, dflt in pins(typ):
            if name == "TS" or ty.startswith("STRING"):
                continue
            init = lit(ty, par[name]) if name in par else (dflt or zero(ty))
            GINIT["%s_%s" % (t, name)] = init
            note = ""
            if name in bind:
                note = "  (* = %s *)" % bind[name]
            keep = name in RETAINED.get(typ, []) and name not in bind
            (ret.append if keep else v)("    %s_%s : %s := %s { EHMI };%s" % (t, name, ty, init, note))
        if typ in TYPES:
            v("    %s_AP : INT { EHMI };  (* highest active alarm priority *)\n    %s_AU : BOOL { EHMI };  (* an alarm not acknowledged *)" % (t, t))
            v("    %s_V1 : INT { EHMI };  (* style 1: 0 off / closed, 1 on / open, 2 starting / travelling *)" % t)
            v("    %s_V2 : INT { EHMI };  (* style 2: 0 off, 1 on, 2 fault, 3 interlocked, 4 simulated, 5 starting / travelling *)" % t)
        for port, pin in TREND.get(typ, []):
            v("    %s%s : REAL { OutputPort };  (* trend; the chart prints this name as its legend: kept short *)" % (t, port.lower()))

    for d in devs:
        devvars(d, d["type"])
    devvars(plant, PLANT_TYPE)
    v("    (* --- last good numbers of the parameters (not retained: after a start the configured value) --- *)")
    for n in gpars(cfg):
        v("    %s_ok : REAL := %s;" % (n, GINIT[n]))

    v("    (* --- faceplate copies of the selected device --- *)")
    for typ, (L, _, _) in TYPES.items():
        for sec, name, ty, dflt in pins(typ):
            if name == "TS" or ty.startswith("STRING"):
                continue
            v("    Q%s_%s : %s { EHMI };" % (L, name, ty))
            if name in EDIT[typ]:
                v("    QO%s_%s : %s;" % (L, name, ty))
        for x in ("AP", "AU", "V1", "V2"):
            v("    Q%s_%s : %s { EHMI };" % (L, x, "BOOL" if x == "AU" else "INT"))
    v("    QP_Kp10 : INT { EHMI };  (* Kp x 10: a page button steps whole numbers only *)\n    QOP_Kp10 : INT;")
    v("END_VAR")
    v("\nVAR RETAIN\n    (* kept over a stop / warm start: the operator's mode and the values set on the faceplates *)")
    v("    T_RAWBAD : INT { EHMI };  (* test A4b: %s's Raw from the first call after a start: 1 NaN, 2 wire break 0 mA *)" % RAWHOOK)
    v("    T_PINSET : INT { EHMI };  (* test A4c, the blocks alone: parameter n of gen.gpars() gets T_PINK in the call itself,\n"
      "          after MAIN's guard, every call while set (kept over a warm start); MAIN's variable keeps its number *)")
    v("    T_PINK : INT := 1 { EHMI };  (* 1 NaN, 2 +infinity, 3 -infinity, 4 3E38 *)")
    for line in ret:
        v(line)
    v("END_VAR")

    # ------------------------------------------------------------------------------------------------ code
    c("(* Generated by gen.py from devices.json: do not edit, change devices.json or gen.py and generate again.")
    c("   %s: %d device(s) of library %s %s, plant model %s. *)" % (cfg["title"], len(devs), cfg["library"], cfg["version"], plant["tag"]))
    c("""UPMS := UPMS + %d;
IF UPMS > 2000000000 THEN
    UPMS := 0;                   (* wraps after about 23 days instead of overflowing the DINT *)
END_IF;
BLINK_T""" % int(cfg["cycle_ms"]) + """ := BLINK_T + TS;
IF BLINK_T >= 0.5 THEN
    BLINK_T := 0.0;
    BLINK := NOT BLINK;
END_IF;
ANIM_T := ANIM_T + TS;
IF ANIM_T >= 0.6 THEN
    ANIM_T := 0.0;
    ANIM := (ANIM + 1) MOD 3;
END_IF;
xAckAll := ACK_ALL;
ACK_ALL := FALSE;
ACKD := 0;
""")
    c("(* ---- faceplate command to the selected device ---- *)")
    c("IF FCMD <> 0 THEN")
    c("    IF FCMD = 4 THEN\n        ACKD := FSEL;\n    END_IF;")
    c("    CASE FSEL OF")
    for d in cfg["devices"]:
        t, typ = d["tag"], d["type"]
        have = {p[1] for p in pins(typ) if p[0] == "VAR_IN_OUT"}
        lines = []
        for code, pin in sorted(CMD.items()):
            if pin in have:
                lines.append("IF FCMD = %d THEN\n                %s_%s := TRUE;\n            END_IF;" % (code, t, pin))
        if "OpMode" in have:
            lines.append("IF (FCMD >= 10) AND (FCMD <= 13) THEN\n                %s_OpMode := FCMD - 10;\n            END_IF;" % t)
        c("        %d:" % d["k"])
        for l in lines:
            c("            " + l)
    c("    END_CASE;\n    FCMD := 0;\nEND_IF;")
    c("(* ---- number test hook: a parameter that is no number, as a client could write it ---- *)")
    c("IF T_NANSET > 0 THEN\n    CASE T_NANK OF\n    2:  T_NANV := 1.0E38 * T_BIG;\n    3:  T_NANV := -1.0E38 * T_BIG;\n"
      "    4:  T_NANV := 3.0E38;\n    ELSE\n        T_NANV := SQRT(T_NEG);\n    END_CASE;\n    CASE T_NANSET OF")
    for k, n in enumerate(hooked(cfg), 1):
        c("    %d:  %s := T_NANV;" % (k, n))
    c("    END_CASE;\n    T_NANSET := 0;\nEND_IF;")
    c("CASE T_PINK OF\n2:  T_PINV := 1.0E38 * T_BIG;\n3:  T_PINV := -1.0E38 * T_BIG;\n4:  T_PINV := 3.0E38;\n"
      "ELSE\n    T_PINV := SQRT(T_NEG);\nEND_CASE;")
    c("IF xAckAll THEN")
    for d in cfg["devices"]:
        c("    %s_OpAck := TRUE;" % d["tag"])
    c("END_IF;\n")

    GPI = {n: i for i, n in enumerate(gpars(cfg), 1)}

    def call(d, typ):
        t, bind = d["tag"], d.get("bind", {})
        c("(* ---- %s %s: %s ---- *)" % (t, typ, d.get("desc", "")))
        for name, text in bind.items():
            if name not in {p[1] for p in pins(typ) if p[0] == "VAR_INPUT"}:
                sys.exit("%s: %s is not an input of %s" % (t, name, typ))
            c("%s_%s := %s;" % (t, name, expr(cfg, text, t)))
        # a parameter that is no number (NaN, +-infinity, beyond 1.1E12: a field bus or OPC UA client can write one)
        # gets its last good number back before the call, after a start the configured one; the block guards its
        # own copy as well (guards.py), for a caller that does not
        for n in (gpars({"devices": [d]}) if typ != PLANT_TYPE else []):
            lo, hi = guards.pin_range(typ, n.split("_", 1)[1]) or ("-1.1E12", "1.1E12")   # a parked alarm limit is a number
            c("IF (%s > %s) AND (%s < %s) THEN\n    %s_ok := %s;\nELSE\n    %s := %s_ok;\nEND_IF;" % (n, lo, n, hi, n, n, n, n))
        mine = gpars({"devices": [d]}) if typ != PLANT_TYPE else []
        for n in mine:                                       # test A4c, the blocks alone
            c("IF T_PINSET = %d THEN\n    T_PINS := %s;\n    %s := T_PINV;\nEND_IF;" % (GPI[n], n, n))
        if t == RAWHOOK:
            c("IF T_RAWBAD = 1 THEN\n    %s_Raw := SQRT(T_NEG);       (* test A4b *)\nELSIF T_RAWBAD = 2 THEN\n    %s_Raw := 0.0;\nEND_IF;" % (t, t))
        args = []
        for sec, name, ty, dflt in pins(typ):
            if sec == "VAR_OUTPUT":
                continue
            if name == "TS":
                args.append("TS := TS")
            elif ty.startswith("STRING"):
                args.append("%s := %s" % (name, lit(ty, d.get("unit", d.get("par", {}).get(name, "")))))
            else:
                args.append("%s := %s_%s" % (name, t, name))
        lines, cur = [], "fb%s(" % t
        for i, a in enumerate(args):
            piece = a + (", " if i < len(args) - 1 else ");")
            if len(cur) + len(piece) > 112:
                lines.append(cur.rstrip())
                cur = "    "
            cur += piece
        lines.append(cur)
        c("\n".join(lines))
        for sec, name, ty, dflt in pins(typ):
            if sec == "VAR_OUTPUT":
                c("%s_%s := fb%s.%s;" % (t, name, t, name))
        for port, pin in TREND.get(typ, []):
            c("%s%s := %s_%s;" % (t, port.lower(), t, pin))
        for n in mine:
            c("IF T_PINSET = %d THEN\n    %s := T_PINS;\nEND_IF;" % (GPI[n], n))
        c("")

    # the plant model first: its signals (overload relay, level switch, feedback) are there in the very first cycle;
    # called after the devices, their FALSE of cycle 1 latched a safety trip and an overload fault at every start
    call(plant, PLANT_TYPE)
    for d in devs:
        call(d, d["type"])

    c("(* ---- the first call after a start, as the tests cannot see it over REST (A4b) ---- *)")
    c("IF NOT FC_DONE THEN\n    FC_%s_BAD := %s_Bad;\n    FC_%s_OUT := %s_Out;\n    FC_DONE := TRUE;\nEND_IF;\n" % (RAWHOOK, RAWHOOK, FCMOTOR, FCMOTOR))
    # ---- test stopwatch: an on-delay is never early, and a poll over REST cannot see one cycle ----
    c("""(* ---- test stopwatch: SW_N = cycles from the cycle the condition appears to the cycle its output appears ---- *)
CASE SW_SEL OF
    1:
        xSwA := TA1_Pv > TA1_LimH;
        xSwB := TA1_H;
    2:
        xSwA := TM1_RunCmd;
        xSwB := TM1_Fault;
    3:
        xSwA := TV1_OpenCmd;
        xSwB := TV1_Fault;
    4:
        xSwA := NOT TM1_PrcIlk2;
        xSwB := NOT TM1_RunCmd;
    5:
        xSwA := NOT TV1_Ilk2;
        xSwB := TV1_OpenCmd = TV1_FailPos;
ELSE
    xSwA := FALSE;
    xSwB := FALSE;
END_CASE;
IF SW_ARM AND xSwA AND NOT xSwAold AND NOT xSwRun THEN
    xSwRun := TRUE;
    SW_N := 0;
    SW_DONE := FALSE;
END_IF;
IF xSwRun THEN
    IF xSwB THEN
        xSwRun := FALSE;
        SW_DONE := TRUE;
        SW_ARM := FALSE;
    ELSE
        SW_N := SW_N + 1;
    END_IF;
END_IF;
xSwAold := xSwA;
""")

    # ---- alarm list ----
    c("(* ---- alarm list: a new alarm is unacknowledged until Ack (all, or its device's faceplate) ---- *)")
    for n, d, kn, prio, cond in al:
        c("IF (%s) AND NOT AL%d THEN\n    AU%d := TRUE;\nEND_IF;\nAL%d := %s;" % (cond, n, n, n, cond))
        c("IF xAckAll OR (ACKD = %d) THEN\n    AU%d := FALSE;\nEND_IF;" % (d["k"], n))
    c("N_ALM := 0;\nN_UNACK := 0;\niK := 0;")
    for s in range(1, NSLOT + 1):
        c("SL%dD := 0;\nSL%dK := 0;\nSL%dP := 0;\nSL%dU := FALSE;\nSL%dA := FALSE;" % (s, s, s, s, s))
    for prio in (3, 2, 1):
        for n, d, kn, pr, cond in al:
            if pr != prio:
                continue
            c("IF AL%d THEN N_ALM := N_ALM + 1; END_IF;\nIF AU%d THEN N_UNACK := N_UNACK + 1; END_IF;" % (n, n))
            c("IF AL%d OR AU%d THEN\n    iK := iK + 1;\n    CASE iK OF" % (n, n))
            for s in range(1, NSLOT + 1):
                c("        %d:\n            SL%dD := %d;\n            SL%dK := %d;\n            SL%dP := %d;\n            SL%dU := AU%d;\n            SL%dA := AL%d;"
                  % (s, s, d["k"], s, kn, s, prio, s, n, s, n))
            c("    END_CASE;\nEND_IF;")

    # ---- per device: alarm priority, unack, visual states ----
    c("\n(* ---- per device: highest active alarm, unacknowledged, visual state of the two page styles ---- *)")
    for d in devs:
        t, typ = d["tag"], d["type"]
        mine = [a for a in al if a[1] is d]
        c("%s_AP := 0;\n%s_AU := FALSE;" % (t, t))
        for prio in (1, 2, 3):
            for n, _, _, pr, _ in mine:
                if pr == prio:
                    c("IF AL%d THEN %s_AP := %d; END_IF;" % (n, t, prio))
        for n, *_ in mine:
            c("IF AU%d THEN %s_AU := TRUE; END_IF;" % (n, t))
        if typ in ("LibMotor", "LibMotorVsd"):
            on, trav, flt, ilk = "%s_Running" % t, "%s_RunCmd" % t, "%s_Fault OR %s_Tripped" % (t, t), "%s_IlkAct" % t
        elif typ in ("LibValve", "LibValvePos"):
            on, trav, flt, ilk = "%s_Opened" % t, "NOT %s_Closed" % t, "%s_Fault" % t, "%s_IlkAct" % t
        elif typ == "LibTotal":                      # on while adding; "fault" while its input is bad; no Sim
            c("""IF %s_Adding THEN
    %s_V1 := 1;
ELSE
    %s_V1 := 0;
END_IF;
IF %s_FlowBad THEN
    %s_V2 := 2;
ELSIF %s_V1 = 1 THEN
    %s_V2 := 1;
ELSE
    %s_V2 := 0;
END_IF;""" % (t, t, t, t, t, t, t, t))
            continue
        else:                                        # a measurement or a controller has no on / off state
            flt = "%s_Bad" % t if typ == "LibAnalog" else "%s_Forced" % t
            c("""%s_V1 := 0;
IF %s THEN
    %s_V2 := 2;
ELSIF %s_Sim THEN
    %s_V2 := 4;
ELSE
    %s_V2 := 0;
END_IF;""" % (t, flt, t, t, t, t))
            continue
        c("""IF %s THEN
    %s_V1 := 1;
ELSIF %s THEN
    %s_V1 := 2;
ELSE
    %s_V1 := 0;
END_IF;
IF %s THEN
    %s_V2 := 2;
ELSIF %s THEN
    %s_V2 := 3;
ELSIF %s_Sim THEN
    %s_V2 := 4;
ELSIF %s_V1 = 1 THEN
    %s_V2 := 1;
ELSIF %s_V1 = 2 THEN
    %s_V2 := 5;
ELSE
    %s_V2 := 0;
END_IF;""" % (on, t, trav, t, t, flt, t, ilk, t, t, t, t, t, t, t, t))

    # ---- demo page helpers ----
    lt = [d for d in devs if d["type"] == "LibAnalog" and not d.get("test")]
    pt = plant["tag"]
    c("\n(* ---- demo page ---- *)")
    if lt:
        c("LVL_SHOW := %s_Pv;\nIF LVL_SHOW > 100.0 THEN LVL_SHOW := 100.0; END_IF;\nIF LVL_SHOW < 0.0 THEN LVL_SHOW := 0.0; END_IF;" % lt[0]["tag"])
    c("FLOW_IN := %s_Qin > 0.05;\nFLOW_OUT := %s_Qout > 0.05;" % (pt, pt))

    # ---- shared faceplate ----
    c("""
(* ---- shared faceplate: the selected device's values are copied to Q*; a value the operator changed on the page
   (Q differs from what was copied last cycle) is written to the device, otherwise Q follows the device.
   Weakness: FSEL is one variable of the controller, so every browser shows the same device. ---- *)
xLoad := FSEL <> FSEL_OLD;
IF xLoad THEN
    POP_LOCK := 1.0;
    FTAB := 0;
ELSIF POP_LOCK > 0.0 THEN
    POP_LOCK := POP_LOCK - TS;
END_IF;
xWr := NOT xLoad AND (POP_LOCK <= 0.0);
FSELT := 0;
CASE FSEL OF""")
    for d in cfg["devices"]:
        t, typ = d["tag"], d["type"]
        L, tn, _ = TYPES[typ]
        c("    %d:\n        FSELT := %d;" % (d["k"], tn))
        for sec, name, ty, dflt in pins(typ):
            if name == "TS" or ty.startswith("STRING"):
                continue
            q, dv = "Q%s_%s" % (L, name), "%s_%s" % (t, name)
            if name in EDIT[typ] and name not in d.get("bind", {}):
                diff = "ABS(%s - QO%s_%s) > 0.0001" % (q, L, name) if ty == "REAL" else "%s <> QO%s_%s" % (q, L, name)
                c("        IF xWr AND (%s) THEN\n            %s := %s;\n        ELSE\n            %s := %s;\n        END_IF;" % (diff, dv, q, q, dv))
            else:
                c("        %s := %s;" % (q, dv))
        for x in ("AP", "AU", "V1", "V2"):
            c("        Q%s_%s := %s_%s;" % (L, x, t, x))
        if typ == "LibPid":
            c("        IF xWr AND (QP_Kp10 <> QOP_Kp10) THEN\n            %s_Kp := TO_REAL(QP_Kp10) / 10.0;\n        ELSE\n            QP_Kp10 := TO_INT(LIMIT(-3000.0, %s_Kp * 10.0, 3000.0));  (* within an INT *)\n        END_IF;" % (t, t))
    c("END_CASE;")
    for typ, (L, _, _) in TYPES.items():
        for name in EDIT[typ]:
            c("QO%s_%s := Q%s_%s;" % (L, name, L, name))
    c("QOP_Kp10 := QP_Kp10;")
    c("""FSEL_OLD := FSEL;
IF (FSEL < 0) OR (FSEL > %d) THEN
    FSEL := 0;
END_IF;""" % len(cfg["devices"]))
    return "\n".join(V) + "\n", "\n".join(C) + "\n"


def main():
    cfg = load()
    var, code = program(cfg)
    names = [m.group(1).upper() for m in re.finditer(r"^\s+(\w+)\s*:", var, re.M)]
    dup = sorted({n for n in names if names.count(n) > 1})
    clash = sorted(set(names) & {"SEL", "LEN", "NEG", "RS", "DT", "T", "EN", "ENO", "IN", "OUT", "TIME", "DATE",
                                 "LIBMOTOR", "LIBVALVE", "LIBANALOG", "LIBPID", "LIBMOTORVSD", "LIBVALVEPOS",
                                 "LIBTOTAL", PLANT_TYPE, PROGRAM})
    if dup or clash:
        sys.exit("MAIN: names clash (the tool compares names without case): %s" % ", ".join(dup + clash))
    d = os.path.join(HERE, "src", PROGRAM)
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "Variables.var"), "w").write(var)
    open(os.path.join(d, "Code.st"), "w").write(code)
    # one recording session per trended device: a chart draws every pen of its session, so a shared session put
    # the other devices' curves (painted white) over the one shown
    sessions = [{"name": "Trend_" + x["tag"], "sampling_ms": 1000,
                 "variables": ["%s.%s%s" % (INSTANCE, x["tag"], port.lower()) for port, _ in TREND[x["type"]]]}
                for x in cfg["devices"] if TREND.get(x["type"])]
    spec = {
        "name": "DEVLIB",
        "base": cfg["controller"]["base"],
        "pous": [{"name": p, "kind": "FunctionBlock"} for p in ("LibMotor", "LibValve", "LibAnalog", "LibPid",
                                                                    "LibMotorVsd", "LibValvePos", "LibTotal", PLANT_TYPE)]
                + [{"name": PROGRAM, "kind": "Program"}],
        "tasks": [{"name": "Cyclic100", "interval_ms": cfg["cycle_ms"], "instances": [{"name": INSTANCE, "program": PROGRAM}]}],
        "datalogger": sessions,
        "target": {"ip": os.environ.get("PLC_HOST") or cfg["controller"]["ip"]},
        "hmi": "hmi.py",
        "hmi_server": {"login": False, "rest": True},
    }
    if os.environ.get("OPCUA_VISIBILITY"):            # "all" for test A4D (memtest.py): block internals over OPC UA
        spec["opcua"] = {"visibility": os.environ["OPCUA_VISIBILITY"]}
    json.dump(spec, open(os.path.join(HERE, "program.json"), "w"), indent=1)
    nv = var.count("{ EHMI")
    print("DEVLIB: %d device(s), %d alarm(s), MAIN %d lines of code, %d page variables"
          % (len(cfg["devices"]), len(alarms(cfg)), code.count("\n"), nv))


if __name__ == "__main__":
    main()
