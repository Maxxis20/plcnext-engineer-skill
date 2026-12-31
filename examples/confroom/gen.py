#!/usr/bin/env python3
"""Conference room floor for a PLCnext controller: generates the program FLOOR (one FB_ROOM + FB_ROOM_SIM instance
per entry of rooms.json, with that room's own variables and bindings), copies AHU01 from the skill's example with
the three connections to the floor, and writes program.json.

    python3 gen.py                  the whole floor, project CONFROOM
    python3 gen.py --only CR103     a floor of one room, project CONFONE (the room type tested alone first)

Adding a room = one entry in rooms.json, then gen.py and build / open / write. The room types (src/FB_ROOM,
src/FB_ROOM_SIM) are written by hand and are the same for every room."""
import json, os, re, shutil, sys

HERE = os.path.dirname(os.path.abspath(__file__))
AHU = os.path.join(HERE, "..", "ahu01")
AHU_POUS = ["FB_LAG", "FB_RAMP", "FB_PI", "FB_MOTOR", "FB_VALVE", "FB_DAMPER", "FB_AHU_PLANT", "FB_PROTECT"]

# per room: (suffix, type, FB_ROOM output) - values of the room, shown on the plan and in the pop-up
STAT = [("OCC", "BOOL", "OCC"), ("HOLD", "REAL", "HOLD_LEFT"), ("MODE", "INT", "MODE"), ("SPH", "REAL", "SP_H"),
        ("SPC", "REAL", "SP_C"), ("QMIN", "REAL", "Q_MIN"), ("HV", "REAL", "HV"), ("CV", "REAL", "CV"),
        ("VSP", "REAL", "VAV_SP"), ("COMF", "INT", "COMFORT"), ("ILK", "INT", "ILK"), ("FRC", "INT", "OVR_ACT"),
        ("OVRL", "REAL", "OVR_LEFT"), ("TFLT", "BOOL", "T_FLT"), ("TDEW", "REAL", "TDEW"), ("ROG", "BOOL", "ROGUE"),
        ("A_CND", "BOOL", "ALM_COND"), ("GRD", "BOOL", "COND_ON"), ("TBAD", "BOOL", "T_BAD"), ("FLW", "BOOL", "FLAT_W"),
        ("CBAD", "BOOL", "CO2_BAD"), ("HBAD", "BOOL", "RH_BAD"), ("A_CO2", "BOOL", "ALM_CO2"), ("A_T", "BOOL", "ALM_TEMP"),
        ("A_SEN", "BOOL", "ALM_SENSOR"), ("A_VAV", "BOOL", "ALM_VAV"), ("A_HV", "BOOL", "ALM_HV"),
        ("A_CV", "BOOL", "ALM_CV"), ("ALM", "BOOL", "ANY_ALM"), ("AST", "INT", "ALM_ST"), ("BOTH", "BOOL", "BOTH")]
# per room: inputs (the room's I/O): (suffix, type, binding key, FB_ROOM_SIM output)
INP = [("RT", "REAL", "T", "RT"), ("RH", "REAL", "RH", "RH"), ("CO2", "REAL", "CO2", "CO2"), ("PIR", "BOOL", "PIR", "PIR"),
       ("FLOW", "REAL", "Flow", "FLOW"), ("DMP", "REAL", "Damper", "DAMPER")]
# per room: operator set values and test inputs: (suffix, type, default key or value)
SETS = [("CO2_SP", "REAL", "air.CO2_SP"), ("CO2_LIM", "REAL", "air.CO2_Lim"), ("RH_LIM", "REAL", "air.RH_Lim"),
        ("H_OCC", "REAL", "setpoints.H_Occ"), ("C_OCC", "REAL", "setpoints.C_Occ"), ("H_STBY", "REAL", "setpoints.H_Stby"),
        ("C_STBY", "REAL", "setpoints.C_Stby"), ("H_UNOCC", "REAL", "setpoints.H_Unocc"),
        ("C_UNOCC", "REAL", "setpoints.C_Unocc"), ("OFS10", "INT", 0), ("OVR", "INT", 0),
        ("QMAX", "REAL", "room.q_max"), ("QOCC", "REAL", "room.q_occ"), ("QSTBY", "REAL", "room.q_stby"),
        ("QUNOCC", "REAL", "room.q_unocc"),
        ("HVM_EN", "BOOL", False), ("HVM", "REAL", 0.0), ("CVM_EN", "BOOL", False), ("CVM", "REAL", 0.0),
        ("PPL", "INT", 0), ("GAIN", "REAL", 0.0), ("RHADD", "REAL", 0.0), ("TBRK", "BOOL", False), ("VFAIL", "BOOL", False),
        ("CO2STK", "BOOL", False),
        ("TSB", "BOOL", False), ("CSB", "BOOL", False), ("HSB", "BOOL", False),   # test inputs: the source's status is bad
        ("FSB", "BOOL", False), ("DSB", "BOOL", False)]                           # the same for measured airflow and damper feedback


# operator values that survive a restart (and that sets.py saves and restores around a deploy)
KEEP = ["CO2_SP", "CO2_LIM", "RH_LIM", "H_OCC", "C_OCC", "H_STBY", "C_STBY", "H_UNOCC", "C_UNOCC", "OFS10", "OVR",
        "QMAX", "QOCC", "QSTBY", "QUNOCC", "HVM_EN", "HVM", "CVM_EN", "CVM"]
HN, HPER = 120, 15   # the pop-up's trend: samples kept per room, seconds between them (120 x 15 s = 30 min)
RETAIN = ""          # "{ Retain }" is not a pragma of this tool ("The pragma with the name 'RETAIN' cannot be found"): sets.py keeps them


def lit(typ, v):
    if typ == "BOOL":
        return "TRUE" if v else "FALSE"
    if typ == "INT":
        return str(int(v))
    return repr(float(v))


def load(only=None):
    cfg = json.load(open(os.path.join(HERE, "rooms.json")))
    if only:
        cfg["rooms"] = [r for r in cfg["rooms"] if r["name"] == only]
        if not cfg["rooms"]:
            sys.exit("no such room: " + only)
    return cfg


def default(cfg, room, key):
    if not isinstance(key, str):
        return key
    sec, k = key.split(".")
    return room[k] if sec == "room" else room.get(sec, {}).get(k, cfg["defaults"][sec][k])


def minutes(hhmm):
    return int(hhmm[:2]) * 60 + int(hhmm[3:])


DAYS = {"sun": 0, "mon": 1, "tue": 2, "wed": 3, "thu": 4, "fri": 5, "sat": 6}


def floor(cfg):
    rooms = cfg["rooms"]
    V, C = [], []                                    # declarations, code
    flowbad = {}                                     # per room: the expression that says its measured airflow is bad
    v, c = V.append, C.append
    feeds = sorted({b[4:] for r in rooms for b in {**cfg["defaults"]["bindings"], **r.get("bindings", {})}.values()
                    if b.startswith("ext:")})
    (span, win), = cfg["schedule"]["week"].items()   # one window, e.g. "mon-fri": [["07:00", "18:00", true]]
    d0, d1 = (DAYS[x] for x in span.split("-"))
    on, off = minutes(win[0][0]), minutes(win[0][1])
    hol = []
    for name, h in cfg["schedule"]["holidays"].items():
        a, b = (h, h) if not isinstance(h[0], list) else h
        hol.append((name, a[1] * 100 + a[2], b[1] * 100 + b[2]))

    v("VAR_EXTERNAL\n    RTC : RTC_TYPE;  (* controller clock (UTC), system variable *)\nEND_VAR\n\nVAR")
    v("    (* --- cycle, time lapse, clock --- *)")
    v("    TS : REAL := 0.1 { EHMI };  (* task cycle, s *)")
    v("    FF : REAL := 1.0 { EHMI };  (* time lapse of the rooms (control and model alike): 1 = real time *)")
    v("    TSW : REAL;")
    v("    UPTIME : REAL { EHMI };  (* seconds counted with TS: a test compares it with real time *)")
    v("    TZ_H : INT := %d { EHMI };  (* local standard time = UTC + TZ_H *)" % cfg.get("clock", {}).get("utc_offset_h", 2))
    v("    DST_EU : BOOL := %s { EHMI };  (* summer time by the European rule (last Sunday of March / October, 01:00 UTC) *)" % lit("BOOL", cfg.get("clock", {}).get("dst_eu", True)))
    v("    DST : BOOL { EHMI };  (* summer time now *)")
    v("    TCLK : BOOL { EHMI };  (* test clock: UTC date and time from TC_* instead of the controller's clock *)")
    for n in ("iMo", "iD", "iH", "iMi"):
        v("    %s : INT;" % n)
    for n in ("dY", "dEra", "dYoe", "dMp", "dDoy", "dDoe", "dDays", "dUtc", "dBase", "dOn", "dOff", "dLoc", "dMin", "dZ", "dM"):
        v("    %s : DINT;" % n)
    v("    CAL_MD : INT;")
    for n, d in (("TC_Y", 2026), ("TC_MO", 12), ("TC_D", 9), ("TC_H", 12), ("TC_MI", 0)):
        v("    %s : INT := %d { EHMI };" % (n, d))
    for n in ("CAL_Y", "CAL_MO", "CAL_D", "CLK_H", "CLK_M", "CLK_MIN", "DOW"):
        v("    %s : INT { EHMI };" % n)
    v("    iY : INT;")
    v("    (* --- building schedule --- *)")
    v("    SCH_ON : INT := %d { EHMI };  (* in use from, minutes of the day *)" % on)
    v("    SCH_OFF : INT := %d { EHMI };  (* until *)" % off)
    v("    WORKDAY : BOOL { EHMI };\n    HOLIDAY : BOOL { EHMI };")
    v("    SCHED_AUTO : BOOL { EHMI };  (* what the week and the holidays say *)")
    v("    SCH_OVR : INT { EHMI };  (* 0 auto, 1 in use, 2 closed *)")
    v("    SCHED : BOOL { EHMI };  (* building in use *)")
    v("    (* --- air handling unit --- *)")
    v("    AHU_LINK : BOOL := TRUE { EHMI };  (* supply air and duct pressure from AHU01; FALSE: the stand-ins below *)")
    v("    T_SUP_SIM : REAL := 19.0 { EHMI };\n    P_DUCT_SIM : REAL := 80.0 { EHMI };")
    v("    T_SUP_IN : REAL { InputPort };\n    P_DUCT_IN : REAL { InputPort };\n    AHU_RUN_IN : BOOL { InputPort };")
    v("    HB_IN : INT { InputPort };  (* AHU01's program counts this up every cycle: the link is alive while it moves *)")
    v("    LINK_D : REAL := 2.0 { EHMI };  (* no beat for this long: the values from AHU01 are bad, s *)")
    v("    AHU_BAD : BOOL { EHMI };  (* the link from AHU01 is dead *)\n    TSUP_BAD : BOOL { EHMI };\n    P_BAD : BOOL { EHMI };")
    v("    HB_HOLD : BOOL { EHMI };  (* test input: the floor sees no beat (as with AHU01's program stopped) *)\n    iHbOld : INT;\n    tHb : REAL;")
    v("    (* --- test stopwatch: cycles from a condition's own edge to its delayed effect, room %s (SW_SEL: 1 sensor fault\n       debounce, 2 sensor alarm, 3 airflow alarm, 4 rogue zone, 5 temperature alarm) --- *)" % cfg.get("test_room", "CR103"))
    v("    SW_SEL : INT { EHMI };\n    SW_ARM : BOOL { EHMI };\n    SW_N : DINT { EHMI };\n    SW_DONE : BOOL { EHMI };")
    v("    xSwA : BOOL;\n    xSwB : BOOL;\n    xSwAold : BOOL;\n    xSwRun : BOOL;\n    rSwB : REAL;")
    v("    BLDG_OUT : BOOL { OutputPort };\n    P_SP_OUT : REAL { OutputPort };\n    RST_EN_OUT : BOOL { OutputPort };")
    v("    T_SUP : REAL { EHMI };  (* supply air temperature for every room *)")
    v("    P_DUCT : REAL { EHMI };\n    AHU_RUN : BOOL { EHMI };")
    v("    AHU_REQ : BOOL { EHMI };  (* the schedule, or a room occupied outside it *)")
    v("    AFTER_H : BOOL { EHMI };  (* the AHU runs for a room occupied outside the schedule *)")
    v("    (* --- start / stop order of the floor (step chain) --- *)")
    v("    FSQ : INT { EHMI };  (* 0 closed, 1 AHU requested: waiting for the supply fan, 2 hold-off, 3 in operation, 4 run-on *)")
    v("    FSQ_T : REAL { EHMI };  (* time in the step, s *)")
    v("    FSQ_LEFT : REAL { EHMI };  (* time the step still waits, s (steps 2 and 4) *)")
    v("    FSQ_ALM : BOOL { EHMI };  (* the supply fan did not come in FSQ_SUP seconds *)")
    v("    FSQ_SUP : REAL := 300.0 { EHMI };\n    HOLDOFF : REAL := 300.0 { EHMI };  (* after the fan is proven, s *)")
    v("    RUNON : REAL := 900.0 { EHMI };  (* after the last room outside the schedule is left, s *)")
    v("    xNight : BOOL;\n    iFsqOld : INT;")
    v("    P_MIN : REAL := 30.0 { EHMI };  (* below this duct pressure no airflow alarm *)")
    v("    VAV_INH : BOOL { EHMI };")
    v("    (* --- duct pressure reset --- *)")
    v("    RST_EN : BOOL := TRUE { EHMI };\n    RST_ACT : BOOL { EHMI };")
    v("    P_RST : REAL := 80.0 { EHMI };  (* duct pressure set value for the AHU, Pa *)")
    v("    P_DEF : REAL := 80.0 { EHMI };\n    P_LO : REAL := 50.0 { EHMI };\n    P_HI : REAL := 150.0 { EHMI };")
    v("    RST_UP : REAL := 90.0 { EHMI };  (* most open damper above: raise *)\n    RST_DN : REAL := 70.0 { EHMI };  (* below: lower *)")
    v("    RST_T : REAL := 120.0 { EHMI };  (* one step every, s *)")
    v("    RST_UPS : REAL := 4.0 { EHMI };  (* step up, Pa (never more than 4) *)\n    RST_DNS : REAL := 2.0 { EHMI };  (* step down, Pa *)")
    v("    RST_CNT : REAL { EHMI };  (* time since the last step, s *)\n    RST_STEP : REAL { EHMI };  (* the last step, Pa *)")
    v("    RST_MAXSTEP : REAL { EHMI };  (* test monitor: the largest step seen *)")
    v("    DMP_REQ : REAL { EHMI };  (* most open damper of the rooms that count for the reset *)\n    N_ROGUE : INT { EHMI };\n    rP : REAL;")
    v("    P_REF : REAL := %s { EHMI };" % lit("REAL", cfg["damper_ref_pa"]))
    v("    (* --- shared model inputs, common parameters --- *)")
    v("    OT : REAL := %s { EHMI };  (* outdoor temperature of the room models *)" % lit("REAL", cfg["env"]["OT"]))
    v("    RH_BASE : REAL := %s { EHMI };" % lit("REAL", cfg["env"]["RH_Base"]))
    v("    CO2_OUT : REAL := %s { EHMI };" % lit("REAL", cfg["env"]["CO2_Out"]))
    v("    PIR_HOLD : REAL := 900.0 { EHMI };  (* occupancy off-delay, s *)")
    v("    KP : REAL := 20.0 { EHMI };\n    TI : REAL := 300.0 { EHMI };\n    HV_FAULTPOS : REAL := 30.0 { EHMI };")
    v("    CO2_ALM : REAL := 1200.0 { EHMI };\n    CO2_ALM_D : REAL := 600.0 { EHMI };\n    TEMP_ALM_D : REAL := 900.0 { EHMI };")
    v("    SEN_ALM_D : REAL := 30.0 { EHMI };\n    VAV_ALM_D : REAL := 300.0 { EHMI };\n    TEMP_HOLD : REAL := 3600.0 { EHMI };")
    v("    ROGUE_D : REAL := 1800.0 { EHMI };\n    T_BAD_D : REAL := 5.0 { EHMI };\n    OVR_TIME : REAL := 14400.0 { EHMI };")
    v("    FLAT_D : REAL := 28800.0 { EHMI };\n    COND_D : REAL := 60.0 { EHMI };\n    VLV_RATE : REAL := 2.0 { EHMI };")
    v("    T_CHW : REAL := 15.0 { EHMI };  (* chilled water flow temperature (a parameter: no such point on the bench) *)")
    v("    DEW_MARGIN : REAL := 2.0 { EHMI };")
    v("    ACK_CMD : BOOL { EHMI };\n    xAck : BOOL;\n    MON_RST : BOOL { EHMI };\n    xMon : BOOL;")
    v("    FEED_STALE : REAL := 60.0 { EHMI };  (* an external value without a new beat for this long is bad, s *)")
    for f in feeds:
        v("    %s : REAL { EHMI };  (* external value (written from outside) *)" % f)
        v("    %s_N : INT { EHMI };  (* its beat: the writer counts it up with every value *)" % f)
        v("    %s_BAD : BOOL { EHMI };\n    %s_NO : INT;\n    %s_AGE : REAL := 9999.0 { EHMI };" % (f, f, f))
    v("    (* --- floor aggregates --- *)")
    for q in ("T", "CO2", "RH"):
        v("    %s_AVG : REAL { EHMI };\n    %s_MIN : REAL { EHMI };\n    %s_MAX : REAL { EHMI };" % (q, q, q))
        v("    %s_N : INT { EHMI };  (* rooms with a good value *)" % q)
    v("    N_REQ : INT { EHMI };  (* rooms that ask for the AHU: mode occupied, or forced to standby *)\n    Q_TOT_OUT : REAL { OutputPort };")
    v("    N_ROOMS : INT := %d { EHMI };\n    N_OCC : INT { EHMI };\n    N_ALM : INT { EHMI };\n    N_UNACK : INT { EHMI };" % len(rooms))
    v("    Q_TOT : REAL { EHMI };  (* measured airflow of the floor = what the AHU supplies, l/s *)")
    v("    QSP_TOT : REAL { EHMI };\n    DMP_MAX : REAL { EHMI };\n    ANY_BOTH : BOOL { EHMI };")
    v("    iN : INT;\n    rSum : REAL;")
    v("    (* --- page: selected room (pop-up), animation phase --- *)")
    v("    SELR : INT { EHMI };  (* room shown in the pop-up, 0 = none *)")
    v("    POP_LOCK : REAL { EHMI };  (* s: writes from the pop-up are not taken just after the selection changed *)\n    xWr : BOOL;")
    v("    SELR_OLD : INT;\n    xLoad : BOOL;\n    xTouch : BOOL;\n    POP_T : REAL;\n    POP_CLOSE : REAL := 300.0 { EHMI };")
    v("    ANIM : INT { EHMI };\n    ANIM_T : REAL;")
    v("    P_OFS : REAL { EHMI };\n    P_QPCT : REAL { EHMI };  (* airflow in % of the room's maximum *)\n    P_VPCT : REAL { EHMI };")
    for s, t, _, _ in INP:
        v("    P_%s : %s { EHMI };" % (s, t))
    for s, t, _ in STAT:
        v("    P_%s : %s { EHMI };" % (s, t))
    for s, t, _ in SETS:
        v("    P_%s : %s { EHMI };\n    PO_%s : %s;" % (s, t, s, t))
    for r in rooms:
        n = r["name"]
        v("    (* --- %s %s: %d seats, %d m2 --- *)" % (n, r["label"], r["people"], r["area"]))
        v("    fbR_%s : FB_ROOM;\n    fbS_%s : FB_ROOM_SIM;" % (n, n))
        for s, t, _, _ in INP:
            v("    %s_%s : %s { EHMI };" % (n, s, t))
        v("    %s_RTBAD : BOOL { EHMI };" % n)
        for s, t, _ in STAT:
            v("    %s_%s : %s { EHMI };" % (n, s, t))
        for s, t, k in SETS:
            v("    %s_%s : %s := %s { EHMI%s };" % (n, s, t, lit(t, default(cfg, r, k)), RETAIN if s in KEEP else ""))
        v("    TR_%s : REAL;  (* last good room temperature, for the trend *)" % n)
        v("    H_%s : ARRAY[0..%d] OF REAL;  (* trend: the last %d samples, newest last *)" % (n, HN - 1, HN))
    v("    (* --- page: the pop-up's trend, drawn as %d columns (the chart object has a 12 hour axis and a fixed layout) --- *)" % HN)
    v("    H_PER : REAL := %s;  (* s between samples: %d samples = %d min *)" % (lit("REAL", HPER), HN, HN * HPER // 60))
    v("    H_T : REAL;\n    H_N : INT { EHMI };  (* samples recorded since the start, at most %d *)" % HN)
    v("    H_SEL : ARRAY[0..%d] OF REAL;\n    iMn : INT;\n    rHk : REAL;\n    rHv : REAL;" % (HN - 1))
    v("    P_YLO : REAL { EHMI };  (* trend axis: unoccupied heating set value - 1 K *)\n    P_YHI : REAL { EHMI };\n    P_YMID : REAL { EHMI };")
    v("    P_YSPH : REAL { EHMI };  (* active set values in % of the axis *)\n    P_YSPC : REAL { EHMI };")
    for i in range(1, HN + 1):
        v("    P_TR%d : REAL { EHMI };" % i)
    for k in (1, 2, 3):
        v("    TL%d_H : INT { EHMI };  (* clock label %d min back *)\n    TL%d_M : INT { EHMI };" % (k, 10 * k, k))
    v("END_VAR")

    c("(* Generated by gen.py from rooms.json: do not edit, change rooms.json or gen.py and generate again.")
    c("   %s: %d room(s), each an instance of FB_ROOM (control) and FB_ROOM_SIM (plant model). *)" % (cfg["title"], len(rooms)))
    c("TSW := TS * FF;\nxAck := ACK_CMD;\nACK_CMD := FALSE;\nxMon := MON_RST;\nMON_RST := FALSE;\n")
    c("(* ---- clock: local date and time, weekday (0 = Sunday) ---- *)")
    c("""UPTIME := UPTIME + TS;
IF TCLK THEN
    iY := TC_Y;
    iMo := TC_MO;
    iD := TC_D;
    iH := TC_H;
    iMi := TC_MI;
ELSE
    iY := TO_INT(RTC.YEAR);
    iMo := TO_INT(RTC.MONTH);
    iD := TO_INT(RTC.DAY);
    iH := TO_INT(RTC.HOURS);
    iMi := TO_INT(RTC.MINUTES);
END_IF;
(* UTC date -> days since 1970-01-01 -> minutes; all date arithmetic is done on that number *)
dY := TO_DINT(iY);
dM := TO_DINT(iMo);
IF iMo <= 2 THEN
    dY := dY - 1;
    dMp := dM + 9;
ELSE
    dMp := dM - 3;
END_IF;
dEra := dY / 400;
dYoe := dY - dEra * 400;
dDoy := (153 * dMp + 2) / 5 + TO_DINT(iD) - 1;
dDoe := dYoe * 365 + dYoe / 4 - dYoe / 100 + dDoy;
dDays := dEra * 146097 + dDoe - 719468;
dUtc := dDays * 1440 + TO_DINT(iH) * 60 + TO_DINT(iMi);
(* European summer time: from the last Sunday of March 01:00 UTC to the last Sunday of October 01:00 UTC *)
dY := TO_DINT(iY);
dEra := dY / 400;
dYoe := dY - dEra * 400;
dBase := dEra * 146097 + dYoe * 365 + dYoe / 4 - dYoe / 100 - 719468;      (* 1 March of this year *)
dOn := dBase + 30;                                                         (* 31 March *)
dOn := (dOn - ((dOn + 4) MOD 7)) * 1440 + 60;
dOff := dBase + 244;                                                       (* 31 October *)
dOff := (dOff - ((dOff + 4) MOD 7)) * 1440 + 60;
DST := DST_EU AND (dUtc >= dOn) AND (dUtc < dOff);
dLoc := dUtc + TO_DINT(TZ_H) * 60;
IF DST THEN
    dLoc := dLoc + 60;
END_IF;
(* local minutes -> local date, time and weekday (0 = Sunday) *)
dDays := dLoc / 1440;
dMin := dLoc - dDays * 1440;
CLK_MIN := TO_INT(dMin);
CLK_H := CLK_MIN / 60;
CLK_M := CLK_MIN - CLK_H * 60;
DOW := TO_INT((dDays + 4) MOD 7);
dZ := dDays + 719468;
dEra := dZ / 146097;
dDoe := dZ - dEra * 146097;
dYoe := (dDoe - dDoe / 1460 + dDoe / 36524 - dDoe / 146096) / 365;
dY := dYoe + dEra * 400;
dDoy := dDoe - (365 * dYoe + dYoe / 4 - dYoe / 100);
dMp := (5 * dDoy + 2) / 153;
CAL_D := TO_INT(dDoy - (153 * dMp + 2) / 5 + 1);
IF dMp < 10 THEN
    CAL_MO := TO_INT(dMp + 3);
ELSE
    CAL_MO := TO_INT(dMp - 9);
END_IF;
IF CAL_MO <= 2 THEN
    dY := dY + 1;
END_IF;
CAL_Y := TO_INT(dY);
CAL_MD := CAL_MO * 100 + CAL_D;
""")
    c("(* ---- building schedule: %s %s-%s, holidays %s ---- *)" % (span, win[0][0], win[0][1], ", ".join(h[0] for h in hol)))
    c("WORKDAY := (DOW >= %d) AND (DOW <= %d);" % (d0, d1))
    terms = ["((CAL_MD >= %d) %s (CAL_MD <= %d))" % (a, "AND" if a <= b else "OR", b) for _, a, b in hol]   # OR: across the year's end
    c("HOLIDAY := " + ("\n        OR ".join(terms) if terms else "FALSE") + ";")
    c("""SCHED_AUTO := WORKDAY AND NOT HOLIDAY AND (CLK_MIN >= SCH_ON) AND (CLK_MIN < SCH_OFF);
IF SCH_OVR = 1 THEN
    SCHED := TRUE;
ELSIF SCH_OVR = 2 THEN
    SCHED := FALSE;
ELSE
    SCHED := SCHED_AUTO;
END_IF;

(* ---- the air handling unit supplies the floor ---- *)
(* a value that comes over a link is never taken as a plain number: the beat tells whether AHU01's program is
   alive, each value has its range. Dead or out of range = bad: no airflow alarm release, no reset, "no value" *)
IF AHU_LINK THEN
    IF (HB_IN <> iHbOld) AND NOT HB_HOLD THEN
        tHb := 0.0;
    ELSIF tHb < 99999.0 THEN
        tHb := tHb + TS;
    END_IF;
    iHbOld := HB_IN;
    AHU_BAD := tHb >= LINK_D + TS;
    TSUP_BAD := AHU_BAD OR NOT ((T_SUP_IN >= -30.0) AND (T_SUP_IN <= 80.0));
    P_BAD := AHU_BAD OR NOT ((P_DUCT_IN >= -100.0) AND (P_DUCT_IN <= 2000.0));
    T_SUP := T_SUP_IN;
    P_DUCT := P_DUCT_IN;
    AHU_RUN := AHU_RUN_IN AND NOT AHU_BAD;
ELSE
    AHU_BAD := FALSE;
    TSUP_BAD := FALSE;
    P_BAD := FALSE;
    T_SUP := T_SUP_SIM;
    P_DUCT := P_DUCT_SIM;
    AHU_RUN := TRUE;
END_IF;
""")
    if feeds:
        c("(* ---- external values: bad when their beat stops ---- *)")
    for f in feeds:
        c("IF %s_N <> %s_NO THEN\n    %s_NO := %s_N;\n    %s_AGE := 0.0;\nELSIF %s_AGE < 9999.0 THEN\n    %s_AGE := %s_AGE + TS;\nEND_IF;"
          % (f, f, f, f, f, f, f, f))
        c("%s_BAD := %s_AGE > FEED_STALE;\n" % (f, f))

    for r in rooms:
        n = r["name"]
        b = {**cfg["defaults"]["bindings"], **r.get("bindings", {})}
        c("(* ---- %s %s ---- *)" % (n, r["label"]))
        c("fbS_%s(HV := %s_HV, CV := %s_CV, VAV_SP := %s_VSP, T_SUP := T_SUP, P_DUCT := P_DUCT, P_REF := P_REF, OT := OT," % (n, n, n, n))
        c("    RH_BASE := RH_BASE, CO2_OUT := CO2_OUT, PEOPLE := %s_PPL, GAIN_W := %s_GAIN, RH_ADD := %s_RHADD," % (n, n, n))
        c("    T_BROKEN := %s_TBRK, VAV_FAIL := %s_VFAIL, CO2_STUCK := %s_CO2STK, AREA := %s, Q_MAX := %s_QMAX, TS := TSW);" % (n, n, n, lit("REAL", r["area"]), n))
        bad = {"T": "FALSE", "CO2": "FALSE", "RH": "FALSE", "Flow": "FALSE", "Damper": "FALSE"}     # every bound value brings its status
        for s, t, key, out in INP:
            src = b.get(key, "sim")
            if src == "sim":
                c("%s_%s := fbS_%s.%s;" % (n, s, n, out))
            elif src.startswith("ext:"):
                c("%s_%s := %s;    (* binding: external value *)" % (n, s, src[4:]))
                if key in bad:
                    bad[key] = src[4:] + "_BAD"
            else:
                sys.exit("%s: binding %s = %r: sim or ext:<NAME>" % (n, key, src))
        c("%s_RTBAD := %s OR %s_TSB;" % (n, bad["T"], n))
        fault = lambda key: "FALSE" if b.get(key, "none") == "none" else b[key][4:]
        c("IF %s_CO2_LIM < %s_CO2_SP + 50.0 THEN\n    %s_CO2_LIM := %s_CO2_SP + 50.0;\nEND_IF;" % (n, n, n, n))
        c("fbR_%s(RT := %s_RT, RT_BAD := %s_RTBAD, RH := %s_RH, CO2 := %s_CO2, PIR := %s_PIR, FLOW := %s_FLOW, SCHED := SCHED,"
          % (n, n, n, n, n, n, n))
        c("    CO2_SBAD := %s OR %s_CSB, RH_SBAD := %s OR %s_HSB," % (bad["CO2"], n, bad["RH"], n))
        c("    FLOW_BAD := %s OR %s_FSB, DMP_BAD := %s OR %s_DSB," % (bad["Flow"], n, bad["Damper"], n))
        flowbad[n] = "(%s OR %s_FSB)" % (bad["Flow"], n)
        c("    DAMPER := %s_DMP, VAV_INH := VAV_INH, OVR_TIME := OVR_TIME, HV_MAN_EN := %s_HVM_EN, HV_MAN := %s_HVM," % (n, n, n))
        c("    CV_MAN_EN := %s_CVM_EN, CV_MAN := %s_CVM, T_BAD_D := T_BAD_D, T_CHW := T_CHW, DEW_MARGIN := DEW_MARGIN," % (n, n))
        c("    TEMP_HOLD := TEMP_HOLD, ROGUE_D := ROGUE_D, FLAT_D := FLAT_D, COND_D := COND_D, VLV_RATE := VLV_RATE,")
        # the type's own defaults, but set in every call (a client write to an unassigned pin would stay)
        c("    CO2_RANGE := 5000.0, RES_T := 0.1, RES_C := 1.0, RES_H := 0.1, CO_WAIT := 120.0,")
        c("    HV_FAULT := %s, CV_FAULT := %s, MODE_OVR := %s_OVR, H_OCC := %s_H_OCC, C_OCC := %s_C_OCC," % (fault("HV_Fault"), fault("CV_Fault"), n, n, n))
        c("    H_STBY := %s_H_STBY, C_STBY := %s_C_STBY, H_UNOCC := %s_H_UNOCC, C_UNOCC := %s_C_UNOCC," % (n, n, n, n))
        c("    OFFSET := TO_REAL(%s_OFS10) / 10.0, CO2_SP := %s_CO2_SP, CO2_LIM := %s_CO2_LIM, RH_LIM := %s_RH_LIM," % (n, n, n, n))
        c("    Q_MAX := %s_QMAX, Q_OCC := %s_QOCC, Q_STBY := %s_QSTBY, Q_UNOCC := %s_QUNOCC, PIR_HOLD := PIR_HOLD," % (n, n, n, n))
        c("    KP := KP, TI := TI, HV_FAULTPOS := HV_FAULTPOS, CO2_ALM := CO2_ALM, CO2_ALM_D := CO2_ALM_D,")
        c("    TEMP_ALM_D := TEMP_ALM_D, SEN_ALM_D := SEN_ALM_D, VAV_ALM_D := VAV_ALM_D, ACK := xAck, MON_RST := xMon, TS := TSW);")
        for s, t, out in STAT:
            c("%s_%s := fbR_%s.%s;" % (n, s, n, out))
        c("IF fbR_%s.OVR_CLR THEN\n    %s_OVR := 0;\nEND_IF;" % (n, n))
        c("IF NOT %s_HVM_EN THEN\n    %s_HVM := %s_HV;\nEND_IF;\nIF NOT %s_CVM_EN THEN\n    %s_CVM := %s_CV;\nEND_IF;" % (n, n, n, n, n, n))
        c("IF NOT fbR_%s.T_BAD THEN\n    TR_%s := %s_RT;\nEND_IF;\n" % (n, n, n))

    tr = cfg.get("test_room", "CR103")
    if tr in [r["name"] for r in rooms]:
        c("""(* ---- test stopwatch: SW_N = cycles from the cycle a condition appears to the cycle its delayed effect appears ---- *)
CASE SW_SEL OF
    1:
        xSwA := %(r)s_RTBAD;
        xSwB := %(r)s_TFLT;
    2:
        xSwA := %(r)s_TBAD OR %(r)s_CBAD OR %(r)s_HBAD;
        xSwB := %(r)s_A_SEN;
    3:
        rSwB := 0.2 * %(r)s_VSP;
        IF rSwB < 10.0 THEN
            rSwB := 10.0;
        END_IF;
        xSwA := NOT VAV_INH AND (ABS(%(r)s_FLOW - %(r)s_VSP) > rSwB);
        xSwB := %(r)s_A_VAV;
    4:
        xSwA := (%(r)s_DMP > 95.0) AND %(r)s_A_VAV;
        xSwB := %(r)s_ROG;
    5:
        xSwA := NOT %(r)s_TBAD AND ((%(r)s_RT < %(r)s_SPH - 2.0) OR (%(r)s_RT > %(r)s_SPC + 2.0));
        xSwB := %(r)s_A_T;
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
""" % {"r": tr})
    c("(* ---- trend: one sample of every room each H_PER seconds (real time), newest at the end ---- *)")
    c("H_T := H_T + TS;\nIF H_T >= H_PER THEN\n    H_T := 0.0;\n    FOR iH := 0 TO %d DO" % (HN - 2))
    for r in rooms:
        c("        H_%s[iH] := H_%s[iH + 1];" % (r["name"], r["name"]))
    c("    END_FOR;")
    for r in rooms:
        c("    H_%s[%d] := TR_%s;" % (r["name"], HN - 1, r["name"]))
    c("    IF H_N < %d THEN\n        H_N := H_N + 1;\n    END_IF;\nEND_IF;\n" % HN)
    c("(* ---- floor aggregates ---- *)")
    for q, s, badflag in (("T", "RT", "T_BAD"), ("CO2", "CO2", "CO2_BAD"), ("RH", "RH", "RH_BAD")):
        c("iN := 0;\nrSum := 0.0;\n%s_MIN := 99999.0;\n%s_MAX := -99999.0;" % (q, q))
        for r in rooms:
            n = r["name"]
            c("IF NOT fbR_%s.%s THEN\n    iN := iN + 1;\n    rSum := rSum + %s_%s;" % (n, badflag, n, s))
            c("    IF %s_%s < %s_MIN THEN %s_MIN := %s_%s; END_IF;" % (n, s, q, q, n, s))
            c("    IF %s_%s > %s_MAX THEN %s_MAX := %s_%s; END_IF;\nEND_IF;" % (n, s, q, q, n, s))
        c("%s_N := iN;" % q)
        c("IF iN > 0 THEN\n    %s_AVG := rSum / TO_REAL(iN);\nELSE\n    %s_AVG := 0.0;\n    %s_MIN := 0.0;\n    %s_MAX := 0.0;\nEND_IF;" % (q, q, q, q))
    c("N_REQ := 0;\nN_OCC := 0;\nN_ALM := 0;\nN_UNACK := 0;\nQ_TOT := 0.0;\nQSP_TOT := 0.0;\nDMP_MAX := 0.0;\nDMP_REQ := 0.0;\nN_ROGUE := 0;\nANY_BOTH := FALSE;")
    for r in rooms:
        n = r["name"]
        c("IF %s_MODE = 1 THEN N_OCC := N_OCC + 1; END_IF;" % n)
        c("IF (%s_MODE = 1) OR ((%s_FRC > 0) AND (%s_MODE = 2)) THEN N_REQ := N_REQ + 1; END_IF;" % (n, n, n))
        c("IF %s_ALM THEN N_ALM := N_ALM + 1; END_IF;" % n)
        c("IF (%s_AST = 1) OR (%s_AST = 3) THEN N_UNACK := N_UNACK + 1; END_IF;" % (n, n))
        c("IF NOT %s THEN\n    Q_TOT := Q_TOT + %s_FLOW;    (* an airflow whose source is bad is left out, never a number *)\nEND_IF;\nQSP_TOT := QSP_TOT + %s_VSP;" % (flowbad[n], n, n))
        c("IF %s_DMP > DMP_MAX THEN DMP_MAX := %s_DMP; END_IF;" % (n, n))
        c("ANY_BOTH := ANY_BOTH OR %s_BOTH;" % n)
        c("IF %s_ROG THEN\n    N_ROGUE := N_ROGUE + 1;\nELSIF %s_DMP > DMP_REQ THEN\n    DMP_REQ := %s_DMP;\nEND_IF;" % (n, n, n))
    c("""
(* ---- start / stop order of the floor: a step chain (ST: SFC needs a licence this bench does not have).
   0 closed -> run request -> 1 AHU requested, waits for the supply fan (supervised) -> 2 hold-off -> 3 in
   operation: pressure reset and airflow alarms released -> request gone -> 4 run-on (after a room occupied
   outside the schedule) -> 0. The request is the schedule or any occupied room. ---- *)
AHU_REQ := SCHED OR (N_REQ > 0);
Q_TOT_OUT := Q_TOT;
IF AHU_REQ THEN
    xNight := NOT SCHED;
END_IF;
CASE FSQ OF
    0:
        FSQ_ALM := FALSE;
        IF AHU_REQ THEN
            FSQ := 1;
        END_IF;
    1:
        IF NOT AHU_REQ THEN
            FSQ := 0;
        ELSIF AHU_RUN THEN
            FSQ := 2;
        ELSIF FSQ_T >= FSQ_SUP THEN
            FSQ_ALM := TRUE;
        END_IF;
    2:
        FSQ_ALM := FALSE;
        FSQ_LEFT := HOLDOFF - FSQ_T;
        IF NOT AHU_RUN THEN
            FSQ := 1;
        ELSIF NOT AHU_REQ THEN
            FSQ := 4;
        ELSIF FSQ_T >= HOLDOFF THEN
            FSQ := 3;
        END_IF;
    3:
        IF NOT AHU_RUN THEN
            FSQ := 1;
        ELSIF NOT AHU_REQ THEN
            FSQ := 4;
        END_IF;
    4:
        FSQ_LEFT := RUNON - FSQ_T;
        IF AHU_REQ THEN
            IF AHU_RUN THEN
                FSQ := 3;
            ELSE
                FSQ := 1;
            END_IF;
        ELSIF NOT xNight OR (FSQ_T >= RUNON) THEN
            FSQ := 0;
        END_IF;
ELSE
    FSQ := 0;
END_CASE;
IF FSQ <> iFsqOld THEN
    FSQ_T := 0.0;
    iFsqOld := FSQ;
ELSIF FSQ_T < 99999.0 THEN
    FSQ_T := FSQ_T + TS;
END_IF;
IF (FSQ <> 2) AND (FSQ <> 4) THEN
    FSQ_LEFT := 0.0;
END_IF;
BLDG_OUT := FSQ >= 1;
AFTER_H := (FSQ >= 1) AND NOT SCHED;
VAV_INH := (FSQ < 3) OR NOT AHU_RUN OR P_BAD OR (P_DUCT < P_MIN);

(* ---- duct pressure reset, trim and respond: one step every RST_T seconds. Most open damper of the rooms that
   count (no rogue zone) above RST_UP: + RST_UPS, below RST_DN: - RST_DNS, else hold; inside P_LO..P_HI.
   Frozen (the value stays) unless the floor is in operation (step 3). ---- *)
RST_ACT := RST_EN AND (FSQ = 3) AND AHU_RUN;
IF RST_UPS > 4.0 THEN RST_UPS := 4.0; END_IF;
IF RST_DNS > 4.0 THEN RST_DNS := 4.0; END_IF;
IF RST_UPS < 0.0 THEN RST_UPS := 0.0; END_IF;
IF RST_DNS < 0.0 THEN RST_DNS := 0.0; END_IF;
IF RST_T < 10.0 THEN RST_T := 10.0; END_IF;      (* never a step every cycle *)
IF NOT RST_EN THEN
    P_RST := P_DEF;
    RST_CNT := 0.0;
ELSIF RST_ACT THEN
    RST_CNT := RST_CNT + TS;
    IF RST_CNT >= RST_T THEN
        RST_CNT := 0.0;
        rP := P_RST;
        IF (N_ROGUE < N_ROOMS) AND (DMP_REQ > RST_UP) THEN      (* no room counts: hold *)
            P_RST := P_RST + RST_UPS;
        ELSIF (N_ROGUE < N_ROOMS) AND (DMP_REQ < RST_DN) THEN
            P_RST := P_RST - RST_DNS;
        END_IF;
        IF P_RST > P_HI THEN P_RST := P_HI; END_IF;
        IF P_RST < P_LO THEN P_RST := P_LO; END_IF;
        RST_STEP := P_RST - rP;
        IF ABS(RST_STEP) > RST_MAXSTEP THEN
            RST_MAXSTEP := ABS(RST_STEP);
        END_IF;
    END_IF;
ELSE
    RST_CNT := 0.0;
END_IF;
IF xMon THEN
    RST_MAXSTEP := 0.0;
END_IF;
P_SP_OUT := P_RST;
RST_EN_OUT := RST_EN;

(* ---- page: the pop-up shows the selected room. Values are copied to P_*; a set value changed on the page
   (P_x differs from what was copied last cycle) is written to the room, otherwise P_x follows the room. ---- *)
xLoad := SELR <> SELR_OLD;
xTouch := xLoad;
IF xLoad THEN
    POP_LOCK := 2.0;
ELSIF POP_LOCK > 0.0 THEN
    POP_LOCK := POP_LOCK - TS;
END_IF;
xWr := NOT xLoad AND (POP_LOCK <= 0.0);
CASE SELR OF""")
    for k, r in enumerate(rooms, start=1):
        n = r["name"]
        c("    %d:" % k)
        for s, t, _, _ in INP:
            c("        P_%s := %s_%s;" % (s, n, s))
        for s, t, _ in STAT:
            c("        P_%s := %s_%s;" % (s, n, s))
        c("        FOR iH := 0 TO %d DO\n            H_SEL[iH] := H_%s[iH];\n        END_FOR;" % (HN - 1, n))
        for s, t, _ in SETS:
            diff = "ABS(P_%s - PO_%s) > 0.0001" % (s, s) if t == "REAL" else "P_%s <> PO_%s" % (s, s)
            c("        IF xWr AND (%s) THEN\n            %s_%s := P_%s;\n            xTouch := TRUE;\n        ELSE\n            P_%s := %s_%s;\n        END_IF;"
              % (diff, n, s, s, s, n, s))
    c("END_CASE;")
    for s, t, _ in SETS:
        c("PO_%s := P_%s;" % (s, s))
    c("""(* the trend of the selected room: columns in %% of the axis, 0 = nothing recorded yet *)
P_YLO := P_H_UNOCC - 1.0;
P_YHI := P_C_UNOCC + 1.0;
IF P_YHI < P_YLO + 2.0 THEN
    P_YHI := P_YLO + 2.0;
END_IF;
P_YMID := (P_YLO + P_YHI) / 2.0;
rHk := 100.0 / (P_YHI - P_YLO);
P_YSPH := (P_SPH - P_YLO) * rHk;
IF P_YSPH < 0.0 THEN P_YSPH := 0.0; END_IF;
IF P_YSPH > 100.0 THEN P_YSPH := 100.0; END_IF;
P_YSPC := (P_SPC - P_YLO) * rHk;
IF P_YSPC < 0.0 THEN P_YSPC := 0.0; END_IF;
IF P_YSPC > 100.0 THEN P_YSPC := 100.0; END_IF;
FOR iH := 0 TO %d DO
    rHv := 0.0;
    IF iH >= %d - H_N THEN
        rHv := (H_SEL[iH] - P_YLO) * rHk;
        IF rHv < 1.0 THEN rHv := 1.0; END_IF;
        IF rHv > 100.0 THEN rHv := 100.0; END_IF;
    END_IF;
    H_SEL[iH] := rHv;
END_FOR;""" % (HN - 1, HN))
    for i in range(1, HN + 1):
        c("P_TR%d := H_SEL[%d];" % (i, i - 1))
    for k in (1, 2, 3):
        c("iMn := CLK_MIN - %d;\nIF iMn < 0 THEN\n    iMn := iMn + 1440;\nEND_IF;\nTL%d_H := iMn / 60;\nTL%d_M := iMn - TL%d_H * 60;" % (10 * k, k, k, k))
    c("""P_OFS := TO_REAL(P_OFS10) / 10.0;
P_QPCT := 0.0;
P_VPCT := 0.0;
IF P_QMAX > 0.5 THEN
    P_QPCT := 100.0 * P_FLOW / P_QMAX;
    P_VPCT := 100.0 * P_VSP / P_QMAX;
END_IF;
SELR_OLD := SELR;
IF (SELR < 0) OR (SELR > N_ROOMS) THEN
    SELR := 0;
END_IF;
IF xTouch THEN                      (* the pop-up closes by itself *)
    POP_T := 0.0;
ELSIF SELR > 0 THEN
    POP_T := POP_T + TS;
    IF POP_T > POP_CLOSE THEN
        SELR := 0;
    END_IF;
END_IF;
ANIM_T := ANIM_T + TS;
IF ANIM_T >= 0.6 THEN
    ANIM_T := 0.0;
    ANIM := (ANIM + 1) MOD 3;
END_IF;""")
    return "\n".join(V) + "\n", "\n".join(C) + "\n"


def ahu_main(qdes):
    """AHU01's program with three connections to the floor: the building schedule (run request), the duct pressure
    set value from the reset, and its enable."""
    var = open(os.path.join(AHU, "src", "MAIN", "Variables.var")).read()
    code = open(os.path.join(AHU, "src", "MAIN", "Code.st")).read()
    k = "    TZ_H : INT := 2 { EHMI };  (* local time = UTC + TZ_H *)"
    assert k in var
    var = var.replace(k, k + """
    (* --- connections to the floor (program FLOOR) --- *)
    FLOOR_LINK : BOOL := TRUE { EHMI };  (* use the floor's run request and duct pressure reset *)
    BLDG_IN : BOOL { InputPort };
    P_EXT_IN : REAL { InputPort };
    P_RST_EN_IN : BOOL { InputPort };
    BLDG_SCHED : BOOL { EHMI };
    SP_PE1_ACT : REAL := 80.0 { EHMI };  (* duct pressure set value in force *)
    Q_FLOOR_IN : REAL { InputPort };  (* total airflow the floor's VAV boxes take, l/s *)
    Q_FLOOR : REAL { EHMI };
    Q_DESIGN : REAL := %s { EHMI };  (* sum of the rooms' maximum airflows, l/s *)
    PE1_DROP : REAL := 0.4 { EHMI };  (* share of the duct pressure lost at the design airflow (model) *)
    rQn : REAL;
    HB_OUT : INT { OutputPort };  (* a beat for the floor: counts every cycle, so a reader can tell this program is alive *)""" % lit("REAL", qdes), 1)
    k = "PE1 := fbPlant.PE1;"
    assert k in code
    code = code.replace(k, k + """
IF FLOOR_LINK THEN                  (* model: the open VAV boxes pull the duct pressure down; the fan control answers *)
    Q_FLOOR := Q_FLOOR_IN;
    rQn := Q_FLOOR / Q_DESIGN;
    IF rQn > 1.2 THEN rQn := 1.2; END_IF;
    IF rQn < 0.0 THEN rQn := 0.0; END_IF;
    PE1 := PE1 * (1.0 - PE1_DROP * rQn * rQn);
END_IF;""", 1)
    code, n = re.subn(r"\bSP_PE1\b", "SP_PE1_ACT", code)
    assert n >= 4, n
    k = "IF HS10 THEN\n    HS10_T := HS10_RUN;"
    assert k in code
    code = code.replace(k, """HB_OUT := HB_OUT + 1;
IF HB_OUT > 30000 THEN
    HB_OUT := 0;
END_IF;
(* the floor: the unit runs when the floor asks for it (its own time window is not used then); the duct pressure set value
   comes from the floor's reset while that is enabled *)
BLDG_SCHED := BLDG_IN;
IF FLOOR_LINK THEN
    SCHED_ON := BLDG_SCHED;
END_IF;
IF FLOOR_LINK AND P_RST_EN_IN THEN
    SP_PE1_ACT := P_EXT_IN;
    IF SP_PE1_ACT > 150.0 THEN SP_PE1_ACT := 150.0; END_IF;
    IF SP_PE1_ACT < 50.0 THEN SP_PE1_ACT := 50.0; END_IF;
ELSE
    SP_PE1_ACT := SP_PE1;
END_IF;
""" + k, 1)
    return var, code


def main():
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    cfg = load(only)
    src = os.path.join(HERE, "src")
    for p in AHU_POUS:                               # AHU01 as it is in the skill's example
        shutil.rmtree(os.path.join(src, p), ignore_errors=True)
        shutil.copytree(os.path.join(AHU, "src", p), os.path.join(src, p))
    for name, (var, code) in (("MAIN", ahu_main(sum(r["q_max"] for r in load()["rooms"]))), ("FLOOR", floor(cfg))):
        os.makedirs(os.path.join(src, name), exist_ok=True)
        open(os.path.join(src, name, "Variables.var"), "w").write(var)
        open(os.path.join(src, name, "Code.st"), "w").write(code)
    a = cfg["ahu"]
    m = a["instance"]
    spec = {
        "name": "CONFONE" if only else "CONFROOM",
        "base": cfg["controller"]["base"],
        "pous": [{"name": p, "kind": "FunctionBlock"} for p in AHU_POUS + ["FB_ROOM", "FB_ROOM_SIM"]]
                + [{"name": "MAIN", "kind": "Program"}, {"name": "FLOOR", "kind": "Program"}],
        "tasks": [{"name": "Cyclic100", "interval_ms": 100,
                   "instances": [{"name": m, "program": "MAIN"}, {"name": "F", "program": "FLOOR"}]}],
        "links": {"F.T_SUP_IN": "%s.%s" % (m, a["supply_temp"]), "F.P_DUCT_IN": "%s.%s" % (m, a["duct_pressure"]),
                  "F.AHU_RUN_IN": "%s.%s" % (m, a["running"]), "F.HB_IN": m + ".HB_OUT", m + ".BLDG_IN": "F.BLDG_OUT",
                  m + ".P_EXT_IN": "F.P_SP_OUT", m + ".Q_FLOOR_IN": "F.Q_TOT_OUT", m + ".P_RST_EN_IN": "F.RST_EN_OUT"},
        "target": {"ip": os.environ.get("PLC_HOST") or cfg["controller"]["ip"]},
        "hmi": "hmi.py",
        "hmi_server": {"login": False, "rest": True},
    }
    json.dump(spec, open(os.path.join(HERE, "program.json"), "w"), indent=1)
    json.dump({"only": only}, open(os.path.join(HERE, ".gen.json"), "w"))
    print("%s: %d room(s), FLOOR %d lines of code" % (spec["name"], len(cfg["rooms"]), floor(cfg)[1].count("\n")))


if __name__ == "__main__":
    main()
