#!/usr/bin/env python3
"""Pumping stations for a PLCnext controller: reads stations.json and writes the program MAIN and program.json.

    python3 gen.py

Per station of stations.json MAIN gets one plant model (FB_WELL), a level transmitter (LibAnalog), the float backup
(FB_FLOATBK), the station control (FB_STATION), the level controller (LibPid), three pump units (FB_PUMP, inside
them LibMotorVsd / LibMotor / LibTotal) and a telemetry link (FB_TLM). Adding a station = one entry in
stations.json, python3 gen.py, build / open / write. The blocks are written by hand and are the same for every
station; this file only writes the wiring between them.

Naming: every pin of every instance is a program variable flagged { EHMI } (program instance M):
    S<s>_<Pin>      station control        S<s>W_<Pin>    plant model          S<s>LT_<Pin>   level transmitter
    S<s>P<p>_<Pin>  pump unit p            S<s>B_<Pin>    float backup         S<s>LIC_<Pin>  level controller
    S<s>T_<Pin>     telemetry link
A wired input is assigned from its source at every call; an input that is not wired is a free variable: a set
value from stations.json that the page may change, or a test input.

Time-warp: WARP 1..600. Everything is called NSUB = (WARP + 9) / 10 times per 100 ms task cycle with TS = DTS (at most
1 s of model time per call), so model and control see the same, finer time grid at every speed."""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROGRAM, INSTANCE, NAME = "MAIN", "M", "PUMPSTN"
CYCLE_MS = 100
NSLOT = 8                                             # rows of the alarm list on the page
LIBS = ["LibMotor", "LibMotorVsd", "LibAnalog", "LibPid", "LibTotal"]
SRC = os.environ.get("PUMPSTN_SRC") or os.path.join(HERE, "src")   # another copy of the sources (a test of old blocks)
OWN = ["FB_WELL", "FB_FLOATBK", "FB_TLM", "FB_PUMP", "FB_STATION"]

# instance key -> (type, variable prefix after S<s>)
INST = [("W", "FB_WELL", "W"), ("LT", "LibAnalog", "LT"), ("B", "FB_FLOATBK", "B"), ("S", "FB_STATION", ""),
        ("LIC", "LibPid", "LIC"), ("P1", "FB_PUMP", "P1"), ("P2", "FB_PUMP", "P2"), ("P3", "FB_PUMP", "P3"),
        ("T", "FB_TLM", "T")]

# the wiring, per station: {instance: {input pin: expression}}; {s} = station number, names as program variables.
# {up} = l/s arriving from the upstream station's main, {p}-lines are repeated for p = 1..3
BIND = {
    "W": {"Clk": "CLK", "QUp": "{up}",
          "Cmd{p}": "S{s}P{p}_Out", "Spd{p}": "S{s}P{p}_SpdRef", "Rev{p}": "S{s}P{p}_Rev"},
    "LT": {"Raw": "S{s}W_LtMa"},
    "B": {"HiFloat": "S{s}W_HiFloat", "LoFloat": "S{s}W_LoFloat", "Release": "S{s}_BkRel"},
    "S": {"Lvl": "S{s}LT_Pv", "LvlBad": "S{s}LT_Bad", "LvlHigh": "S{s}LT_HH", "HiFloat": "S{s}W_HiFloat",
          "LoFloat": "S{s}W_LoFloat", "OvfSens": "S{s}W_OvfSens", "Flow": "S{s}W_Flow", "Press": "S{s}W_Press",
          "Mains": "S{s}W_Mains", "Supply": "S{s}W_Supply", "FlowSt": "S{s}W_FlowSt AND NOT S{s}_FmNan",
          "GenReady": "S{s}W_GenReady", "PidOut": "S{s}LIC_Out", "BkAct": "S{s}B_Act",
          "BkCnt": "S{s}B_Cnt", "Clk": "CLK", "DayPulse": "DayPulse", "DayNo": "DAYNO", "LSet": "S{s}LIC_OpSp",
          "Avail{p}": "S{s}P{p}_Avail", "Ready{p}": "S{s}P{p}_Ready", "Run{p}": "S{s}P{p}_Running",
          "Busy{p}": "S{s}P{p}_Busy", "Vsd{p}": "S{s}P{p}_Vsd", "StartLim{p}": "S{s}P{p}_StartLim",
          "Hrs{p}": "S{s}P{p}_RunHrs", "Spd{p}": "S{s}W_SpdFb{p}", "CurRel{p}": "S{s}P{p}_CurRel",
          "Pwr{p}": "S{s}P{p}_Pwr", "QNom{p}": "S{s}P{p}_QNom", "Cmd{p}": "S{s}P{p}_Out",
          "Lost{p}": "S{s}P{p}_FbLost", "Dry{p}": "S{s}P{p}_DryRun", "Kept{p}": "S{s}P{p}_KeptOut"},
    "LIC": {"Pv": "S{s}LT_Pv", "PvBad": "S{s}LT_Bad", "TrkOn": "S{s}_TrkOn", "TrkVal": "S{s}_TrkVal",
            "OutLo": "S{s}_NMin"},
    "P": {"Req": "S{s}_Req{p}", "SpdReq": "S{s}_SpdReq", "Force": "S{s}_Force{p}", "RunFb": "S{s}W_RunFb{p}",
          "OvlOk": "S{s}W_OvlOk{p}", "DrvOk": "S{s}W_DrvOk{p}", "SealLeak": "S{s}W_SealLeak{p}",
          "SpdFb": "S{s}W_SpdFb{p}", "Cur": "S{s}W_Cur{p}", "PwrDrv": "{pwr}", "Supply": "S{s}_SupOk",
          "LoFloat": "S{s}W_LoFloat", "QShare": "S{s}_QShare{p}", "CapStb": "S{s}_CapStb{p}",
          "FlowOk": "S{s}_FlowOk", "StartOk": "S{s}_StartOk{p}",
          "CapVal": "S{s}_CapVal", "DayPulse": "DayPulse", "NoMinRun": "S{s}_PdStep <> 0", "SpdMinCtl": "S{s}_NMin",
          "HiFloat": "S{s}W_HiFloat", "Spare": "S{s}_Spare", "DipOut": "S{s}_DipOut{p}"},
    "T": {"Link": "S{s}_LINK", "V1": "S{s}LT_Pv", "V2": "S{s}W_Flow", "V3": "S{s}W_Press",
          "V4": "TO_REAL(S{s}_State)", "V5": "S{s}_PW", "V6": "S{s}_AW", "V7": "S{s}_M3Day", "V8": "S{s}_KwhDay"},
}

# what an operator may change on the page and what is therefore kept over a stop / warm start (VAR RETAIN)
RETAIN = {"S": ["LStop", "LStart1", "LStart2", "LStart3", "LHigh", "LSnore", "AltMode", "PdHour"],
          "LIC": ["OpMode", "OpSp", "OpOut", "Kp", "Ti"],
          "P": ["OpMode", "OpSpd", "MaxStarts"]}

# alarm kinds: (kind, priority 1 call-out / 2 / 3, text, operator action); the page draws one text per kind
KINDS = [
    ("ovf", 1, "Overflow to the receiving water", "call out; report start, end and volume"),
    ("high", 1, "High level", "check pumps and inflow on site"),
    ("hifloat", 1, "High float lifted (float backup pumping)", "check transmitter and pumps on site"),
    ("nopump", 1, "No pump can run", "call out the pump service; check the low float"),
    ("nogen", 1, "Mains failure, no generator after 5 min", "call out; bring a mobile generator"),
    ("pfault", 2, "pump fault (drive or thermal trip)", "read the fault code; a thermal trip resets itself after 15 min"),
    ("pblock", 2, "pump blocked (3 cleaning cycles failed)", "lift and clean the pump, then reset"),
    ("pthlock", 2, "pump thermal lockout (3 trips in 24 h)", "check motor and cooling, then reset"),
    ("pdryf", 2, "pump dry-run fault (3rd time)", "check floats and level, then reset"),
    ("lt", 2, "Level transmitter fault (float backup)", "check or replace the transmitter, then reset"),
    ("mains", 2, "Mains failure", "check supply; generator takes over"),
    ("com", 2, "Communication loss to the overview", "check the telemetry link"),
    ("storm", 2, "Storm mode: all pumps at full speed", "watch level and overflow"),
    ("cap25", 2, "pump capacity 25 % below baseline", "plan lifting the pump: wear or partial blockage"),
    ("cap15", 3, "pump capacity 15 % below baseline", "watch the trend"),
    ("hold", 3, "Holding back: downstream station full", "none: ends by itself"),
    ("seal", 3, "pump seal leak", "plan a seal service"),
    ("dry", 3, "pump dry-run stop", "none: retries after 10 min"),
    ("starts", 3, "Too many starts: pumps at their start limit", "check set values and inflow"),
    ("fm", 2, "Flow meter fault: no capacity, no blockage search", "check the meter and its cable"),
    ("psup", 2, "No supply at the pumps (mains signal on), or a dip no signal showed", "check the switchgear and the pump feeders"),
    ("nan", 2, "A signal or set value was not a number: refused", "check the device, or who wrote the set value"),
    ("lofl", 1, "Low float does not drop: a pump ran dry with it lifted", "check the low float on site"),
    ("pdip", 2, "pump pulls the supply down when it starts: kept out", "check the motor, its starter and cable, then reset"),
]
# (kind, pump (0 = station), condition) per station
ALARMS = [("ovf", 0, "S{s}_AlmOvf"), ("high", 0, "S{s}LT_AlmHH"), ("hifloat", 0, "S{s}_AlmHiFloat"),
          ("nopump", 0, "S{s}_AlmNoPump"), ("nogen", 0, "S{s}_AlmMainsNoGen"), ("lt", 0, "S{s}_AlmLt"),
          ("mains", 0, "S{s}_AlmMains"), ("com", 0, "S{s}T_AlmCom"), ("storm", 0, "S{s}_AlmStorm"),
          ("hold", 0, "S{s}_AlmHold"), ("starts", 0, "S{s}_AlmStarts"), ("fm", 0, "S{s}_AlmFm"),
          ("psup", 0, "S{s}_AlmPSup"), ("nan", 0, "S{s}_AlmNan"), ("lofl", 0, "S{s}_AlmLoFl")]
for _p in (1, 2, 3):
    ALARMS += [("pfault", _p, "((S{s}P%d_FaultCode > 0) AND (S{s}P%d_FaultCode < 10)) OR (S{s}P%d_FaultCode = 13)"
                % (_p, _p, _p)),
               ("pblock", _p, "S{s}P%d_Blocked" % _p), ("pthlock", _p, "S{s}P%d_ThLock" % _p),
               ("pdryf", _p, "S{s}P%d_Fault AND (S{s}P%d_FaultCode = 11)" % (_p, _p)),
               ("cap25", _p, "S{s}P%d_CapAlm" % _p),
               ("cap15", _p, "S{s}P%d_CapWarn AND NOT S{s}P%d_CapAlm" % (_p, _p)),
               ("seal", _p, "S{s}P%d_SealWarn" % _p), ("dry", _p, "S{s}P%d_DryRun" % _p),
               ("pdip", _p, "S{s}P%d_KeptOut" % _p)]

# pump faceplate (one, shared): values the operator may change there; commands through FCMD
EDIT = ["OpSpd", "MaxStarts"]
CMD = {1: "OpStart", 2: "OpStop", 3: "OpReset", 4: "OpAck", 5: "OpCapRst"}


def pins(typ):
    """[(section, name, type, default)] of a POU, from its Variables.var (VAR_INPUT / VAR_IN_OUT / VAR_OUTPUT)"""
    out, sec = [], None
    for line in open(os.path.join(SRC, typ, "Variables.var")):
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
        return "TRUE" if v else "FALSE"
    if typ in ("INT", "DINT"):
        return str(int(v))
    if typ == "REAL":
        s = repr(float(v))
        return s if "e" not in s else "%.9f" % float(v)
    raise ValueError(typ)


def zero(typ):
    return {"BOOL": "FALSE", "INT": "0", "DINT": "0", "REAL": "0.0"}.get(typ, "''")


def params(cfg, st):
    """set values and data per instance from stations.json: {instance: {pin: value}}"""
    L = cfg["levels"]
    out = {
        "W": {"Area": st["area"], "QBase": st["base"], "ZOut": st["z_out"], "Kmain": st["k"], "H0": st["h0"],
              "Apc": st["a"], "LvlInit": L.get("initial", 0.8)},
        "LT": {"EuLo": 0.0, "EuHi": L["lt_hi"], "LimHH": L["high_alarm"], "LimH": L["high_alarm"],
               "LimL": -1.0, "LimLL": -1.0, "Hyst": 0.02, "DlyHHLL": L["alm_high_delay"], "DlyHL": 3600.0,
               "FiltT": 2.0},
        "B": {"T2": L["float_backup_t2"]},
        "S": {"Area": st["area"], "LStop": L["stop"], "LStart1": L["start_duty"], "LStart2": L["start_assist"],
              "LStart3": L["start_assist2"], "LHigh": L["high_alarm"], "LSnore": L["snore"], "LWeir": L["weir_crest"],
              "WeirB": L["weir_width"], "GenMax": st["gen_max_pumps"], "MainD": st["main_d"], "H0": st["h0"],
              "Apc": st["a"], "Kmain": st["k"], "ZOut": st["z_out"], "DsValid": bool(st.get("downstream")),
              "HoldStart": L["hold_start"]},
        "LIC": {"OpMode": 2, "OpSp": L["vsd_set"], "Dir": True, "PvLo": 0.0, "PvHi": L["lt_hi"],
                "Kp": L["pi_kp"] * L["lt_hi"] / 100.0, "Ti": L["pi_ti"], "SpLo": L["stop"],
                "SpHi": L["start_duty"], "SpRate": 0.0, "OutHi": 100.0, "BadAct": 0, "DevLim": 0.0},
        "T": {"D1": 0.02, "D2": 1.0, "D3": 5.0, "D4": 0.5, "D5": 0.5, "D6": 0.5, "D7": 1.0, "D8": 1.0},
    }
    for p, pump in enumerate(st["pumps"], start=1):
        out["P%d" % p] = {"Vsd": pump["vsd"], "QNom": st["q_nom"], "INom": st["i_nom"], "OpMode": 2,
                          "OpSpd": 100.0, "MaxStarts": L["max_starts"], "MinRun": L["min_run"],
                          "MinRest": L["min_rest"]}
    return out


def FIXED(st, key):
    """configuration pins of the blocks that are not a setting of the operator: set in the call in every call from
    stations.json (the unused-pin rule one level up: as page variables MAIN never set, one client write stayed for good; the
    transmitter's Sim TRUE took the level to 2.31 m in a reader's 20 h run). Not on the page as settings: each is a
    copy of this value, which the next call writes again"""
    L = {"LIC": {"Dir": "TRUE", "Sim": "FALSE", "BadAct": "0"},     # pump down on a rising level; bad PV: hold
         "LT": {"Sim": "FALSE", "Supp": "FALSE", "SubstMode": "0"},  # no simulation, no suppression, hold the last good
         "S": {"DsValid": "TRUE" if st.get("downstream") else "FALSE"}}
    if key.startswith("P"):
        return {"Vsd": "TRUE" if st["pumps"][int(key[1]) - 1]["vsd"] else "FALSE"}
    return L.get(key, {})


def SETV(s):
    """every REAL parameter of station s a client may write (a free input or in-out of a control block, not the
    plant model): guarded against NaN, +-infinity and huge numbers. Taken from the pin tables, so a new parameter is
    guarded without being listed (a reader found 13 guarded and HoldStart, StagOn/Off, B_T3, the LT parameters not)"""
    out = []
    for key, typ, pre in INST:
        if key == "W":
            continue
        b = BIND["P" if key.startswith("P") else key]
        bound = {k.format(p=p) for k in b for p in (1, 2, 3)}
        for sec, name, ty, _ in pins(typ):
            if key == "S" and name == "DsAge":                # computed in MAIN (age of the downstream data)
                continue
            if sec in ("VAR_INPUT", "VAR_IN_OUT") and ty == "REAL" and name != "TS" and name not in bound:
                out.append("S%d%s_%s" % (s, pre, name))
    return out


def SIGV(s):
    """the REAL field signals of station s the control reads: (variable, value used instead of a NaN, extra). The
    transmitter's NaN is its bad signal (0 mA: the float backup takes over), the meter's is a meter not trusted;
    current, speed, power and pressure hold their last number (a 0 instead reads as a pump running dry: it stopped
    a healthy pump in the fault test F12)"""
    out = [("S%dW_LtMa" % s, "0.0", ""),
           ("S%dW_Flow" % s, "0.0", "S%d_FmNan := TRUE;" % s),
           ("S%dW_Press" % s, "S%dW_Press_ok" % s, "")]
    for p in (1, 2, 3):
        out += [("S%dW_%s%d" % (s, x, p), "S%dW_%s%d_ok" % (s, x, p), "") for x in ("Cur", "SpdFb", "Pwr")]
    return out


def alarms(cfg):
    """[(n, station, pump, kind number, priority, condition)]"""
    kn = {k[0]: (i, k[1]) for i, k in enumerate(KINDS, start=1)}
    out, n = [], 0
    for st in cfg["stations"]:
        for kind, pump, cond in ALARMS:
            n += 1
            out.append((n, st["id"], pump, kn[kind][0], kn[kind][1], cond.format(s=st["id"])))
    return out


GINIT = {}                                            # variable -> its initial value (the guards' start value)


def program(cfg):
    V, C, R = [], [], []
    v, c = V.append, C.append
    stations = cfg["stations"]
    P = {t: pins(t) for _, t, _ in INST}
    al = alarms(cfg)
    NAL = len(al)

    def var(s, key, pin):
        pre = dict((k, x) for k, _, x in INST)[key]
        return "S%d%s_%s" % (s, pre, pin)

    def binds(s, key):
        """{pin: expression} of one instance of station s"""
        st = next(x for x in stations if x["id"] == s)
        up = [x["id"] for x in stations if x.get("downstream") == s]
        upq = " + ".join("S%dW_QOut" % u for u in up) or "0.0"
        out = {}
        if key.startswith("P"):
            p = int(key[1])
            pwr = "S%dW_Pwr%d" % (s, p) if st["pumps"][p - 1]["vsd"] else "-1.0"
            for pin, e in BIND["P"].items():
                out[pin] = e.format(s=s, p=p, pwr=pwr)
            # the supply's start permissive, worked out right before this pump's call from what the other two do
            # now: their command (this call's for a pump called before, the last call's for one after), their
            # running feedback and the station's request. Counted in the station from running feedback, two hand
            # starts in one call (or one call apart) both passed on a generator for one pump (found by a reader)
            # a running feedback counts only with current (a hanging feedback holds no place: found in another build)
            o2 = ["(S{s}P{q}_Out OR (S{s}P{q}_Running AND (S{s}P{q}_CurRel >= 10.0)) OR S{s}_Req{q})".format(s=s, q=q)
                  for q in (1, 2, 3) if q != p]
            n = "S%d_NAllow" % s
            out["StartOk"] = ("S{s}_StartOk{p} AND ((S{s}P{p}_Out OR S{s}P{p}_Running OR S{s}_Req{p}) OR ({n} >= 3) OR "
                              "(({n} = 2) AND NOT ({a} AND {b})) OR (({n} = 1) AND NOT {a} AND NOT {b}))").format(
                s=s, p=p, n=n, a=o2[0], b=o2[1])
            out.update(FIXED(st, key))
            return out
        for pin, e in BIND[key].items():
            if "{p}" in pin:
                for p in (1, 2, 3):
                    out[pin.format(p=p)] = e.format(s=s, p=p, up=upq)
            else:
                out[pin] = e.format(s=s, up=upq)
        out.update(FIXED(st, key))
        return out

    # ---- variables ----
    v("VAR")
    v("    (* --- time base --- *)")
    v("    WARP : INT := 1 { EHMI };  (* time-warp 1..600: model and every timer of the control run this much faster *)")
    v("    RSTMARK : INT := 0 { EHMI };  (* restart proof for the tests: not retained, the program never writes it, "
      "0 again after a warm or cold start *)")
    v("    SRCID : STRING { EHMI };  (* the fingerprint of src the program was built from (pxproj.py writes it at build"
      " time; the tests' records name it) *)")
    v("    LIBID : STRING { EHMI };  (* the same of the library blocks src/Lib* *)")
    v("    NSUB : INT;  (* calls of everything per task cycle: from WARP, not on the page (a write inside the loop would\n          change its bound) *)")
    v("    zWarp : INT;  (* WARP read once per call: checked and used is the same number *)")
    v("    DTS : REAL;  (* model seconds per call, at most 1: from WARP, not on the page (every block of the loop reads it) *)")
    v("    CLK : REAL { EHMI };  (* model clock, s of the day *)")
    R.append("    CLKS : DINT { EHMI };  (* whole seconds of the day *)")
    v("    CLK_H : INT { EHMI };\n    CLK_M : INT { EHMI };")
    v("    CLK_SET : REAL := -1.0 { EHMI };  (* >= 0: set the clock to this many seconds of the day *)")
    v("    zClkSet : REAL;                    (* CLK_SET read once per call: checked and used is the same number *)")
    R.append("    DAYNO : DINT { EHMI };  (* model days since the start (retained: the clock goes on after a warm start) *)")
    R.append("    MT : DINT { EHMI };  (* model seconds since the start *)")
    v("    DayPulse : BOOL;\n    zFrac : REAL;\n    iSub : INT;\n    iA : INT;\n    iK : INT;\n    xInit : BOOL;")
    v("    (* --- page --- *)")
    v("    BLINK : BOOL { EHMI };\n    BLINK_T : REAL;\n    ANIM : INT { EHMI };  (* flow marks, three phases *)\n    ANIM_T : REAL;")
    v("    FSEL : INT { EHMI };  (* pump shown in the faceplate: (station - 1) x 3 + pump, 0 = none *)")
    v("    FSEL_S : INT { EHMI };\n    FSEL_P : INT { EHMI };")
    v("    FCMD : INT { EHMI };  (* faceplate command: 1 start, 2 stop, 3 reset, 4 ack, 5 capacity baseline reset, 10..12 mode Off / Man / Auto *)")
    v("    FSEL_OLD : INT;\n    POP_LOCK : REAL;\n    xLoad : BOOL;\n    xWr : BOOL;")
    v("    zFcmd : INT;  (* FCMD and FSEL as read ONCE in this call *)\n    zFsel : INT;")
    v("    ACK_ALL : BOOL { EHMI };\n    ACK_ROW : INT { EHMI };  (* acknowledge the alarm in this row of the list *)")
    v("    zAckAll : BOOL;\n    zAckRow : INT;  (* ACK_ALL, ACK_ROW read once per call *)")
    v("    N_ALM : INT { EHMI };\n    N_UNACK : INT { EHMI };\n    N_P1 : INT { EHMI };  (* active call-out alarms *)")
    v("    (* --- alarm list: %d alarms; arrays by alarm number --- *)" % NAL)
    for a, ty in (("ALc", "BOOL"), ("ALs", "INT"), ("ALp", "INT"), ("ALk", "INT"), ("ALpr", "INT")):
        v("    %s : ARRAY[1..%d] OF %s;" % (a, NAL, ty))
    # active, unacknowledged, time: kept over a warm start, so an alarm still on keeps its time and its
    # acknowledgement (found in another build: cleared in the first pass and raised again as new)
    for a, ty in (("ALa", "BOOL"), ("ALu", "BOOL"), ("ALt", "DINT")):
        R.append("    %s : ARRAY[1..%d] OF %s;" % (a, NAL, ty))
    v("    AL_T0 : DINT := -1;  (* model time of the first call after a start (not retained) *)")
    for r in range(1, NSLOT + 1):
        v("    SL%dN : INT { EHMI };  (* row %d: alarm number, 0 = empty; then station, pump, kind, priority, unacknowledged, active, time *)" % (r, r))
        for x, ty in (("S", "INT"), ("P", "INT"), ("K", "INT"), ("PR", "INT"), ("U", "BOOL"), ("A", "BOOL"), ("H", "INT"), ("M", "INT")):
            v("    SL%d%s : %s { EHMI };" % (r, x, ty))
    for st in stations:
        s = st["id"]
        par = params(cfg, st)
        v("    (* ================= %s ================= *)" % st["name"])
        v("    S%d_LINK : BOOL := TRUE { EHMI };  (* telemetry link of the station (a test cuts it) *)" % s)
        v("    S%d_TNanSet : INT { EHMI };  (* test: put TNanK into guarded parameter number n (gen.SETV order, from 1; pulse) *)" % s)
        v("    S%d_TNanK : INT := 1 { EHMI };  (* test: 1 NaN, 2 +infinity, 3 -infinity, 4 3E38 *)" % s)
        v("    S%d_TNeg : REAL := -1.0 { EHMI };  (* test: the NaN is SQRT of this (REST refuses to write a NaN) *)\n    S%d_TNanV : REAL;" % (s, s))
        v("    S%d_TBig : REAL := 10.0 { EHMI };  (* test: infinity is 1E38 x this (32-bit REAL overflows) *)" % s)
        v("    S%d_AlmNan : BOOL { EHMI };  (* a signal or set value was not a number (refused), held 60 s *)\n    S%d_NanT : REAL;\n    S%d_FmNan : BOOL;  (* the meter gave a NaN this call *)" % (s, s, s))
        v("    S%d_AW : REAL { EHMI };  (* alarm word sent to the overview: bits 0..7, + 256 x the highest active alarm priority *)\n    S%d_PW : REAL { EHMI };  (* pumps running + 10 x pumps in fault *)" % (s, s))
        v("    S%d_AP : INT { EHMI };  (* highest active alarm priority (1 = call-out), 0 = none *)\n    S%d_AU : BOOL { EHMI };" % (s, s))
        v("    S%d_OvAP : INT { EHMI };  (* overview: the highest active alarm priority the station sent, 0 = none *)\n    S%d_OvHold : BOOL { EHMI };  (* overview: the hold bit of the received alarm word *)" % (s, s))
        v("    S%dlvl : REAL { OutputPort };  (* trend *)\n    S%dflow : REAL { OutputPort };" % (s, s))
        for key, typ, pre in INST:
            b = binds(s, key)
            v("    (* --- %s --- *)" % typ)
            v("    fbS%d%s : %s;" % (s, key, typ))
            for sec, name, ty, dflt in P[typ]:
                if name == "TS" or ty.startswith("STRING"):
                    continue
                pv = par.get(key, {})
                init = lit(ty, pv[name]) if name in pv else (dflt or zero(ty))
                note = "  (* = %s *)" % b[name] if name in b else ""
                rk = "P" if key.startswith("P") else key
                keep = sec != "VAR_OUTPUT" and name in RETAIN.get(rk, []) and name not in b
                (R.append if keep else v)("    %s : %s := %s { EHMI };%s" % (var(s, key, name), ty, init, note))
                GINIT[var(s, key, name)] = init
            for name in b:
                if name not in {x[1] for x in P[typ] if x[0] == "VAR_INPUT"}:
                    sys.exit("S%d %s: %s is not an input of %s" % (s, key, name, typ))
    v("    (* --- pump faceplate: copies of the selected pump --- *)")
    for sec, name, ty, dflt in P["FB_PUMP"]:
        if name == "TS":
            continue
        v("    QP_%s : %s { EHMI };" % (name, ty))
        if name in EDIT:
            v("    QOP_%s : %s;" % (name, ty))
    SVALL = set(x for st in stations for x in SETV(st["id"]))
    SGALL = set(x[0] for st in stations for x in SIGV(st["id"]))
    IOV = {(typ, name) for _, typ, _ in INST for sec, name, ty, _ in pins(typ) if sec == "VAR_IN_OUT" and ty == "REAL"}
    for st in stations:
        for n in SETV(st["id"]):
            v("    %s_ok : REAL;" % n)
            if any(n.endswith("_" + nm) for _, nm in IOV):
                v("    %s_in : REAL;" % n)
        for n, bad, _ in SIGV(st["id"]):
            v("    %s_c : REAL;                   (* the checked copy the control reads *)" % n)
            if bad.endswith("_ok"):
                v("    %s : REAL;" % bad)
    v("    GD_INIT : BOOL;  (* the guards' start values are set (not retained: set again after every start) *)")
    v("END_VAR")
    v("\nVAR RETAIN\n    (* kept over a stop / warm start: modes and the set values an operator changes *)")
    V.extend(R)
    v("END_VAR")

    # ---- code ----
    # the variables a wiring expression reads: outputs among them are copied right after their block's call
    used = set()
    for st in stations:
        for key, _, _ in INST:
            for e in binds(st["id"], key).values():
                used.update(re.findall(r"\bS\d\w*", e))
        used.update(["S%dLT_AlmHH" % st["id"], "S%d_NRun" % st["id"], "S%dT_R6" % st["id"], "S%dT_Age" % st["id"]]
                    + ["S%d_Alm%s" % (st["id"], x) for x in ("Ovf", "HiFloat", "NoPump", "Lt", "Mains", "Storm", "Hold")]
                    + ["S%dP%d_Fault" % (st["id"], p) for p in (1, 2, 3)])

    c("(* Generated by gen.py from stations.json: do not edit, change stations.json or gen.py and generate again.")
    c("   %d station(s). Order per call: plant model, transmitter, float backup, station control, level controller,\n   pumps, telemetry. *)" % len(stations))
    c("SRCID := '';   (* build fingerprint: the sources, written by pxproj.py into the built project *)")
    c("LIBID := '';   (* build fingerprint: the library blocks *)")
    c("""IF NOT xInit THEN
    xInit := TRUE;""")
    for n, s, p, kn, pr, cond in al:
        c("    ALs[%d] := %d; ALp[%d] := %d; ALk[%d] := %d; ALpr[%d] := %d;" % (n, s, n, p, n, kn, n, pr))
    c("END_IF;")
    c("""
(* ---- time base ---- *)
zWarp := WARP;                       (* a client's write between check and use cannot reach the time base *)
IF zWarp < 1 THEN
    zWarp := 1;
    WARP := 1;
END_IF;
IF zWarp > 600 THEN
    zWarp := 600;
    WARP := 600;
END_IF;
NSUB := (zWarp + 9) / 10;
DTS := %s * TO_REAL(zWarp) / TO_REAL(NSUB);
BLINK_T := BLINK_T + %s;
IF BLINK_T >= 0.5 THEN
    BLINK_T := 0.0;
    BLINK := NOT BLINK;
END_IF;
ANIM_T := ANIM_T + %s;
IF ANIM_T >= 0.6 THEN
    ANIM_T := 0.0;
    ANIM := (ANIM + 1) MOD 3;
END_IF;
""" % ((lit("REAL", CYCLE_MS / 1000.0),) * 3))

    c("(* ---- faceplate command to the selected pump ---- *)")
    c("(* FCMD and FSEL are read once: a command or a selection a client writes inside the call is not half applied,"
      "\n   and FCMD is cleared only if it still holds the command read: a new one waits for the next call *)")
    c("zFcmd := FCMD;\nzFsel := FSEL;")
    c("IF zFcmd <> 0 THEN\n    CASE zFsel OF")
    have = {x[1] for x in P["FB_PUMP"] if x[0] == "VAR_IN_OUT"}
    for i, st in enumerate(stations):
        for p in (1, 2, 3):
            c("        %d:" % (i * 3 + p))
            t = "S%dP%d" % (st["id"], p)
            for code, pin in sorted(CMD.items()):
                if pin in have:
                    c("            IF zFcmd = %d THEN\n                %s_%s := TRUE;\n            END_IF;" % (code, t, pin))
            c("            IF (zFcmd >= 10) AND (zFcmd <= 12) THEN\n                %s_OpMode := zFcmd - 10;\n            END_IF;" % t)
    c("    END_CASE;\n    IF FCMD = zFcmd THEN\n        FCMD := 0;\n    END_IF;\nEND_IF;\n")

    for st in stations:                                # test hook: a NaN into a set value, as a field bus could write it
        s = st["id"]
        c("IF S%d_TNanSet > 0 THEN\n    CASE S%d_TNanK OF\n    2:  S%d_TNanV := 1.0E38 * S%d_TBig;\n"
          "    3:  S%d_TNanV := -1.0E38 * S%d_TBig;\n    4:  S%d_TNanV := 3.0E38;\n    ELSE\n        S%d_TNanV := SQRT(S%d_TNeg);\n"
          "    END_CASE;\n    CASE S%d_TNanSet OF" % ((s,) * 10))
        for k, n in enumerate(SETV(s), 1):
            c("    %d:  %s := S%d_TNanV;" % (k, n, s))
        c("    END_CASE;\n    S%d_TNanSet := 0;\nEND_IF;" % s)
    # a set value that is not a number (a field bus or OPC UA client can write one; REST and the page cannot) keeps
    # its last number and raises the alarm: nothing downstream may compute with it (found in another build: a NaN
    # spread or stopped the controller). Strict comparisons only: on PLCnext a NaN makes >= and <= TRUE (they are
    # NOT < and NOT >), while > and < are FALSE (proven on the virtual controller); +-infinity fails as well
    c("(* ---- parameters: no number (NaN, +-infinity, beyond 1.1E12) is refused, the last number stays; in the first")
    c("   call after a start the last number is the configured one (a value spoiled before a warm start gets that) ---- *)")
    c("IF NOT GD_INIT THEN")
    for st in stations:
        for n in SETV(st["id"]):
            c("    %s_ok := %s;" % (n, GINIT[n]))
    c("    GD_INIT := TRUE;\nEND_IF;")
    for st in stations:
        s = st["id"]
        for n in SETV(s):
            c("IF (%s > -1.1E12) AND (%s < 1.1E12) THEN\n    %s_ok := %s;\nELSE\n    %s := %s_ok;\n    S%d_NanT := 60.0;\nEND_IF;"
              % (n, n, n, n, n, n, s))
    c("FOR iSub := 1 TO NSUB DO")
    c("""    (* model clock *)
    zClkSet := CLK_SET;
    IF (zClkSet > -0.5) AND (zClkSet < 86400.0) THEN     (* not ">= 0": a NaN passes that; out of the day: refused *)
        CLKS := TO_DINT(zClkSet);
        zFrac := 0.0;
        CLK_SET := -1.0;
    ELSIF zClkSet <> -1.0 THEN
        CLK_SET := -1.0;                                    (* no number, or out of the day *)
    END_IF;
    DayPulse := FALSE;
    zFrac := zFrac + DTS;
    WHILE zFrac >= 1.0 DO
        zFrac := zFrac - 1.0;
        CLKS := CLKS + 1;
        MT := MT + 1;
    END_WHILE;
    IF CLKS >= 86400 THEN
        CLKS := CLKS - 86400;
        DAYNO := DAYNO + 1;
        DayPulse := TRUE;
    END_IF;
    CLK := TO_REAL(CLKS) + zFrac;
""")
    ind = "    "
    for st in stations:
        s = st["id"]
        ds = st.get("downstream") or 0
        # the fixed values of every block of the station first, before any call: a call reads the page copy of
        # another block's pin (the station reads each pump's Vsd), and one client write must not reach that call
        c(ind + "(* ---- %s: fixed configuration values, before any call that reads them ---- *)" % st["name"])
        for key, typ, pre in INST:
            for name, e in FIXED(st, key).items():
                c(ind + "%s := %s;" % (var(s, key, name), e))
        for key, typ, pre in INST:
            b = binds(s, key)
            c(ind + "(* ---- %s: %s ---- *)" % (st["name"], typ))
            if key == "S":
                if ds:
                    c(ind + "IF S%d_LINK THEN\n        S%d_DsHigh := (TO_INT(S%dT_R6) MOD 2) = 1;\n        S%d_DsAge := S%dT_Age;\n    ELSE\n        S%d_DsAge := S%d_DsAge + DTS;\n    END_IF;" % (s, s, ds, s, ds, s, s))
            if key == "T":
                c(ind + "S%d_PW := TO_REAL(S%d_NRun);" % (s, s))
                for p in (1, 2, 3):
                    c(ind + "IF S%dP%d_Fault THEN\n        S%d_PW := S%d_PW + 10.0;\n    END_IF;" % (s, p, s, s))
                c(ind + "S%d_AW := 0.0;" % s)
                for bit, cond in enumerate(["S%dLT_AlmHH", "S%d_AlmOvf", "S%d_AlmHiFloat", "S%d_AlmNoPump", "S%d_AlmLt",
                                            "S%d_AlmMains", "S%d_AlmStorm", "S%d_AlmHold"]):
                    c(ind + "IF %s THEN\n        S%d_AW := S%d_AW + %d.0;\n    END_IF;" % (cond % s, s, s, 2 ** bit))
                c(ind + "S%d_AW := S%d_AW + 256.0 * TO_REAL(LIMIT(0, S%d_AP, 9));   (* above the bits: the highest active alarm priority (a client may write it) *)" % (s, s, s))
            for name, e in b.items():                    # a guarded set value in a binding: its checked copy
                e = re.sub(r"\b(S\d\w+)\b", lambda m: m.group(1) + ("_ok" if m.group(1) in SVALL else
                                                                       "_c" if m.group(1) in SGALL else ""), e)
                c(ind + "%s := %s;" % (var(s, key, name), e))
            args, back = [], []
            sv = set(SETV(s))
            for sec, name, ty, dflt in P[typ]:
                if sec == "VAR_OUTPUT":
                    continue
                if name == "TS":
                    args.append("TS := DTS")
                elif ty.startswith("STRING"):
                    args.append("%s := 'm'" % name)
                elif var(s, key, name) in sv:
                    # a guarded set value: the block gets the checked copy, never the variable a client may write
                    # in the middle of the call; an in-out goes back only when the block changed it and no client
                    # wrote the variable meanwhile (that write is checked in the next call)
                    n = var(s, key, name)
                    args.append("%s := %s_ok" % (name, n))
                    if sec == "VAR_IN_OUT":
                        c(ind + "%s_in := %s_ok;" % (n, n))
                        back.append(ind + "IF (%s_ok <> %s_in) AND (%s = %s_in) THEN\n%s    %s := %s_ok;\n%sEND_IF;" % (n, n, n, n, ind, n, n, ind))
                else:
                    args.append("%s := %s" % (name, var(s, key, name)))
            lines, cur = [], ind + "fbS%d%s(" % (s, key)
            for i, a in enumerate(args):
                piece = a + (", " if i < len(args) - 1 else ");")
                if len(cur) + len(piece) > 112:
                    lines.append(cur.rstrip())
                    cur = ind + "    "
                cur += piece
            lines.append(cur)
            c("\n".join(lines))
            for x in back:
                c(x)
            for sec, name, ty, dflt in P[typ]:
                if sec == "VAR_OUTPUT" and var(s, key, name) in used:
                    c(ind + "%s := fbS%d%s.%s;" % (var(s, key, name), s, key, name))
            if key == "W":                               # a signal that is not a number is refused as a bad value
                c(ind + "S%d_FmNan := FALSE;" % s)
                for n, bad, extra in SIGV(s):          # read once into a copy, the copy checked and used
                    keep = ("\n%sELSE\n%s    %s := %s_c;" % (ind, ind, bad, n)) if bad.endswith("_ok") else ""
                    c(ind + "%s_c := %s;" % (n, n))
                    c(ind + "IF NOT ((%s_c > -1.1E12) AND (%s_c < 1.1E12)) THEN\n%s    %s_c := %s;\n%s    %s := %s_c;%s\n%s    S%d_NanT := 60.0;%s\n%sEND_IF;"
                      % (n, n, ind, n, bad, ind, n, n, ("\n" + ind + "    " + extra) if extra else "", ind, s, keep, ind))
                c(ind + "IF S%d_NanT > 0.0 THEN\n%s    S%d_NanT := S%d_NanT - DTS;\n%sEND_IF;\n%sS%d_AlmNan := S%d_NanT > 0.0;"
                  % (s, ind, s, s, ind, ind, s, s))
            if key == "T":                               # what the overview shows of the alarms: from the received word only
                c(ind + "S%d_OvAP := TO_INT(S%dT_R6) / 256;\n" % (s, s) + ind + "S%d_OvHold := (TO_INT(S%dT_R6) MOD 256) >= 128;" % (s, s))
    c("END_FOR;\n")
    c("(* ---- every output to its program variable (page, tests) ---- *)")
    for st in stations:
        s = st["id"]
        for key, typ, pre in INST:
            for sec, name, ty, dflt in P[typ]:
                if sec == "VAR_OUTPUT" and not ty.startswith("STRING"):
                    c("%s := fbS%d%s.%s;" % (var(s, key, name), s, key, name))
        c("S%dlvl := S%dLT_Pv;\nS%dflow := S%dW_Flow;" % (s, s, s, s))
    c("CLK_H := TO_INT(CLKS / 3600);\nCLK_M := TO_INT((CLKS MOD 3600) / 60);")

    # ---- alarm list ----
    c("\n(* ---- alarm list: a new alarm is unacknowledged and gets the model time; rows sorted by priority ---- *)")
    for n, s, p, kn, pr, cond in al:
        c("ALc[%d] := %s;" % (n, cond))
    c("""zAckAll := ACK_ALL;                  (* read once: a write inside the call waits for the next call *)
zAckRow := ACK_ROW;
IF (zAckRow >= 1) AND (zAckRow <= %d) THEN
    CASE zAckRow OF""" % NSLOT)
    for r in range(1, NSLOT + 1):
        c("        %d:\n            iA := SL%dN;" % (r, r))
    c("""    END_CASE;
    IF (iA >= 1) AND (iA <= %d) THEN
        ALu[iA] := FALSE;
    END_IF;
END_IF;
IF ACK_ROW = zAckRow THEN
    ACK_ROW := 0;
END_IF;
N_ALM := 0;
N_UNACK := 0;
N_P1 := 0;
IF AL_T0 < 0 THEN
    AL_T0 := MT;
END_IF;
FOR iA := 1 TO %d DO
    IF ALc[iA] AND NOT ALa[iA] THEN
        ALu[iA] := TRUE;
        ALt[iA] := CLKS;
    END_IF;
    (* for 360 s after a start an alarm kept from before stays on while its delays run up again (the longest,
       "no generator after 5 min", is 300 s; 60 s margin); it goes off when the 360 s are over and it is still off *)
    IF ALc[iA] OR (MT - AL_T0 >= 360) THEN
        ALa[iA] := ALc[iA];
    END_IF;
    IF zAckAll THEN
        ALu[iA] := FALSE;
    END_IF;
    IF ALa[iA] THEN
        N_ALM := N_ALM + 1;
        IF ALpr[iA] = 1 THEN
            N_P1 := N_P1 + 1;
        END_IF;
    END_IF;
    IF ALu[iA] THEN
        N_UNACK := N_UNACK + 1;
    END_IF;
END_FOR;""" % (NAL, NAL))
    if "OpAck" in have:
        c("IF zAckAll THEN")
        for st in stations:
            for p in (1, 2, 3):
                c("    S%dP%d_OpAck := TRUE;" % (st["id"], p))
        c("END_IF;")
    c("IF ACK_ALL = zAckAll THEN\n    ACK_ALL := FALSE;\nEND_IF;")
    for r in range(1, NSLOT + 1):
        c("SL%dN := 0;" % r)
    for st in stations:
        c("S%d_AP := 0;\nS%d_AU := FALSE;" % (st["id"], st["id"]))
    c("iK := 0;\nFOR iSub := 1 TO 3 DO\n    FOR iA := 1 TO %d DO\n        IF (ALpr[iA] = iSub) AND (ALa[iA] OR ALu[iA]) THEN" % NAL)
    c("            iK := iK + 1;\n            CASE iK OF")
    for r in range(1, NSLOT + 1):
        c("                %d:\n                    SL%dN := iA;" % (r, r))
    c("            END_CASE;")
    c("            CASE ALs[iA] OF")
    for st in stations:
        s = st["id"]
        c("                %d:\n                    IF ALa[iA] AND ((S%d_AP = 0) OR (iSub < S%d_AP)) THEN\n                        S%d_AP := iSub;\n                    END_IF;\n                    IF ALu[iA] THEN\n                        S%d_AU := TRUE;\n                    END_IF;" % (s, s, s, s, s))
    c("            END_CASE;\n        END_IF;\n    END_FOR;\nEND_FOR;")
    for r in range(1, NSLOT + 1):
        # the row's alarm number is a page variable: a client's write that lands inside the call between the list
        # above and this line could hold any number; outside 1..NAL the task stops (IndexOutOfRangeException)
        c("""iA := SL%dN;
IF (iA >= 1) AND (iA <= NAL_) THEN
    SL%dS := ALs[iA]; SL%dP := ALp[iA]; SL%dK := ALk[iA]; SL%dPR := ALpr[iA]; SL%dU := ALu[iA]; SL%dA := ALa[iA];
    SL%dH := TO_INT(ALt[iA] / 3600); SL%dM := TO_INT((ALt[iA] MOD 3600) / 60);
ELSE
    SL%dS := 0; SL%dP := 0; SL%dK := 0; SL%dPR := 0; SL%dU := FALSE; SL%dA := FALSE; SL%dH := 0; SL%dM := 0;
END_IF;""".replace("NAL_", str(NAL)) % ((r,) * 17))

    # ---- shared pump faceplate ----
    c("""
(* ---- pump faceplate, one for all pumps: the selected pump's values are copied to QP_*; a value the operator
   changed on the page (QP differs from the last copy) is written to the pump, otherwise QP follows the pump.
   FSEL is one variable of the controller: every browser shows the same pump. ---- *)
xLoad := zFsel <> FSEL_OLD;
IF xLoad THEN
    POP_LOCK := 1.0;
ELSIF POP_LOCK > 0.0 THEN
    POP_LOCK := POP_LOCK - 0.1;
END_IF;
xWr := NOT xLoad AND (POP_LOCK <= 0.0);
FSEL_S := 0;
FSEL_P := 0;
CASE zFsel OF""")
    for i, st in enumerate(stations):
        for p in (1, 2, 3):
            t = "S%dP%d" % (st["id"], p)
            c("    %d:\n        FSEL_S := %d;\n        FSEL_P := %d;" % (i * 3 + p, st["id"], p))
            b = binds(st["id"], "P%d" % p)
            for sec, name, ty, dflt in P["FB_PUMP"]:
                if name == "TS":
                    continue
                q, dv = "QP_%s" % name, "%s_%s" % (t, name)
                if name in EDIT and name not in b:
                    diff = "ABS(%s - QOP_%s) > 0.0001" % (q, name) if ty == "REAL" else "%s <> QOP_%s" % (q, name)
                    c("        IF xWr AND (%s) THEN\n            %s := %s;\n        ELSE\n            %s := %s;\n        END_IF;" % (diff, dv, q, q, dv))
                else:
                    c("        %s := %s;" % (q, dv))
    c("END_CASE;")
    for name in EDIT:
        c("QOP_%s := QP_%s;" % (name, name))
    c("FSEL_OLD := zFsel;\nIF ((zFsel < 0) OR (zFsel > %d)) AND (FSEL = zFsel) THEN\n    FSEL := 0;\nEND_IF;" % (len(stations) * 3))
    return "\n".join(V) + "\n", "\n".join(C) + "\n"


def fb_reads(code):
    """a page copy of a block's output (X := fbY.Z) read BEFORE its copy in the call is last call's value, and the
    page may have written it in between: such a read takes fbY.Z itself, the same number, out of reach of a client
    (a pump's Out written once from the page reached the model's contactor and the station's start gate;
    offline/outcheck.py, offline/midcheck.py M5)"""
    lines = code.split("\n")
    first, src = {}, {}
    for i, l in enumerate(lines):
        m = re.match(r"^\s*(\w+) := (fb\w+\.\w+);\s*(\(\*.*)?$", l)
        if m and m.group(1) not in first:
            first[m.group(1)], src[m.group(1)] = i, m.group(2)
    for i, l in enumerate(lines):
        if "(*" in l and ":=" not in l.split("(*")[0]:
            continue
        head, sep, rhs = l.partition(":=") if re.match(r"^\s*[\w.\[\]]+\s*:=", l) else ("", "", l)
        new = re.sub(r"\b(S\d\w*)\b", lambda m: src[m.group(1)] if m.group(1) in first and i < first[m.group(1)]
                     else m.group(1), rhs)
        lines[i] = head + sep + new
    return "\n".join(lines)


def main():
    cfg = json.load(open(os.path.join(HERE, "stations.json")))
    var, code = program(cfg)
    code = fb_reads(code)
    names = [m.group(1).upper() for m in re.finditer(r"^\s+(\w+)\s*:", var, re.M)]
    dup = sorted({n for n in names if names.count(n) > 1})
    clash = sorted(set(names) & ({"SEL", "LEN", "NEG", "RS", "DT", "T", "EN", "ENO", "IN", "OUT", "TIME", "DATE", PROGRAM}
                                | {x.upper() for x in LIBS + OWN}))
    if dup or clash:
        sys.exit("MAIN: names clash (the tool compares names without case): %s" % ", ".join(dup + clash))
    d = os.path.join(SRC, PROGRAM)
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "Variables.var"), "w").write(var)
    open(os.path.join(d, "Code.st"), "w").write(code)
    spec = {
        "name": NAME,
        "base": cfg.get("controller", {}).get("base", "VPLC2000X86-2026.0"),
        "pous": [{"name": p, "kind": "FunctionBlock"} for p in LIBS + OWN] + [{"name": PROGRAM, "kind": "Program"}],
        "tasks": [{"name": "Cyclic100", "interval_ms": CYCLE_MS, "instances": [{"name": INSTANCE, "program": PROGRAM}]}],
        "datalogger": [{"name": "Trend_S%d" % st["id"], "sampling_ms": 5000,
                        "variables": ["%s.S%dlvl" % (INSTANCE, st["id"]), "%s.S%dflow" % (INSTANCE, st["id"])]}
                       for st in cfg["stations"]],
        "target": {"ip": os.environ.get("PLC_HOST") or cfg.get("controller", {}).get("ip", "192.168.1.10")},
        "hmi_server": {"login": False, "rest": True},
    }
    if os.environ.get("OPCUA_VISIBILITY"):            # "all" only for the in-PLC pin test (pintest.py): block
        spec["opcua"] = {"visibility": os.environ["OPCUA_VISIBILITY"]}   # inputs over OPC UA; the example sets none
    if os.path.exists(os.path.join(HERE, "hmi.py")):
        spec["hmi"] = "hmi.py"
    json.dump(spec, open(os.path.join(HERE, "program.json"), "w"), indent=1)
    print("%s: %d station(s), %d alarm(s), MAIN %d lines of code, %d page variables"
          % (NAME, len(cfg["stations"]), len(alarms(cfg)), code.count("\n"), var.count("{ EHMI")))


if __name__ == "__main__":
    main()
