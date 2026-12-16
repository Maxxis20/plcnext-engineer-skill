#!/usr/bin/env python3
"""Housing company yard for a PLCnext controller: reads outlets.json, lights.json, bookings.json and site.json and
writes the program MAIN (src/MAIN) and program.json.

    python3 gen.py              # the yard: every place of outlets.json
    python3 gen.py --stage 1    # stage S1 of the task: place P01 alone with the clock, the weather and its model

The blocks in src/ are written by hand and are the same for every instance; this file writes only MAIN: the model
clock, the plant models, one FB_OUTLET + FB_OUTSIM per place, the group limit, the snow zones, the lighting groups,
the garage zones, the sauna, the laundry, the site budget, the four EV points, and the copies the pages and the
tests read. Adding a place = one entry in outlets.json and python3 gen.py.

Naming (program instance M, every name flagged { EHMI }):
    CLK_*  model clock        WX_*  weather model / test inputs      SUN_*  astronomical clock
    Pxx_*  one parking place  GRP_* the outlet group limit           SN_<zone>_*  snow zones
    LT_<group>_*  lighting    LUX_* lux sensor                       Z1_*, Z2_*  garage zones
    SA_*   sauna              LA_*  laundry, DR_* drying room        SB_<d>_<h>, LB_<d>_<k>  the booking table
    ST_*   site budget, price EV<k>_*  EV points                      P_*  the outlet pop-up (selected place OSEL)
Time-warp: WARP 1..600. Everything runs NSUB = (WARP + 9) / 10 times per 100 ms task cycle with TS = DTS (at most
1.0 model second per call); the group limit runs once per model second (the clock's Tick)."""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROGRAM, INSTANCE = "MAIN", "M"
STAGE1 = "--stage" in sys.argv and sys.argv[sys.argv.index("--stage") + 1] == "1"
NAME = "YARD1" if STAGE1 else "YARD"
PLC_IP = os.environ.get("PLC_HOST", "192.168.1.10")          # the factory default unless PLC_HOST is set
BASE = os.environ.get("PXE_BASE", "VPLC2000X86-2026.0")
MAXP = 32

J = lambda f: json.load(open(os.path.join(HERE, f)))
OUT = J("outlets.json")["outlets"]
if STAGE1:
    OUT = OUT[:1]
LIGHTS = J("lights.json")
BOOK = J("bookings.json")
S = J("site.json")
assert 1 <= len(OUT) <= MAXP, "1..%d places" % MAXP
NP = len(OUT)
DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
DSUF = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]
SAUNA_H = list(range(S["sauna"]["first_h"], S["sauna"]["first_h"] + S["sauna"]["slots"]))
LA_H = S["laundry"]["slot_h"]
METER = {"none": 0, "current": 1, "energy": 2}
KIND = {"plain": 0, "yard": 1, "stair": 2}


def hm(s):
    """'07:15' -> 435 minutes, None -> -1"""
    if s is None:
        return -1
    h, m = s.split(":")
    return int(h) * 60 + int(m)


def apt(s):
    """'B3' -> 203 (stair x 100 + number), None -> 0"""
    if not s:
        return 0
    return ("ABC".index(s[0].upper()) + 1) * 100 + int(s[1:])


def lit(v):
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, float):
        return repr(v)
    return str(v)


def d(name, typ, init=None, comment=None, flags="EHMI"):
    s = "    %s : %s" % (name, typ)
    if init is not None:
        s += " := %s" % (init if isinstance(init, str) else lit(init))
    if flags:
        s += " { %s }" % flags
    return s + ";" + ("  (* %s *)" % comment if comment else "")


O, SN, LS, GS, SA, LA, SI = S["outlet"], S["snow_set"], S["light"], S["garage_set"], S["sauna"], S["laundry"], S["site"]
SNOW, GAR, GRP = S["snow"], S["garage"], LIGHTS["groups"]
EVS = S["ev"]["points"]


# ------------------------------------------------------------------------------------------------ declarations
def place_vars(o):
    x = o["place"]
    v = ["    (* %s, apartment %s, meter %s%s, contactor %s *)" % (x, o["apartment"], o["meter"],
                                                                   ", cabin socket " + str(o["cabin_contactor"]) if o["cabin"] else "", o["contactor"])]
    for k, day in enumerate(DAYS):
        v.append(d("%s_D%s" % (x, DSUF[k]), "INT", hm(o["dep"][day]), "departure %s, minute of the day, -1 none" % day if k == 0 else None))
    v += [d(x + "_ONEOFF", "INT", -1, "leaving at (one-off), minute of the day, -1 none"),
          d(x + "_MAN", "BOOL", None, "forced on"),
          d(x + "_RST", "BOOL", None, "reset of the overload trip"),
          d(x + "_EN", "BOOL", True, "in service"),
          d(x + "_CABEN", "BOOL", True, "cabin allowance on"),
          d(x + "_PLUG", "BOOL", True, "model: car plugged"),
          d(x + "_NLI", "BOOL", None, "model: no load injected"),
          d(x + "_OVI", "BOOL", None, "model: overload injected")]
    for suf, typ, com in [("ST", "INT", "state"), ("HEAT", "BOOL", "heating contactor"), ("CAB", "BOOL", "cabin contactor"),
                          ("RQ", "BOOL", None), ("GR", "BOOL", "grant of the group limit"), ("I", "REAL", "current, A"),
                          ("KW", "REAL", "power, kW"), ("LEAD", "REAL", "lead, h"), ("TODEP", "REAL", "min to departure"),
                          ("DEPS", "DINT", "wall s of the departure"), ("ONS", "DINT", "wall s heating starts"),
                          ("TON", "DINT", "wall s contactor closed"), ("TOFF", "DINT", "wall s contactor opened"),
                          ("TOVL", "DINT", None), ("TNL", "DINT", None), ("NON", "DINT", "contactor closes"),
                          ("ETHIS", "REAL", "kWh this month"), ("ELAST", "REAL", "kWh last month"), ("EST", "BOOL", "estimated"),
                          ("NOLOAD", "BOOL", "note: no load"), ("MAXN", "BOOL", "note: max on-time"), ("OVL", "BOOL", "alarm: overload"),
                          ("SESS", "REAL", "s on this session"), ("WAIT", "REAL", "s waited this session"),
                          ("TRUEWH", "DINT", "model: true energy, Wh"), ("TRUER", "REAL", None), ("OOD", "DINT", "one-off for day")]:
        v.append(d("%s_%s" % (x, suf), typ, None, com))
    return v


def main_vars():
    v = ["VAR"]
    a = v.append
    a("    (* ---- time base, model clock ---- *)")
    v += [d("WARP", "INT", 1, "time-warp 1..600"), d("NSUB", "INT", 1, "calls per task cycle"),
          d("DTS", "REAL", 0.1, "model s per call"), d("iSub", "INT", None, None, None),
          d("CLK_SET", "BOOL", True, "test / operator: set the model clock to CLK_SY..CLK_SMI (wall time)"),
          d("CLK_SY", "INT", 2026), d("CLK_SMO", "INT", 12), d("CLK_SD", "INT", 14), d("CLK_SH", "INT", 4), d("CLK_SMI", "INT", 0),
          d("CLK_STD", "DINT", None, "model s, standard time"), d("CLK_WALL", "DINT", None, "model s, wall clock"),
          d("CLK_TOD", "DINT", None, "second of the day"), d("CLK_H", "INT"), d("CLK_MI", "INT"), d("CLK_DOW", "INT", None, "0 Monday"),
          d("CLK_DOY", "INT"), d("CLK_Y", "INT"), d("CLK_MO", "INT"), d("CLK_D", "INT"), d("CLK_DST", "BOOL"),
          d("CLK_TODH", "REAL"), d("CLK_JUMPS", "DINT", None, "clock sets"),
          "    (* ---- weather model and test inputs ---- *)",
          d("WX_TOUT", "REAL", -8.0, "outdoor temperature, degC"), d("WX_FALL", "REAL", 0.0, "precipitation, mm/h water"),
          d("WX_RAIN", "BOOL", None, "precipitation type rain (else snow)"), d("WX_CLOUD", "REAL", 0.2, "cloud 0..1"),
          d("WX_LUXF", "REAL", -1.0, "test: lux sensor forced, lx (-1 off)"), d("WX_LUX", "REAL", None, "lux sensor"),
          d("WX_LUXM", "REAL", None, "lux of the model"), d("WX_SNOWING", "BOOL", None, "precipitation input: snowing"),
          d("WX_ELEV", "REAL", None, "model: sun elevation, deg"),
          "    (* ---- astronomical clock (control) ---- *)",
          d("SUN_LAT", "REAL", float(LIGHTS["site"]["lat"])), d("SUN_LON", "REAL", float(LIGHTS["site"]["lon"])),
          d("SUN_ZONE", "INT", LIGHTS["site"]["zone_h"]), d("SUN_DSTEU", "BOOL", LIGHTS["site"]["dst_eu"]),
          d("SUN_RISE", "REAL", None, "sunrise, wall h"), d("SUN_SET", "REAL", None, "sunset, wall h"),
          d("SUN_NOON", "REAL"), d("SUN_ELEV", "REAL"), d("SUN_POLAR", "INT"), d("SUN_DECL", "REAL"), d("SUN_EOT", "REAL"),
          d("SUN_RH", "INT"), d("SUN_RM", "INT"), d("SUN_SH", "INT"), d("SUN_SM", "INT"),
          "    (* ---- outlet parameters (shared) ---- *)"]
    for k in range(5):
        v.append(d("OC_T%d" % (k + 1), "REAL", float(O["curve_t"][k]), "lead curve point %d, degC" % (k + 1)))
        v.append(d("OC_H%d" % (k + 1), "REAL", float(O["curve_h"][k]), "lead at it, h"))
    v += [d("OC_NONE", "REAL", O["none_c"]), d("OC_HYST", "REAL", O["hyst_k"]), d("OC_AFTER", "REAL", float(O["after_min"])),
          d("OC_CABMIN", "REAL", float(O["cabin_min"])), d("OC_CABBELOW", "REAL", O["cabin_below_c"]), d("OC_CABKW", "REAL", O["cabin_kw"]),
          d("OC_MAXH", "REAL", O["max_on_h"]), d("OC_NLA", "REAL", O["noload_a"]), d("OC_NLS", "REAL", float(O["noload_s"])),
          d("OC_OVA", "REAL", O["ovl_a"]), d("OC_OVS", "REAL", float(O["ovl_s"])), d("OC_EST", "REAL", O["est_kw"]),
          d("OC_GRACE", "REAL", float(O["grace_s"])), d("OC_FEEDER", "REAL", O["feeder_kw"]),
          d("OC_STARTS", "INT", O["max_starts"]), d("OC_STARTSS", "DINT", O["starts_s"]), d("OC_SLICE", "DINT", O["slice_min"] * 60),
          d("OC_HKW", "REAL", O["model"]["heater_kw"], "model: engine heater, kW"),
          "    (* ---- group limit ---- *)",
          d("GRP_LIM", "REAL", None, "limit in force, kW"), d("GRP_PLAN", "REAL", None, "planned kW granted"),
          d("GRP_KW", "REAL", None, "measured outlet power, kW"), d("GRP_NWAIT", "INT"), d("GRP_NGR", "INT"),
          d("GRP_ROT", "DINT", None, "rotations"), d("GRP_LROT", "DINT"), d("GRP_RIN", "INT"), d("GRP_ROUT", "INT"),
          d("GRP_STARTS", "DINT"), d("GRP_DROPS", "DINT"), d("GRP_BURST", "INT", None, "most starts within 10 s"),
          d("GRP_OVERS", "REAL", None, "test: s the measured power has been over the limit in a row"),
          d("GRP_MAXOVER", "REAL", None, "test: longest run over the limit, s"), d("GRP_MAXKW", "REAL", None, "test: highest measured kW"),
          d("GRP_MONCLR", "BOOL", None, "test: clear the monitor")]
    for o in OUT:
        v += place_vars(o)
    if not STAGE1:
        v += snow_vars() + light_vars() + garage_vars() + sauna_vars() + laundry_vars() + site_vars() + book_vars() + popup_vars()
    v += ["END_VAR", "", "VAR"]
    v += ["    CLK : FB_CLOCK;", "    SUNC : FB_SUN;           (* astronomical clock of the control *)",
          "    SUNM : FB_SUN;           (* the model's sun (lux) *)", "    GRP : FB_GROUP;"]
    for o in OUT:
        v += ["    %s : FB_OUTLET;" % o["place"], "    M%s : FB_OUTSIM;" % o["place"]]
    for arr, t in [("Rq", "BOOL"), ("Cab", "BOOL"), ("Dep", "DINT"), ("Plan", "REAL"), ("Serv", "REAL"), ("Gr", "BOOL"), ("CGr", "BOOL")]:
        v.append("    a%s : ARRAY[1..32] OF %s;" % (arr, t))
    v += ["    aOPar : ARRAY[1..23] OF REAL;"]
    if not STAGE1:
        v += instances()
    v += ["END_VAR", ""]
    return "\n".join(v)


def snow_vars():
    v = ["    (* ---- snow zones ---- *)"]
    for k, val in SN.items():
        v.append(d("SN_" + k.upper(), "REAL", float(val)))
    for z in SNOW:
        x = "SN_" + z["id"]
        v += ["    (* %s %s, %d m2, %.0f kW, output kind %d *)" % (x, z["name"], z["area_m2"], z["kw"], z["kind"]),
              d(x + "_KIND", "INT", z["kind"], "0 steps, 1 thyristor, 2 valve"), d(x + "_HOLDEN", "BOOL", False, "idle hold"),
              d(x + "_FTS", "BOOL", None, "model: ground sensor fault"), d(x + "_FWET", "BOOL", None, "model: moisture sensor fault"),
              d(x + "_INIT", "BOOL", None, "model: slab to outdoor, dry")]
        for suf, t in [("STEP", "INT"), ("STEPS", "REAL"), ("HEAT", "BOOL"), ("PCT", "REAL"), ("STON", "INT"), ("KW", "REAL"),
                       ("MELT", "BOOL"), ("ALM", "BOOL"), ("AFTER", "REAL"), ("KWH", "REAL"), ("ONH", "REAL"), ("NSTART", "DINT"),
                       ("TS", "REAL"), ("SNOWMM", "REAL"), ("WATMM", "REAL"), ("WET", "BOOL")]:
            v.append(d("%s_%s" % (x, suf), t))
    return v


def light_vars():
    v = ["    (* ---- lighting ---- *)"]
    for k, val in LS.items():
        v.append(d("LS_" + k.upper(), "REAL", float(val)))
    v += [d("LUX_DARK", "BOOL"), d("LUX_FLT", "BOOL", None, "alarm: lux sensor fault"), d("LUX_OK", "BOOL"),
          d("LUX_TFLT", "REAL"), d("LUX_RST", "BOOL")]
    for g in GRP:
        x = "LT_" + g["id"]
        v += ["    (* %s %s, %s, %d W *)" % (x, g["name"], g["kind"], g["nominal_w"]),
              d(x + "_PIR", "BOOL", None, "presence / push button"), d(x + "_RST", "BOOL"),
              d(x + "_FAIL", "REAL", 0.0, "model: share of lamps failed 0..1")]
        for suf, t in [("LVL", "REAL"), ("LIT", "BOOL"), ("MODE", "INT"), ("HOLD", "REAL"), ("BURN", "REAL"), ("LRN", "BOOL"),
                       ("INOM", "REAL"), ("ALM", "BOOL"), ("I", "REAL"), ("CDARK", "BOOL"), ("DARK", "BOOL"),
                       ("TON", "DINT"), ("TOFF", "DINT")]:
            v.append(d("%s_%s" % (x, suf), t))
    return v


def garage_vars():
    v = ["    (* ---- garage ---- *)"]
    for k, val in GS.items():
        v.append(d("GS_" + k.upper(), "REAL", float(val)))
    v += [d("GAR_PH", "BOOL", None, "page: fan blade phase, toggles every 0.5 s"),
          d("GAR_LAMP", "BOOL", None, "entrance alarm lamp"), d("GAR_LMODE", "INT", None, "0 off, 1 steady (fault), 2 flashing (gas)")]
    for z in GAR:
        x = z["id"]
        v += ["    (* %s %s *)" % (x, z["name"]),
              d(x + "_MOVES", "REAL", 0.0, "model: car movements per hour"), d(x + "_COH", "REAL", -1.0, "model: hold CO, ppm (-1 off)"),
              d(x + "_NOH", "REAL", -1.0, "model: hold NO2, ppm"), d(x + "_COBAD", "BOOL"), d(x + "_NOBAD", "BOOL"),
              d(x + "_CORNG", "BOOL"), d(x + "_NORNG", "BOOL"), d(x + "_CLR", "BOOL")]
        for suf, t in [("CO", "REAL"), ("NO", "REAL"), ("STG", "INT"), ("STGS", "REAL"), ("WHY", "INT"), ("SPD", "REAL"),
                       ("ALMG", "BOOL"), ("ALMF", "BOOL"), ("COOK", "BOOL"), ("NOOK", "BOOL"), ("UP", "DINT"), ("DOWN", "DINT"),
                       ("SMAX", "INT"), ("KW", "REAL"), ("LASTS", "REAL")]:
            v.append(d("%s_%s" % (x, suf), t))
    return v


def sauna_vars():
    m = SA["model"]
    v = ["    (* ---- sauna ---- *)",
         d("SA_KWI", "REAL", SA["kw"], "heater, kW"), d("SA_SET", "REAL", SA["set_c"]), d("SA_HYST", "REAL", SA["hyst_k"]),
         d("SA_HEATUP", "REAL", SA["heatup_min"], "heat-up time, min"), d("SA_MAXH", "REAL", SA["max_h"]), d("SA_TRIP", "REAL", SA["trip_c"]),
         d("SA_RST", "BOOL", None, "reset of the trip"), d("SA_DOOR", "BOOL", None, "model: door open"),
         d("SA_FORCE", "REAL", -100.0, "model: hold the room at, degC (-100 off)"), d("SA_BADI", "BOOL", None, "model: sensor fault"),
         d("SA_MASK", "INT", None, "today's booked slots, bit per slot")]
    for suf, t in [("STEP", "INT"), ("STEPS", "REAL"), ("HEAT", "BOOL"), ("T", "REAL"), ("BLKS", "DINT"), ("BLKE", "DINT"),
                   ("SESE", "DINT"), ("START", "DINT"), ("NOTE", "BOOL"), ("ALM", "BOOL"), ("CAUSE", "INT"), ("ONS", "REAL"),
                   ("TSTART", "DINT"), ("TEND", "DINT"), ("THEAT", "DINT"), ("TOFFH", "DINT"), ("TTRIP", "DINT"), ("NSTART", "DINT"),
                   ("KW", "REAL"), ("STH", "INT"), ("STM", "INT"), ("APT", "INT"), ("APTS", "INT"), ("APTN", "INT")]:
        v.append(d("SA_" + suf, t))
    v += [d("SA_TR%d" % k, "REAL", None, "trend: room temperature %d min ago" % (5 * k) if k else "trend, newest") for k in range(13)]
    return v


def laundry_vars():
    dr = LA["dry"]
    v = ["    (* ---- laundry, drying room ---- *)",
         d("LA_TAG", "INT", None, "model: door tag shown (apartment)"), d("LA_TAGN", "DINT", None, "model: counts tags shown"),
         d("LA_RHH", "REAL", -1.0, "model: hold drying room RH (-1 off)"),
         d("DR_RHON", "REAL", dr["rh_on"]), d("DR_RHOFF", "REAL", dr["rh_off"]), d("DR_RUNON", "REAL", float(dr["run_on_min"])),
         d("DR_MAXH", "REAL", dr["max_h"]), d("DR_HOLD", "REAL", float(dr["price_hold_min"])), d("DR_HKW", "REAL", dr["heater_kw"]),
         d("DR_FKW", "REAL", dr["fan_kw"])]
    for k, m in enumerate(LA["machines"], 1):
        v += [d("LA_START%d" % k, "BOOL", None, "model: start %s" % m["name"]), d("LA_EN%d" % k, "BOOL"), d("LA_RUN%d" % k, "BOOL"),
              d("LA_I%d" % k, "REAL"), d("LA_LEFT%d" % k, "REAL")]
    for suf, t in [("SLOT", "INT"), ("APT", "INT"), ("STEP", "INT"), ("STEPS", "REAL"), ("SAPT", "INT"), ("SWH", "DINT"),
                   ("LAPT", "INT"), ("LWH", "DINT"), ("NBOOK", "DINT"), ("NBAD", "DINT"), ("TEND", "DINT"), ("TOFF", "DINT"),
                   ("TRUEWH", "REAL"), ("KW", "REAL"), ("APTS", "INT"), ("APTN", "INT"), ("SAPTS", "INT"), ("SAPTN", "INT"),
                   ("LAPTS", "INT"), ("LAPTN", "INT")]:
        v.append(d("LA_" + suf, t))
    for suf, t in [("STEP", "INT"), ("STEPS", "REAL"), ("FAN", "BOOL"), ("HEAT", "BOOL"), ("HUMID", "BOOL"), ("AFTER", "REAL"),
                   ("RH", "REAL"), ("KW", "REAL")]:
        v.append(d("DR_" + suf, t))
    return v


def site_vars():
    v = ["    (* ---- site budget, price, EV points ---- *)",
         d("ST_PMAX", "REAL", SI["p_max_kw"], "site limit, kW"), d("ST_BASE", "REAL", SI["base_kw"], "model: base load, kW"),
         d("ST_PRICE", "INT", 1, "price from outside: 0 cheap, 1 normal, 2 expensive"), d("ST_BEAT", "DINT", None, "count up at each price write"),
         d("ST_BRST", "BOOL", None, "end the budget episode"), d("ST_PSITE", "REAL", None, "main meter, kW")]
    for suf, t in [("L", "INT"), ("STEPS", "REAL"), ("AVAIL", "REAL"), ("OVER", "BOOL"), ("OVERS", "REAL"), ("FITS", "REAL"),
                   ("EVA", "REAL"), ("DRYOFF", "BOOL"), ("SAOFF", "BOOL"), ("OUTCAP", "REAL"), ("SNOWPCT", "REAL"), ("SNOWLOCK", "BOOL"),
                   ("ALM", "BOOL"), ("PEFF", "INT"), ("STALE", "BOOL"), ("PAGE", "REAL"), ("KWSTEP", "REAL"), ("NSHED", "DINT"),
                   ("NREST", "DINT"), ("PEV", "REAL"), ("PDRY", "REAL"), ("PSA", "REAL"), ("POUT", "REAL"), ("PSNOW", "REAL"),
                   ("PLIGHT", "REAL"), ("PGAR", "REAL"), ("PLA", "REAL"), ("FLEX", "REAL"), ("MINSNOW", "REAL")]:
        v.append(d("ST_" + suf, t))
    for k in range(1, 7):
        v += [d("ST_TSH%d" % k, "DINT"), d("ST_TRS%d" % k, "DINT")]
    for e in EVS:
        v += [d(e + "_PLUG", "BOOL", None, "model: car plugged"), d(e + "_A", "REAL", None, "set current, A"), d(e + "_KW", "REAL")]
    return v


def book_vars():
    v = ["    (* ---- booking table (editable at runtime): apartment = stair x 100 + number, 0 empty ---- *)"]
    for k, day in enumerate(DAYS[:6]):
        for h in SAUNA_H:
            v.append(d("SB_%d_%d" % (k, h), "INT", apt(BOOK["sauna"][day].get(str(h))), "sauna %s %02d:00" % (day, h) if h == SAUNA_H[0] else None))
    for k, day in enumerate(DAYS):
        for j, h in enumerate(LA_H):
            v.append(d("LB_%d_%d" % (k, j), "INT", apt(BOOK["laundry"][day].get(str(h))), "laundry %s %02d:00" % (day, h) if j == 0 else None))
    v += [d("BSEL", "INT", 0, "booking page: selected cell (1..30 sauna, 31..65 laundry), 0 none"),
          d("BCMD", "INT", 0, "booking page: 1..3 stair A..C, 11..19 number, 99 clear; cleared by the program"),
          d("BSELV", "INT", None, "value of the selected cell"), d("BSELS", "INT"), d("BSELN", "INT")]
    for c in cells():
        v += [d(c + "S", "INT", None, None), d(c + "N", "INT", None, None)]
    return v


def cells():
    return ["SB_%d_%d" % (k, h) for k in range(6) for h in SAUNA_H] + ["LB_%d_%d" % (k, j) for k in range(7) for j in range(len(LA_H))]


def popup_vars():
    v = ["    (* ---- outlet pop-up: one view for every place, bound to the copies P_* of the selected place OSEL ---- *)",
         d("OSEL", "INT", 0, "selected place 1..N, 0 = pop-up closed"),
         d("P_DCMD", "INT", 0, "pop-up: day x 10 + 1 (+15 min), 2 (-15 min), 3 (none), 4 (07:00, not on the page); cleared"),
         d("P_OCMD", "INT", 0, "pop-up: one-off 1 +15 min, 2 -15 min, 3 clear, 4 now + 1 h; cleared"),
         d("P_CMD", "INT", 0, "pop-up: 1 forced on, 2 forced off, 3 reset, 4 cabin allowance on / off, 5 in / out of service; cleared"),
         d("P_NUM", "INT"), d("P_APTS", "INT"), d("P_APTN", "INT"), d("P_METER", "INT"), d("P_HASCAB", "BOOL")]
    for k in range(7):
        v += [d("P_D%dH" % k, "INT"), d("P_D%dM" % k, "INT"), d("P_D%dN" % k, "BOOL", None, "no departure that day")]
    v += [d("P_OOH", "INT"), d("P_OOM", "INT"), d("P_OON", "BOOL"), d("P_OOTOM", "BOOL", None, "the one-off is for tomorrow"),
          d("P_DEPH", "INT"), d("P_DEPM", "INT"), d("P_DEPN", "BOOL"), d("P_ONH", "INT"), d("P_ONM", "INT")]
    for suf, t in [("ST", "INT"), ("HEAT", "BOOL"), ("CAB", "BOOL"), ("I", "REAL"), ("KW", "REAL"), ("LEAD", "REAL"),
                   ("TODEP", "REAL"), ("ETHIS", "REAL"), ("ELAST", "REAL"), ("EST", "BOOL"), ("NOLOAD", "BOOL"), ("MAXN", "BOOL"),
                   ("OVL", "BOOL"), ("SESS", "REAL"), ("MAN", "BOOL"), ("EN", "BOOL"), ("CABEN", "BOOL"), ("PLUG", "BOOL"), ("GR", "BOOL")]:
        v.append(d("P_" + suf, t))
    v += [d("AL_N", "INT", None, "active alarms"), d("NT_N", "INT", None, "active notes"), d("OUT_NHEAT", "INT"), d("OUT_NPLUG", "INT")]
    return v


def instances():
    v = ["    LUX : FB_LUX;", "    SA : FB_SAUNA;", "    SAM : FB_SAUNASIM;", "    LA : FB_LAUNDRY;", "    LAM : FB_LAUSIM;",
         "    SITE : FB_SITE;", "    aTSh : ARRAY[1..6] OF DINT;", "    aTRs : ARRAY[1..6] OF DINT;"]
    for z in SNOW:
        v += ["    SN%s : FB_SNOW;" % z["id"], "    SL%s : FB_SLAB;" % z["id"]]
    for g in GRP:
        v.append("    L%s : FB_LIGHT;" % g["id"])
    for z in GAR:
        v += ["    G%s : FB_GARAGE;" % z["id"], "    GM%s : FB_GAS;" % z["id"]]
    v += ["    xSel : INT;", "    xNew : BOOL;", "    dd : ARRAY[0..6] OF INT;", "    oo : INT;", "    ood : DINT;",
          "    pd : INT;", "    pk : INT;", "    pch : BOOL;", "    bv : INT;", "    bch : BOOL;", "    xFlash : INT;",
          "    xTr : REAL;", "    iTr : INT;", "    xLit : ARRAY[1..16] OF BOOL;"]
    return v


# ------------------------------------------------------------------------------------------------ code
def main_code():
    o = []
    w = o.append
    w("(* Generated by gen.py from outlets.json, lights.json, bookings.json and site.json: do not edit, change the")
    w("   data or gen.py and generate again. %d place(s)%s. *)" % (NP, ", stage S1" if STAGE1 else ""))
    w("")
    w("(* ---- time base ---- *)")
    w("IF WARP < 1 THEN\n    WARP := 1;\nEND_IF;\nIF WARP > 600 THEN\n    WARP := 600;\nEND_IF;")
    w("NSUB := (WARP + 9) / 10;")
    w("DTS := 0.1 * TO_REAL(WARP) / TO_REAL(NSUB);")
    w("IF GRP_MONCLR THEN\n    GRP_MAXOVER := 0.0;\n    GRP_MAXKW := 0.0;\n    GRP_MONCLR := FALSE;\nEND_IF;")
    w("")
    w("(* the outlets' shared parameters, one array for every place *)")
    w("\n".join("aOPar[%d] := %s;" % (k + 1, p) for k, p in enumerate(OPAR)))
    w("FOR iSub := 1 TO NSUB DO")
    w("    (* ---- model clock ---- *)")
    w("    CLK(TS := DTS, Zone := SUN_ZONE, DstEU := SUN_DSTEU, SetReq := CLK_SET, SetY := CLK_SY, SetMo := CLK_SMO, SetD := CLK_SD,")
    w("        SetH := CLK_SH, SetMi := CLK_SMI);")
    w("    IF CLK.Jumped THEN\n        CLK_JUMPS := CLK_JUMPS + 1;\n    END_IF;")
    w("")
    w("    (* ---- plant model: weather, sun, lux ---- *)")
    w("    SUNM(Doy := CLK.Doy, TodH := CLK.TodH, Lat := SUN_LAT, Lon := SUN_LON, ZoneH := TO_REAL(SUN_ZONE) + SEL(CLK.Dst, 0.0, 1.0));")
    w("    WX_ELEV := SUNM.Elev;")
    w("    IF WX_ELEV < 0.0 THEN\n        WX_LUXM := 400.0 * EXP(WX_ELEV / 2.7 * 2.302585);\n    ELSE\n        WX_LUXM := 400.0 + 120000.0 * SIN(WX_ELEV * 0.0174532925);\n    END_IF;")
    w("    WX_LUXM := WX_LUXM * (1.0 - 0.75 * LIMIT(0.0, WX_CLOUD, 1.0));")
    w("    IF WX_LUXF >= 0.0 THEN\n        WX_LUX := WX_LUXF;\n    ELSE\n        WX_LUX := WX_LUXM;\n    END_IF;")
    w("    WX_SNOWING := WX_FALL > 0.0 AND NOT WX_RAIN;")
    w("")
    w("    (* ---- plant model: the places (called before the outlets they feed) ---- *)")
    for o_ in OUT:
        x = o_["place"]
        w("    M%s(Plug := %s_PLUG, HeatOn := %s.HeatOut, CabOn := %s.CabOut, NoLoadInj := %s_NLI, OvlInj := %s_OVI, HeaterKW := OC_HKW,"
          % (x, x, x, x, x, x))
        w("        CabKW := OC_CABKW, TS := DTS);")
    if not STAGE1:
        plant_models(w)
    w("")
    w("    (* ---- astronomical clock of the control ---- *)")
    w("    SUNC(Doy := CLK.Doy, TodH := CLK.TodH, Lat := SUN_LAT, Lon := SUN_LON, ZoneH := TO_REAL(SUN_ZONE) + SEL(CLK.Dst, 0.0, 1.0));")
    w("")
    w("    (* ---- the places: one OUTLET type each ---- *)")
    for i, o_ in enumerate(OUT, 1):
        x = o_["place"]
        w("    %s(Tout := WX_TOUT, WallS := CLK.WallS, Dow := CLK.Dow, DepMo := %s_DMO, DepTu := %s_DTU, DepWe := %s_DWE, DepTh := %s_DTH,"
          % (x, x, x, x, x))
        w("        DepFr := %s_DFR, DepSa := %s_DSA, DepSu := %s_DSU, HasCab := %s AND %s_CABEN, Meter := %d, Enabled := %s_EN,"
          % (x, x, x, lit(o_["cabin"]), x, METER[o_["meter"]], x))
        w("        I := M%s.I, ERegWh := M%s.RegWh, Grant := aGr[%d], CabGrant := aCGr[%d], Month := CLK.Month,"
          % (x, x, i, i))
        w("        NewMonth := CLK.NewMonth, Jumped := CLK.Jumped, TS := DTS, Par := aOPar, OneOff := %s_ONEOFF, ManOn := %s_MAN,"
          % (x, x))
        w("        Reset := %s_RST);" % x)
        w("    aRq[%d] := %s.Rq;\n    aCab[%d] := %s.CabRq;\n    aDep[%d] := %s.DepS;\n    aPlan[%d] := %s.PlanKW;\n    aServ[%d] := %s.SessS;"
          % (i, x, i, x, i, x, i, x, i, x))
    w("")
    w("    (* ---- the outlet feeder's group limit, once per model second ---- *)")
    w("    GRP_LIM := %s;" % ("OC_FEEDER" if STAGE1 else "MIN(OC_FEEDER, SITE.OutCap)"))
    w("    GRP(N := %d, LimitKW := GRP_LIM, CabKW := OC_CABKW, Tick := CLK.Tick, NowS := CLK.StdS, MaxStarts := OC_STARTS," % NP)
    w("        StartsS := OC_STARTSS, SliceS := OC_SLICE, Rq := aRq, CabRq := aCab, DepS := aDep, PlanKW := aPlan, Served := aServ,")
    w("        Grant := aGr, CabGrant := aCGr);")
    w("    GRP_KW := %s;" % " + ".join("M%s.PkW" % o_["place"] for o_ in OUT))
    w("    IF GRP_KW > GRP_LIM + 0.05 THEN\n        GRP_OVERS := GRP_OVERS + DTS;\n    ELSE\n        GRP_OVERS := 0.0;\n    END_IF;")
    w("    GRP_MAXOVER := MAX(GRP_MAXOVER, GRP_OVERS);\n    GRP_MAXKW := MAX(GRP_MAXKW, GRP_KW);")
    if not STAGE1:
        control(w)
    w("END_FOR;")
    w("")
    w("(* ---- copies for the page and the tests ---- *)")
    copies(w)
    if not STAGE1:
        page_code(w)
    return "\n".join(o) + "\n"


def plant_models(w):
    sl = S["slab"]
    for z in SNOW:
        x, n = "SN_" + z["id"], z["id"]
        w("    SL%s(PkW := SN%s.PowKW, Area := %.1f, Tout := WX_TOUT, FallMmH := WX_FALL, Rain := WX_RAIN, U := %.1f, C := %.1f,"
          % (n, n, z["area_m2"], sl["u"], sl["c"]))
        w("        Latent := %.1f, DryMmH := %.3f, DryAbove := %.1f, FilmMax := %.3f, Init := %s_INIT, TS := DTS);"
          % (sl["latent"], sl["dry_mm_h"], sl["dry_above_c"], sl["film_max_mm"], x))
        w("    %s_INIT := FALSE;" % x)
    gm = S["garage_model"]
    for z in GAR:
        x = z["id"]
        w("    GM%s(Speed := G%s.Speed, Q100 := GS_Q100_M3S, Vol := %.1f, LeakAch := %.2f, MovesH := %s_MOVES, CoG := %.2f, NoG := %.2f,"
          % (x, x, z["area_m2"] * z["height_m"], gm["leak_ach"], x, gm["co_g"], gm["no_g"]))
        w("        CoMg := %.2f, NoMg := %.2f, CoBg := %.2f, NoBg := %.3f, CoHold := %s_COH, NoHold := %s_NOH, CoBadInj := %s_COBAD,"
          % (gm["co_mg"], gm["no_mg"], gm["co_bg"], gm["no_bg"], x, x, x))
        w("        NoBadInj := %s_NOBAD, CoRngInj := %s_CORNG, NoRngInj := %s_NORNG, TS := DTS);" % (x, x, x))
    m = SA["model"]
    w("    SAM(HeatOn := SA.HeatOn, KW := SA_KWI, C := %.1f, UA := %.1f, UADoor := %.1f, Amb := %.1f, DoorOpen := SA_DOOR,"
      % (m["c"], m["ua"], m["ua_door"], m["amb"]))
    w("        ForceC := SA_FORCE, BadInj := SA_BADI, TS := DTS);")
    w("    LAM(En1 := LA.En1, En2 := LA.En2, En3 := LA.En3, En4 := LA.En4, Fan := LA.Fan, Heater := LA.Heater, RhHold := LA_RHH,")
    w("        TS := DTS, Start1 := LA_START1, Start2 := LA_START2, Start3 := LA_START3, Start4 := LA_START4);")
    for e in EVS:
        w("    IF %s_PLUG THEN\n        %s_KW := 3.0 * 0.23 * SITE.EvA;\n    ELSE\n        %s_KW := 0.0;\n    END_IF;" % (e, e, e))


def control(w):
    w("")
    w("    (* ---- snow zones ---- *)")
    for z in SNOW:
        x, n = "SN_" + z["id"], z["id"]
        w("    SN%s(TSlab := SL%s.TSlab, Wet := SL%s.Wet, Tout := WX_TOUT, Snowing := WX_SNOWING, FltTs := %s_FTS, FltWet := %s_FWET,"
          % (n, n, n, x, x))
        w("        KW := %.1f, Kind := %s_KIND, NSteps := %d, OnC := SN_ON_C, OffC := SN_OFF_C, AfterMin := SN_AFTER_MIN,"
          % (z["kw"], x, z["steps"]))
        w("        CutLo := SN_CUT_LO_C, CutHi := SN_CUT_HI_C, HoldEn := %s_HOLDEN, HoldC := SN_HOLD_C, HoldMax := SN_HOLD_MAX_C,"
          % x)
        w("        FbC := SN_FB_C, MaxPct := SITE.SnowPct, PriceExp := SITE.PriceEff = 2, TS := DTS);")
    w("")
    w("    (* ---- lighting ---- *)")
    w("    LUX(Lux := WX_LUX, Elev := SUNC.Elev, DarkLx := LS_DARK_LX, DarkS := LS_DARK_S, LightLx := LS_LIGHT_LX,")
    w("        LightS := LS_LIGHT_S, FltLx := LS_FLT_LX, FltS := LS_FLT_S, FltElev := LS_FLT_ELEV, TS := DTS, Reset := LUX_RST);")
    for g in GRP:
        x, n = "LT_" + g["id"], g["id"]
        w("    L%s(Kind := %d, TodH := CLK.TodH, Rise := SUNC.Rise, SunSet := SUNC.SunSet, OnMin := LS_ON_MIN, OffMin := LS_OFF_MIN,"
          % (n, KIND[g["kind"]]))
        w("        LuxDark := LUX.Dark, LuxOk := LUX.Ok, NightFrom := LS_NIGHT_FROM_H, NightTo := LS_NIGHT_TO_H,"
          " NightPct := LS_YARD_NIGHT_PCT,")
        w("        HoldS := LS_STAIR_HOLD_S, StairPct := LS_STAIR_NIGHT_PCT, I := %s_I, FltRatio := LS_LAMP_FLT_RATIO,"
          " FltS := LS_LAMP_FLT_S," % x)
        w("        LearnH := LS_LEARN_H, TS := DTS, Pir := %s_PIR, Reset := %s_RST);" % (x, x))
        w("    %s_I := L%s.Level / 100.0 * %.1f / 230.0 * (1.0 - LIMIT(0.0, %s_FAIL, 1.0));      (* lamp model *)"
          % (x, n, g["nominal_w"], x))
    w("")
    w("    (* ---- garage ---- *)")
    for z in GAR:
        x = z["id"]
        w("    G%s(CO := GM%s.CO, NO2 := GM%s.NO2, CoBad := GM%s.CoBad, NoBad := GM%s.NoBad, TodH := CLK.TodH, Minute := CLK.Minute,"
          % (x, x, x, x, x))
        w("        CoT1 := GS_CO1, CoT2 := GS_CO2, CoTA := GS_COA, NoT1 := GS_NO1, NoT2 := GS_NO2, NoTA := GS_NOA, Down := GS_DOWN,")
        w("        MinStageS := GS_MIN_STAGE_S, AlarmS := GS_ALARM_S, AirFrom := GS_AIR_FROM_H, AirTo := GS_AIR_TO_H,"
          " AirMin := GS_AIR_MIN,")
        w("        CoMax := GS_CO_MAX, NoMax := GS_NO_MAX, TS := DTS, Clear := %s_CLR);" % x)
    w("")
    w("    (* ---- sauna: today's booked slots as a bit mask ---- *)")
    w("    CASE CLK.Dow OF")
    for k in range(6):
        w("        %d:\n            SA_MASK := %s;" % (k, " + ".join("SEL(SB_%d_%d > 0, 0, %d)" % (k, h, 1 << j) for j, h in enumerate(SAUNA_H))))
    w("    ELSE\n        SA_MASK := 0;\n    END_CASE;")
    w("    SA(Mask := SA_MASK, FirstH := %d, NSlots := %d, TodS := CLK.TodS, WallS := CLK.WallS, HeatupMin := SA_HEATUP,"
      % (SAUNA_H[0], len(SAUNA_H)))
    w("        SetC := SA_SET, HystK := SA_HYST, MaxH := SA_MAXH, TripC := SA_TRIP, Temp := SAM.Temp, TempBad := SAM.Bad,")
    w("        DoorClosed := SAM.DoorClosed, Shed := SITE.SaunaOff, TS := DTS, Reset := SA_RST);")
    w("")
    w("    (* ---- laundry: the live slot and its apartment ---- *)")
    w("    LA_SLOT := -1;\n    LA_APT := 0;")
    for j, h in enumerate(LA_H):
        w("    IF CLK.TodS >= %d AND CLK.TodS < %d THEN\n        LA_SLOT := %d;\n    END_IF;" % (h * 3600, (h + LA["slot_len_h"]) * 3600, j))
    w("    CASE CLK.Dow OF")
    for k in range(7):
        w("        %d:\n            CASE LA_SLOT OF" % k)
        for j in range(len(LA_H)):
            w("                %d:\n                    LA_APT := LB_%d_%d;" % (j, k, j))
        w("            END_CASE;")
    w("    END_CASE;")
    w("    LA(SlotIdx := LA_SLOT, SlotApt := LA_APT, Tag := LA_TAG, TagN := LA_TAGN, I1 := LAM.I1, I2 := LAM.I2, I3 := LAM.I3,")
    w("        I4 := LAM.I4, Wh1 := LAM.Wh1, Wh2 := LAM.Wh2, Wh3 := LAM.Wh3, Wh4 := LAM.Wh4, RH := LAM.RH, ShedDry := SITE.DryOff,")
    w("        PriceExp := SITE.PriceEff = 2, RunA := %.2f, StopS := %.1f, FinishMin := %.1f, RhOn := DR_RHON, RhOff := DR_RHOFF,"
      % (LA["run_a"], LA["stop_s"], LA["finish_min"]))
    w("        RunOnMin := DR_RUNON, MaxH := DR_MAXH, HoldMin := DR_HOLD, WallS := CLK.WallS, TS := DTS);")
    w("")
    w("    (* ---- main meter model and the site budget ---- *)")
    w("    ST_PEV := %s;" % " + ".join(e + "_KW" for e in EVS))
    w("    ST_PDRY := SEL(LA.Heater, 0.0, DR_HKW);")
    w("    ST_PSA := SAM.PkW;")
    w("    ST_POUT := GRP_KW;")
    w("    ST_PSNOW := %s;" % " + ".join("SN%s.PowKW" % z["id"] for z in SNOW))
    w("    ST_PLIGHT := (%s) * 0.23;" % " + ".join("LT_%s_I" % g["id"] for g in GRP))
    w("    ST_PGAR := %s;" % " + ".join("GM%s.PkW" % z["id"] for z in GAR))
    w("    ST_PLA := LAM.PkW + SEL(LA.Fan, 0.0, DR_FKW);")
    w("    ST_PSITE := ST_BASE + ST_PEV + ST_PDRY + ST_PSA + ST_POUT + ST_PSNOW + ST_PLIGHT + ST_PGAR + ST_PLA;")
    w("    SITE(PSite := ST_PSITE, PEv := ST_PEV, PDry := ST_PDRY, PSauna := ST_PSA, POut := ST_POUT, PSnow := ST_PSNOW,")
    w("        DemEv := %s, DemDry := LA.Humid AND LA.DStep > 0, DemSauna := SA.Step = 1 OR SA.Step = 2," % " OR ".join(e + "_PLUG" for e in EVS))
    w("        DemOut := GRP_NGR + GRP_NWAIT > 0, DemSnow := %s, PMax := ST_PMAX," % " OR ".join("SN%s.Melting" % z["id"] for z in SNOW))
    w("        ShedS := %.1f, RestoreS := %.1f, MinOffS := %.1f, SnowMaxS := %.1f, Margin := %.1f, FeederKW := OC_FEEDER,"
      % (SI["shed_s"], SI["restore_s"], SI["min_off_s"], SI["snow_max_s"], SI["margin_kw"]))
    w("        EvMax := %.1f, EvMin := %.1f, Price := ST_PRICE, PriceBeat := ST_BEAT, StaleS := %.1f, NowS := CLK.StdS, TS := DTS,"
      % (S["ev"]["max_a"], S["ev"]["min_a"], S["price"]["stale_s"]))
    w("        TShed := aTSh, TRest := aTRs, BudReset := ST_BRST);")
    w("    IF SITE.L >= 6 THEN\n        ST_MINSNOW := MIN(ST_MINSNOW, MIN(%s));\n    END_IF;"
      % ", ".join("SEL(SN%s.Heat, 100.0, SN%s.Pct)" % (z["id"], z["id"]) for z in SNOW))


def copies(w):
    w("CLK_STD := CLK.StdS;\nCLK_WALL := CLK.WallS;\nCLK_TOD := CLK.TodS;\nCLK_H := CLK.Hour;\nCLK_MI := CLK.Minute;\nCLK_DOW := CLK.Dow;")
    w("CLK_DOY := CLK.Doy;\nCLK_Y := CLK.Year;\nCLK_MO := CLK.Month;\nCLK_D := CLK.MDay;\nCLK_DST := CLK.Dst;\nCLK_TODH := CLK.TodH;")
    w("SUN_RISE := SUNC.Rise;\nSUN_SET := SUNC.SunSet;\nSUN_NOON := SUNC.Noon;\nSUN_ELEV := SUNC.Elev;\nSUN_POLAR := SUNC.Polar;")
    w("SUN_DECL := SUNC.Decl;\nSUN_EOT := SUNC.EoT;")
    w("SUN_RH := TO_INT(SUNC.Rise * 60.0) / 60;\nSUN_RM := TO_INT(SUNC.Rise * 60.0) MOD 60;")
    w("SUN_SH := TO_INT(SUNC.SunSet * 60.0) / 60;\nSUN_SM := TO_INT(SUNC.SunSet * 60.0) MOD 60;")
    w("GRP_PLAN := GRP.PlanSum;\nGRP_NWAIT := GRP.NWait;\nGRP_NGR := GRP.NGrant;\nGRP_ROT := GRP.Rotations;\nGRP_LROT := GRP.LastRot;")
    w("GRP_RIN := GRP.RotIn;\nGRP_ROUT := GRP.RotOut;\nGRP_STARTS := GRP.Starts;\nGRP_DROPS := GRP.Drops;\nGRP_BURST := GRP.MaxBurst;")
    for i, o_ in enumerate(OUT, 1):
        x = o_["place"]
        for suf, src in [("ST", "State"), ("HEAT", "HeatOut"), ("CAB", "CabOut"), ("RQ", "Rq"), ("KW", "PkW"), ("LEAD", "Lead"),
                         ("TODEP", "ToDep"), ("DEPS", "DepS"), ("ONS", "OnS"), ("TON", "TOnS"), ("TOFF", "TOffS"), ("TOVL", "TOvl"),
                         ("TNL", "TNl"), ("NON", "NOn"), ("ETHIS", "EThis"), ("ELAST", "ELast"), ("EST", "Est"), ("NOLOAD", "NoLoad"),
                         ("MAXN", "MaxNote"), ("OVL", "Ovl"), ("SESS", "SessS"), ("WAIT", "Waited"), ("OOD", "OneOffDay")]:
            w("%s_%s := %s.%s;" % (x, suf, x, src))
        w("%s_GR := aGr[%d];\n%s_I := M%s.I;\n%s_TRUEWH := M%s.TrueWh;\n%s_TRUER := M%s.TrueRem;" % (x, i, x, x, x, x, x, x))
    if STAGE1:
        return
    for z in SNOW:
        x, n = "SN_" + z["id"], z["id"]
        for suf, src in [("STEP", "SN%s.Step"), ("STEPS", "SN%s.StepS"), ("HEAT", "SN%s.Heat"), ("PCT", "SN%s.Pct"),
                         ("STON", "SN%s.StepsOn"), ("KW", "SN%s.PowKW"), ("MELT", "SN%s.Melting"), ("ALM", "SN%s.Alm"),
                         ("AFTER", "SN%s.AfterLeft"), ("KWH", "SN%s.KWh"), ("ONH", "SN%s.OnH"), ("NSTART", "SN%s.TStart"),
                         ("TS", "SL%s.TSlab"), ("SNOWMM", "SL%s.SnowMm"), ("WATMM", "SL%s.WaterMm"), ("WET", "SL%s.Wet")]:
            w("%s_%s := %s;" % (x, suf, src % n))
    w("LUX_DARK := LUX.Dark;\nLUX_FLT := LUX.Fault;\nLUX_OK := LUX.Ok;\nLUX_TFLT := LUX.TFlt;")
    for gi, g in enumerate(GRP, 1):
        x, n = "LT_" + g["id"], g["id"]
        for suf, src in [("LVL", "Level"), ("LIT", "Lit"), ("MODE", "Mode"), ("HOLD", "HoldLeft"), ("BURN", "BurnH"),
                         ("LRN", "Learned"), ("INOM", "Inom"), ("ALM", "Alm"), ("CDARK", "ClockDark"), ("DARK", "Dark")]:
            w("%s_%s := L%s.%s;" % (x, suf, n, src))
        w("IF L%s.Lit AND NOT xLit[%d] THEN\n    %s_TON := CLK.WallS;\nEND_IF;\nIF xLit[%d] AND NOT L%s.Lit THEN\n    %s_TOFF := CLK.WallS;\nEND_IF;\nxLit[%d] := L%s.Lit;"
          % (n, gi, x, gi, n, x, gi, n))
    for z in GAR:
        x = z["id"]
        for suf, src in [("CO", "GM%s.CO"), ("NO", "GM%s.NO2"), ("STG", "G%s.Stage"), ("STGS", "G%s.StageS"), ("WHY", "G%s.Why"),
                         ("SPD", "G%s.Speed"), ("ALMG", "G%s.AlmGas"), ("ALMF", "G%s.AlmFlt"), ("COOK", "G%s.CoOk"),
                         ("NOOK", "G%s.NoOk"), ("UP", "G%s.TUp"), ("DOWN", "G%s.TDown"), ("SMAX", "G%s.StageMax"), ("KW", "GM%s.PkW"), ("LASTS", "G%s.LastS")]:
            w("%s_%s := %s;" % (x, suf, src % x))
    w("(* entrance alarm lamp: flashing at a gas alarm, steady on a sensor fault *)")
    w("xFlash := (xFlash + 1) MOD 10;")
    w("IF %s THEN\n    GAR_LMODE := 2;\nELSIF %s THEN\n    GAR_LMODE := 1;\nELSE\n    GAR_LMODE := 0;\nEND_IF;"
      % (" OR ".join("G%s.AlmGas" % z["id"] for z in GAR), " OR ".join("G%s.AlmFlt" % z["id"] for z in GAR)))
    w("GAR_LAMP := GAR_LMODE = 1 OR (GAR_LMODE = 2 AND xFlash < 5);\nGAR_PH := xFlash < 5;")
    for suf, src in [("STEP", "Step"), ("STEPS", "StepS"), ("HEAT", "HeatOn"), ("BLKS", "BlkS"), ("BLKE", "BlkE"), ("SESE", "SesE"),
                     ("START", "StartAt"), ("NOTE", "NoteDoor"), ("ALM", "Alm"), ("CAUSE", "Cause"), ("ONS", "OnS"),
                     ("TSTART", "TStart"), ("TEND", "TEnd"), ("THEAT", "THeat"), ("TOFFH", "TOffH"), ("TTRIP", "TTrip"),
                     ("NSTART", "NStart")]:
        w("SA_%s := SA.%s;" % (suf, src))
    w("SA_T := SAM.Temp;\nSA_KW := SAM.PkW;")
    w("IF SA.StartAt >= 0 THEN\n    SA_STH := TO_INT(SA.StartAt / 3600);\n    SA_STM := TO_INT((SA.StartAt MOD 3600) / 60);\nELSE\n    SA_STH := -1;\n    SA_STM := 0;\nEND_IF;")
    w("(* the sauna's apartment now: the slot of the running hour *)")
    w("SA_APT := 0;\nCASE CLK.Dow OF")
    for k in range(6):
        w("    %d:\n        CASE CLK.Hour OF" % k)
        for h in SAUNA_H:
            w("            %d:\n                SA_APT := SB_%d_%d;" % (h, k, h))
        w("        END_CASE;")
    w("END_CASE;")
    w("SA_APTS := SA_APT / 100;\nSA_APTN := SA_APT MOD 100;")
    w("(* sauna trend: a sample every 5 model minutes, 13 points (1 h) *)")
    w("iTr := TO_INT(CLK.TodS / 300);\nIF TO_REAL(iTr) <> xTr THEN\n    xTr := TO_REAL(iTr);")
    w("".join("    SA_TR%d := SA_TR%d;\n" % (k, k - 1) for k in range(12, 0, -1)) + "END_IF;\nSA_TR0 := SAM.Temp;")
    for k in range(1, 5):
        w("LA_EN%d := LA.En%d;\nLA_RUN%d := LA.Run%d;\nLA_I%d := LAM.I%d;\nLA_LEFT%d := LAM.Left%d;" % ((k,) * 8))
    for suf, src in [("STEP", "LA.Step"), ("STEPS", "LA.StepS"), ("SAPT", "LA.SesApt"), ("SWH", "LA.SesWh"), ("LAPT", "LA.LastApt"),
                     ("LWH", "LA.LastWh"), ("NBOOK", "LA.NBook"), ("NBAD", "LA.NTagBad"), ("TEND", "LA.TEnd"), ("TOFF", "LA.TOffAll"),
                     ("TRUEWH", "LAM.TrueWh"), ("KW", "LAM.PkW")]:
        w("LA_%s := %s;" % (suf, src))
    w("LA_LAPTS := LA.LastApt / 100;\nLA_LAPTN := LA.LastApt MOD 100;")
    w("LA_APTS := LA_APT / 100;\nLA_APTN := LA_APT MOD 100;\nLA_SAPTS := LA.SesApt / 100;\nLA_SAPTN := LA.SesApt MOD 100;")
    for suf, src in [("STEP", "LA.DStep"), ("STEPS", "LA.DStepS"), ("FAN", "LA.Fan"), ("HEAT", "LA.Heater"), ("HUMID", "LA.Humid"),
                     ("AFTER", "LA.AfterS"), ("RH", "LAM.RH")]:
        w("DR_%s := %s;" % (suf, src))
    w("DR_KW := ST_PDRY + SEL(LA.Fan, 0.0, DR_FKW);")
    for suf, src in [("L", "L"), ("STEPS", "StepS"), ("AVAIL", "Avail"), ("OVER", "Over"), ("OVERS", "OverS"), ("FITS", "FitS"),
                     ("EVA", "EvA"), ("DRYOFF", "DryOff"), ("SAOFF", "SaunaOff"), ("OUTCAP", "OutCap"), ("SNOWPCT", "SnowPct"),
                     ("SNOWLOCK", "SnowLock"), ("ALM", "AlmBudget"), ("PEFF", "PriceEff"), ("STALE", "Stale"), ("PAGE", "PriceAge"),
                     ("KWSTEP", "KwStep"), ("NSHED", "NShed"), ("NREST", "NRest")]:
        w("ST_%s := SITE.%s;" % (suf, src))
    w("ST_FLEX := ST_PEV + ST_PDRY + ST_PSA + ST_POUT + ST_PSNOW;")
    w("IF SITE.L < 6 THEN\n    ST_MINSNOW := 100.0;\nEND_IF;")
    for k in range(1, 7):
        w("ST_TSH%d := aTSh[%d];\nST_TRS%d := aTRs[%d];" % (k, k, k, k))
    for e in EVS:
        w("IF %s_PLUG THEN\n    %s_A := SITE.EvA;\nELSE\n    %s_A := 0.0;\nEND_IF;" % (e, e, e))


def page_code(w):
    w("")
    w("(* ---- booking table: stair and number of every cell for the page; edits of the selected cell ---- *)")
    cs = cells()
    for c in cs:
        w("%sS := %s / 100;\n%sN := %s MOD 100;" % (c, c, c, c))
    w("bv := 0;\nCASE BSEL OF")
    for i, c in enumerate(cs, 1):
        w("    %d:\n        bv := %s;" % (i, c))
    w("END_CASE;")
    w("bch := FALSE;")
    w("IF BCMD >= 1 AND BCMD <= 3 THEN\n    bv := BCMD * 100 + MAX(1, bv MOD 100);\n    bch := TRUE;")
    w("ELSIF BCMD >= 11 AND BCMD <= 19 THEN\n    bv := MAX(1, bv / 100) * 100 + BCMD - 10;\n    bch := TRUE;")
    w("ELSIF BCMD = 99 THEN\n    bv := 0;\n    bch := TRUE;\nEND_IF;\nBCMD := 0;")
    w("IF bch THEN\n    CASE BSEL OF")
    for i, c in enumerate(cs, 1):
        w("        %d:\n            %s := bv;" % (i, c))
    w("    END_CASE;\nEND_IF;")
    w("BSELV := bv;\nBSELS := bv / 100;\nBSELN := bv MOD 100;")
    w("")
    w("(* ---- outlet pop-up: the selected place's values into P_*, its edits back ---- *)")
    w("IF OSEL <> xSel THEN\n    xSel := OSEL;\n    xNew := TRUE;\nELSE\n    xNew := FALSE;\nEND_IF;")
    w("CASE OSEL OF")
    for i, o_ in enumerate(OUT, 1):
        x = o_["place"]
        w("    %d:" % i)
        w("        " + "\n        ".join("dd[%d] := %s_D%s;" % (k, x, DSUF[k]) for k in range(7)))
        w("        oo := %s_ONEOFF;\n        ood := %s.OneOffDay;" % (x, x))
    w("END_CASE;")
    w("pch := FALSE;")
    w("IF NOT xNew AND P_DCMD > 0 THEN\n    pd := LIMIT(0, P_DCMD / 10, 6);\n    pk := P_DCMD MOD 10;")
    w("    IF pk = 1 THEN\n        IF dd[pd] < 0 THEN\n            dd[pd] := 420;\n        ELSE\n            dd[pd] := MIN(1425, dd[pd] + 15);\n        END_IF;")
    w("    ELSIF pk = 2 THEN\n        IF dd[pd] >= 15 THEN\n            dd[pd] := dd[pd] - 15;\n        END_IF;")
    w("    ELSIF pk = 3 THEN\n        dd[pd] := -1;\n    ELSIF pk = 4 THEN\n        dd[pd] := 420;\n    END_IF;\n    pch := TRUE;\nEND_IF;")
    w("IF NOT xNew AND P_OCMD > 0 THEN")
    w("    IF P_OCMD = 1 THEN\n        IF oo < 0 THEN\n            oo := ((CLK.Hour + 1) * 60 + 15 * (CLK.Minute / 15)) MOD 1440;\n        ELSE\n            oo := (oo + 15) MOD 1440;\n        END_IF;")
    w("    ELSIF P_OCMD = 2 AND oo >= 15 THEN\n        oo := oo - 15;\n    ELSIF P_OCMD = 3 THEN\n        oo := -1;")
    w("    ELSIF P_OCMD = 4 THEN\n        oo := ((CLK.Hour + 1) * 60 + 15 * (CLK.Minute / 15)) MOD 1440;\n    END_IF;\n    pch := TRUE;\nEND_IF;")
    w("P_DCMD := 0;\nP_OCMD := 0;")
    w("(* one IF per place, not one CASE: a CASE of 24 long branches failed the native code generation *)")
    for i, o_ in enumerate(OUT, 1):
        x = o_["place"]
        w("IF OSEL = %d THEN" % i)
        w("        IF pch THEN")
        w("            " + "\n            ".join("%s_D%s := dd[%d];" % (x, DSUF[k], k) for k in range(7)))
        w("            %s_ONEOFF := oo;\n        END_IF;" % x)
        w("        IF NOT xNew THEN")
        w("            IF P_CMD = 1 THEN\n                %s_MAN := TRUE;\n            ELSIF P_CMD = 2 THEN\n                %s_MAN := FALSE;" % (x, x))
        w("            ELSIF P_CMD = 3 THEN\n                %s_RST := TRUE;\n            ELSIF P_CMD = 4 THEN\n                %s_CABEN := NOT %s_CABEN;" % (x, x, x))
        w("            ELSIF P_CMD = 5 THEN\n                %s_EN := NOT %s_EN;\n            ELSIF P_CMD = 6 THEN\n                %s_PLUG := NOT %s_PLUG;\n            END_IF;\n        END_IF;"
          % (x, x, x, x))
        w("        P_NUM := %d;\n        P_APTS := %d;\n        P_APTN := %d;\n        P_METER := %d;\n        P_HASCAB := %s;"
          % (int(x[1:]), apt(o_["apartment"]) // 100, apt(o_["apartment"]) % 100, METER[o_["meter"]], lit(o_["cabin"])))
        for suf in ["ST", "HEAT", "CAB", "I", "KW", "LEAD", "TODEP", "ETHIS", "ELAST", "EST", "NOLOAD", "MAXN", "OVL", "SESS", "MAN",
                    "EN", "CABEN", "PLUG", "GR"]:
            w("        P_%s := %s_%s;" % (suf, x, suf))
        w("        IF %s.DepS >= 0 THEN\n            P_DEPH := TO_INT((%s.DepS MOD 86400) / 3600);\n            P_DEPM := TO_INT((%s.DepS MOD 3600) / 60);"
          "\n            P_ONH := TO_INT((%s.OnS MOD 86400) / 3600);\n            P_ONM := TO_INT((%s.OnS MOD 3600) / 60);\n        END_IF;"
          % (x, x, x, x, x))
        w("        P_DEPN := %s.DepS < 0 OR NOT %s.Cold;" % (x, x))
        w("END_IF;")
    w("P_CMD := 0;")
    for k in range(7):
        w("P_D%dN := dd[%d] < 0;\nP_D%dH := MAX(0, dd[%d]) / 60;\nP_D%dM := MAX(0, dd[%d]) MOD 60;" % (k, k, k, k, k, k))
    w("P_OON := oo < 0;\nP_OOH := MAX(0, oo) / 60;\nP_OOM := MAX(0, oo) MOD 60;\nP_OOTOM := oo >= 0 AND ood > CLK.WallDays;")
    w("")
    w("(* ---- counts for the top bar ---- *)")
    alarms = ["%s_OVL" % o_["place"] for o_ in OUT] + ["SN_%s_ALM" % z["id"] for z in SNOW] + ["LUX_FLT"] + \
             ["LT_%s_ALM" % g["id"] for g in GRP] + ["%s_ALMG" % z["id"] for z in GAR] + ["%s_ALMF" % z["id"] for z in GAR] + \
             ["SA_ALM", "ST_ALM"]
    notes = ["%s_NOLOAD" % o_["place"] for o_ in OUT] + ["%s_MAXN" % o_["place"] for o_ in OUT] + ["SA_NOTE", "ST_STALE"]
    w("(* plain counting: a sum of 50 SEL terms in one expression failed the native code generation *)")
    for var, items in [("AL_N", alarms), ("NT_N", notes), ("OUT_NHEAT", ["%s_HEAT" % o_["place"] for o_ in OUT]),
                       ("OUT_NPLUG", ["%s_PLUG" % o_["place"] for o_ in OUT])]:
        w("%s := 0;" % var)
        for it in items:
            w("IF %s THEN\n    %s := %s + 1;\nEND_IF;" % (it, var, var))


OPAR = ['OC_T1', 'OC_T2', 'OC_T3', 'OC_T4', 'OC_T5', 'OC_H1', 'OC_H2', 'OC_H3', 'OC_H4', 'OC_H5', 'OC_NONE', 'OC_HYST', 'OC_AFTER', 'OC_CABMIN', 'OC_CABBELOW', 'OC_CABKW', 'OC_MAXH', 'OC_NLA', 'OC_NLS', 'OC_OVA', 'OC_OVS', 'OC_EST', 'OC_GRACE']

POUS = ["FB_CLOCK", "FB_SUN", "FB_OUTLET", "FB_OUTSIM", "FB_GROUP"]
POUS_FULL = ["FB_SNOW", "FB_SLAB", "FB_LUX", "FB_LIGHT", "FB_GARAGE", "FB_GAS", "FB_SAUNA", "FB_SAUNASIM", "FB_LAUNDRY",
             "FB_LAUSIM", "FB_SITE"]


def write():
    dd_ = os.path.join(HERE, "src", PROGRAM)
    os.makedirs(dd_, exist_ok=True)
    open(os.path.join(dd_, "Variables.var"), "w").write(main_vars())
    open(os.path.join(dd_, "Code.st"), "w").write(main_code())
    pous = POUS + ([] if STAGE1 else POUS_FULL)
    prog = {
        "name": NAME,
        "base": BASE,
        "pous": [{"name": p, "kind": "FunctionBlock"} for p in pous] + [{"name": PROGRAM, "kind": "Program"}],
        "tasks": [{"name": "Cyclic100", "interval_ms": 100, "instances": [{"name": INSTANCE, "program": PROGRAM}]}],
        "target": {"ip": PLC_IP},
        "hmi_server": {"login": False, "rest": True},
    }
    if os.path.exists(os.path.join(HERE, "hmi.py")) and not STAGE1:
        prog["hmi"] = "hmi.py"
    json.dump(prog, open(os.path.join(HERE, "program.json"), "w"), indent=1)
    print("%s: %d places, target %s, base %s" % (NAME, NP, PLC_IP, BASE))


if __name__ == "__main__":
    write()
