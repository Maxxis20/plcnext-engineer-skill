"""Stage B parts of MAIN (the site): written by gen.py when it builds the whole site (not --stage A).
Clock with hour / day / month pulses, the site model (FB_SITE), the price from the bridge (FB_PRICEIN) or the
profile, FB_SPOT, the peak limit and its ladder (FB_PEAK), the EV scheduler (FB_SCHED), PV surplus (FB_PVS), the
caps per charger, metering (FB_METER per register), KPIs (FB_KPI) and the session log (FB_SLOG).

Names (program instance M, flagged { EHMI }):
    S_*   site model     SP_*  spot price      PI_*  price intake      PK_*  peak limit / ladder
    SC_*  scheduler      PV_*  PV surplus      MT_<m>_*  meter <m>     KP_*  KPIs      SL_*  session log
    PR<h>, PK<h>, PL<h>  price, known, planned EV kWh of hour h (0..47) for the price page"""
import os


def lit(v):
    return repr(float(v))


class B:
    def __init__(self, chargers, site, decl, env):
        self.ch, self.s, self.decl, self.env = chargers, site, decl, env
        self.lad = site["ladder"]
        assert len(self.lad) <= 8
        self.k = {}
        for i, st in enumerate(self.lad, 1):
            self.k[st.get("load", st["kind"])] = i
        self.meters = site["meters"]
        b = site["building"]
        self.month_peak = "KP.PeakKWh * 60.0 / TO_REAL(MAX(PK_PERIOD, 1))"   # the month's highest period, as kW
        self.maxkw = {"IMP": 250, "EXP": 70, "PV": 70, "HVAC": 200, "LIGHT": 80, "KIT": 50, "EV": 140, "LIFT": 20}

    # ---------------------------------------------------------------------------------------------------------
    def vars(self):
        d = self.decl
        p, pk, pv, b, g = self.s["price"], self.s["peak"], self.s["pv"], self.s["building"], self.s["grid"]
        v = [
            "    (* ---- stage B: the site ---- *)",
            d("BLD_MODE", "INT", "1", "0 flat bench building (stage A tests), 1 the site model"),
            d("DAYN", "DINT", None, "model day"),
            d("HOUR", "INT", None, "model hour"),
            d("MINU", "INT", None, "model minute"),
            d("WDAY", "INT", None, "weekday 0 Monday"),
            d("MONTHD", "INT", None, "days into the model month (30 days)"),
            d("MONTH_ROLL", "BOOL", None, "test: start a new month now"),
            d("HOURP", "BOOL", None, None, None),
            d("DAYP", "BOOL", None, None, None),
            d("MONTHP", "BOOL", None, None, None),
            d("xHour", "INT", "-1", None, None),
            d("xDay", "DINT", "-1", None, None),
            d("S_NIGHTKW", "REAL", lit(b["night_kw"]), "model: base load at night, kW"),
            d("S_DAYKW", "REAL", lit(b["day_kw"]), "model: base load by day, kW"),
            d("S_STEPKW", "REAL", "0.0", "model: step on the base load, kW (test)"),
            d("S_NONOISE", "BOOL", None, "model: no noise, no lift runs (test)"),
            d("S_CLOUD", "REAL", "0.0", "model: cloud 0..1"),
            d("S_EHDEM1", "BOOL", None, "model: heating 1 wants heat"),
            d("S_EHDEM2", "BOOL", None, None),
            d("S_EHDEM3", "BOOL", None, None),
            d("S_VENTON", "BOOL", "TRUE", "model: ventilation running"),
            d("REG_SETIDX", "INT", "0", "test: register 1..8 to set"),
            d("REG_SETVAL", "DINT", "0", "test: value, Wh"),
            d("EVA1", "REAL", None, "EV current on grid L1 (model), A"),
            d("EVA2", "REAL", None, None),
            d("EVA3", "REAL", None, None),
        ]
        for n in ["BLDKW", "PVKW", "IMPKW", "EVKW", "HVACKW", "LIGHTKW", "KITKW", "LIFTKW", "UNMKW", "HWKW", "EHKW",
                  "VENTKW", "TANKT", "CLOUDF", "HWSET"]:
            v.append(d("S_" + n, "REAL", None, None))
        for n in ["HWON", "EHON1", "EHON2", "EHON3", "VENTSB"]:
            v.append(d("S_" + n, "BOOL", None, None))
        for m in self.meters:
            v.append(d("REG_" + m["id"], "DINT", None, "register %s, Wh" % m["name"]))
            v.append(d("TRUE_" + m["id"], "DINT", None, "model truth %s, Wh" % m["name"]))
        v += [
            d("EV_KWH", "REAL", "0.0", "test: EV energy since reset, kWh"),
            d("EVGRID_KWH", "REAL", "0.0", "test: EV energy taken from the grid since reset, kWh"),
            d("PRICE_SRC", "INT", "1", "price source: 0 the bridge (MQTT), 1 the built-in profile"),
            d("PI_OK", "BOOL", None, "bridge: connected, complete, valid, beat moving"),
            d("PI_CONN", "BOOL", None, None),
            d("PI_STATE", "INT", None, None),
            d("PI_MSGS", "UDINT", None, None),
            d("PI_HOUR", "INT", None, None),
            d("PI_KNOWN", "INT", None, None),
            d("PI_TOMOK", "BOOL", None, None),
            d("SP_FORCEINV", "BOOL", None, "test: prices not valid"),
            d("SP_TOMMISS", "BOOL", None, "test: tomorrow not published (profile)"),
            d("SP_PROFDAY", "DINT", "0", "model day on which the profile's today applies"),
        ]
        for n, t in [("VALID", "BOOL"), ("ALMINV", "BOOL"), ("ALMTOM", "BOOL"), ("PNOW", "REAL"), ("COSTNOW", "REAL"),
                     ("EXPNOW", "REAL"), ("SPREAD", "REAL"), ("PMIN", "REAL"), ("PMAX", "REAL"), ("RANK", "INT"),
                     ("SIGNAL", "INT"), ("NKNOWN", "INT"), ("VERSION", "DINT"), ("PRECOOL", "REAL")]:
            v.append(d("SP_" + n, t, None, None))
        v += [
            d("PK_LIMIT", "REAL", lit(pk["limit_kw"]), "peak limit, kW"),
            d("PK_PERIOD", "INT", str(pk["period_min"]), "period, min (60 / 15)"),
            d("PK_RAISE", "BOOL", "TRUE" if pk["raise_to_month_peak"] else "FALSE", "raise the limit to the month's peak"),
            d("PK_RESETMAX", "BOOL", None, "test: clear the period maximum and the event log"),
        ]
        for n, t in [("EKWH", "REAL"), ("P1M", "REAL"), ("FC", "REAL"), ("LIM", "REAL"), ("TREM", "REAL"),
                     ("STEP", "INT"), ("SHEDT", "REAL"), ("RESTT", "REAL"), ("FROZEN", "BOOL"), ("ALMNR", "BOOL"),
                     ("LASTKWH", "REAL"), ("MAXKWH", "REAL"), ("SHEDS", "DINT"), ("RESTS", "DINT"), ("EVN", "INT"),
                     ("FCPCT", "REAL")]:
            v.append(d("PK_" + n, t, None, None))
        for k in range(1, len(self.lad) + 1):
            for n, t in [("SHED", "BOOL"), ("ST", "INT"), ("T", "REAL"), ("KW", "REAL"), ("AV", "BOOL")]:
                v.append(d("PK_%s%d" % (n, k), t, None, None))
        for k in range(1, 17):
            v.append(d("PK_EV%d" % k, "INT", None, None))
            v.append(d("PK_EVT%d" % k, "DINT", None, None))
        for m in self.meters:
            x = "MT_" + m["id"]
            v += [d(x + "_ROLD", "DINT", "0", "meter replacement: old meter's final reading, Wh"),
                  d(x + "_RNEW", "DINT", "0", "meter replacement: new meter's start reading, Wh"),
                  d(x + "_RAPPLY", "BOOL", None, "meter replacement: apply (pulse)")]
            for n, t in [("TOT", "REAL"), ("HOUR", "DINT"), ("PHOUR", "DINT"), ("DAY", "DINT"), ("PDAY", "DINT"),
                         ("MONTH", "DINT"), ("FLAG", "BOOL"), ("PFLAG", "BOOL"), ("ALM", "BOOL"), ("ROLLS", "DINT"),
                         ("REJ", "DINT"), ("LAST", "DINT")]:
                v.append(d("%s_%s" % (x, n), t, None, None))
        for n in ["IMPH", "IMPPH", "IMPD", "IMPM", "EXPD", "PVD", "CONSD", "CONSM", "COSTH", "COSTPH", "COSTD", "COSTPD",
                  "COSTM", "SCD", "SCM", "SSD", "SSM", "CO2D", "PEAK", "TOP1", "TOP2", "TOP3"]:
            v.append(d("KP_" + n, "REAL", None, None))
        for n in ["PEAKS", "TOP1S", "TOP2S", "TOP3S"]:
            v.append(d("KP_" + n, "DINT", None, None))
        v += [d("SL_PAGE", "INT", "0", "session log page 0..19"), d("SL_COUNT", "DINT", None, None),
              d("SL_STORED", "INT", None, None)]
        for ln in range(1, 11):
            for n, t in [("NO", "DINT"), ("CH", "INT"), ("START", "DINT"), ("END", "DINT"), ("KWH", "REAL"),
                         ("SPOT", "REAL"), ("COST", "REAL"), ("PAUSES", "INT"), ("DEP", "INT"), ("RISK", "BOOL")]:
                v.append(d("SL_%d_%s" % (ln, n), t, None, None))
        v += [d("PV_SURPLUS", "REAL", None, "export + PV-mode EV, kW"), d("SC_REPLANS", "DINT", None, None),
              d("SC_NRISK", "INT", None, None), d("SC_LASTS", "DINT", None, None)]
        for h in range(48):
            v.append(d("PR%d" % h, "REAL", None, None))
            v.append(d("KN%d" % h, "BOOL", None, None))
            v.append(d("PL%d" % h, "REAL", None, None))
        return v

    def pous(self):
        return ["FB_MQTT_SUB", "FB_JSON_NUM", "FB_PRICEIN", "FB_SITE", "FB_SPOT", "FB_PEAK", "FB_SCHED", "FB_PVS", "FB_METER", "FB_KPI", "FB_SLOG", "FB_FLOW"]

    def ch_vars(self):
        return [("REQKWH", "REAL", "0.0", "kWh wanted by the departure (0 unknown)"),
                ("PVMODE", "INT", "0", "0 off, 1 PV surplus only, 2 blend"),
                ("CAPPK", "REAL", None, "cap of the peak ladder, A"),
                ("CAPE", "REAL", None, "cap of schedule / PV, A"),
                ("CAPPV", "REAL", None, "cap of PV mode, A"),
                ("PVACT", "BOOL", None, "PV session active"),
                ("SMODE", "INT", None, "scheduler: 0 none, 1 at once, 2 planned, 3 at risk, 4 cheap only, 5 done"),
                ("RISK", "BOOL", None, "departure at risk"),
                ("PLANC", "REAL", None, "planned spot cost, c"),
                ("DEPH", "REAL", None, "hours to the departure (-1 none)"),
                ("EVHK", "REAL", None, "EV kWh this hour"),
                ("EVDK", "REAL", None, "EV kWh today"),
                ("EVMK", "REAL", None, "EV kWh this month"),
                ("SSPOT", "REAL", None, "session spot cost, c"),
                ("SCOST", "REAL", None, "session total cost, c")]

    def instances(self):
        v = ["    SITE : FB_SITE;", "    PI : FB_PRICEIN;", "    SP : FB_SPOT;", "    PK : FB_PEAK;",
             "    SC : FB_SCHED;", "    PVS : FB_PVS;", "    xInit : BOOL;"]
        for a, t, r in [("LiveP", "REAL", "0..47"), ("ProfT", "REAL", "0..23"), ("ProfM", "REAL", "0..23"),
                        ("Pr", "REAL", "0..47"), ("Kn", "BOOL", "0..47"), ("BldFc", "REAL", "0..47"),
                        ("pkKW", "REAL", "1..8"), ("pkAv", "BOOL", "1..8"), ("pkMinOff", "REAL", "1..8"),
                        ("pkMaxOff", "REAL", "1..8"), ("pkMinOn", "REAL", "1..8"), ("pkShed", "BOOL", "1..8"),
                        ("pkSt", "INT", "1..8"), ("pkT", "REAL", "1..8"), ("pkLog", "INT", "1..16"), ("pkEvT", "DINT", "1..16"),
                        ("sPlug", "BOOL", "1..16"), ("sReq", "REAL", "1..16"), ("sKWh", "REAL", "1..16"),
                        ("sPhK", "BOOL", "1..16"), ("sCapS", "REAL", "1..16"), ("sRisk", "BOOL", "1..16"),
                        ("sMode", "INT", "1..16"), ("sCost", "REAL", "1..16"), ("sPlan", "REAL", "1..768"),
                        ("pvMode", "INT", "1..16"), ("pvPlug", "BOOL", "1..16"), ("pvKW", "REAL", "1..16"),
                        ("pvCap", "REAL", "1..16"), ("pvAct", "BOOL", "1..16"), ("pvStT", "REAL", "1..16"),
                        ("pvSpT", "REAL", "1..16")]:
            v.append("    a%s : ARRAY[%s] OF %s;" % (a, r, t))
        for m in self.meters:
            v.append("    MTR_%s : FB_METER;" % m["id"])
        v += ["    KP : FB_KPI;", "    SL : FB_SLOG;", "    slEv : BOOL;", "    slCh : INT;", "    slStart : DINT;",
              "    slEnd : DINT;", "    slKWh : REAL;", "    slSpot : REAL;", "    slCost : REAL;", "    slPauses : INT;",
              "    slDep : INT;", "    slRisk : BOOL;"]
        for a, t in [("kEvH", "REAL"), ("kEvD", "REAL"), ("kEvM", "REAL"), ("kSess", "REAL"), ("kSpot", "REAL"),
                     ("kCost", "REAL"), ("xRisk", "BOOL")]:
            v.append("    a%s : ARRAY[1..16] OF %s;" % (a, t))
        v.append("    aXLog : ARRAY[1..16] OF DINT;")
        v.append("    aXDone : ARRAY[1..16] OF DINT;    (* model s the session's kWh were reached, -1 not yet *)")
        v.append("    aXPlug : ARRAY[1..16] OF BOOL;")
        v += ["    iB : INT;", "    hB : INT;", "    xB : REAL;"] + self.hmi_inst()
        return v

    # ---------------------------------------------------------------------------------------------------------
    def hmi_vars(self):
        d = self.decl
        v = ["    (* ---- the page ---- *)", d("FSEL", "INT", "0", "charger of the pop-up, 0 closed"),
             d("P_DEPCMD", "INT", "0", "pop-up: 1 departure +1 h, 2 -1 h, 3 unknown")]
        for n in ["ST", "NPH", "NPAUSE", "SMODE", "DEPHR", "DEPMI", "CLS", "PVMODE"]:
            v.append(d("P_" + n, "INT", None, None))
        for n in ["OFFER", "ALLOC", "CAP", "G1", "G2", "G3", "KWH", "SOC", "DEPH", "SCOSTE", "PLANCE", "REQKWH"]:
            v.append(d("P_" + n, "REAL", None, None))
        for n in ["SINGLE", "RISK", "ALC", "ALF", "PAUSE", "PVACT", "DEPTOM"]:
            v.append(d("P_" + n, "BOOL", None, None))
        for h in range(48):
            v.append(d("P_PL%d" % h, "REAL", None, None))
            v.append(d("PC%d" % h, "INT", None, None))
        for h in range(24):
            v.append(d("SH%d" % h, "BOOL", None, None))
        for n in ["FL_GRID", "FL_PV", "FL_BLD", "FL_EV", "KP_PEAKD", "KP_PEAKH", "KP_PEAKMI", "AL_N", "AL_CH"]:
            v.append(d(n, "INT", None, None))
        for n in ["KP_COSTDE", "KP_COSTME", "PK_TREMM"] + ["PK_TM%d" % k for k in range(1, len(self.lad) + 1)]:
            v.append(d(n, "REAL", None, None))
        return v

    def hmi_inst(self):
        return ["    FLG : FB_FLOW;", "    FLP : FB_FLOW;", "    FLB : FB_FLOW;", "    FLE : FB_FLOW;", "    xSel : INT;",
                "    xNew : BOOL;", "    xCls : INT;", "    xPv : INT;", "    xReq : REAL;", "    xPcVer : DINT := -1;",
                "    nB : INT;", "    dB : INT;", "    jB : INT;", "    aPc : ARRAY[0..47] OF INT;", "    aSh : ARRAY[0..23] OF BOOL;"]

    def hmi_code(self, w):
        w("(* ---- the page: pop-up of the selected charger (FSEL), its edits, flow marks, price classes ---- *)")
        w("IF FSEL <> xSel THEN\n    xSel := FSEL;\n    xNew := TRUE;\nELSE\n    xNew := FALSE;\nEND_IF;")
        w("CASE FSEL OF")
        for i, c in enumerate(self.ch, 1):
            x = c["id"]
            w("%d:\n    IF NOT xNew THEN" % i)
            w("        IF P_CLS <> xCls THEN\n            %s_CLS := LIMIT(1, P_CLS, 3);\n        END_IF;" % x)
            w("        IF P_PVMODE <> xPv THEN\n            %s_PVMODE := LIMIT(0, P_PVMODE, 2);\n        END_IF;" % x)
            w("        IF P_REQKWH <> xReq THEN\n            %s_REQKWH := LIMIT(0.0, P_REQKWH, 100.0);\n        END_IF;" % x)
            w("        IF P_DEPCMD = 1 THEN\n            IF %s_DEP < 0 THEN\n                %s_DEP := CLKS - CLKS MOD 3600 + 3600;"
              "\n            ELSE\n                %s_DEP := %s_DEP + 3600;\n            END_IF;" % (x, x, x, x))
            w("        ELSIF P_DEPCMD = 2 AND %s_DEP - 3600 > CLKS THEN\n            %s_DEP := %s_DEP - 3600;" % (x, x, x))
            w("        ELSIF P_DEPCMD = 3 THEN\n            %s_DEP := -1;\n        END_IF;\n    END_IF;" % x)
            for a in ["ST", "OFFER", "ALLOC", "CAP", "G1", "G2", "G3", "NPH", "SINGLE", "KWH", "SOC", "NPAUSE", "PAUSE",
                      "SMODE", "RISK", "ALC", "ALF", "PVACT", "DEPH", "CLS", "PVMODE", "REQKWH"]:
                w("    P_%s := %s_%s;" % (a, x, a))
            w("    P_SCOSTE := %s_SCOST / 100.0;\n    P_PLANCE := %s_PLANC / 100.0;" % (x, x))
            w("    P_DEPHR := TO_INT((%s_DEP MOD 86400) / 3600);\n    P_DEPMI := TO_INT((%s_DEP MOD 3600) / 60);" % (x, x))
            w("    P_DEPTOM := %s_DEP >= 0 AND %s_DEP / 86400 > CLKS / 86400;" % (x, x))
            for h in range(48):
                w("    P_PL%d := aSPlan[%d];" % (h, (i - 1) * 48 + h + 1))
        w("END_CASE;")
        w("P_DEPCMD := 0;\nxCls := P_CLS;\nxPv := P_PVMODE;\nxReq := P_REQKWH;")
        w("FLG(KW := S_IMPKW);\nFL_GRID := FLG.Ph;\nFLP(KW := S_PVKW);\nFL_PV := FLP.Ph;\nFLB(KW := S_BLDKW);\nFL_BLD := FLB.Ph;"
          "\nFLE(KW := S_EVKW);\nFL_EV := FLE.Ph;")
        w("IF SP.Version <> xPcVer THEN\n    xPcVer := SP.Version;\n    FOR hB := 0 TO 47 DO\n        nB := 0;\n        dB := (hB / 24) * 24;"
          "\n        FOR jB := dB TO dB + 23 DO\n            IF aKn[jB] AND aPr[jB] < aPr[hB] THEN\n                nB := nB + 1;\n            END_IF;"
          "\n        END_FOR;\n        IF NOT aKn[hB] THEN\n            aPc[hB] := 0;\n        ELSIF nB < 6 THEN\n            aPc[hB] := 1;"
          "\n        ELSIF nB >= 18 THEN\n            aPc[hB] := 2;\n        ELSE\n            aPc[hB] := 0;\n        END_IF;\n    END_FOR;\nEND_IF;")
        for h in range(48):
            w("PC%d := aPc[%d];" % (h, h))
        w("IF DAYP THEN\n    FOR hB := 0 TO 23 DO\n        aSh[hB] := FALSE;\n    END_FOR;\nEND_IF;")
        w("IF PK.Step > 0 AND HOUR >= 0 AND HOUR <= 23 THEN\n    aSh[HOUR] := TRUE;\nEND_IF;")
        for h in range(24):
            w("SH%d := aSh[%d];" % (h, h))
        w("KP_COSTDE := KP_COSTD / 100.0;\nKP_COSTME := KP_COSTM / 100.0;\nPK_TREMM := PK_TREM / 60.0;")
        for k in range(1, len(self.lad) + 1):
            w("PK_TM%d := PK_T%d / 60.0;" % (k, k))
        w("KP_PEAKD := TO_INT(KP_PEAKS / 86400);\nKP_PEAKH := TO_INT((KP_PEAKS MOD 86400) / 3600);"
          "\nKP_PEAKMI := TO_INT((KP_PEAKS MOD 3600) / 60);")
        w("AL_CH := 0;")
        for c in self.ch:
            w("IF %s_ALC OR %s_ALF THEN\n    AL_CH := AL_CH + 1;\nEND_IF;" % (c["id"], c["id"]))
        w("AL_N := AL_CH;")
        for a in ["MC_ALM", "SP_ALMINV", "SP_ALMTOM", "PK_ALMNR", "LM_IMBALM"]:
            w("IF %s THEN\n    AL_N := AL_N + 1;\nEND_IF;" % a)

    def init(self, w):
        p = self.s["price"]
        w("IF NOT xInit THEN")
        w("    xInit := TRUE;")
        for i, x in enumerate(p["today"]):
            w("    aProfT[%d] := %s;" % (i, lit(x)))
        for i, x in enumerate(p["tomorrow"]):
            w("    aProfM[%d] := %s;" % (i, lit(x)))
        for k, st in enumerate(self.lad, 1):
            w("    aPkMinOff[%d] := %s;\n    aPkMaxOff[%d] := %s;\n    aPkMinOn[%d] := %s;"
              % (k, lit(st["min_off_min"] * 60), k, lit(st["max_off_min"] * 60), k, lit(st["min_on_min"] * 60)))
        w("END_IF;")
        w("")
        mq = p["mqtt"]
        w("(* ---- the price from the bridge (MQTT, wall time) ---- *)")
        w("PI(Enable := PRICE_SRC = 0, BrokerIP := '%s', BrokerPort := %d, ClientId := '%s', Topic := '%s', TS := 0.1,"
          % (self.env["broker"], mq["port"], mq["client_id"], mq["topic"]))
        w("   LiveP := aLiveP);")
        w("PI_OK := PI.OK;\nPI_CONN := PI.Connected;\nPI_STATE := PI.MqState;\nPI_MSGS := PI.Msgs;\nPI_HOUR := PI.Hour;"
          "\nPI_KNOWN := PI.Known;\nPI_TOMOK := PI.TomOK;")
        w("")

    def clock(self, w):
        w("    (* calendar of the model clock: hour, day, month (30 model days) pulses *)")
        w("    HOURP := FALSE;\n    DAYP := FALSE;\n    MONTHP := FALSE;")
        w("    IF TICK THEN")
        w("        DAYN := CLKS / 86400;\n        HOUR := TO_INT((CLKS MOD 86400) / 3600);"
          "\n        MINU := TO_INT((CLKS MOD 3600) / 60);\n        WDAY := TO_INT(DAYN MOD 7);")
        w("        IF HOUR <> xHour THEN\n            HOURP := xHour >= 0;\n            xHour := HOUR;\n        END_IF;")
        w("        IF DAYN <> xDay THEN\n            DAYP := xDay >= 0;\n            xDay := DAYN;"
          "\n            MONTHD := MONTHD + 1;\n            IF MONTHD >= 30 THEN\n                MONTHD := 0;"
          "\n                MONTHP := TRUE;\n            END_IF;\n        END_IF;")
        w("        IF MONTH_ROLL THEN\n            MONTH_ROLL := FALSE;\n            MONTHD := 0;\n            MONTHP := TRUE;"
          "\n        END_IF;")
        w("    END_IF;")

    def site(self, w, ev_terms):
        """after the cars: EV per grid phase into the site model; main current from it (BLD_MODE 1)"""
        k = self.k
        for p in (1, 2, 3):
            w("    xB := %s;" % ev_terms[p])
            w("    IF BLD_MODE = 1 THEN\n        EVA%d := xB;\n    ELSE\n        MT%d := BLD%d + xB;\n    END_IF;" % (p, p, p))
        w("    SITE(Tick := TICK, NowS := CLKS, TS := DTS, NightKW := S_NIGHTKW, DayKW := S_DAYKW, StepKW := S_STEPKW,")
        w("        NoNoise := S_NONOISE, Cloud := S_CLOUD, HwSet := SP.HwSet, HwShed := aPkShed[%d], EhDem1 := S_EHDEM1,"
          % k["HW"])
        w("        EhDem2 := S_EHDEM2, EhDem3 := S_EHDEM3, EhShed1 := aPkShed[%d], EhShed2 := aPkShed[%d],"
          " EhShed3 := aPkShed[%d]," % (k["EH1"], k["EH2"], k["EH3"]))
        w("        VentOn := S_VENTON, VentSetback := aPkShed[%d], E1 := EVA1, E2 := EVA2, E3 := EVA3, BldFc := aBldFc,"
          % k["VENT"])
        w("        SetIdx := REG_SETIDX, SetVal := REG_SETVAL);")
        w("    IF BLD_MODE = 1 THEN\n        BLD1 := SITE.B1;\n        BLD2 := SITE.B2;\n        BLD3 := SITE.B3;"
          "\n        MT1 := SITE.I1;\n        MT2 := SITE.I2;\n        MT3 := SITE.I3;\n        S_IMPKW := SITE.ImpKW;"
          "\n    ELSE\n        S_IMPKW := (MT1 + MT2 + MT3) * 0.23;\n    END_IF;")
        w("    EV_KWH := EV_KWH + SITE.EvKW * DTS / 3600.0;")
        w("    EVGRID_KWH := EVGRID_KWH + MIN(SITE.EvKW, MAX(SITE.ImpKW, 0.0)) * DTS / 3600.0;")

    def pre(self, w):
        """before the chargers, every call: spot, peak, scheduler, PV, the caps"""
        k, ch = self.k, self.ch
        w("    (* ---- spot price ---- *)")
        w("    SP(Src := PRICE_SRC, Tick := TICK, NowS := CLKS, LiveOK := PI.OK, LiveHour := PI.Hour, LiveKnown := PI.Known,")
        w("        ForceInvalid := SP_FORCEINV, TomMissing := SP_TOMMISS, ProfDay := SP_PROFDAY, LiveP := aLiveP,")
        w("        ProfToday := aProfT, ProfTom := aProfM, Pr := aPr, Kn := aKn);")
        w("    (* ---- peak ladder: what each stage could shed now ---- *)")
        e3 = " OR ".join("(%s.Offer > 0.0 AND %s_CLS = 3)" % (c["id"], c["id"]) for c in ch)
        e3kw = " + ".join("SEL(%s_CLS = 3, 0.0, (%s.G1 + %s.G2 + %s.G3) * 0.23)" % (c["id"], c["id"], c["id"], c["id"]) for c in ch)
        e6 = " OR ".join("%s.Offer > 6.0" % c["id"] for c in ch)
        e6kw = " + ".join("MAX(0.0, %s.Offer - 6.0) * TO_REAL(MAX(%s.NPh, 1)) * 0.23" % (c["id"], c["id"]) for c in ch)
        w("    aPkAv[%d] := %s;" % (k["ev3"], e3))
        w("    aPkKW[%d] := %s;" % (k["ev3"], e3kw))
        w("    aPkAv[%d] := %s;" % (k["ev6"], e6))
        w("    aPkKW[%d] := %s;" % (k["ev6"], e6kw))
        w("    aPkAv[%d] := SITE.HwOn OR aPkShed[%d];\n    aPkKW[%d] := %s;" % (k["HW"], k["HW"], k["HW"], lit(self.lad[k["HW"] - 1]["kw"])))
        for j in (1, 2, 3):
            kk = k["EH%d" % j]
            w("    aPkAv[%d] := S_EHDEM%d;\n    aPkKW[%d] := %s;" % (kk, j, kk, lit(self.lad[kk - 1]["kw"])))
        w("    aPkAv[%d] := S_VENTON;\n    aPkKW[%d] := %s;" % (k["VENT"], k["VENT"], lit(self.lad[k["VENT"] - 1]["kw"])))
        pk = self.s["peak"]
        w("    PK(Tick := TICK, NowS := CLKS, ImpKW := S_IMPKW, LimitKW := PK_LIMIT, PeriodMin := PK_PERIOD,")
        w("        ShedMarg := %s, ShedDly := %s, RestMarg := %s, RestDly := %s, FreezeS := %s, RaiseToPeak := PK_RAISE,"
          % (lit(pk["shed_margin_pct"]), lit(pk["shed_delay_s"]), lit(pk["restore_margin_pct"]), lit(pk["restore_delay_s"]),
             lit(pk["freeze_last_s"])))
        w("        MonthPeakKW := %s, NSt := %d, StKW := aPkKW, StAvail := aPkAv," % (self.month_peak, len(self.lad)))
        w("        StMinOff := aPkMinOff, StMaxOff := aPkMaxOff, StMinOn := aPkMinOn, Shed := aPkShed, StState := aPkSt,")
        w("        StT := aPkT, ResetMax := PK_RESETMAX, EvLog := aPkLog, EvT := aPkEvT);")
        w("    (* ---- EV scheduler and PV surplus ---- *)")
        for i, c in enumerate(ch, 1):
            x, n = c["id"], c["id"][2:]
            w("    aSPlug[%d] := CAR%s.Plugged;\n    aSReq[%d] := %s_REQKWH;\n    aSKWh[%d] := %s.SessKWh;\n    aSPhK[%d] := %s.PhKnown;"
              % (i, n, i, x, i, x, i, x))
            w("    aPvMode[%d] := %s_PVMODE;\n    aPvPlug[%d] := %s.Cand;\n    aPvKW[%d] := (%s.G1 + %s.G2 + %s.G3) * 0.23;"
              % (i, x, i, x, i, x, x, x))
        w("    SC(N := %d, Tick := TICK, NowS := CLKS, Valid := SP.Valid AND NOT SP.AlmTomMissing, Version := SP.Version," % len(ch))
        w("        LimitKW := PK_LIMIT, Signal := SP.Signal, Pr := aPr, Kn := aKn, BldFc := aBldFc, Plug := aSPlug,")
        w("        Cls := aCls, Dep := aDep, ReqKWh := aSReq, SessKWh := aSKWh, PhK := aSPhK, Single := aSingle,")
        w("        CapS := aSCapS, Risk := aSRisk, Mode := aSMode, PlanKWh := aSPlan, PlanCost := aSCost);")
        w("    PVS(N := %d, Tick := TICK, ExportKW := -S_IMPKW, Mode := aPvMode, Plug := aPvPlug, EvKW := aPvKW,"
          % len(ch))
        w("        Single := aSingle, CapPV := aPvCap, Act := aPvAct, StT := aPvStT, SpT := aPvSpT);")
        w("    (* ---- caps: peak ladder, then schedule or PV ---- *)")
        for i, c in enumerate(ch, 1):
            x = c["id"]
            w("    IF aPkShed[%d] AND %s_CLS = 3 THEN\n        %s_CAPPK := 0.0;\n    ELSIF aPkShed[%d] THEN\n        %s_CAPPK := 6.0;"
              "\n    ELSE\n        %s_CAPPK := %s_MAXA;\n    END_IF;" % (k["ev3"], x, x, k["ev6"], x, x, x))
            w("    IF %s_PVMODE > 0 THEN\n        IF aSMode[%d] = 2 OR aSMode[%d] = 3 THEN\n            %s_CAPE := MAX(aPvCap[%d], aSCapS[%d]);"
              "\n        ELSE\n            %s_CAPE := aPvCap[%d];\n        END_IF;\n    ELSE\n        %s_CAPE := aSCapS[%d];\n    END_IF;"
              % (x, i, i, x, i, i, x, i, x, i))

    def cap(self, i, c):
        x, n = c["id"], c["id"][2:]
        return "MIN(%s_CAPOP, MIN(%s_MAXA, MIN(CAR%s.ReqA, MIN(%s_CAPPK, %s_CAPE))))" % (x, x, n, x, x)

    def post(self, w):
        """after the load management: metering, KPIs, session log"""
        regs = {"IMP": "RegImp", "EXP": "RegExp", "PV": "RegPv", "HVAC": "RegHvac", "LIGHT": "RegLight",
                "KIT": "RegKit", "EV": "RegEv", "LIFT": "RegLift"}
        w("    (* ---- metering: one FB_METER per register ---- *)")
        for m in self.meters:
            x = m["id"]
            w("    MTR_%s(Reg := SITE.%s, MaxKW := %s, Tick := TICK, NowS := CLKS, HourP := HOURP, DayP := DAYP, MonthP := MONTHP,"
              % (x, regs[x], lit(self.maxkw[x])))
            w("        ReplOld := MT_%s_ROLD, ReplNew := MT_%s_RNEW, ReplApply := MT_%s_RAPPLY);" % (x, x, x))
        w("    KP(Tick := TICK, NowS := CLKS, HourP := HOURP, DayP := DAYP, MonthP := MONTHP, dImpWh := MTR_IMP.DeltaWh,")
        w("        dExpWh := MTR_EXP.DeltaWh, dPvWh := MTR_PV.DeltaWh, CostNow := SP.CostNow, ExpNow := SP.ExpNow,")
        w("        SpotNow := SP.PNow, Co2G := %s, N := %d, TS := DTS, EvKW := aPvKW, Plug := aSPlug, EvHourKWh := akEvH,"
          % (lit(self.s["price"]["co2_g_kwh"]), len(self.ch)))
        w("        EvDayKWh := akEvD, EvMonthKWh := akEvM, SessKWh := akSess, SessSpotC := akSpot, SessCostC := akCost);")
        w("    (* ---- session log: one line when a charger's session ends ---- *)")
        w("    slEv := FALSE;")
        for i, c in enumerate(self.ch, 1):
            x = c["id"]
            w("    IF CAR%s.Plugged AND NOT aXPlug[%d] THEN\n        aXDone[%d] := -1;\n    END_IF;\n    aXPlug[%d] := CAR%s.Plugged;"
              % (c["id"][2:], i, i, i, c["id"][2:]))
            w("    IF aXDone[%d] < 0 AND %s_REQKWH > 0.0 AND %s.SessKWh >= %s_REQKWH - 0.1 THEN\n        aXDone[%d] := CLKS;\n    END_IF;"
              % (i, x, x, x, i))
            w("    IF aSRisk[%d] THEN\n        axRisk[%d] := TRUE;\n    END_IF;" % (i, i))
            w("    IF NOT slEv AND %s.LogCnt <> aXLog[%d] THEN" % (x, i))
            w("        aXLog[%d] := %s.LogCnt;\n        slEv := TRUE;\n        slCh := %d;\n        slStart := %s.LastStart;"
              "\n        slEnd := %s.LastEnd;\n        slKWh := %s.LastKWh;\n        slSpot := akSpot[%d];\n        slCost := akCost[%d];"
              "\n        slPauses := %s.LastPauses;\n        slRisk := axRisk[%d];\n        axRisk[%d] := FALSE;"
              % (i, x, i, x, x, x, i, i, x, i, i))
            w("        IF %s_DEP < 0 OR %s_REQKWH <= 0.0 THEN\n            slDep := -1;\n        ELSIF aXDone[%d] >= 0 AND aXDone[%d] <= %s_DEP THEN"
              "\n            slDep := 1;\n        ELSE\n            slDep := 0;\n        END_IF;" % (x, x, i, i, x))
            w("    END_IF;")
        w("    SL(Ev := slEv, Ch := slCh, StartS := slStart, EndS := slEnd, KWh := slKWh, SpotC := slSpot, CostC := slCost,")
        w("        Pauses := slPauses, DepMet := slDep, RiskFlag := slRisk, Page := SL_PAGE);")

    def copies(self, w):
        site_pairs = [("BLDKW", "BldKW"), ("PVKW", "PvKW"), ("EVKW", "EvKW"), ("HVACKW", "HvacKW"),
                      ("LIGHTKW", "LightKW"), ("KITKW", "KitchKW"), ("LIFTKW", "LiftsKW"), ("UNMKW", "UnmetKW"),
                      ("HWKW", "HwKW"), ("EHKW", "EhKW"), ("VENTKW", "VentKW"), ("TANKT", "TankT"), ("CLOUDF", "CloudF"),
                      ("HWON", "HwOn"), ("EHON1", "EhOn1"), ("EHON2", "EhOn2"), ("EHON3", "EhOn3")]
        for a, b in site_pairs:
            w("S_%s := SITE.%s;" % (a, b))
        w("S_VENTSB := aPkShed[%d];\nS_HWSET := SP.HwSet;" % self.k["VENT"])
        regs = {"IMP": "RegImp", "EXP": "RegExp", "PV": "RegPv", "HVAC": "RegHvac", "LIGHT": "RegLight",
                "KIT": "RegKit", "EV": "RegEv", "LIFT": "RegLift"}
        for i, m in enumerate(self.meters, 1):
            w("REG_%s := SITE.%s;\nTRUE_%s := SITE.TrueWh[%d];" % (m["id"], regs[m["id"]], m["id"], i))
        for a, b in [("VALID", "Valid"), ("ALMINV", "AlmInvalid"), ("ALMTOM", "AlmTomMissing"), ("PNOW", "PNow"),
                     ("COSTNOW", "CostNow"), ("EXPNOW", "ExpNow"), ("SPREAD", "Spread"), ("PMIN", "PMin"),
                     ("PMAX", "PMax"), ("RANK", "Rank"), ("SIGNAL", "Signal"), ("NKNOWN", "NKnown"),
                     ("VERSION", "Version"), ("PRECOOL", "PreCool")]:
            w("SP_%s := SP.%s;" % (a, b))
        for a, b in [("EKWH", "EKWh"), ("P1M", "P1m"), ("FC", "Fc"), ("LIM", "Lim"), ("TREM", "TRem"), ("STEP", "Step"),
                     ("SHEDT", "ShedT"), ("RESTT", "RestT"), ("FROZEN", "Frozen"), ("ALMNR", "AlmNotReach"),
                     ("LASTKWH", "LastPeriodKWh"), ("MAXKWH", "MaxPeriodKWh"), ("SHEDS", "Sheds"), ("RESTS", "Restores"),
                     ("EVN", "EvN")]:
            w("PK_%s := PK.%s;" % (a, b))
        w("PK_FCPCT := PK.Fc / MAX(PK.Lim, 1.0) * 100.0;")
        for k in range(1, len(self.lad) + 1):
            w("PK_SHED%d := aPkShed[%d];\nPK_ST%d := aPkSt[%d];\nPK_T%d := aPkT[%d];\nPK_KW%d := aPkKW[%d];\nPK_AV%d := aPkAv[%d];"
              % ((k, k) * 5))
        for k in range(1, 17):
            w("PK_EV%d := aPkLog[%d];\nPK_EVT%d := aPkEvT[%d];" % (k, k, k, k))
        for m in self.meters:
            x = m["id"]
            for a, b in [("TOT", "TotKWhR"), ("HOUR", "HourWh"), ("PHOUR", "PrevHourWh"), ("DAY", "DayWh"),
                         ("PDAY", "PrevDayWh"), ("MONTH", "MonthWh"), ("FLAG", "Flag"), ("PFLAG", "PrevFlag"),
                         ("ALM", "Alm"), ("ROLLS", "Rolls"), ("REJ", "Rejects"), ("LAST", "Last")]:
                w("MT_%s_%s := MTR_%s.%s;" % (x, a, x, b))
        for a, b in [("IMPH", "ImpHourKWh"), ("IMPPH", "ImpPrevHourKWh"), ("IMPD", "ImpDayKWh"), ("IMPM", "ImpMonthKWh"),
                     ("EXPD", "ExpDayKWh"), ("PVD", "PvDayKWh"), ("CONSD", "ConsDayKWh"), ("CONSM", "ConsMonthKWh"),
                     ("COSTH", "CostHourC"), ("COSTPH", "CostPrevHourC"), ("COSTD", "CostDayC"), ("COSTPD", "CostPrevDayC"),
                     ("COSTM", "CostMonthC"), ("SCD", "SelfConsDay"), ("SCM", "SelfConsMonth"), ("SSD", "SelfSuffDay"),
                     ("SSM", "SelfSuffMonth"), ("CO2D", "Co2DayKg"), ("PEAK", "PeakKWh"), ("TOP1", "Top1KWh"),
                     ("TOP2", "Top2KWh"), ("TOP3", "Top3KWh"), ("PEAKS", "PeakAtS"), ("TOP1S", "Top1S"),
                     ("TOP2S", "Top2S"), ("TOP3S", "Top3S")]:
            w("KP_%s := KP.%s;" % (a, b))
        w("SL_COUNT := SL.Count;\nSL_STORED := SL.Stored;")
        for ln in range(1, 11):
            for a, b in [("NO", "No"), ("CH", "Ch"), ("START", "StartS"), ("END", "EndS"), ("KWH", "KWh"),
                         ("SPOT", "SpotC"), ("COST", "CostC"), ("PAUSES", "Pauses"), ("DEP", "Dep"), ("RISK", "Risk")]:
                w("SL_%d_%s := SL.L%d%s;" % (ln, a, ln, b))
        for i, c in enumerate(self.ch, 1):
            x = c["id"]
            w("%s_EVHK := akEvH[%d];\n%s_EVDK := akEvD[%d];\n%s_EVMK := akEvM[%d];\n%s_SSPOT := akSpot[%d];\n%s_SCOST := akCost[%d];"
              % (x, i, x, i, x, i, x, i, x, i))
        w("PV_SURPLUS := PVS.SurplusKW;\nSC_REPLANS := SC.Replans;\nSC_NRISK := SC.NRisk;\nSC_LASTS := SC.LastS;")
        n = len(self.ch)
        for h in range(48):
            terms = " + ".join("aSPlan[%d]" % (i * 48 + h + 1) for i in range(n))
            w("PR%d := aPr[%d];\nKN%d := aKn[%d];\nPL%d := %s;" % (h, h, h, h, h, terms))
        for i, c in enumerate(self.ch, 1):
            x = c["id"]
            w("%s_CAPPV := aPvCap[%d];\n%s_PVACT := aPvAct[%d];\n%s_SMODE := aSMode[%d];\n%s_RISK := aSRisk[%d];"
              "\n%s_PLANC := aSCost[%d];" % (x, i, x, i, x, i, x, i, x, i))
            w("IF %s_DEP >= 0 THEN\n    %s_DEPH := TO_REAL(%s_DEP - CLKS) / 3600.0;\nELSE\n    %s_DEPH := -1.0;\nEND_IF;"
              % (x, x, x, x))
