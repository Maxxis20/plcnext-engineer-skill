#!/usr/bin/env python3
"""Generate the program MAIN (src/MAIN/Variables.var, Code.st) and program.json from loops.json.

Per loop <T> (tag): a plant model <T>_M (FB_FOPDT), the controller <T>_C (LibPid, unchanged from the device
library) and its tuner <T>_T (LibTune), called in that order in every sub-step of the time-warp; page / test
variables <T>_*. The tuner touches the controller only through TrkOn / TrkVal and, on Apply / Undo, Kp / Ti / Td.

    python3 gen.py                 PLC_HOST=<address> sets program.json's target (else the last one is kept; first default 192.168.1.10)
"""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
CFG = json.load(open(os.path.join(HERE, "loops.json")))
LOOPS = CFG["loops"]
if os.environ.get("PIDTUNE_DT"):                   # test build of the dead-time rule: the dead-time loops too
    LOOPS = LOOPS + CFG["deadtime_loops"]
RESERVED = {"SEL", "MUX", "LIMIT", "MAX", "MIN", "MOVE", "LEN", "DT", "T", "EN", "ENO", "IN", "TIME", "DATE", "NEG", "RS"}


def f(x):
    s = repr(float(x))
    return s if "e" not in s else "%.6f" % x


# page and test variables per loop: (suffix, type, init, comment)
def loop_vars(lp):
    p, t, m = lp["pid"], lp["tune"], lp["model"]
    return [
        ("PV", "REAL", None, "PV, EU"),
        ("SP", "REAL", None, "set value in force, EU"),
        ("OUT", "REAL", None, "controller output, %"),
        ("ERR", "REAL", None, "error, % of span"),
        ("MODE", "INT", "1", "operator: 1 Man, 2 Auto, 3 Cas (Auto after the first cycle)"),
        ("OPSP", "REAL", f(p["sp"]), "operator: set value"),
        ("OPOUT", "REAL", f(m["uref"]), "operator: manual output"),
        ("RST", "BOOL", None, "operator: reset (pulse)"),
        ("ACK", "BOOL", None, "operator: acknowledge (pulse)"),
        ("KP", "REAL", f(p["kp"]), "tuning in force: gain, % per % of span"),
        ("TI", "REAL", f(p["ti"]), "integral time, s"),
        ("TD", "REAL", f(p["td"]), "derivative time, s"),
        ("TRK", "BOOL", None, "the controller tracks (the tuner drives)"),
        ("OLO", "REAL", f(p["out_lo"]), "controller: output limits, %"),
        ("OHI", "REAL", f(p["out_hi"]), ""),
        ("PVLO", "REAL", f(p["pv_lo"]), "controller: PV span, EU"),
        ("PVHI", "REAL", f(p["pv_hi"]), ""),
        ("DIR", "BOOL", "TRUE" if p["dir"] else None, "controller: direct (e = PV - SP)"),
        ("RULE", "INT", str(t["rule"]), "tuner: 1 calm PI, 2 fast PI, 3 PID"),
        ("CMD", "INT", None, "tuner: 1 start, 2 abort / close, 3 apply, 4 undo"),
        ("TMAX", "REAL", f(t["tmax"]), "tuner: time limit of a test, s"),
        ("D0", "REAL", f(t["d"]), "tuner: relay amplitude, %"),
        ("STEP", "INT", None, "tuner step: 0 Idle, 1 Check, 2 Settle, 3 Relay, 4 Result, 9 Aborted"),
        ("STEPT", "REAL", None, "s in the step"),
        ("RUNT", "REAL", None, "s since Start"),
        ("TUNE", "BOOL", None, "a test runs (the TUNE marker)"),
        ("CYC", "INT", None, "relay cycles"),
        ("GOOD", "INT", None, "measured cycles, 0..3"),
        ("PROG", "REAL", None, "progress, %"),
        ("SETT", "REAL", None, "s steady in Settle"),
        ("OUT0", "REAL", None, "mean output before the test, %"),
        ("DZ", "REAL", None, "relay amplitude used, %"),
        ("HZ", "REAL", None, "hysteresis used, % of span"),
        ("NOISE", "REAL", None, "noise measured, % of span"),
        ("HMIN", "REAL", None, "shortest half cycle, s"),
        ("KU", "REAL", None, "ultimate gain"),
        ("TU", "REAL", None, "ultimate period, s"),
        ("AMP", "REAL", None, "amplitude a, % of span"),
        ("PKP", "REAL", None, "proposal"),
        ("PTI", "REAL", None, ""),
        ("PTD", "REAL", None, ""),
        ("CHKP", "REAL", None, "change, %"),
        ("CHTI", "REAL", None, ""),
        ("CHTD", "REAL", None, ""),
        ("CLAMP", "BOOL", None, "proposal clamped"),
        ("DEAD", "REAL", None, "s from a relay switch to the turn of the PV"),
        ("NOTD", "BOOL", None, "PID rule: Td 0, the dead time is long"),
        ("VALID", "BOOL", None, "a result exists"),
        ("REASON", "INT", None, "abort reason"),
        ("REFUSED", "INT", None, "start refused, reason"),
        ("OKP", "REAL", None, "values before the last Apply"),
        ("OTI", "REAL", None, ""),
        ("OTD", "REAL", None, ""),
        ("HASOLD", "BOOL", None, "Undo possible"),
        ("TDATE", "DINT", None, "last result, YYYYMMDD"),
        ("TTIME", "INT", None, "last result, hhmm"),
        ("SWING", "REAL", None, "expected PV swing, +- % of span"),
        # test inputs (plant model and PV)
        ("PVBAD", "BOOL", None, "test: PV bad"),
        ("GAINF", "REAL", "1.0", "test: plant gain factor"),
        ("STUCK", "BOOL", None, "test: valve stuck"),
        ("NOISEA", "REAL", None, "test: PV noise, +- % of span"),
        ("SEEDSET", "DINT", None, "test: > 0 restarts the PV noise generator from this value (taken in one call, then 0)"),
        ("LOAD", "REAL", f(m["load"]), "test: plant load offset, % of span"),
        ("ILK", "BOOL", None, "test: output interlocked by another function"),
        # recorders for the tests (counted inside the controller, every sub-step)
        ("SEQ", "DINT", None, "rec: steps since the last start, as digits"),
        ("J0", "REAL", None, "rec: output change at the relay start, %"),
        ("JB", "REAL", None, "rec: first controller output after the hand-back minus Out0, %"),
        ("REC", "BOOL", None, "rec: reset the step-response recorder (pulse)"),
        ("RMAX", "REAL", None, "rec: highest PV since REC, % of span"),
        ("RMIN", "REAL", None, "rec: lowest PV since REC, % of span"),
        ("RT", "REAL", None, "rec: s since REC"),
        ("TOUT", "REAL", None, "rec: last time the PV was outside SP +- 0.5 % of span, s since REC"),
        ("TX", "REAL", None, "rec: first time the error was outside the PV guard since REC, s (0 none)"),
        ("TA", "REAL", None, "rec: time of the last abort since REC, s"),
        ("EMX", "REAL", None, "rec: largest error while the tuner drove, since REC, % of span"),
        ("EVN", "DINT", None, "rec: tuner events counted"),
        ("LEV", "INT", None, "rec: last tuner event"),
    ]


NTR = 120                                            # trend points (TuneTrend)
NLOG = 6                                             # event log lines
# panel values copied from the selected loop: (panel name, loop variable suffix, type)
PANEL = [("PV", "PV", "REAL"), ("SP", "SP", "REAL"), ("OUT", "OUT", "REAL"), ("MODE", "MODE", "INT"),
         ("KP", "KP", "REAL"), ("TI", "TI", "REAL"), ("TD", "TD", "REAL"), ("TRK", "TRK", "BOOL"),
         ("RULE", "RULE", "INT"), ("STEP", "STEP", "INT"), ("STEPT", "STEPT", "REAL"), ("RUNT", "RUNT", "REAL"),
         ("TUNE", "TUNE", "BOOL"), ("CYC", "CYC", "INT"), ("GOOD", "GOOD", "INT"), ("PROG", "PROG", "REAL"),
         ("SETT", "SETT", "REAL"), ("OUT0", "OUT0", "REAL"), ("DZ", "DZ", "REAL"), ("HZ", "HZ", "REAL"),
         ("NOISE", "NOISE", "REAL"), ("KU", "KU", "REAL"), ("TU", "TU", "REAL"), ("AMP", "AMP", "REAL"),
         ("PKP", "PKP", "REAL"), ("PTI", "PTI", "REAL"), ("PTD", "PTD", "REAL"), ("CHKP", "CHKP", "REAL"),
         ("CHTI", "CHTI", "REAL"), ("CHTD", "CHTD", "REAL"), ("CLAMP", "CLAMP", "BOOL"), ("DEAD", "DEAD", "REAL"),
         ("NOTD", "NOTD", "BOOL"), ("VALID", "VALID", "BOOL"),
         ("REASON", "REASON", "INT"), ("REFUSED", "REFUSED", "INT"), ("OKP", "OKP", "REAL"), ("OTI", "OTI", "REAL"),
         ("OTD", "OTD", "REAL"), ("HASOLD", "HASOLD", "BOOL"), ("SWING", "SWING", "REAL"), ("D0", "D0", "REAL"),
         ("TMAX", "TMAX", "REAL")]


def qp(T):
    """prefix of loop T's pop-up copy: one copy per loop, so two browsers on the pop-ups of two loops each see
    their own (G16; a page is chosen per browser, a variable is shared by all)"""
    return "Q%s_" % T


def panel_vars():
    V = []
    for lp in LOOPS:
        Q = qp(lp["tag"])
        V.append("    (* ---- pop-up page of loop %s: %s* = its values, written back on a change ---- *)" % (lp["tag"], Q))
        for n, _, typ in PANEL:
            V.append("    %s%s : %s { EHMI };" % (Q, n, typ))
        V += ["    %sKP100 : INT { EHMI };            (* Kp x 100: page buttons step whole numbers only *)" % Q,
              "    %sTI1 : INT { EHMI };              (* Ti, s *)" % Q,
              "    %sTD1 : INT { EHMI };              (* Td, s *)" % Q,
              "    %sRULEW : INT { EHMI };            (* rule chosen on the page *)" % Q,
              "    z%sKP100 : INT;" % Q, "    z%sTI1 : INT;" % Q, "    z%sTD1 : INT;" % Q, "    z%sRULEW : INT;" % Q,
              "    %sCMD : INT { EHMI };              (* page: 1 start, 2 abort / close, 3 apply, 4 undo, 11 Man, 12 Auto *)" % Q,
              "    %sASK : BOOL { EHMI };             (* page: the start question is open (closes by itself after 60 s) *)" % Q,
              "    z%sASKT : REAL;" % Q,
              "    %sTAB : INT := 1 { EHMI };         (* page: tab of the pop-up (version 2) *)" % Q,
              "    %sDIR : BOOL { EHMI };" % Q, "    %sOLO : REAL { EHMI };" % Q, "    %sOHI : REAL { EHMI };" % Q,
              "    %sGUARD : REAL { EHMI };" % Q,
              "    %sTY : INT { EHMI };               (* last result: year, month, day, hour, minute *)" % Q,
              "    %sTMO : INT { EHMI };" % Q, "    %sTDY : INT { EHMI };" % Q, "    %sTHH : INT { EHMI };" % Q,
              "    %sTMI : INT { EHMI };" % Q,
              "    %sTRN : INT { EHMI };              (* trend points *)" % Q,
              "    %sTRW : REAL { EHMI };             (* trend window, s *)" % Q]
        for i in range(1, NTR + 1):
            V.append("    %sE%d : REAL { EHMI };" % (Q, i))
        for i in range(1, NTR + 1):
            V.append("    %sU%d : REAL { EHMI };" % (Q, i))
    for i in range(1, NLOG + 1):
        V += ["    L%d_LP : INT { EHMI };             (* event log line %d: loop number, event, reason, date, time *)" % (i, i),
              "    L%d_EV : INT { EHMI };" % i, "    L%d_RS : INT { EHMI };" % i, "    L%d_MO : INT { EHMI };" % i,
              "    L%d_DY : INT { EHMI };" % i, "    L%d_HH : INT { EHMI };" % i, "    L%d_MI : INT { EHMI };" % i]
    return V


def panel_in():
    """write-back of what the operator changed on a loop's pop-up page, before the loops run"""
    C = ["(* ---- pop-up pages: what the operator changed goes to that page's loop ---- *)"]
    for lp in LOOPS:
        T, t, Q = lp["tag"], lp["tune"], qp(lp["tag"])
        # every page value is read once into zW: checked and used is the same number (a client's write in the
        # middle of the call waits for the next call); the command is cleared only if no new one came meanwhile
        C += ["zW := %sKP100;" % Q, "IF zW <> z%sKP100 THEN" % Q,
              "    %s_KP := LIMIT(%s, TO_REAL(zW) / 100.0, %s);" % (T, f(t["kp_min"]), f(t["kp_max"])),
              "END_IF;",
              "zW := %sTI1;" % Q, "IF zW <> z%sTI1 THEN" % Q,
              "    %s_TI := LIMIT(%s, TO_REAL(zW), %s);" % (T, f(t["ti_min"]), f(t["ti_max"])),
              "END_IF;",
              "zW := %sTD1;" % Q, "IF zW <> z%sTD1 THEN" % Q,
              "    %s_TD := LIMIT(0.0, TO_REAL(zW), %s);" % (T, f(t["ti_max"] / 4.0)),
              "END_IF;",
              "zW := %sRULEW;" % Q, "IF (zW <> z%sRULEW) AND (zW >= 1) AND (zW <= 3) THEN" % Q,
              "    %s_RULE := zW;" % T,
              "END_IF;",
              "zW := %sCMD;" % Q,
              "IF (zW >= 1) AND (zW <= 4) THEN",
              "    %s_CMD := zW;" % T,
              "ELSIF zW = 11 THEN",
              "    %s_MODE := 1;" % T,
              "ELSIF zW = 12 THEN",
              "    %s_MODE := 2;" % T,
              "END_IF;",
              "IF zW = 1 THEN", "    %sASK := FALSE;" % Q, "END_IF;", "IF %sCMD = zW THEN" % Q, "    %sCMD := 0;" % Q, "END_IF;",
              "IF %sASK THEN" % Q,
              "    z%sASKT := z%sASKT + %s;" % (Q, Q, f(CFG["task_ms"] / 1000.0)),
              "    IF z%sASKT > 60.0 THEN" % Q, "        %sASK := FALSE;" % Q, "    END_IF;",
              "ELSE", "    z%sASKT := 0.0;" % Q, "END_IF;", ""]
    return C


def log_code(T, k):
    """one event of loop k: the log moves down one line, the newest on top"""
    C = ["    IF %s_T.Event > 0 THEN" % T]
    for i in range(NLOG, 1, -1):
        for x in ("LP", "EV", "RS", "MO", "DY", "HH", "MI"):
            C.append("        L%d_%s := L%d_%s;" % (i, x, i - 1, x))
    C += ["        L1_LP := %d;" % k,
          "        L1_EV := %s_T.Event;" % T,
          "        L1_RS := %s_T.Reason + %s_T.Refused;" % (T, T),
          "        L1_MO := TO_INT((DATEN / 100) MOD 100);",
          "        L1_DY := TO_INT(DATEN MOD 100);",
          "        L1_HH := TIMEN / 100;",
          "        L1_MI := TIMEN MOD 100;",
          "    END_IF;"]
    return C


def panel_out():
    C = ["(* ---- pop-up pages: each loop's values into its own copy ---- *)"]
    for lp in LOOPS:
        T, t, Q = lp["tag"], lp["tune"], qp(lp["tag"])
        for n, src, _ in PANEL:
            C.append("%s%s := %s_%s;" % (Q, n, T, src))
        C += ["%sDIR := %s_DIR;" % (Q, T),
              "%sOLO := %s_OLO;" % (Q, T), "%sOHI := %s_OHI;" % (Q, T),
              "%sGUARD := %s;" % (Q, f(t["guard"])),
              "%sTRN := %s_TR.N;" % (Q, T), "%sTRW := %s_TR.Iv * 120.0;" % (Q, T)]
        for i in range(1, NTR + 1):
            C.append("%sE%d := %s_PE[%d];" % (Q, i, T, i))
        for i in range(1, NTR + 1):
            C.append("%sU%d := %s_PU[%d];" % (Q, i, T, i))
        C += ["%sTY := TO_INT(%s_TDATE / 10000);" % (Q, T), "%sTMO := TO_INT((%s_TDATE / 100) MOD 100);" % (Q, T),
              "%sTDY := TO_INT(%s_TDATE MOD 100);" % (Q, T),
              "%sTHH := %s_TTIME / 100;" % (Q, T), "%sTMI := %s_TTIME MOD 100;" % (Q, T),
              # in INT range before the conversion: the copy runs every cycle, also with a value written past the
              # pop-up (3E38; a NaN gives 0 in TO_INT, proven on the controller)
              "z%sKP100 := TO_INT(LIMIT(-32000.0, %sKP * 100.0, 32000.0));" % (Q, Q), "%sKP100 := z%sKP100;" % (Q, Q),
              "z%sTI1 := TO_INT(LIMIT(-32000.0, %sTI, 32000.0));" % (Q, Q), "%sTI1 := z%sTI1;" % (Q, Q),
              "z%sTD1 := TO_INT(LIMIT(-32000.0, %sTD, 32000.0));" % (Q, Q), "%sTD1 := z%sTD1;" % (Q, Q),
              "z%sRULEW := %sRULE;" % (Q, Q), "%sRULEW := z%sRULEW;" % (Q, Q), ""]
    return C


def old_ip():
    """the target of the last generated program.json: a run without PLC_HOST must not move the project elsewhere"""
    try:
        return json.load(open(os.path.join(HERE, "program.json")))["target"]["ip"]
    except (OSError, KeyError, ValueError):
        return "192.168.1.10"


def main():
    tags = [lp["tag"] for lp in LOOPS]
    assert len(set(t.upper() for t in tags)) == len(tags), "two loops with the same tag"
    assert not any(t.upper().startswith("Q") for t in tags), "a tag starting with Q: its variables could meet a pop-up copy"
    V, C = [], []
    V.append("VAR")
    V.append("    WARP : INT := 1 { EHMI };          (* time-warp 1..50: sub-steps of one task cycle per cycle *)")
    V.append("    NSUB : INT;")
    V.append("    zWarp : INT;                       (* WARP read once per call: checked and used is the same number *)")
    V.append("    zW : INT;                          (* a page value read once: checked and used is the same number *)")
    V.append("    DTS : REAL := 0.1;                (* model seconds per sub-step *)")
    V.append("    iSub : INT;")
    V.append("    CLKS : DINT { EHMI };             (* model clock, whole seconds *)")
    V.append("    CLKF : REAL;")
    V.append("    CLK : REAL { EHMI };              (* model clock, s (display) *)")
    V.append("    DATEN : DINT { EHMI };            (* YYYYMMDD of the controller clock *)")
    V.append("    TIMEN : INT { EHMI };             (* hhmm *)")
    V.append("    xInit : BOOL;")
    for lp in LOOPS:
        V.append("    z%s_SS : DINT;                    (* %s_SEEDSET read once per call *)" % (lp["tag"], lp["tag"]))
    V.append("    SRCID : STRING { EHMI };          (* the fingerprint of src the program was built from (pxproj.py writes it at build time; the records name it) *)")
    V.append("    LIBID : STRING { EHMI };          (* the same of the library blocks src/Lib* *)")
    for lp in LOOPS:
        T = lp["tag"]
        V.append("    (* ---- loop %s: %s ---- *)" % (T, lp["text"]))
        V.append("    %s_M : FB_FOPDT;" % T)
        V.append("    %s_C : LibPid;" % T)
        V.append("    %s_T : LibTune;" % T)
        V.append("    %s_TR : TuneTrend;" % T)
        V.append("    %s_PE : ARRAY[1..%d] OF REAL;      (* trend of the last test: error, output *)" % (T, NTR))
        V.append("    %s_PU : ARRAY[1..%d] OF REAL;" % (T, NTR))
        for suf, typ, init, com in loop_vars(lp):
            name = "%s_%s" % (T, suf)
            assert name.upper() not in RESERVED
            V.append("    %s : %s%s { EHMI };%s" % (name, typ, " := " + init if init else "",
                                                 "  (* %s *)" % com if com else ""))
        V.append("    %s_zStep : INT;" % T)
        V.append("    %s_zTrk : BOOL;" % T)
        V.append("    %s_zU : REAL;" % T)
        V.append("    %s_zP : REAL;" % T)
    V += panel_vars()
    V.append("END_VAR")
    V.append("VAR_EXTERNAL")
    V.append("    RTC : RTC_TYPE;                   (* controller clock (UTC), system variable: VAR_EXTERNAL, a plain VAR stays 0 *) (* ONLINE *)")
    V.append("END_VAR")
    names = [l.split(":")[0].strip().upper() for l in V if ":" in l and not l.strip().startswith("(*")]
    assert len(names) == len(set(names)), "duplicate declarations"

    C.append("(* Generated by gen.py from loops.json: do not edit, regenerate. *)")
    C.append("(* ONLINE *)")
    C.append("DATEN := TO_DINT(RTC.YEAR) * 10000 + TO_DINT(RTC.MONTH) * 100 + TO_DINT(RTC.DAY);")
    C.append("TIMEN := TO_INT(RTC.HOURS) * 100 + TO_INT(RTC.MINUTES);")
    C.append("(* END ONLINE *)")
    C.append("zWarp := WARP;")
    C.append("IF zWarp < 1 THEN zWarp := 1; WARP := 1; END_IF;")
    C.append("IF zWarp > 50 THEN zWarp := 50; WARP := 50; END_IF;")
    C.append("NSUB := zWarp;                      (* every sub-step is one task cycle of model time: the same result at any warp *)")
    C.append("DTS := %s;" % f(CFG["task_ms"] / 1000.0))
    C += panel_in()
    for lp in LOOPS:
        C.append("z%s_SS := %s_SEEDSET;" % (lp["tag"], lp["tag"]))
    C.append("FOR iSub := 1 TO NSUB DO")
    C.append("    CLKF := CLKF + DTS;")
    C.append("    IF CLKF >= 1.0 THEN")
    C.append("        CLKS := CLKS + TO_DINT(CLKF - 0.5);")
    C.append("        CLKF := CLKF - TO_REAL(TO_DINT(CLKF - 0.5));")
    C.append("    END_IF;")
    for lp in LOOPS:
        T, p, t, m = lp["tag"], lp["pid"], lp["tune"], lp["model"]
        span = p["pv_hi"] - p["pv_lo"]
        others = [o["tag"] for o in LOOPS if o["group"] == lp["group"] and o["tag"] != T]
        busy = " OR ".join("%s_T.Running" % o for o in others) or "FALSE"
        C.append("")
        C.append("    (* ---- loop %s ---- *)" % T)
        C.append("    %s_M(U := %s_C.Out, K := %s, Tau := %s, L := %s, Uref := %s, Load := %s_LOAD, GainF := %s_GAINF,"
                 % (T, T, f(m["K"]), f(m["tau"]), f(m["L"]), f(m["uref"]), T, T))
        C.append("        Stuck := %s_STUCK, NoiseA := %s_NOISEA, Seed := %d, SeedSet := SEL(iSub = 1, 0, z%s_SS), TS := DTS);"
                 % (T, T, m["seed"], T))
        C.append("    %s_PV := %s + %s_M.Y * %s;" % (T, f(p["pv_lo"]), T, f(span / 100.0)))
        C.append("    %s_T(Pv := %s_PV, PvBad := %s_PVBAD, Sp := %s_C.Sp, Out := %s_C.Out, Mode := %s_MODE,"
                 % (T, T, T, T, T, T))   # the mode the operator set in this cycle (the PID takes it in this call)
        C.append("        OutLo := %s_OLO, OutHi := %s_OHI, Dir := %s_DIR, PvLo := %s_PVLO, PvHi := %s_PVHI, Ilk := %s_ILK, GroupBusy := %s,"
                 % (T, T, T, T, T, T, busy))
        C.append("        D0 := %s_D0, H0 := %s, TMax := %s_TMAX, Guard := %s, KpMin := %s, KpMax := %s, TiMin := %s, TiMax := %s,"
                 % (T, f(t["h"]), T, f(t["guard"]), f(t["kp_min"]), f(t["kp_max"]), f(t["ti_min"]), f(t["ti_max"])))
        C.append("        DateNow := DATEN, TimeNow := TIMEN, TS := DTS,")
        C.append("        Kp := %s_KP, Ti := %s_TI, Td := %s_TD, Cmd := %s_CMD, Rule := %s_RULE, TSet := 30.0, Band := 2.0);"
                 % (T, T, T, T, T))
        C.append("    %s_zU := %s_C.Out;" % (T, T))
        C.append("    %s_C(Pv := %s_PV, PvBad := %s_PVBAD, TrkOn := %s_T.TrkOn, TrkVal := %s_T.TrkVal,"
                 % (T, T, T, T, T))
        C.append("        Kp := %s_KP, Ti := %s_TI, Td := %s_TD, Dir := %s_DIR, PvLo := %s_PVLO, PvHi := %s_PVHI,"
                 % (T, T, T, T, T, T))
        C.append("        SpLo := %s_PVLO, SpHi := %s_PVHI, SpRate := 0.0, OutLo := %s_OLO, OutHi := %s_OHI, BadAct := 0, TS := DTS,"
                 % (T, T, T, T))
        C.append("        OpMode := %s_MODE, OpSp := %s_OPSP, OpOut := %s_OPOUT, OpReset := %s_RST, OpAck := %s_ACK,"
                 % (T, T, T, T, T))
        # the pins this example does not use, set in every call (a client write would stay for good)
        C.append("        Sim := FALSE, SpExt := 0.0, SafeOut := 0.0, DevLim := 10.0, DevDly := 60.0);")
        C.append("    %s_TR(Clear := %s_T.Event = 1, Rec := %s_T.Running, E := (%s_PV - %s_C.Sp) / %s * 100.0, U := %s_C.Out, TS := DTS,"
                 % (T, T, T, T, T, f(span), T))
        C.append("        PE := %s_PE, PU := %s_PU, Iv0 := 1.0);" % (T, T))
        C += log_code(T, LOOPS.index(lp) + 1)
        C.append("    (* recorders *)")
        C.append("    %s_zP := (%s_PV - %s) / %s;" % (T, T, f(p["pv_lo"]), f(span / 100.0)))
        C.append("    IF %s_T.Event > 0 THEN" % T)
        C.append("        %s_EVN := %s_EVN + 1;" % (T, T))
        C.append("        %s_LEV := %s_T.Event;" % (T, T))
        C.append("    END_IF;")
        C.append("    IF %s_T.Event = 1 THEN" % T)
        C.append("        %s_SEQ := 1;" % T)
        C.append("    END_IF;")
        C.append("    IF (%s_T.Step <> %s_zStep) AND (%s_SEQ > 0) AND (%s_SEQ < 10000000) THEN" % (T, T, T, T))
        C.append("        %s_SEQ := %s_SEQ * 10 + TO_DINT(%s_T.Step);" % (T, T, T))
        C.append("    END_IF;")
        C.append("    IF (%s_zStep = 2) AND (%s_T.Step = 3) THEN" % (T, T))
        C.append("        %s_J0 := %s_C.Out - %s_zU;" % (T, T, T))
        C.append("    END_IF;")
        C.append("    IF %s_zTrk AND NOT %s_C.Trk THEN" % (T, T))
        C.append("        %s_JB := %s_C.Out - %s_T.Out0;" % (T, T, T))
        C.append("    END_IF;")
        C.append("    %s_zStep := %s_T.Step;" % (T, T))
        C.append("    %s_zTrk := %s_C.Trk;" % (T, T))
        C.append("    IF %s_REC THEN" % T)
        C.append("        %s_REC := FALSE;" % T)
        C.append("        %s_RMAX := %s_zP;" % (T, T))
        C.append("        %s_RMIN := %s_zP;" % (T, T))
        C.append("        %s_RT := 0.0;" % T)
        C.append("        %s_TOUT := 0.0;" % T)
        C.append("        %s_TX := 0.0;" % T)
        C.append("        %s_TA := 0.0;" % T)
        C.append("        %s_EMX := 0.0;" % T)
        C.append("    END_IF;")
        C.append("    %s_RT := %s_RT + DTS;" % (T, T))
        C.append("    %s_RMAX := MAX(%s_RMAX, %s_zP);" % (T, T, T))
        C.append("    %s_RMIN := MIN(%s_RMIN, %s_zP);" % (T, T, T))
        C.append("    IF ABS(%s_zP - (%s_C.Sp - %s) / %s) > 0.5 THEN" % (T, T, f(p["pv_lo"]), f(span / 100.0)))
        C.append("        %s_TOUT := %s_RT;" % (T, T))
        C.append("    END_IF;")
        C.append("    IF (%s_TX <= 0.0) AND (ABS(%s_C.Err) > %s) THEN" % (T, T, f(t["guard"])))
        C.append("        %s_TX := %s_RT;" % (T, T))
        C.append("    END_IF;")
        C.append("    IF %s_T.Event = 3 THEN" % T)
        C.append("        %s_TA := %s_RT;" % (T, T))
        C.append("    END_IF;")
        C.append("    IF %s_C.Trk THEN" % T)
        C.append("        %s_EMX := MAX(%s_EMX, ABS(%s_C.Err));" % (T, T, T))
        C.append("    END_IF;")
    C.append("END_FOR;")
    for lp in LOOPS:
        C.append("IF (z{t}_SS <> 0) AND ({t}_SEEDSET = z{t}_SS) THEN\n    {t}_SEEDSET := 0;               (* taken: cleared only if no client wrote another meanwhile *)\nEND_IF;".format(t=lp["tag"]))
    C.append("CLK := TO_REAL(CLKS) + CLKF;")
    C.append("")
    C.append("(* page values *)")
    for lp in LOOPS:
        T = lp["tag"]
        for suf, src in [("SP", "C.Sp"), ("OUT", "C.Out"), ("ERR", "C.Err"), ("TRK", "C.Trk"), ("STEP", "T.Step"),
                         ("STEPT", "T.StepT"), ("RUNT", "T.RunT"), ("TUNE", "T.Running"), ("CYC", "T.Cycle"),
                         ("GOOD", "T.Good"), ("PROG", "T.Progress"), ("SETT", "T.SetT"), ("OUT0", "T.Out0"),
                         ("DZ", "T.Dz"), ("HZ", "T.Hz"), ("NOISE", "T.Noise"), ("HMIN", "T.HalfMin"), ("KU", "T.Ku"),
                         ("TU", "T.Tu"), ("AMP", "T.Amp"), ("PKP", "T.PKp"), ("PTI", "T.PTi"), ("PTD", "T.PTd"),
                         ("CHKP", "T.ChKp"), ("CHTI", "T.ChTi"), ("CHTD", "T.ChTd"), ("CLAMP", "T.Clamp"), ("DEAD", "T.Dead"), ("NOTD", "T.NoTd"),
                         ("VALID", "T.Valid"), ("REASON", "T.Reason"), ("REFUSED", "T.Refused"), ("OKP", "T.OldKp"),
                         ("OTI", "T.OldTi"), ("OTD", "T.OldTd"), ("HASOLD", "T.HasOld"), ("TDATE", "T.TDate"),
                         ("TTIME", "T.TTime"), ("SWING", "T.Swing")]:
            C.append("%s_%s := %s_%s;" % (T, suf, T, src))
    C.append("")
    C += panel_out()
    C.append("")
    C.append("(* first cycle: every loop starts in Man at its working output, then goes to Auto without a jump *)")
    C.append("SRCID := '';   (* build fingerprint: the sources, written by pxproj.py into the built project *)")
    C.append("LIBID := '';   (* build fingerprint: the library blocks *)")
    C.append("IF NOT xInit THEN")
    C.append("    xInit := TRUE;")
    for lp in LOOPS:
        C.append("    %s_MODE := 2;" % lp["tag"])
    C.append("END_IF;")

    os.makedirs(os.path.join(HERE, "src", "MAIN"), exist_ok=True)
    open(os.path.join(HERE, "src", "MAIN", "Variables.var"), "w").write("\n".join(V) + "\n")
    open(os.path.join(HERE, "src", "MAIN", "Code.st"), "w").write("\n".join(C) + "\n")
    prog = {
        "name": "PIDTUNE",
        "base": os.environ.get("PIDTUNE_BASE", "VPLC2000X86-2026.0"),
        "pous": [{"name": n, "kind": "FunctionBlock"} for n in ("LibPid", "TuneCore", "LibTune", "TuneTrend", "FB_FOPDT")]
                + [{"name": "MAIN", "kind": "Program"}],
        "tasks": [{"name": "Cyclic100", "interval_ms": CFG["task_ms"], "instances": [{"name": "M", "program": "MAIN"}]}],
        "target": {"ip": os.environ.get("PLC_HOST") or old_ip()},
        "hmi": "hmi.py",
        "hmi_server": {"login": False, "rest": True},
    }
    if not os.path.exists(os.path.join(HERE, "hmi.py")):
        del prog["hmi"]
    json.dump(prog, open(os.path.join(HERE, "program.json"), "w"), indent=1)
    print("MAIN: %d declarations, %d lines; loops %s" % (len(V), len(C), ", ".join(tags)))


if __name__ == "__main__":
    main()
