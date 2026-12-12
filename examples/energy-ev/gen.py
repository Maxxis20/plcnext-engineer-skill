#!/usr/bin/env python3
"""Energy management and EV charging for a PLCnext controller: reads chargers.json and site.json and writes the
program MAIN and program.json.

    python3 gen.py            # the site: every charger of chargers.json
    python3 gen.py --stage A  # the bench of stage A: the first three chargers only

The blocks in src/ are written by hand and are the same for every charger; this file writes only MAIN: one
FB_CAR (plant model) and one FB_CHARGER (the CHARGER type) per entry of chargers.json, the wiring into the load
management (FB_LM, arrays of 16), the main meter model and its check (FB_MCHK), the test monitor (FB_MON) and
the copies the page and the tests read. Adding a charger = one entry in chargers.json and python3 gen.py.

Naming (program instance M, every name flagged { EHMI }):
    CHxx_*   per charger: operator values, test inputs of its model, what the type gives out
    LM_*     load management        MC_*  main meter check      MON_*  test monitor
    BLD_*    building model         MT*   true main current (model)   MAIN*  main meter reading
Time-warp: WARP 1..120. Everything runs NSUB = (WARP + 4) / 5 times per 100 ms task cycle with TS = DTS (at most
0.5 model seconds per call); the load management runs once per model second (TICK), at every warp."""
import json, os, sys
import gen_b

HERE = os.path.dirname(os.path.abspath(__file__))
PROGRAM, INSTANCE = "MAIN", "M"
MAXCH = 16
ROT = {"L1L2L3": 1, "L2L3L1": 2, "L3L1L2": 3}
STAGE_A = "--stage" in sys.argv and sys.argv[sys.argv.index("--stage") + 1].upper() == "A"
NAME = "EEVA" if STAGE_A else "EEV"
PLC_IP = os.environ.get("PLC_HOST", "192.168.1.10")
BASE = os.environ.get("PXE_BASE", "VPLC2000X86-2026.0")

chargers = json.load(open(os.path.join(HERE, "chargers.json")))["chargers"]
if STAGE_A:
    chargers = chargers[:3]
site = json.load(open(os.path.join(HERE, "site.json")))
BROKER = os.environ.get("EEV_MQTT_HOST", "192.0.2.10")         # documentation address: set yours
G = site["grid"]
assert 1 <= len(chargers) <= MAXCH, "1..%d chargers" % MAXCH
N = len(chargers)

# per charger variables: (suffix, type, initial value or None, comment)
def ch_vars(c):
    return [
        # operator values
        ("EN", "BOOL", "TRUE", "in service"),
        ("CLS", "INT", str(c["class"]), "class 1 fleet .. 3 surplus / cheap only"),
        ("MAXA", "REAL", "%.1f" % c["max_a"], "charger maximum, A"),
        ("FSA", "REAL", "%.1f" % c["failsafe_a"], "failsafe current, A"),
        ("CAPOP", "REAL", "%.1f" % c["max_a"], "operator cap, A"),
        ("DEP", "DINT", "-1", "departure, model s (-1 unknown)"),
        # test inputs of the model
        ("PLUG", "BOOL", None, "model: car plugged"),
        ("PH", "INT", "3", "model: car phases 1 / 3"),
        ("CARPH", "INT", "1", "model: charger phase a single-phase car uses"),
        ("CARMAX", "REAL", "16.0", "model: car maximum current, A"),
        ("SOC0", "REAL", "20.0", "model: SOC at plug-in, %"),
        ("CUT", "BOOL", None, "model: comms cut"),
        ("FLT", "BOOL", None, "model: charger fault"),
        # out
        ("ST", "INT", None, "state 0..6"),
        ("OFFER", "REAL", None, "offered current, A"),
        ("ALLOC", "REAL", None, "allocation of the load management, A"),
        ("PAUSE", "BOOL", None, "paused by the load management"),
        ("CAP", "REAL", None, "own cap, A"),
        ("I", "REAL", None, "actual current per used phase, A"),
        ("G1", "REAL", None, "actual on grid L1, A"),
        ("G2", "REAL", None, "actual on grid L2, A"),
        ("G3", "REAL", None, "actual on grid L3, A"),
        ("REQ", "REAL", None, "car request, A"),
        ("SOC", "REAL", None, "SOC, %"),
        ("KWH", "REAL", None, "session kWh (register)"),
        ("EST", "REAL", None, "session kWh (own estimate)"),
        ("CHGS", "REAL", None, "s charged this session"),
        ("RUNS", "REAL", None, "s into this charging run"),
        ("PAUSES", "REAL", None, "s into this pause"),
        ("CHMIN", "REAL", None, "minutes charged in this episode"),
        ("NPAUSE", "INT", None, "pauses this session"),
        ("MINPS", "REAL", None, "shortest completed pause, s"),
        ("ARR", "DINT", None, "arrival, model s"),
        ("TPLUG", "DINT", None, "model s of the plug-in"),
        ("TCHG", "DINT", None, "model s of the first charging"),
        ("TMAX", "DINT", None, "model s the offer reached MaxA"),
        ("TLOST", "DINT", None, "model s comms declared lost"),
        ("TCUT", "DINT", "-1", "model s the comms cut was applied (test)"),
        ("LOG", "DINT", None, "sessions ended"),
        ("LKWH", "REAL", None, "last session kWh (register)"),
        ("LEST", "REAL", None, "last session kWh (estimate)"),
        ("PHK", "BOOL", None, "phases learnt"),
        ("SINGLE", "BOOL", None, "single-phase car"),
        ("NPH", "INT", None, "phases in use"),
        ("UP", "BOOL", None, "may step up"),
        ("TRAIL", "DINT", None, "last states, newest last"),
        ("ALC", "BOOL", None, "alarm: comms lost"),
        ("ALF", "BOOL", None, "alarm: fault"),
    ]


def decl(name, typ, init, comment, flags="EHMI"):
    s = "    %s : %s" % (name, typ)
    if init is not None:
        s += " := %s" % init
    if flags:
        s += " { %s }" % flags
    return s + ";" + ("  (* %s *)" % comment if comment else "")


XB = None


def main_vars():
    v = ["VAR"]
    v += [
        decl("WARP", "INT", "1", "time-warp 1..120"),
        decl("NSUB", "INT", "1", "calls per task cycle"),
        decl("DTS", "REAL", "0.1", "model s per call"),
        decl("iSub", "INT", None, None, None),
        decl("CLKS", "DINT", "0", "model clock, s since Monday 00:00 of week 0"),
        decl("CLKF", "REAL", "0.0", None, None),
        decl("CLK_SET", "DINT", "-1", "test: set the model clock, s (then back to -1)"),
        decl("TICK", "BOOL", None, None, None),
        decl("ISET", "REAL", "%.1f" % G["i_set"], "A per phase the main may carry"),
        decl("FUSE", "REAL", "%.1f" % G["fuse"], "main fuse, A"),
        decl("STATIC_A", "REAL", "%.1f" % G["static_a"], "EV budget per phase, main meter lost"),
        decl("IMB_MAX", "REAL", "%.1f" % G["imbalance_a"], "phase imbalance limit, A"),
        decl("STRAT", "INT", "0", "0 first-come, 1 earliest-departure-first"),
        decl("BLD_BASE", "REAL", "%.1f" % G["bench_building_a"], "model: building current per phase, A"),
        decl("BLD_STEP", "REAL", "0.0", "model: step on every phase, A (test)"),
        decl("T_STEP", "DINT", "-1", "model s the last step was applied"),
        decl("BLD_D1", "REAL", "0.0", "model: extra building current on L1, A (test)"),
        decl("BLD_D2", "REAL", "0.0", None),
        decl("BLD_D3", "REAL", "0.0", None),
        decl("BLD1", "REAL", None, "model: building L1, A"),
        decl("BLD2", "REAL", None, None),
        decl("BLD3", "REAL", None, None),
        decl("MT1", "REAL", None, "model: true main current L1, A"),
        decl("MT2", "REAL", None, None),
        decl("MT3", "REAL", None, None),
        decl("MAIN1", "REAL", None, "main meter reading L1, A"),
        decl("MAIN2", "REAL", None, None),
        decl("MAIN3", "REAL", None, None),
        decl("MAIN_UPD", "DINT", None, "main meter update counter"),
        decl("MAIN_FREEZE", "BOOL", None, "test: the meter stops updating"),
        decl("MAIN_BADST", "BOOL", None, "test: the meter reports bad status"),
        decl("MAIN_OFFS", "REAL", "0.0", "test: added to the readings, A"),
        decl("T_FREEZE", "DINT", "-1", "model s the freeze was applied"),
        decl("T_UNFRZ", "DINT", "-1", "model s the freeze was lifted"),
        decl("MC_OK", "BOOL", None, "main meter good: dynamic budget"),
        decl("MC_ALM", "BOOL", None, "alarm: main meter lost, static budget"),
        decl("MC_CAUSE", "INT", None, "1 stale, 2 status, 3 range"),
        decl("MC_TBAD", "DINT", None, "model s declared bad"),
        decl("MC_TOK", "DINT", None, "model s dynamic again"),
        decl("MC_GOODT", "REAL", None, "s of good readings"),
        decl("MON_ARM", "BOOL", None, "test: arm the monitor (rising edge)"),
        decl("MON_TOL", "REAL", "1.0", "test: a main above ISET + this counts as over, A"),
        decl("MON_ARMS", "DINT", None, None),
        decl("MON_MAXM", "REAL", None, "highest main since the arm, A"),
        decl("MON_OVERFUSE", "DINT", None, "calls above the fuse"),
        decl("MON_OVERS", "REAL", None, "s above ISet + 1 A"),
        decl("MON_TLAST", "DINT", None, "model s last above ISet + 1 A"),
        decl("MON_IMB", "REAL", None, "highest actual EV imbalance, A"),
        decl("MON_REVS", "INT", None, "reversals of the total offer"),
        decl("MON_MAXRUN", "REAL", None, "longest run above ISet + tol, s"),
        decl("OFFER_SUM", "REAL", None, "sum of the offers, A"),
        decl("EV_KW", "REAL", None, "EV power, kW"),
    ]
    for s in ["A1", "A2", "A3", "EV1", "EV2", "EV3", "R1", "R2", "R3", "H1", "H2", "H3", "P1", "P2", "P3", "IMB",
              "SLOTT", "REST"]:
        v.append(decl("LM_" + s, "REAL", None, None))
    for s in ["NCAND", "NPAUSED", "NCHG", "FIRST"]:
        v.append(decl("LM_" + s, "INT", None, None))
    for s in ["FORCED", "ROT", "IMBP", "VIOL"]:
        v.append(decl("LM_" + s, "DINT", None, None))
    for s in ["IMBALM", "EPISODE"]:
        v.append(decl("LM_" + s, "BOOL", None, None))
    if XB:
        v += XB.vars() + XB.hmi_vars()
    for c in chargers:
        v.append("    (* %s %s, %s *)" % (c["id"], c["name"], c["rotation"]))
        for suf, typ, init, com in ch_vars(c) + (XB.ch_vars() if XB else []):
            v.append(decl("%s_%s" % (c["id"], suf), typ, init, com))
    v += ["END_VAR", "", "VAR"]
    if XB:
        v += XB.instances()
    v += ["    LM : FB_LM;", "    MC : FB_MCHK;", "    MON : FB_MON;"]
    for c in chargers:
        v += ["    %s : FB_CHARGER;" % c["id"], "    CAR%s : FB_CAR;" % c["id"][2:]]
    for a, t in [("Cand", "BOOL"), ("Lost", "BOOL"), ("Cls", "INT"), ("Arr", "DINT"), ("Dep", "DINT"), ("Cap", "REAL"),
                 ("U1", "BOOL"), ("U2", "BOOL"), ("U3", "BOOL"), ("G1", "REAL"), ("G2", "REAL"), ("G3", "REAL"),
                 ("Off", "REAL"), ("RunS", "REAL"), ("PauseS", "REAL"), ("ChMin", "REAL"), ("Single", "BOOL"),
                 ("Fs", "REAL"), ("Alloc", "REAL"), ("Pause", "BOOL"), ("UpOK", "BOOL")]:
        v.append("    a%s : ARRAY[1..16] OF %s;" % (a, t))
    v += ["    xCutOld : ARRAY[1..16] OF BOOL;", "    xStepOld : REAL;", "    xFrzOld : BOOL;", "    xMtrT : REAL;",
          "END_VAR", ""]
    return "\n".join(v)


def grid_of(c, k):
    """the car model's charger phase k (1..3) on grid phase ..."""
    r = ROT[c["rotation"]]
    return (k - 1 + r - 1) % 3 + 1


def main_code():
    o = []
    w = o.append
    w("(* Generated by gen.py from chargers.json and site.json: do not edit, change the data or gen.py and generate")
    w("   again. %d charger(s). *)" % N)
    w("")
    w("(* ---- time base ---- *)")
    w("IF WARP < 1 THEN\n    WARP := 1;\nEND_IF;\nIF WARP > 120 THEN\n    WARP := 120;\nEND_IF;")
    w("NSUB := (WARP + 4) / 5;")
    w("DTS := 0.1 * TO_REAL(WARP) / TO_REAL(NSUB);")
    w("")
    if XB:
        XB.init(w)
    w("FOR iSub := 1 TO NSUB DO")
    w("    (* model clock; TICK once per model second: the load management's cycle *)")
    w("    IF CLK_SET >= 0 THEN\n        CLKS := CLK_SET;\n        CLKF := 0.0;\n        CLK_SET := -1;\n    END_IF;")
    w("    TICK := FALSE;")
    w("    CLKF := CLKF + DTS;")
    w("    IF CLKF >= 1.0 THEN\n        CLKF := CLKF - 1.0;\n        CLKS := CLKS + 1;\n        TICK := TRUE;\n    END_IF;")
    if XB:
        XB.clock(w)
    w("")
    w("    (* ---- plant model: building, cars, main ---- *)")
    w("    IF BLD_STEP <> xStepOld THEN\n        T_STEP := CLKS;\n        xStepOld := BLD_STEP;\n    END_IF;")
    w("    BLD1 := BLD_BASE + BLD_STEP + BLD_D1;\n    BLD2 := BLD_BASE + BLD_STEP + BLD_D2;\n    BLD3 := BLD_BASE + BLD_STEP + BLD_D3;")
    for i, c in enumerate(chargers, 1):
        x = c["id"]
        n = x[2:]
        w("    IF %s_CUT AND NOT xCutOld[%d] THEN\n        %s_TCUT := CLKS;\n    END_IF;\n    xCutOld[%d] := %s_CUT;" % (x, i, x, i, x))
        w("    CAR%s(Plug := %s_PLUG, Phases := %s_PH, CarPh := %s_CARPH, CarMaxA := %s_CARMAX, SocStart := %s_SOC0, Offer := %s.Offer,"
          % (n, x, x, x, x, x, x))
        w("        Enable := %s.Enable, CommsCut := %s_CUT, FailsafeA := %s_FSA, FaultSim := %s_FLT, TS := DTS);"
          % (x, x, x, x))
    ev = {}
    for p in (1, 2, 3):
        terms = []
        for c in chargers:
            for k in (1, 2, 3):
                if grid_of(c, k) == p:
                    terms.append("CAR%s.I%d" % (c["id"][2:], k))
        ev[p] = " + ".join(terms)
        if not XB:
            w("    MT%d := BLD%d + %s;" % (p, p, ev[p]))
    if XB:
        XB.site(w, ev)
    w("    (* the main meter: a new reading every second *)")
    w("    IF MAIN_FREEZE AND NOT xFrzOld THEN\n        T_FREEZE := CLKS;\n    END_IF;")
    w("    IF xFrzOld AND NOT MAIN_FREEZE THEN\n        T_UNFRZ := CLKS;\n    END_IF;\n    xFrzOld := MAIN_FREEZE;")
    w("    IF TICK AND NOT MAIN_FREEZE THEN")
    w("        MAIN1 := MT1 + MAIN_OFFS;\n        MAIN2 := MT2 + MAIN_OFFS;\n        MAIN3 := MT3 + MAIN_OFFS;")
    w("        MAIN_UPD := MAIN_UPD + 1;\n    END_IF;")
    w("    MC(M1 := MAIN1, M2 := MAIN2, M3 := MAIN3, Upd := MAIN_UPD, BadSt := MAIN_BADST, NowS := CLKS, TS := DTS);")
    if XB:
        XB.pre(w)
    w("")
    w("    (* ---- the chargers: one CHARGER type each ---- *)")
    for i, c in enumerate(chargers, 1):
        x = c["id"]
        n = x[2:]
        w("    %s(Plugged := CAR%s.Plugged, ReqA := CAR%s.ReqA, I1 := CAR%s.I1, I2 := CAR%s.I2, I3 := CAR%s.I3,"
          % (x, n, n, n, n, n))
        w("        EWh := CAR%s.EWh, Beat := CAR%s.Beat, FaultIn := CAR%s.Fault, Rot := %d, MaxA := %s_MAXA,"
          % (n, n, n, ROT[c["rotation"]], x))
        w("        Enabled := %s_EN, Alloc := aAlloc[%d], LmPause := aPause[%d], UpOK := aUpOK[%d], Episode := LM.Episode,"
          % (x, i, i, i))
        w("        EpReset := LM.EpReset, NowS := CLKS, TS := DTS);")
        w("    aCand[%d] := %s.Cand;\n    aLost[%d] := %s.Lost;\n    aCls[%d] := %s_CLS;\n    aArr[%d] := %s.ArrS;"
          % (i, x, i, x, i, x, i, x))
        cap = XB.cap(i, c) if XB else "MIN(%s_CAPOP, MIN(%s_MAXA, CAR%s.ReqA))" % (x, x, n)
        w("    aDep[%d] := %s_DEP;\n    aCap[%d] := %s;" % (i, x, i, cap))
        w("    aU1[%d] := %s.U1;\n    aU2[%d] := %s.U2;\n    aU3[%d] := %s.U3;" % (i, x, i, x, i, x))
        w("    aG1[%d] := %s.G1;\n    aG2[%d] := %s.G2;\n    aG3[%d] := %s.G3;" % (i, x, i, x, i, x))
        w("    aOff[%d] := %s.Offer;\n    aRunS[%d] := %s.RunS;\n    aPauseS[%d] := %s.PauseS;\n    aChMin[%d] := %s.ChMin;"
          % (i, x, i, x, i, x, i, x))
        w("    aSingle[%d] := %s.Single;\n    aFs[%d] := %s_FSA;" % (i, x, i, x))
    w("")
    w("    (* ---- load management, once per model second ---- *)")
    w("    LM(N := %d, ISet := ISET, M1 := MAIN1, M2 := MAIN2, M3 := MAIN3, MainOK := MC.OK, StaticA := STATIC_A," % N)
    w("        Strat := STRAT, ImbMax := IMB_MAX, Tick := TICK, Cand := aCand, Lost := aLost, Cls := aCls, Arr := aArr,")
    w("        Dep := aDep, Cap := aCap, U1 := aU1, U2 := aU2, U3 := aU3, G1 := aG1, G2 := aG2, G3 := aG3,")
    w("        Offer := aOff, RunS := aRunS, PauseS := aPauseS, ChMin := aChMin, Single := aSingle, Fs := aFs,")
    w("        Alloc := aAlloc, Pause := aPause, UpOK := aUpOK);")
    w("    OFFER_SUM := %s;" % " + ".join("%s.Offer" % c["id"] for c in chargers))
    w("    MON(Arm := MON_ARM, M1 := MT1, M2 := MT2, M3 := MT3, E1 := MT1 - BLD1, E2 := MT2 - BLD2, E3 := MT3 - BLD3,")
    w("        ISet := ISET, Fuse := FUSE, Tol := MON_TOL, OfferSum := OFFER_SUM, NowS := CLKS, TS := DTS);")
    if XB:
        XB.post(w)
    w("END_FOR;")
    w("")
    w("(* ---- copies for the page and the tests ---- *)")
    w("MC_OK := MC.OK;\nMC_ALM := MC.Alm;\nMC_CAUSE := MC.Cause;\nMC_TBAD := MC.TBadS;\nMC_TOK := MC.TOkS;\nMC_GOODT := MC.GoodT;")
    for s, pin in [("A1", "A1"), ("A2", "A2"), ("A3", "A3"), ("EV1", "EV1"), ("EV2", "EV2"), ("EV3", "EV3"),
                   ("R1", "R1"), ("R2", "R2"), ("R3", "R3"), ("H1", "H1"), ("H2", "H2"), ("H3", "H3"),
                   ("P1", "P1"), ("P2", "P2"), ("P3", "P3"), ("IMB", "Imb"), ("SLOTT", "SlotT"), ("REST", "ResT"),
                   ("NCAND", "NCand"), ("NPAUSED", "NPaused"), ("NCHG", "NChg"), ("FIRST", "First"),
                   ("FORCED", "Forced"), ("ROT", "Rotations"), ("IMBP", "ImbPauses"), ("VIOL", "ViolCls"),
                   ("IMBALM", "ImbAlm"), ("EPISODE", "Episode")]:
        w("LM_%s := LM.%s;" % (s, pin))
    w("MON_ARMS := MON.ArmS;\nMON_MAXM := MON.MaxM;\nMON_OVERFUSE := MON.OverFuse;\nMON_OVERS := MON.OverS;")
    w("MON_TLAST := MON.TLastOver;\nMON_IMB := MON.MaxImbAct;\nMON_REVS := MON.Revs;\nMON_MAXRUN := MON.MaxRunS;")
    w("EV_KW := (LM.EV1 + LM.EV2 + LM.EV3) * 0.23;")
    if XB:
        XB.copies(w)
        XB.hmi_code(w)
    for i, c in enumerate(chargers, 1):
        x = c["id"]
        n = x[2:]
        pairs = [("ST", "%s.State"), ("OFFER", "%s.Offer"), ("ALLOC", "aAlloc[%d]" % i), ("PAUSE", "aPause[%d]" % i),
                 ("CAP", "aCap[%d]" % i), ("I", "CAR" + n + ".IAct"), ("G1", "%s.G1"), ("G2", "%s.G2"), ("G3", "%s.G3"),
                 ("REQ", "CAR" + n + ".ReqA"), ("SOC", "CAR" + n + ".Soc"), ("KWH", "%s.SessKWh"), ("EST", "%s.EstKWh"),
                 ("CHGS", "%s.ChgS"), ("RUNS", "%s.RunS"), ("PAUSES", "%s.PauseS"), ("CHMIN", "%s.ChMin"),
                 ("NPAUSE", "%s.NPause"), ("MINPS", "%s.MinPauseS"), ("ARR", "%s.ArrS"), ("TPLUG", "%s.TPlugS"),
                 ("TCHG", "%s.TChgS"), ("TMAX", "%s.TMaxS"), ("TLOST", "%s.TLostS"), ("LOG", "%s.LogCnt"),
                 ("LKWH", "%s.LastKWh"), ("LEST", "%s.LastEstKWh"), ("PHK", "%s.PhKnown"), ("SINGLE", "%s.Single"),
                 ("NPH", "%s.NPh"), ("TRAIL", "%s.Trail"), ("UP", "aUpOK[%d]" % i), ("ALC", "%s.AlmComms"), ("ALF", "%s.AlmFault")]
        for suf, src in pairs:
            w("%s_%s := %s;" % (x, suf, src.replace("%s", x) if "%s" in src else src))
    return "\n".join(o) + "\n"


def write():
    d = os.path.join(HERE, "src", PROGRAM)
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, "Variables.var"), "w").write(main_vars())
    open(os.path.join(d, "Code.st"), "w").write(main_code())
    pous = ["FB_CAR", "FB_CHARGER", "FB_FILL", "FB_LM", "FB_MCHK", "FB_MON"]
    if XB:
        pous += XB.pous()
    prog = {
        "name": NAME,
        "base": BASE,
        "pous": [{"name": p, "kind": "FunctionBlock"} for p in pous] + [{"name": PROGRAM, "kind": "Program"}],
        "tasks": [{"name": "Cyclic100", "interval_ms": 100, "instances": [{"name": INSTANCE, "program": PROGRAM}]}],
        "target": {"ip": PLC_IP},
        "hmi_server": {"login": False, "rest": True},
    }
    if os.path.exists(os.path.join(HERE, "hmi.py")) and not STAGE_A:
        prog["hmi"] = "hmi.py"
    json.dump(prog, open(os.path.join(HERE, "program.json"), "w"), indent=1)
    print("%s: %d chargers, target %s, base %s" % (NAME, N, PLC_IP, BASE))


if not STAGE_A:
    XB = gen_b.B(chargers, site, decl, {"broker": BROKER})

if __name__ == "__main__":
    write()
