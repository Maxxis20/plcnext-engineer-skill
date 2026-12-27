#!/usr/bin/env python3
"""dhtest.py - the recorded rows of README "Checked and not checked" again, over REST (page server with "rest": true),
SIM TRUE, after the FB_PI repair (conditional integration). Each row prints pass/fail and the values;
the result goes to $DH_RES/dhtest.json.

  N  normal state, outdoor -5 degC, tapping 6 l/min: settles (TE1 within 1 K of 58 and steady 60 s); recorded on
     2026-11-22: TE1 57.5 / SP 58.0 / TV1 39 %, TE2A 44.75 / SP 45.25 / TV2 23 %, both pumps on, no alarm
  (a pump "stops": P*_ST 2, drawn red; P*_RUN is the run command and stays on, the trip stops the pump)
  T2 P2 trip: P2 stops, P2 fault and common alarm on, TV2 to 0 %, TE2A falls; trip cleared: P2 runs, fault off,
     TV2 controls again and TE2A comes back within 1 K of its set value
  T1 P1 trip: P1 stops, P1 fault and common alarm on, TV1 keeps controlling (TE1 within 1 K of 58); cleared: no alarm
  O  outdoor step -5 to -15 degC: TE2B follows at once, TE2B_F slowly (900 s filter), HEAT_SP starts to rise

    PXC_URL=https://<controller> python3 dhtest.py [N T2 T1 O]"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "devlib"))
import px                                            # noqa: E402

I = "DH."
RES = os.environ.get("DH_RES") or os.path.join(HERE, "results")
LOG = {"when": time.strftime("%Y-%m-%d %H:%M:%S"), "build": os.environ.get("DH_BUILD", ""), "rows": []}


def rd(*n):
    v = px.read(*[I + x for x in n])
    return {x: v[I + x] for x in n}


def wr(**kv):
    px.put({I + k: v for k, v in kv.items()})


def row(name, ok, what, vals):
    LOG["rows"].append({"row": name, "ok": bool(ok), "what": what, "values": vals})
    print("%-3s %-4s %s %s" % (name, "pass" if ok else "FAIL", what, json.dumps(vals)))
    return ok


def watch(names, until, seconds, every=1.0):
    end = time.time() + seconds
    while time.time() < end:
        s = rd(*names)
        if until(s):
            return s
        time.sleep(every)
    return None


MAIN = ("TE1", "DHW_SP", "TV1", "TE2A", "HEAT_SP", "TV2", "P1_RUN", "P2_RUN", "P1_ST", "P2_ST", "ALARM_SUM", "P1_FAULT", "P2_FAULT",
        "TE2B", "TE2B_F", "TOUT")


def settled(seconds=900):
    """TE1 within 1 K of its set value and TE2A within 1 K of its own, both moving less than 0.1 K over 60 s"""
    end, hist = time.time() + seconds, []
    while time.time() < end:
        s = rd(*MAIN)
        hist.append(s)
        old = [h for h in hist[-61:]]
        if len(old) > 60 and all(abs(float(s[k]) - float(old[0][k])) < 0.1 for k in ("TE1", "TE2A")) \
                and abs(float(s["TE1"]) - float(s["DHW_SP"])) < 1.0 and abs(float(s["TE2A"]) - float(s["HEAT_SP"])) < 1.0:
            return s
        time.sleep(1.0)
    return None


def N():
    wr(SIM=True, TOUT=-5.0, DHW_TAP=6.0, P1_TRIP=False, P2_TRIP=False, DHW_ENABLE=True, HEAT_ENABLE=True)
    s = settled()
    if not s:
        return row("N", False, "did not settle in 900 s", rd(*MAIN))
    return row("N", s["P1_RUN"] and s["P2_RUN"] and not s["ALARM_SUM"] and 0.0 < float(s["TV1"]) < 100.0
               and 0.0 < float(s["TV2"]) < 100.0,
               "normal state settled, both pumps on, no alarm, both valves controlling (recorded 2026-11-22: TE1 57.5 "
               "TV1 39, TE2A 44.75 / 45.25 TV2 23)", {k: s[k] for k in MAIN})


def T2():
    s0 = rd(*MAIN)
    wr(P2_TRIP=True)
    s = watch(MAIN, lambda x: int(x["P2_ST"]) == 2 and x["P2_FAULT"] and x["ALARM_SUM"] and float(x["TV2"]) == 0.0, 10)
    time.sleep(30)
    s1 = rd(*MAIN)
    ok = row("T2", bool(s) and float(s1["TE2A"]) < float(s0["TE2A"]) - 0.2,
             "P2 trip: P2 stops, fault and common alarm on, TV2 0 %, TE2A falls (30 s)",
             {"before": s0["TE2A"], "after 30 s": s1["TE2A"], "TV2": s1["TV2"]})
    wr(P2_TRIP=False)
    s = watch(MAIN, lambda x: int(x["P2_ST"]) == 1 and not x["P2_FAULT"] and not x["ALARM_SUM"]
              and abs(float(x["TE2A"]) - float(x["HEAT_SP"])) < 1.0, 600)
    return row("T2r", bool(s) and ok, "trip cleared: P2 runs, no alarm, TE2A back within 1 K of its set value "
               "(600 s at most)", {k: (s or rd(*MAIN))[k] for k in ("TE2A", "HEAT_SP", "TV2", "P2_ST", "ALARM_SUM")})


def T1():
    wr(P1_TRIP=True)
    s = watch(MAIN, lambda x: int(x["P1_ST"]) == 2 and x["P1_FAULT"] and x["ALARM_SUM"], 10)
    time.sleep(30)
    s1 = rd(*MAIN)
    ok = row("T1", bool(s) and 0.0 < float(s1["TV1"]) < 100.0 and abs(float(s1["TE1"]) - float(s1["DHW_SP"])) < 1.0,
             "P1 trip: P1 stops, fault and common alarm on, TV1 keeps controlling (30 s)",
             {k: s1[k] for k in ("TE1", "DHW_SP", "TV1", "P1_ST", "P1_FAULT", "ALARM_SUM")})
    wr(P1_TRIP=False)
    s = watch(MAIN, lambda x: int(x["P1_ST"]) == 1 and not x["ALARM_SUM"], 10)
    return row("T1r", bool(s) and ok, "trip cleared: P1 runs, no alarm", rd("P1_ST", "ALARM_SUM"))


def O():
    s0 = rd(*MAIN)
    wr(TOUT=-15.0)
    time.sleep(5)
    s1 = rd(*MAIN)
    time.sleep(55)
    s2 = rd(*MAIN)
    wr(TOUT=-5.0)
    return row("O", abs(float(s1["TE2B"]) + 15.0) < 0.5 and float(s0["TE2B_F"]) > float(s2["TE2B_F"]) > -14.0
               and float(s2["HEAT_SP"]) > float(s0["HEAT_SP"]),
               "outdoor -5 to -15: TE2B at once, TE2B_F slowly, HEAT_SP rises (5 s / 60 s)",
               {"TE2B 5 s": s1["TE2B"], "TE2B_F": [s0["TE2B_F"], s2["TE2B_F"]], "HEAT_SP": [s0["HEAT_SP"], s2["HEAT_SP"]]})


def main():
    which = sys.argv[1:] or ["N", "T2", "T1", "O"]
    # what the running program was built from: SRCID, written into the project at build time (pxproj.py)
    try:
        LOG["sources"] = rd("SRCID")["SRCID"] or "build without a fingerprint"
    except Exception as e:                           # noqa: BLE001
        LOG["sources"] = "not read: %s" % e
    ok = all([{"N": N, "T2": T2, "T1": T1, "O": O}[w]() for w in which])
    os.makedirs(RES, exist_ok=True)
    json.dump(LOG, open(os.path.join(RES, "dhtest.json"), "w"), indent=1)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
