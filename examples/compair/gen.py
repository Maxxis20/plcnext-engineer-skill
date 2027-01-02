#!/usr/bin/env python3
"""Compressed air station for a PLCnext controller: reads compressors.json, station.json and halls.json and writes
the program MAIN and program.json.

    python3 gen.py [compressors file]        # default compressors.json; compressors-4.json adds a fourth machine
    python3 gen.py --table [compressors file]  # only print the selection table and the control-gap check

MAIN gets, per compressor of the data file, one control block (FB_COMP) and one machine model (FB_CSIM); one air
network model (FB_NET), the measurements (LibAnalog), the master control (FB_MASTER) with its pressure controller
(LibPid), the dryers (LibMotor) and their control (FB_TREAT), the zone, dryer and bypass valves (LibValve), leak
monitoring (FB_LEAK) and energy figures (FB_ENERGY); and a second copy of the plant on the same demand under a
plain pressure-band cascade (FB_CASC), to compare the energy. Adding a compressor = one entry in the data file and
python3 gen.py; the blocks are written by hand and are the same for every machine, this file only writes the
wiring between them.

Naming: every pin of every instance is a program variable <prefix>_<Pin> flagged { EHMI } (program instance M):
    C<id>_   compressor control      C<id>W_  its machine model       M_    master        PIC_  pressure controller
    N_       air network model       PT01_ PT02_ FT01_ DEW_ PH<h>_ DPF1_ DPF2_  measurements
    TR_      dryer control           D<d>_    dryer                   DV<d>_ BV_ ZV<h>_   valves
    LK_      leak monitoring         EN_      energy                  BN_ B<id>W_ B<id>_ BE_  the cascade baseline
A wired input is assigned from its source before every call; an input that is not wired is a free variable: a
set value from the data files that the page may change, or a test input.

Time-warp: WARP 1..600. Everything is called NSUB = (WARP + 4) / 5 times per 100 ms task cycle with TS = DTS (at
most 0.5 s of model time per call), so model and control see the same, finer time grid at every speed."""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROGRAM, INSTANCE, NAME = "MAIN", "M", "COMPAIR"
CYCLE_MS = 100
NSLOT = 8                                             # rows of the alarm list on the page
NB = 48                                               # buckets of the demand / supply chart (30 min each)
NTR = 20                                              # points of the pressure trail (one every 30 s)
LIBS = ["LibMotor", "LibValve", "LibAnalog", "LibPid", "LibTotal"]
OWN = ["FB_CSIM", "FB_NET", "FB_COMP", "FB_MASTER", "FB_CASC", "FB_TREAT", "FB_LEAK", "FB_ENERGY"]
MAXC, MAXH = 5, 4

# alarm kinds: (kind, priority 1 call-out / 2 / 3, text, operator action); the page draws one text per kind
KINDS = [
    ("allcomp", 1, "All compressors unavailable", "call out; check supply and the machines"),
    ("ilk", 1, "Production interlock: pressure below 550 kPa", "processes stopped; find the lost capacity"),
    ("low", 2, "Low pressure: 50 kPa below the set value", "check machines and demand"),
    ("high", 2, "High pressure: above 720 kPa", "check the unloading of the fixed machines"),
    ("notrim", 2, "Trim machine unavailable: fixed machines on the band", "bring the variable speed machine back"),
    ("pt01", 2, "Station pressure PT01 bad", "check the transmitter"),
    ("p2bad", 3, "Far-end pressure PT02 bad: set value back to 650 kPa", "check the transmitter"),
    ("mains", 2, "Mains failure", "none: staggered restart when the mains are back"),
    ("dew", 2, "Dew point above +10 degC", "check the dryers; wet-air halls isolate"),
    ("nodry", 2, "No dryer available", "repair a dryer; the bypass is a manual decision"),
    ("bypass", 2, "Dryer bypass open: undried air", "close it when a dryer is back"),
    ("leak", 3, "Leak rate above the 4-week median", "walk the halls: run the hall leak test"),
    ("spec", 3, "Specific power today above the target", "check unloaded running and the set value"),
    ("cfault", 2, "fault", "read the machine's own display, then reset"),
    ("ctempa", 2, "outlet temperature 105 degC: stopped", "check cooler and oil, then reset"),
    ("ctempw", 3, "outlet temperature 100 degC", "clean the cooler"),
    ("cwarn", 3, "warning from the machine", "read the machine's own display"),
    ("crefused", 3, "start refused: start budget of the hour spent", "none: starts when a start is free"),
    ("ccycling", 3, "excessive cycling: over 40 load cycles an hour", "receiver too small or band too narrow"),
    ("csvc", 3, "service overdue by 100 h", "plan the service, then service reset"),
    ("dfault", 2, "fault", "check the dryer, then reset"),
    ("hiso", 2, "isolated: wet air", "reopen when the dew point is back"),
    ("zvfault", 2, "zone valve fault", "check the valve, then reset"),
    ("falarm", 2, "differential pressure 60 kPa", "change the element"),
    ("fwarn", 3, "differential pressure 35 kPa", "plan the element change"),
    ("drain", 3, "condensate drain fault", "check the drain"),
]
DRAINS = ["wet receiver", "dryer D1", "dryer D2", "filter F1", "filter F2"]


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
        return "TRUE" if v else "FALSE"
    if typ in ("INT", "DINT"):
        return str(int(v))
    if typ == "REAL":
        s = repr(float(v))
        return s if "e" not in s else "%.9f" % float(v)
    raise ValueError(typ)


def zero(typ):
    return {"BOOL": "FALSE", "INT": "0", "DINT": "0", "REAL": "0.0"}.get(typ, "''")


def load(argv):
    f = next((a for a in argv if a.endswith(".json")), "compressors.json")
    comps = sorted(json.load(open(os.path.join(HERE, f)))["compressors"], key=lambda c: c["id"])
    st = json.load(open(os.path.join(HERE, "station.json")))
    halls = json.load(open(os.path.join(HERE, "halls.json")))["halls"]
    if len(comps) > MAXC or len(halls) > MAXH:
        sys.exit("at most %d compressors and %d halls" % (MAXC, MAXH))
    if sum(1 for c in comps if c["vsd"]) != 1:
        sys.exit("exactly one variable speed (trim) machine is needed")
    if sum(1 for c in comps if not c["vsd"]) > 4:
        sys.exit("at most four fixed machines")
    return comps, st, halls


def table(comps, st):
    """the selection table from the data: rows (machines, base, covers, up at, down at), and the control-gap check"""
    m = st["master"]
    trim = next(c for c in comps if c["vsd"])
    tmax, tmin = trim["q_per_pct"] * 100.0, trim["q_per_pct"] * trim["n_min"]
    fixed = [c for c in comps if not c["vsd"]]
    bases = {}
    for mask in range(2 ** len(fixed)):
        mem = [c for i, c in enumerate(fixed) if mask >> i & 1]
        b = sum(c["fad"] for c in mem)
        if b not in bases or len(mem) < len(bases[b]):
            bases[b] = mem
    # left out, as in FB_MASTER: a base that one with fewer machines matches within 10 l/s (C1+C4 against C2)
    bases = {b: mem for b, mem in bases.items()
             if not any(len(m2) < len(mem) and abs(b2 - b) < 10.0 for b2, m2 in bases.items())}
    rows, warn = [], []
    bs = sorted(bases)
    for n, b in enumerate(bs):
        up = b + tmax - m["up_margin"] if n < len(bs) - 1 else None
        dn = max(bs[n - 1] + tmax - m["down_margin"], b + tmin + 2.0) if n else None   # not below the own range
        rows.append(("+".join([c["tag"] for c in bases[b]] + [trim["tag"]]), b, b + tmin, b + tmax, up, dn))
        if n and b - bs[n - 1] > tmax - tmin:
            warn.append("control gap: base %.0f -> %.0f l/s is a step of %.1f, the trim span is only %.1f l/s"
                        % (bs[n - 1], b, b - bs[n - 1], tmax - tmin))
    return rows, warn


def print_table(comps, st):
    rows, warn = table(comps, st)
    print("| Row | Fixed base | Covers D | Up when D > | Down when D < |\n|---|---|---|---|---|")
    for name, b, lo, hi, up, dn in rows:
        print("| %s | %.0f | %.0f..%.0f | %s | %s |" % (name, b, lo, hi, "-" if up is None else "%.0f" % up,
                                                       "-" if dn is None else "%.0f" % dn))
    for w in warn:
        print("WARNING", w)
    if not warn:
        print("no control gap: every step between neighbouring bases is inside the trim span")
    return warn


def old_target():
    """the controller address of the program.json written last (a regenerate without PLC_HOST keeps it)"""
    try:
        return json.load(open(os.path.join(HERE, "program.json")))["target"]["ip"]
    except (OSError, KeyError, ValueError):
        return None


def build(comps, st, halls):
    """the instances in call order: [key, type, prefix, {pin: expression}, {pin: value}, quiet, [code lines before]]"""
    m, cp, dr, lk, en, mo, vo = (st[k] for k in ("master", "compressor", "dryers", "leak", "energy", "model", "volumes"))
    trim = next(c for c in comps if c["vsd"])
    ids = [c["id"] for c in comps]
    I = []

    def add(key, typ, bind=None, par=None, quiet=False, pre=None):
        I.append([key, typ, key, bind or {}, par or {}, quiet, pre or []])

    def netpar():
        p = {"V1": vo["v1"], "VMain": vo["v_main"], "PInit": mo["p_init"], "PipeDp": mo["pipe_dp"],
             "PipeQ": mo["pipe_q"], "LeakMain": mo["leak_main"], "Relief": mo["relief"], "DryQ": dr["q_nom"],
             "DpDry": dr["dp_dryer"], "DpFil": dr["dp_filter"], "DryKw": dr["power_kw"]}
        for h in halls:
            p.update({"HV%d" % h["id"]: h["volume"], "HShare%d" % h["id"]: h["share"], "HLeak%d" % h["id"]: h["leak"]})
        return p

    def simpar(c):
        p = {"Vsd": c["vsd"], "TStar": cp["star_delta"]}
        if c["vsd"]:
            p.update({"QPct": c["q_per_pct"], "NMin": c["n_min"], "PZero": c["p_zero"], "PPerLs": c["p_per_ls"]})
        else:
            p.update({"Fad": c["fad"], "PLoad": c["p_load"], "PUnl": c["p_unl"]})
        return p

    # --- plant model ---
    b = {"QIn": "SUM_Q", "Clk": "CLK", "WDay": "WDAY", "BvCmd": "BV_OpenCmd"}
    for h in halls:
        b["ZvCmd%d" % h["id"]] = "ZV%d_OpenCmd" % h["id"]
    for d in (1, 2):
        b["DryRun%d" % d] = "D%d_Out" % d
        b["DvCmd%d" % d] = "DV%d_OpenCmd" % d
    add("N", "FB_NET", b, netpar(), pre=["SUM_Q := %s;" % " + ".join("C%dW_Q" % i for i in ids)])
    for c in comps:
        i = c["id"]
        add("C%dW" % i, "FB_CSIM", {"Start": "C%d_StartCmd" % i, "LoadCmd": "C%d_LoadCmd" % i, "SpdSet": "C%d_SpdOut" % i,
                                    "Rst": "C%d_RstOut" % i, "PDis": "N_PDis", "Supply": "N_Supply"}, simpar(c))
    # --- measurements ---
    off = {"LimHH": 100000.0, "LimH": 100000.0, "LimL": -100000.0, "LimLL": -100000.0}
    add("PT01", "LibAnalog", {"Raw": "N_Pt01Ma"}, dict(off, EuLo=0.0, EuHi=1000.0, FiltT=1.0))
    add("PT02", "LibAnalog", {"Raw": "N_Pt02Ma"}, dict(off, EuLo=0.0, EuHi=1000.0, FiltT=1.0))
    add("FT01", "LibAnalog", {"Raw": "N_Ft01Ma"}, dict(off, EuLo=0.0, EuHi=500.0, FiltT=2.0))
    add("DEW", "LibAnalog", {"Raw": "N_DewMa"}, dict(off, EuLo=-20.0, EuHi=40.0, FiltT=2.0))
    for h in halls:
        add("PH%d" % h["id"], "LibAnalog", {"Raw": "N_HpMa%d" % h["id"]}, dict(off, EuLo=0.0, EuHi=1000.0, FiltT=1.0))
    for f in (1, 2):
        add("DPF%d" % f, "LibAnalog", {"Raw": "N_Dpf%dMa" % f},
            {"EuLo": 0.0, "EuHi": 100.0, "FiltT": 2.0, "LimHH": dr["dp_alarm"], "LimH": dr["dp_warn"], "LimL": -2.0,
             "LimLL": -3.0, "Hyst": 1.0, "DlyHL": 5.0, "DlyHHLL": 5.0})
    # --- master and pressure controller ---
    b = {"Pv": "PT01_Pv", "PvBad": "PT01_Bad", "P2": "PT02_Pv", "P2Bad": "PT02_Bad", "Clk": "CLK", "WDay": "WDAY",
         "Holiday": "HOLIDAY", "Supply": "N_Supply", "PidOut": "PIC_Out", "TestSp": "LK_TestSp",
         "TrimSpd": "C%dW_Spd" % trim["id"]}
    p = {"NMin": trim["n_min"], "SpProd": m["sp_prod"], "SpNight": m["sp_night"], "Band": m["band"],
         "RampRate": m["ramp_kpa_min"], "PreMin": m["pre_min"], "ShiftStart": m["shift_start_h"] * 3600.0,
         "ShiftEnd": m["shift_end_h"] * 3600.0, "UpDly": m["up_delay"], "DnDly": m["down_delay"],
         "UpMargin": m["up_margin"], "DnMargin": m["down_margin"], "DemFilt": m["d_filter"], "VStore": vo["v1"],
         "SlopeFilt": m["antic_filter"], "TLead": m["antic_lead"], "NoDown": m["antic_no_down"],
         "LowStop": m["low_stop"], "LowStart": m["low_start"], "RotGap": m["rot_gap_h"], "RotEvery": m["rot_every_h"],
         "RemLo": m["rem_lo"], "RemHi": m["rem_hi"], "RemUp": m["rem_up"], "RemDn": m["rem_down"],
         "RemMin": m["rem_min"], "RemMax": m["rem_max"], "RemEvery": m["rem_every"], "PwrWait": m["pwr_wait"],
         "PwrStag": m["pwr_stagger"], "LowOfs": m["alm_low_ofs"], "LowDly": m["alm_low_delay"], "IlkP": m["ilk_p"],
         "IlkDly": m["ilk_delay"], "IlkRst": m["ilk_reset"], "HighP": m["alm_high"], "OpRemEn": True}
    for k, c in enumerate(comps, start=1):
        i = c["id"]
        b.update({"Avail%d" % k: "C%d_Avail" % i, "Run%d" % k: "C%d_Running" % i, "Loaded%d" % k: "C%d_Loaded" % i,
                  "LHrs%d" % k: "C%d_HrsLoad" % i, "SvcDue%d" % k: "C%d_SvcDue" % i})
        p.update({"Has%d" % k: True, "Vsd%d" % k: c["vsd"], "Grp%d" % k: c["group"],
                  "Fad%d" % k: c["q_per_pct"] * 100.0 if c["vsd"] else c["fad"]})
    add("M", "FB_MASTER", b, p)
    add("PIC", "LibPid", {"Pv": "PT01_Pv", "PvBad": "PT01_Bad", "SpExt": "M_Sp", "TrkOn": "M_TrkOn", "TrkVal": "M_TrkVal"},
        {"OpMode": 3, "OpSp": m["sp_prod"], "Kp": m["pi_kp"] * 10.0, "Ti": m["pi_ti"], "Dir": False, "PvLo": 0.0,
         "PvHi": 1000.0, "SpLo": 400.0, "SpHi": 800.0, "SpRate": 0.0, "OutLo": trim["n_min"], "OutHi": 100.0,
         "BadAct": 0, "DevLim": 0.0})
    # --- compressors ---
    for k, c in enumerate(comps, start=1):
        i = c["id"]
        add("C%d" % i, "FB_COMP",
            {"ReqRun": "M_ReqRun%d" % k, "ReqLoad": "M_ReqLoad%d" % k, "SpdReq": "PIC_Out", "Remote": "C%dW_Remote" % i,
             "Ready": "C%dW_Ready" % i, "RunFb": "C%dW_Running" % i, "LoadFb": "C%dW_Loaded" % i, "FltIn": "C%dW_Fault" % i,
             "WarnIn": "C%dW_Warn" % i, "SvcIn": "C%dW_SvcDue" % i, "Pwr": "C%dW_Pwr" % i, "TOut": "C%dW_TOut" % i,
             "SpdFb": "C%dW_Spd" % i, "Supply": "N_Supply", "DayPulse": "DayPulse"},
            {"Vsd": c["vsd"], "MaxStarts": c["max_starts"], "TStar": cp["star_delta"], "MinLoad": cp["min_load"],
             "MinUnl": cp["min_unload"], "MinRun": cp["min_run"], "MinStop": cp["min_stop"], "RunOn": cp["run_on"],
             "RunOnMax": cp["run_on_max"], "TWarn": cp["t_warn"], "TAlm": cp["t_alarm"], "CycMax": cp["cycles_max"],
             "SvcInt": c["service_h"], "SvcOver": cp["service_overdue_h"], "SetHrs": c.get("load_hours", 0.0),
             "OpMode": 2, "OpSpd": 50.0})
    # --- dryers, valves ---
    b = {"Dew": "DEW_Pv", "DewBad": "DEW_Bad", "Flow": "FT01_Pv", "PAvg": "EN_PAvg", "Dpf1": "DPF1_Pv", "Dpf2": "DPF2_Pv",
         "BvOpened": "BV_Opened OR BV_OpenCmd", "Supply": "N_Supply"}
    p = {"DewChg": dr["dew_change"], "DewChgDly": dr["dew_change_delay"], "DewAlm": dr["dew_alarm"],
         "DewAlmDly": dr["dew_alarm_delay"], "CoolT": dr["cool_down"], "DrainDly": dr["drain_delay"], "DryQ": dr["q_nom"],
         "DpFil": dr["dp_filter"], "HYear": en["hours_year"], "Price": en["price"]}
    for d in (1, 2):
        b.update({"Av%d" % d: "(D%d_Mode = 2) AND NOT D%d_Fault" % (d, d), "Run%d" % d: "D%d_Running" % d,
                  "DvOpened%d" % d: "DV%d_Opened" % d})
    for n in range(1, 6):
        b["Drain%d" % n] = "N_Drain%d" % n
    for h in halls:
        p.update({"IsoWet%d" % h["id"]: h["isolate_on_wet"], "IsoEn%d" % h["id"]: h["isolate_on_wet"]})
    add("TR", "FB_TREAT", b, p)
    for d in (1, 2):
        add("D%d" % d, "LibMotor", {"AutoCmd": "TR_Req%d" % d, "RunFb": "N_DryFb%d" % d, "OvlOk": "N_DryOk%d" % d,
                                 "PrcIlk1": "N_Supply"},     # a mains failure is no dryer fault: off, back by itself
            {"OpMode": 2, "MaxStarts": 0, "FbTime": 5.0, "FbLoss": 2.0})
        add("DV%d" % d, "LibValve", {"AutoCmd": "TR_DvReq%d" % d, "ZSO": "N_DvO%d" % d, "ZSC": "N_DvC%d" % d}, {"OpMode": 2})
    add("BV", "LibValve", {"AutoCmd": "TR_BvReq", "ZSO": "N_BvO", "ZSC": "N_BvC"}, {"OpMode": 2})
    for h in halls:
        i = h["id"]
        add("ZV%d" % i, "LibValve", {"AutoCmd": "TR_HallOk%d AND NOT LK_ZvClose%d" % (i, i), "ZSO": "N_ZSO%d" % i,
                                     "ZSC": "N_ZSC%d" % i}, {"OpMode": 2})
    # --- leak and energy ---
    b = {"Flow": "FT01_Pv", "FlowBad": "FT01_Bad", "P1": "PT01_Pv", "P2": "PT02_Pv", "DpDt": "M_DpDt", "Prod": "M_Prod",
         "ProdIn": "M_ProdIn", "Clk": "CLK", "WDay": "WDAY", "DayNo": "DAYNO", "DayPulse": "DayPulse"}
    p = {"PRef": lk["p_ref"], "AfterShift": lk["after_shift"], "StdLim": lk["std_limit"], "Win": lk["window"],
         "AlmFac": lk["alarm_factor"], "AlmAbs": lk["alarm_abs"], "TestWDay": lk["test_weekday"],
         "TestHour": lk["test_hour"], "TestPMin": lk["test_p_min"], "TestPAbort": lk["test_p_abort"],
         "TestHAbort": lk["test_hall_abort"], "TestSettle": lk["test_settle"], "TestLog": lk["test_log"],
         "TestDecay": lk["test_decay"], "VMain": vo["v_main"]}
    for h in halls:
        i = h["id"]
        b.update({"HP%d" % i: "PH%d_Pv" % i, "ZvOpened%d" % i: "ZV%d_Opened" % i, "ZvClosed%d" % i: "ZV%d_Closed" % i})
        p["HV%d" % i] = h["volume"]
    add("LK", "FB_LEAK", b, p)
    enp = {"Price": en["price"], "Target": en["target"], "HeatFrac": en["heat_fraction"], "HeatPrice": en["heat_price"]}
    add("EN", "FB_ENERGY", {"PwrComp": "SUM_PWR", "PwrUnl": "SUM_UNL", "PwrDry": "N_DryPwr", "Flow": "FT01_Pv",
                            "FlowBad": "FT01_Bad", "DayPulse": "DayPulse", "MonPulse": "MonPulse"}, enp,
        pre=["SUM_PWR := %s;" % " + ".join("C%dW_Pwr" % i for i in ids), "SUM_UNL := 0.0;"]
        + ["IF C%dW_Running AND NOT C%dW_Loaded THEN\n    SUM_UNL := SUM_UNL + C%dW_Pwr;\nEND_IF;" % (i, i, i) for i in ids])
    # --- the cascade baseline: a second plant on the same demand ---
    b = {"QIn": "BSUM_Q", "Clk": "CLK", "WDay": "WDAY"}
    for h in halls:
        b["DemIn%d" % h["id"]] = "N_Dem%d" % h["id"]
    add("BN", "FB_NET", b, dict(netpar(), DemExt=True, DryRun1=True, DvCmd2=False), quiet=True,
        pre=["BSUM_Q := %s;" % " + ".join("B%dW_Q" % i for i in ids)])
    for c in comps:
        i, ca = c["id"], c["cascade"]
        add("B%dW" % i, "FB_CSIM", {"Start": "B%d_Start" % i, "LoadCmd": "B%d_LoadCmd" % i, "SpdSet": "B%d_SpdSet" % i,
                                    "PDis": "BN_PDis"}, simpar(c), quiet=True)
        p = {"Vsd": c["vsd"], "RunOn": 600.0}
        if c["vsd"]:
            p.update({"PiSp": ca["pi"], "Kp": m["pi_kp"], "Ti": m["pi_ti"], "NMin": c["n_min"]})
        else:
            p.update({"PLoadAt": ca["load"], "PUnlAt": ca["unload"]})
        add("B%d" % i, "FB_CASC", {"P": "BN_P1", "RunFb": "B%dW_Running" % i}, p, quiet=True)
    add("BE", "FB_ENERGY", {"PwrComp": "BSUM_PWR", "PwrUnl": "BSUM_UNL", "PwrDry": "BN_DryPwr", "Flow": "BN_Q12",
                            "DayPulse": "DayPulse", "MonPulse": "MonPulse"}, enp,
        pre=["BSUM_PWR := %s;" % " + ".join("B%dW_Pwr" % i for i in ids), "BSUM_UNL := 0.0;"]
        + ["IF B%dW_Running AND NOT B%dW_Loaded THEN\n    BSUM_UNL := BSUM_UNL + B%dW_Pwr;\nEND_IF;" % (i, i, i) for i in ids])
    return I


# what stays visible of the quiet (baseline) instances
LOUD = {"BN": ["P1", "P2", "Q12", "QLeak", "PDis"], "B": ["Start", "LoadCmd", "SpdSet"],
        "BW": ["Running", "Loaded", "Pwr", "Q", "Spd"]}
# what an operator changes on the page and is therefore kept over a stop / warm start (VAR RETAIN)
RETAIN = {"FB_COMP": ["OpMode", "OpSpd"], "FB_MASTER": ["OpRemEn", "SpProd", "SpNight"],
          "FB_TREAT": ["IsoEn1", "IsoEn2", "IsoEn3", "IsoEn4"], "LibMotor": ["OpMode"], "LibValve": ["OpMode"]}
# compressor faceplate (one, shared): values the operator may change there; commands through FCMD
EDIT = ["OpSpd", "SetHrs"]
CMD = {1: "OpStart", 2: "OpStop", 3: "OpLoad", 4: "OpUnl", 5: "OpReset", 6: "OpSvcRst", 7: "OpHrsSet"}


def alarms(comps, halls):
    """[(n, unit, kind number, priority, condition)]; unit: 0 station, compressor id, 11 / 12 dryer, 20 + hall,
    31 / 32 filter, 41..45 drain"""
    kn = {k[0]: (i, k[1]) for i, k in enumerate(KINDS, start=1)}
    L = [("allcomp", 0, "M_AlmNoComp AND N_Supply"), ("ilk", 0, "M_Ilk"), ("low", 0, "M_AlmLow"), ("high", 0, "M_AlmHigh"),
         ("notrim", 0, "M_AlmNoTrim AND NOT M_AlmNoComp AND N_Supply"), ("pt01", 0, "PT01_Bad"), ("p2bad", 0, "M_AlmP2Bad"),
         ("mains", 0, "NOT N_Supply"), ("dew", 0, "TR_AlmDew"), ("nodry", 0, "TR_AlmNoDry"), ("bypass", 0, "TR_AlmByp"),
         ("leak", 0, "LK_AlmLeak"), ("spec", 0, "EN_SpecHigh AND M_Prod AND (CLKS > 43200)")]
    for c in comps:
        i = c["id"]
        L += [("cfault", i, "C%d_AlmFault" % i), ("ctempa", i, "C%d_AlmTempA" % i), ("ctempw", i, "C%d_AlmTempW" % i),
              ("cwarn", i, "C%d_AlmWarn" % i), ("crefused", i, "C%d_AlmRefused" % i), ("ccycling", i, "C%d_AlmCycling" % i),
              ("csvc", i, "C%d_AlmSvc" % i)]
    for d in (1, 2):
        L.append(("dfault", 10 + d, "D%d_Fault" % d))
    for h in halls:
        L += [("hiso", 20 + h["id"], "NOT TR_HallOk%d" % h["id"]), ("zvfault", 20 + h["id"], "ZV%d_Fault" % h["id"])]
    for f in (1, 2):
        L += [("falarm", 30 + f, "DPF%d_AlmHH" % f), ("fwarn", 30 + f, "DPF%d_AlmH AND NOT DPF%d_AlmHH" % (f, f))]
    for n in range(1, 6):
        L.append(("drain", 40 + n, "TR_AlmDrain%d" % n))
    return [(n, u, kn[k][0], kn[k][1], cond) for n, (k, u, cond) in enumerate(L, start=1)]


def program(comps, st, halls):
    V, C, R = [], [], []
    v, c = V.append, C.append
    I = build(comps, st, halls)
    P = {t: pins(t) for t in {x[1] for x in I}}
    al = alarms(comps, halls)
    NAL = len(al)
    units = sorted({a[1] for a in al})
    ids = [x["id"] for x in comps]
    trim = next(x for x in comps if x["vsd"])
    hol = st["master"].get("holidays", [])

    def loud(key, name):
        k = "BN" if key == "BN" else ("BW" if key.endswith("W") else "B")
        return name in LOUD.get(k, [])

    # ---- variables ----
    v("VAR")
    v("    (* --- time base --- *)")
    v("    WARP : INT := 1 { EHMI };  (* time-warp 1..600: model and every timer of the control run this much faster *)")
    v("    SRCID : STRING { EHMI };  (* the fingerprint of src the program was built from (pxproj.py writes it at build"
      " time; the tests' records name it) *)")
    v("    LIBID : STRING { EHMI };  (* the same of the library blocks src/Lib* *)")
    v("    NSUB : INT { EHMI };  (* calls of everything per task cycle *)")
    v("    DTS : REAL { EHMI };  (* model seconds per call, at most 0.5 *)")
    v("    CLK : REAL { EHMI };  (* model clock, s of the day *)")
    v("    CLKS : DINT { EHMI };  (* whole seconds of the day *)")
    v("    CLK_H : INT { EHMI };\n    CLK_M : INT { EHMI };")
    v("    CLK_SET : REAL := -1.0 { EHMI };  (* >= 0: set the clock to this many seconds of the day *)")
    v("    DAY_SET : DINT := -1 { EHMI };  (* >= 0: set the day number (day 0 is a Monday) *)")
    v("    DAYNO : DINT { EHMI };  (* model days since the start *)")
    v("    WDAY : INT { EHMI };  (* 0 = Monday .. 6 = Sunday *)")
    v("    HOLIDAY : BOOL { EHMI };  (* today is in the holiday calendar of the data file *)")
    v("    HOL_IN : BOOL { EHMI };  (* or a holiday by hand *)")
    v("    MT : DINT { EHMI };  (* model seconds since the start *)")
    v("    DayPulse : BOOL;\n    MonPulse : BOOL;\n    zFrac : REAL;\n    iSub : INT;\n    iA : INT;\n    iK : INT;\n    iB : INT;\n    xInit : BOOL;")
    v("    BL_ON : BOOL := TRUE { EHMI };  (* the cascade baseline plant runs beside the real one *)")
    v("    SUM_Q : REAL { EHMI };  (* all compressors: delivery, power, power of the unloaded ones *)\n    SUM_PWR : REAL { EHMI };\n    SUM_UNL : REAL { EHMI };")
    v("    BSUM_Q : REAL { EHMI };\n    BSUM_PWR : REAL { EHMI };\n    BSUM_UNL : REAL { EHMI };")
    v("    GAP : BOOL := %s { EHMI };  (* the generator found a control gap in the machine sizes *)" % lit("BOOL", bool(table(comps, st)[1])))
    v("    (* --- page --- *)")
    v("    BLINK : BOOL { EHMI };\n    BLINK_T : REAL;\n    ANIM : INT { EHMI };  (* flow marks, three phases *)\n    ANIM_T : REAL;")
    v("    FSEL : INT { EHMI };  (* compressor shown in the faceplate: its id, 0 = none *)")
    v("    FCMD : INT { EHMI };  (* faceplate command: 1 start, 2 stop, 3 load, 4 unload, 5 reset, 6 service reset, 7 hour preset, 10..12 mode out of service / local / auto *)")
    v("    FSEL_OLD : INT;\n    POP_LOCK : REAL;\n    xLoad : BOOL;\n    xWr : BOOL;")
    v("    ACK_ALL : BOOL { EHMI };\n    ACK_ROW : INT { EHMI };  (* acknowledge the alarm in this row of the list *)")
    v("    RST_ALL : BOOL { EHMI };  (* reset every device (dryers, valves, measurements) *)")
    v("    NA_ALL : INT { EHMI };\n    NA_UNACK : INT { EHMI };\n    NA_P1 : INT { EHMI };  (* active call-out alarms *)")
    v("    AP_ALL : INT { EHMI };  (* highest active alarm priority of the station (1 = call-out), 0 = none *)")
    for u in units:
        v("    UAP%d : INT { EHMI };  (* highest active alarm priority of unit %d, 0 = none (0 station, compressor id, 11 / 12 dryer, 21.. hall, 31 / 32 filter, 41.. drain) *)" % (u, u))
    v("    (* --- alarm list: %d alarms; arrays by alarm number --- *)" % NAL)
    for a, ty in (("ALc", "BOOL"), ("ALa", "BOOL"), ("ALu", "BOOL"), ("ALt", "DINT"), ("ALs", "INT"), ("ALk", "INT"), ("ALpr", "INT")):
        v("    %s : ARRAY[1..%d] OF %s;" % (a, NAL, ty))
    for r in range(1, NSLOT + 1):
        v("    SL%dN : INT { EHMI };  (* row %d: alarm number, 0 = empty; then unit, kind, priority, unacknowledged, active, time *)" % (r, r))
        for x, ty in (("S", "INT"), ("K", "INT"), ("PR", "INT"), ("U", "BOOL"), ("A", "BOOL"), ("H", "INT"), ("M", "INT")):
            v("    SL%d%s : %s { EHMI };" % (r, x, ty))
    v("    (* --- demand / supply chart of today: %d buckets of 30 min; DSD = mean station flow, DS<k> = mean delivery of\n       the machines stacked up to machine k (fixed machines first, the trim machine on top) --- *)" % NB)
    v("    DSB : INT { EHMI };  (* the bucket being filled, 1..%d *)\n    DSB_OLD : INT;\n    accT : REAL;\n    accD : REAL;" % NB)
    order = [x for x in comps if not x["vsd"]] + [trim]
    for k in range(1, len(order) + 1):
        v("    acc%d : REAL;" % k)
    for bk in range(1, NB + 1):
        v("    DSD%d : REAL { EHMI };" % bk)
        for k in range(1, len(order) + 1):
            v("    DS%d_%d : REAL { EHMI };" % (k, bk))
    v("    (* --- pressure trail: PT01 every 30 s, 1 = the newest --- *)\n    TRL_T : REAL;")
    for n in range(1, NTR + 1):
        v("    TRL%d : REAL := %s { EHMI };" % (n, lit("REAL", st["model"]["p_init"])))
    v("    (* --- trends --- *)")
    for n in ("tP1", "tSp", "tPred", "tFlow", "tPwr", "tDew", "tSel"):
        v("    %s : REAL { OutputPort };" % n)
    for key, typ, pre, b, par, quiet, prc in I:
        v("    (* --- %s: %s --- *)" % (key, typ))
        v("    fb%s : %s;" % (key, typ))
        for sec, name, ty, dflt in P[typ]:
            if name == "TS" or ty.startswith("STRING"):
                continue
            init = lit(ty, par[name]) if name in par else (dflt or zero(ty))
            note = "  (* = %s *)" % b[name] if name in b else ""
            keep = sec != "VAR_OUTPUT" and name in RETAIN.get(typ, []) and name not in b and not quiet
            flag = "" if (quiet and not loud(key, name)) else " { EHMI }"
            (R.append if keep else v)("    %s_%s : %s := %s%s;%s" % (pre, name, ty, init, flag, note))
        for name in list(b) + list(par):
            if name not in {x[1] for x in P[typ] if x[0] != "VAR_OUTPUT"}:
                sys.exit("%s: %s is not an input of %s" % (key, name, typ))
    v("    (* --- compressor faceplate: copies of the selected machine --- *)")
    for sec, name, ty, dflt in P["FB_COMP"]:
        if name == "TS":
            continue
        v("    QC_%s : %s { EHMI };" % (name, ty))
        if name in EDIT:
            v("    QOC_%s : %s;" % (name, ty))
    v("END_VAR")
    v("\nVAR RETAIN\n    (* kept over a stop / warm start: modes and the set values an operator changes *)")
    V.extend(R)
    v("END_VAR")

    # ---- code ----
    used = set(["PT01_Pv", "M_Sp", "M_PPred", "FT01_Pv", "EN_Pwr", "DEW_Pv", "N_Supply"])
    for key, typ, pre, b, par, quiet, prc in I:
        for e in list(b.values()) + prc:
            used.update(re.findall(r"\b[A-Z]\w*_\w+", e))
    for a in al:
        used.update(re.findall(r"\b[A-Z]\w*_\w+", a[4]))
    for x in comps:
        used.update(["C%dW_Spd" % x["id"], "C%d_Loaded" % x["id"]])

    c("(* Generated by gen.py from compressors.json, station.json and halls.json: do not edit, change the data files or")
    c("   gen.py and generate again. %d compressor(s), %d hall(s). *)" % (len(comps), len(halls)))
    c("SRCID := '';   (* build fingerprint: the sources, written by pxproj.py into the built project *)")
    c("LIBID := '';   (* build fingerprint: the library blocks *)")
    c("IF NOT xInit THEN\n    xInit := TRUE;")
    for n, u, kn, pr, cond in al:
        c("    ALs[%d] := %d; ALk[%d] := %d; ALpr[%d] := %d;" % (n, u, n, kn, n, pr))
    c("END_IF;")
    c("""
(* ---- time base ---- *)
IF WARP < 1 THEN
    WARP := 1;
END_IF;
IF WARP > 600 THEN
    WARP := 600;
END_IF;
NSUB := (WARP + 4) / 5;
IF NSUB < 1 THEN
    NSUB := 1;
END_IF;
DTS := %s * TO_REAL(WARP) / TO_REAL(NSUB);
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

    c("(* ---- faceplate command to the selected compressor ---- *)")
    c("IF FCMD <> 0 THEN\n    CASE FSEL OF")
    for x in comps:
        t = "C%d" % x["id"]
        c("        %d:" % x["id"])
        for code, pin in sorted(CMD.items()):
            c("            IF FCMD = %d THEN\n                %s_%s := TRUE;\n            END_IF;" % (code, t, pin))
        c("            IF (FCMD >= 10) AND (FCMD <= 12) THEN\n                %s_OpMode := FCMD - 10;\n            END_IF;" % t)
    c("    END_CASE;\n    FCMD := 0;\nEND_IF;")
    c("IF RST_ALL THEN")
    for key, typ, pre, b, par, quiet, prc in I:
        if typ in ("LibMotor", "LibValve", "LibAnalog", "LibPid") and not quiet:
            c("    %s_OpReset := TRUE;" % pre)
    c("    RST_ALL := FALSE;\nEND_IF;\n")

    c("FOR iSub := 1 TO NSUB DO")
    c("""    (* model clock *)
    IF CLK_SET >= 0.0 THEN
        CLKS := TO_DINT(CLK_SET);
        zFrac := 0.0;
        CLK_SET := -1.0;
    END_IF;
    IF DAY_SET >= 0 THEN
        DAYNO := DAY_SET;
        DAY_SET := -1;
    END_IF;
    DayPulse := FALSE;
    MonPulse := FALSE;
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
        MonPulse := (DAYNO MOD 30) = 0;
    END_IF;
    CLK := TO_REAL(CLKS) + zFrac;
    WDAY := TO_INT(DAYNO MOD 7);
    HOLIDAY := HOL_IN%s;
""" % "".join(" OR (DAYNO = %d)" % d for d in hol))
    ind = "    "
    base_open = False
    for key, typ, pre, b, par, quiet, prc in I:
        if quiet and not base_open and key == "BN":
            c(ind + "IF BL_ON THEN")
            base_open = True
        c(ind + "(* ---- %s: %s ---- *)" % (key, typ))
        for line in prc:
            c(ind + line.replace("\n", "\n" + ind))
        for name, e in b.items():
            c(ind + "%s_%s := %s;" % (pre, name, e))
        args = []
        for sec, name, ty, dflt in P[typ]:
            if sec == "VAR_OUTPUT":
                continue
            if name == "TS":
                args.append("TS := DTS")
            elif ty.startswith("STRING"):          # display only: its default, but set in every call
                args.append("%s := %s" % (name, dflt if dflt else "''"))
            else:
                args.append("%s := %s_%s" % (name, pre, name))
        lines, cur = [], ind + "fb%s(" % key
        for i, a in enumerate(args):
            piece = a + (", " if i < len(args) - 1 else ");")
            if len(cur) + len(piece) > 112:
                lines.append(cur.rstrip())
                cur = ind + "    "
            cur += piece
        lines.append(cur)
        c("\n".join(lines))
        for sec, name, ty, dflt in P[typ]:
            if sec == "VAR_OUTPUT" and "%s_%s" % (pre, name) in used:
                c(ind + "%s_%s := fb%s.%s;" % (pre, name, key, name))
        if key == "BE":
            c(ind + "END_IF;")
    # demand / supply buckets and the pressure trail, on the model clock
    c(ind + "(* ---- demand / supply chart and pressure trail ---- *)")
    c(ind + "IF DayPulse THEN")
    for bk in range(1, NB + 1):
        c(ind + "    DSD%d := 0.0;%s" % (bk, "".join(" DS%d_%d := 0.0;" % (k, bk) for k in range(1, len(order) + 1))))
    c(ind + "END_IF;")
    c(ind + "DSB := TO_INT(CLKS / 1800) + 1;\n" + ind + "IF DSB <> DSB_OLD THEN\n" + ind + "    accT := 0.0;\n" + ind + "    accD := 0.0;")
    for k in range(1, len(order) + 1):
        c(ind + "    acc%d := 0.0;" % k)
    c(ind + "    DSB_OLD := DSB;\n" + ind + "END_IF;")
    c(ind + "accT := accT + DTS;\n" + ind + "accD := accD + FT01_Pv * DTS;")
    for k, x in enumerate(order, start=1):
        q = "%s * C%dW_Spd" % (lit("REAL", x["q_per_pct"]), x["id"]) if x["vsd"] else lit("REAL", x["fad"])
        c(ind + "IF C%d_Loaded THEN\n" % x["id"] + ind + "    acc%d := acc%d + %s * DTS;\n" % (k, k, q) + ind + "END_IF;")
    c(ind + "CASE DSB OF")
    for bk in range(1, NB + 1):
        s = ind + "    %d:\n" % bk + ind + "        DSD%d := accD / accT;" % bk
        cum = []
        for k in range(1, len(order) + 1):
            cum.append("acc%d" % k)
            s += " DS%d_%d := (%s) / accT;" % (k, bk, " + ".join(cum))
        c(s)
    c(ind + "END_CASE;")
    c(ind + "TRL_T := TRL_T + DTS;\n" + ind + "IF TRL_T >= 30.0 THEN\n" + ind + "    TRL_T := 0.0;")
    for n in range(NTR, 1, -1):
        c(ind + "    TRL%d := TRL%d;" % (n, n - 1))
    c(ind + "    TRL1 := PT01_Pv;\n" + ind + "END_IF;")
    c("END_FOR;\n")
    c("(* ---- every output to its program variable (page, tests) ---- *)")
    for key, typ, pre, b, par, quiet, prc in I:
        for sec, name, ty, dflt in P[typ]:
            if sec == "VAR_OUTPUT" and not ty.startswith("STRING"):
                c("%s_%s := fb%s.%s;" % (pre, name, key, name))
    c("CLK_H := TO_INT(CLKS / 3600);\nCLK_M := TO_INT((CLKS MOD 3600) / 60);")
    c("tP1 := PT01_Pv;\ntSp := M_Sp;\ntPred := M_PPred;\ntFlow := FT01_Pv;\ntPwr := EN_Pwr;\ntDew := DEW_Pv;\ntSel := QC_Pwr;")

    # ---- alarm list ----
    c("\n(* ---- alarm list: a new alarm is unacknowledged and gets the model time; rows sorted by priority ---- *)")
    for n, u, kn, pr, cond in al:
        c("ALc[%d] := (%s) AND (MT >= 3);" % (n, cond))
    c("IF (ACK_ROW >= 1) AND (ACK_ROW <= %d) THEN\n    CASE ACK_ROW OF" % NSLOT)
    for r in range(1, NSLOT + 1):
        c("        %d:\n            iA := SL%dN;" % (r, r))
    c("""    END_CASE;
    IF (iA >= 1) AND (iA <= %d) THEN
        ALu[iA] := FALSE;
    END_IF;
END_IF;
ACK_ROW := 0;
NA_ALL := 0;
NA_UNACK := 0;
NA_P1 := 0;
FOR iA := 1 TO %d DO
    IF ALc[iA] AND NOT ALa[iA] THEN
        ALu[iA] := TRUE;
        ALt[iA] := CLKS;
    END_IF;
    ALa[iA] := ALc[iA];
    IF ACK_ALL THEN
        ALu[iA] := FALSE;
    END_IF;
    IF ALa[iA] THEN
        NA_ALL := NA_ALL + 1;
        IF ALpr[iA] = 1 THEN
            NA_P1 := NA_P1 + 1;
        END_IF;
    END_IF;
    IF ALu[iA] THEN
        NA_UNACK := NA_UNACK + 1;
    END_IF;
END_FOR;
ACK_ALL := FALSE;""" % (NAL, NAL))
    for r in range(1, NSLOT + 1):
        c("SL%dN := 0;" % r)
    c("AP_ALL := 0;")
    for u in units:
        c("UAP%d := 0;" % u)
    c("iK := 0;\nFOR iB := 1 TO 3 DO\n    FOR iA := 1 TO %d DO\n        IF (ALpr[iA] = iB) AND (ALa[iA] OR ALu[iA]) THEN" % NAL)
    c("            iK := iK + 1;\n            CASE iK OF")
    for r in range(1, NSLOT + 1):
        c("                %d:\n                    SL%dN := iA;" % (r, r))
    c("            END_CASE;\n        END_IF;")
    c("        IF (ALpr[iA] = iB) AND ALa[iA] THEN\n            IF AP_ALL = 0 THEN\n                AP_ALL := iB;\n            END_IF;\n            CASE ALs[iA] OF")
    for u in units:
        c("                %d:\n                    IF UAP%d = 0 THEN\n                        UAP%d := iB;\n                    END_IF;" % (u, u, u))
    c("            END_CASE;\n        END_IF;\n    END_FOR;\nEND_FOR;")
    for r in range(1, NSLOT + 1):
        c("""iA := SL%dN;
IF iA > 0 THEN
    SL%dS := ALs[iA]; SL%dK := ALk[iA]; SL%dPR := ALpr[iA]; SL%dU := ALu[iA]; SL%dA := ALa[iA];
    SL%dH := TO_INT(ALt[iA] / 3600); SL%dM := TO_INT((ALt[iA] MOD 3600) / 60);
ELSE
    SL%dS := 0; SL%dK := 0; SL%dPR := 0; SL%dU := FALSE; SL%dA := FALSE; SL%dH := 0; SL%dM := 0;
END_IF;""" % ((r,) * 15))

    # ---- shared compressor faceplate ----
    c("""
(* ---- compressor faceplate, one for all machines: the selected machine's values are copied to QC_*; a value the
   operator changed on the page (QC differs from the last copy) is written to the machine, otherwise QC follows
   the machine. FSEL is one variable of the controller: every browser shows the same machine. ---- *)
xLoad := FSEL <> FSEL_OLD;
IF xLoad THEN
    POP_LOCK := 1.0;
ELSIF POP_LOCK > 0.0 THEN
    POP_LOCK := POP_LOCK - 0.1;
END_IF;
xWr := NOT xLoad AND (POP_LOCK <= 0.0);
CASE FSEL OF""")
    for key, typ, pre, b, par, quiet, prc in I:
        if typ != "FB_COMP":
            continue
        c("    %d:" % int(key[1:]))
        for sec, name, ty, dflt in P["FB_COMP"]:
            if name == "TS":
                continue
            q, dv = "QC_%s" % name, "%s_%s" % (pre, name)
            if name in EDIT and name not in b:
                diff = "ABS(%s - QOC_%s) > 0.0001" % (q, name) if ty == "REAL" else "%s <> QOC_%s" % (q, name)
                c("        IF xWr AND (%s) THEN\n            %s := %s;\n        ELSE\n            %s := %s;\n        END_IF;" % (diff, dv, q, q, dv))
            else:
                c("        %s := %s;" % (q, dv))
    c("END_CASE;")
    for name in EDIT:
        c("QOC_%s := QC_%s;" % (name, name))
    c("FSEL_OLD := FSEL;\nIF (FSEL < 0) OR (FSEL > 9) THEN\n    FSEL := 0;\nEND_IF;")
    return "\n".join(V) + "\n", "\n".join(C) + "\n", NAL


def main():
    comps, st, halls = load(sys.argv[1:])
    warn = print_table(comps, st)
    if "--table" in sys.argv:
        return
    var, code, nal = program(comps, st, halls)
    names = [m.group(1).upper() for m in re.finditer(r"^\s+(\w+)\s*:", var, re.M)]
    dup = sorted({n for n in names if names.count(n) > 1})
    clash = sorted(set(names) & ({"SEL", "LEN", "NEG", "RS", "DT", "T", "EN", "ENO", "IN", "OUT", "TIME", "DATE", PROGRAM}
                                | {x.upper() for x in LIBS + OWN}))
    if dup or clash:
        sys.exit("MAIN: names clash (the tool compares names without case): %s" % ", ".join(dup + clash))
    d = os.path.join(HERE, "src", PROGRAM)
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "Variables.var"), "w").write(var)
    open(os.path.join(d, "Code.st"), "w").write(code)
    spec = {
        "name": NAME,
        "base": st.get("controller", {}).get("base", "VPLC2000X86-2026.0"),
        "pous": [{"name": p, "kind": "FunctionBlock"} for p in LIBS + OWN] + [{"name": PROGRAM, "kind": "Program"}],
        "tasks": [{"name": "Cyclic100", "interval_ms": CYCLE_MS, "instances": [{"name": INSTANCE, "program": PROGRAM}]}],
        "datalogger": [{"name": "Trend_P", "sampling_ms": 1000, "variables": ["%s.%s" % (INSTANCE, n) for n in ("tP1", "tSp", "tPred")]},
                       {"name": "Trend_S", "sampling_ms": 5000, "variables": ["%s.%s" % (INSTANCE, n) for n in ("tFlow", "tPwr", "tDew", "tSel")]}],
        "target": {"ip": os.environ.get("PLC_HOST") or st.get("controller", {}).get("ip") or old_target() or "192.168.1.10"},
        "hmi_server": {"login": False, "rest": True},
    }
    if os.path.exists(os.path.join(HERE, "hmi.py")):
        spec["hmi"] = "hmi.py"
    json.dump(spec, open(os.path.join(HERE, "program.json"), "w"), indent=1)
    print("%s: %d compressor(s), %d hall(s), %d alarm(s), MAIN %d lines of code, %d page variables%s"
          % (NAME, len(comps), len(halls), nal, code.count("\n"), var.count("{ EHMI"),
             "; CONTROL GAP, see above" if warn else ""))


if __name__ == "__main__":
    main()
