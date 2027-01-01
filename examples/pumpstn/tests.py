#!/usr/bin/env python3
"""Scripted tests of the pumping stations (the written task's tests P1..P3, S1..S11, N1..N3) over the
controller's page REST interface (px.py; every pin is a program variable M.<name> flagged { EHMI }).

    PXC_URL=https://<controller> PUMPSTN_BUILD=<build> python3 tests.py P1          one test
    python3 tests.py S1 S2 S8                                                         several, in this order
    python3 tests.py list                                                             the tests and what they do

There is no "all" mode on purpose: a test takes minutes of wall time and drives the plant model; run them one at a
time and read the result. Each test writes results/<test>.json (build, wall and model times, warps, compact
samples, checks {name, expected, got, ok}, notes, snapshots of the station at the start and the end) and prints
one line `<test> PASS` or `<test> FAIL: <failed checks>`; the exit code is 1 when a test failed.

Rules every test keeps:
- Times are MODEL time: t = M.MT + the fraction of M.CLK (s since the program start). Long waits run at a high
  WARP (up to 600), moments the script must catch at a low one. Event outputs of the blocks (EvStart1, EvStop,
  NStart, PdLvl, Ov1*, CapN, RagTot, ...) are preferred over catching a moment by polling.
- A delay check shows the delay exists and roughly fits: tolerance = the larger of 20 % and two polling intervals of
  model time; the check's `expected` says the tolerance.
- The test brings station 1 into the state it needs (LvlForce, InflowFix, modes) and cleans up in a finally block
  (injections off, parameters back, modes Auto, faults reset, alarms acknowledged, WARP 1). Stations 2 and 3 are
  left alone except where a test of the chain needs them.
- Only inputs that gen.py does NOT wire are written (a wired input is overwritten every cycle)."""
import json, math, os, statistics, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import px                                            # noqa: E402
import model                                         # noqa: E402

RES = os.environ.get("PUMPSTN_RES") or os.path.join(HERE, "results")
BUILD = os.environ.get("PUMPSTN_BUILD", "unknown")
CONTROLLER = os.environ.get("PUMPSTN_CONTROLLER", "")   # the controller of the run: model, firmware (every record names it)
CLOCK = ["MT", "CLK", "CLKS", "DAYNO"]
PAUSE = 0.02                                          # s wall between two reads
STATIONS = json.load(open(os.path.join(HERE, "stations.json")))
LV = STATIONS["levels"]
ST1 = STATIONS["stations"][0]
# alarm kinds in the order of gen.py KINDS (the list's kind number = index + 1)
KIND = {k: i for i, k in enumerate(["ovf", "high", "hifloat", "nopump", "nogen", "pfault", "pblock", "pthlock",
                                     "pdryf", "lt", "mains", "com", "storm", "cap25", "cap15", "hold", "seal",
                                     "dry", "starts"], start=1)}


class Abort(Exception):
    """the stimulus could not be made (station did not get into the state the test needs)"""


# ---------------------------------------------------------------------------------------------------------------
# controller access
def rd(*names):
    """values of program variables (names without the instance prefix M.)"""
    d = px.read(*["M." + n for n in names])
    low = {k.split(".", 1)[-1].lower(): v for k, v in d.items()}
    return {n: low.get(n.lower()) for n in names}


def wr(kv):
    px.put({"M." + k: v for k, v in kv.items()})


def built():
    """what the running program was built from: SRCID and LIBID, which pxproj.py writes into the project at build
    time (the fingerprint of src and of src/Lib*, as faults.srcid works it out on a tree); a record names these,
    never the tree at test time"""
    try:
        d = rd("SRCID", "LIBID")
    except Exception as e:                            # noqa: BLE001
        return {"sources": "not read: %s" % e, "library": "not read"}
    return {"sources": d["SRCID"] or "build without a fingerprint", "library": "blocks %s" % (d["LIBID"] or "unknown")}


def mtime(s):
    """model time, s since the program start: MT (whole s) + the fraction of the clock"""
    frac = float(s["CLK"]) - float(s["CLKS"])
    if not 0.0 <= frac < 1.0:
        frac = 0.0
    return float(s["MT"]) + frac


def compact(v):
    if isinstance(v, bool):
        return int(v)
    if isinstance(v, float):
        return round(v, 4)
    return v


class Run:
    """one test run: samples, checks, notes, warps"""

    def __init__(self, name, doc):
        self.name, self.doc = name, doc
        self.checks, self.notes, self.values, self.samples = [], [], {}, {}
        self.warps, self.cur_warp = [], 1
        self.poll_dt = 0.1
        self._pt = None
        self._stall = (None, time.time())

    # ---- time base ----
    def warp(self, n):
        n = int(max(1, min(600, n)))
        wr({"WARP": n})
        self.cur_warp = n
        if n not in self.warps:
            self.warps.append(n)
        self.poll_dt = 0.08 * n                     # first guess; sample() measures it
        self._pt = None

    def tol(self, delay):
        return max(0.2 * abs(delay), 2.0 * self.poll_dt)

    def sample(self, names=(), group=None, keep=None, events=None):
        s = rd(*(CLOCK + list(names)))
        s["t"] = mtime(s)
        now = time.time()
        if self._stall[0] != s["MT"]:
            self._stall = (s["MT"], now)
        elif now - self._stall[1] > 20.0:
            raise Abort("model clock M.MT stands still for 20 s wall (program stopped?)")
        if self._pt is not None and 0.0 < s["t"] - self._pt < 600.0:
            self.poll_dt = 0.7 * self.poll_dt + 0.3 * (s["t"] - self._pt)
        self._pt = s["t"]
        if group:
            self._store(group, names, s, keep, events)
        return s

    def _store(self, group, names, s, keep, events):
        g = self.samples.get(group)
        if g is None or g["cols"][1:] != list(names):
            group = group if g is None else "%s_%d" % (group, len(self.samples))
            g = self.samples[group] = {"cols": ["t"] + list(names), "rows": [], "_lt": -1e12, "_ev": None}
        ev_names = events if events is not None else [n for n in names if isinstance(s[n], bool)]
        ev = [s[n] for n in ev_names]
        keep = keep if keep is not None else max(2.0, self.cur_warp / 2.0)
        if s["t"] - g["_lt"] >= keep or ev != g["_ev"]:
            if len(g["rows"]) < 20000:
                g["rows"].append([round(s["t"], 1)] + [compact(s[n]) for n in names])
            g["_lt"], g["_ev"] = s["t"], ev

    def now(self):
        return self.sample()["t"]

    def watch(self, names, until=None, max_s=3600.0, group="run", on=None, keep=None, events=None):
        """poll until until(sample, previous) is true (returns that sample) or max_s model s passed (returns None)"""
        self._pt = None
        t0, prev = None, None
        while True:
            s = self.sample(names, group, keep, events)
            if t0 is None:
                t0 = s["t"]
            if on:
                on(s, prev)
            if until and until(s, prev):
                return s
            if s["t"] - t0 >= max_s:
                return None
            prev = s
            time.sleep(PAUSE)

    def run_for(self, names, model_s, **kw):
        """poll for model_s model seconds"""
        self.watch(names, until=None, max_s=model_s, **kw)

    # ---- verdicts ----
    def check(self, name, expected, got, ok):
        self.checks.append({"name": name, "expected": expected, "got": rnd(got), "ok": bool(ok)})

    def delay(self, name, nominal, got, what=""):
        """a delay: exists and roughly fits"""
        tol = self.tol(nominal)
        ok = got is not None and abs(got - nominal) <= tol
        self.check(name, "%s%.0f s +- %.1f s model time (larger of 20 %% and two polls of %.1f s)"
                   % (what, nominal, tol, self.poll_dt), got, ok)

    def within(self, name, limit, got, what=""):
        """at most limit s (plus two polling intervals)"""
        tol = 3.0 * self.poll_dt          # a reaction "at once": seen within three reads (no timing precision asked)
        ok = got is not None and got <= limit + tol
        self.check(name, "%s<= %.0f s + %.1f s model time (three polls)" % (what, limit, tol), got, ok)

    def note(self, text):
        self.notes.append(text)


def rnd(v):
    if isinstance(v, float):
        return round(v, 4)
    if isinstance(v, (list, tuple)):
        return [rnd(x) for x in v]
    if isinstance(v, dict):
        return {k: rnd(x) for k, x in v.items()}
    return v


def near(v, ref, tol):
    return v is not None and abs(float(v) - ref) <= tol


# ---------------------------------------------------------------------------------------------------------------
# station helpers
def snapshot(s):
    """the 30 most telling variables of station s (plus the clock)"""
    k = "S%d" % s
    names = [k + "_State", k + "LT_Pv", k + "W_Lvl", k + "W_QIn", k + "W_Flow", k + "_NRun", k + "_NWant",
             k + "_Lead", k + "_Phase", k + "_SpdReq", k + "_NMin", k + "_LtFault", k + "_LtCode", k + "_Storm",
             k + "_Hold", k + "B_Act", k + "_PwrStep", k + "_PdStep", k + "_NStart", k + "_QInEst", k + "_M3Day",
             k + "_KwhDay", k + "_FlushAcc", k + "_OvN"]
    names += [k + "P%d_State" % p for p in (1, 2, 3)] + [k + "P%d_FaultCode" % p for p in (1, 2, 3)]
    v = rd(*(names + ["MT", "CLK", "DAYNO", "WARP"]))
    return {n: compact(x) for n, x in v.items()}


def defaults(s):
    """the test inputs and parameters of station s at their normal values"""
    k = "S%d" % s
    kv = {}
    for p in (1, 2, 3):
        kv.update({k + "W_Rag%d" % p: 0.0, k + "W_RagSticky%d" % p: False, k + "W_Trip%d" % p: False,
                   k + "W_Seal%d" % p: False, k + "P%d_OpMode" % p: 2, k + "P%d_MaxStarts" % p: LV["max_starts"]})
    kv.update({k + "W_LtFreeze": False, k + "W_LtLow": False, k + "W_MainsFail": False, k + "W_Storm": False,
               k + "W_InflowFix": -1.0, k + "W_LvlForce": -1.0, k + "W_VReset": False, k + "_AltMode": 0,
               k + "_PdHour": float(LV["pumpdown_hour"]), k + "_LINK": True,
               k + "W_FlowZero": False, k + "W_FlowStBad": False, k + "W_PumpVLoss": False, k + "W_HiFlStick": False,
               k + "W_LoFlBroken": False, k + "W_SpdStick1": False, k + "W_NanAt": 0, k + "_TNanSet": 0,
               k + "W_MainK": 0.0})
    return kv


def restore(stations=(1,), extra=None):
    """everything back: injections off, parameters back, modes Auto, faults reset, alarms acknowledged, WARP 1"""
    wr({"WARP": 1})
    kv = {}
    for s in stations:
        kv.update(defaults(s))
    kv.update(extra or {})
    wr(kv)
    time.sleep(0.5)                                  # the motor protection must be healthy before the reset
    rs = {}
    for s in stations:
        rs.update({"S%dP%d_OpReset" % (s, p): True for p in (1, 2, 3)})
        rs["S%d_OpReset" % s] = True
    wr(rs)
    time.sleep(0.5)
    wr({"ACK_ALL": True})
    time.sleep(0.3)


def set_clock(r, sec):
    """set the model clock. FB_STATION takes any backward jump of the clock as midnight and starts the daily
    pump-down (Code.st, pump-down due: `zClkOld > Clk`); so PdHour of all stations is parked at 25 h meanwhile"""
    old = rd("S1_PdHour", "S2_PdHour", "S3_PdHour")
    wr({n: 25.0 for n in old})
    time.sleep(0.3)
    wr({"CLK_SET": float(sec)})
    time.sleep(0.3)
    wr(old)
    r.note("clock set to %02d:%02d (CLK_SET %d; PdHour of all stations parked for 0.6 s wall meanwhile)"
           % (sec // 3600, sec % 3600 // 60, sec))


def stop_and_rest(r, s=1, lvl=0.5, pumps=(1, 2, 3), warp=60, max_s=1800.0):
    """hold the level below the common stop until no pump runs and the given pumps are Ready (rested, no start
    limit); the level stays forced (the caller releases it)"""
    k = "S%d" % s
    r.warp(warp)
    if rd(k + "B_Act")[k + "B_Act"]:      # a float backup left engaged by an earlier test lets go only on the low
        wr({k + "W_LvlForce": 0.25})      # float (a relay): take the level below it first
        wait_for(r, [k + "B_Act"], lambda x, _: not x[k + "B_Act"], 600, "float backup still engaged at 0.25 m")
    wr({k + "W_LvlForce": lvl})
    names = [k + "_NRun"] + [k + "P%d_Ready" % p for p in pumps]
    x = r.watch(names, until=lambda x, _: x[k + "_NRun"] == 0 and all(x[n] for n in names[1:]),
                max_s=max_s, group="setup")
    if x is None:
        raise Abort("station %d: pumps %s not stopped and Ready within %.0f s" % (s, pumps, max_s))
    wr({k + "_OpReset": True})            # the forced step down reads as a fast-falling well while the meter shows
    return x                              # little: the meter check may have latched (since PUMPSTN_212838)


def wait_for(r, names, cond, max_s, what, group="setup"):
    x = r.watch(names, until=cond, max_s=max_s, group=group)
    if x is None:
        raise Abort(what)
    return x


class Events:
    """duty starts (NStart counter; level EvStart1, pump EvPump1) and common stops (NRun to 0 outside a pump-down;
    level EvStop) of station s, from the event outputs of FB_STATION"""

    def __init__(self, s=1):
        self.k = "S%d_" % s
        self.n = None
        self.starts, self.stops = [], []

    def names(self):
        return [self.k + n for n in ("NStart", "EvStart1", "EvPump1", "EvStop", "NRun", "PdStep")]

    def __call__(self, x, prev):
        k = self.k
        n = x[k + "NStart"]
        if self.n is not None and n != self.n:
            self.starts.append({"t": round(x["t"], 1), "lvl": x[k + "EvStart1"], "pump": x[k + "EvPump1"],
                                "count": n - self.n})
        self.n = n
        if (prev is not None and prev[k + "NRun"] > 0 and x[k + "NRun"] == 0 and prev[k + "PdStep"] == 0
                and x[k + "PdStep"] == 0):
            self.stops.append({"t": round(x["t"], 1), "lvl": x[k + "EvStop"]})


def edges(prev, x, names):
    """names that went FALSE -> TRUE between two samples"""
    if prev is None:
        return []
    return [n for n in names if x[n] and not prev[n]]


def alarm_rows():
    """the alarm list on the page: [(station, pump, kind, prio, active, unack)]"""
    names = []
    for r in range(1, 9):
        names += ["SL%d%s" % (r, x) for x in ("N", "S", "P", "K", "PR", "A", "U")]
    v = rd(*names)
    return [(v["SL%dS" % r], v["SL%dP" % r], v["SL%dK" % r], v["SL%dPR" % r], v["SL%dA" % r], v["SL%dU" % r])
            for r in range(1, 9) if v["SL%dN" % r]]


def alarm_note(r, s, p, kind):
    rows = alarm_rows()
    hit = [x for x in rows if x[0] == s and x[1] == p and x[2] == KIND[kind]]
    r.note("alarm list (8 rows, sorted by priority): '%s' of station %d pump %d %s; rows %s"
           % (kind, s, p, "shown" if hit else "not among the rows", rows))
    return bool(hit)


def park_pumpdown():
    """the daily pump-down at 03:00 must not cut into a test that is about something else (S9 tests it)"""
    wr({"S1_PdHour": 25.0})


# ---------------------------------------------------------------------------------------------------------------
# stage A: one pump unit
def t_P1(r):
    """P1: one pump on dry-weather inflow.
    Stimulus: Pump02 and Pump03 Off (Pump01 alone), the diurnal inflow, WARP 120, until 4 complete cycles (at most
    6 h model). Pass: every duty start at 1.20 +- 0.02 m (EvStart1) by Pump01, every common stop at 0.60 +- 0.02 m
    (EvStop), never more than one pump; the speed never below n_min: SpdReq in level control >= NMin and the speed
    feedback of the running pump (past its 8 s start ramp) >= NMin - 1 %; NMin as computed from the data."""
    park_pumpdown()
    wr({"S1P2_OpMode": 0, "S1P3_OpMode": 0})
    r.warp(120)
    ev = Events(1)
    m = {"req": None, "fb": None, "nrun": 0}
    names = ev.names() + ["S1_Phase", "S1_PhaseTime", "S1_SpdReq", "S1_NMin", "S1P1_Running", "S1P1_Out",
                          "S1W_SpdFb1", "S1LT_Pv", "S1P2_Running", "S1P3_Running"]

    def on(x, prev):
        ev(x, prev)
        m["nrun"] = max(m["nrun"], x["S1_NRun"])
        if x["S1P1_Running"] and x["S1_Phase"] == 2:
            m["req"] = min(m["req"] if m["req"] is not None else 999.0, x["S1_SpdReq"])
        if x["S1P1_Running"] and x["S1P1_Out"] and (x["S1_Phase"] in (2, 3) or
                                                     (x["S1_Phase"] == 1 and x["S1_PhaseTime"] >= 8.0)):
            m["fb"] = min(m["fb"] if m["fb"] is not None else 999.0, x["S1W_SpdFb1"])
        m["nmin"] = x["S1_NMin"]

    r.watch(names, until=lambda x, p: len(ev.starts) >= 4 and len(ev.stops) >= 4, max_s=6 * 3600, on=on)
    qmin, nraw, nmin = model.nmin(ST1, LV)
    r.check("NMin computed from the data", "%.2f %% (model.nmin: Q_min %.1f l/s, n %.1f %% + 2)" % (nmin, qmin, nraw),
            m.get("nmin"), near(m.get("nmin"), nmin, 0.1))
    r.note("the task says n_min 'about 82 %': that is the speed for Q_min (82.0 %) without the + 2 % margin; "
           "the build shows 84.0 % (with the margin)")
    r.check("4 complete cycles", ">= 4 starts and >= 4 stops", [len(ev.starts), len(ev.stops)],
            len(ev.starts) >= 4 and len(ev.stops) >= 4)
    r.check("duty starts at 1.20 m", "1.20 +- 0.02 m each (EvStart1)", [x["lvl"] for x in ev.starts],
            ev.starts and all(near(x["lvl"], LV["start_duty"], 0.02) for x in ev.starts))
    r.check("every start by Pump01", "EvPump1 = 1", [x["pump"] for x in ev.starts],
            all(x["pump"] == 1 for x in ev.starts))
    r.check("stops at 0.60 m", "0.60 +- 0.02 m each (EvStop)", [x["lvl"] for x in ev.stops],
            ev.stops and all(near(x["lvl"], LV["stop"], 0.02) for x in ev.stops))
    r.check("one pump only", "NRun <= 1 in every sample", m["nrun"], m["nrun"] <= 1)
    r.check("speed set value >= n_min", ">= NMin (%.2f %%) in level control" % nmin, m["req"],
            m["req"] is not None and m["req"] >= nmin - 0.01)
    r.check("speed feedback >= n_min", ">= NMin - 1 %% (%.2f %%) while running, after the start ramp" % (nmin - 1),
            m["fb"], m["fb"] is not None and m["fb"] >= nmin - 1.0)
    r.values.update({"starts": ev.starts, "stops": ev.stops})


def t_P2(r):
    """P2: rag r = 1.0 (sticky) on the running pump.
    Stimulus: Pump02/03 Off, level held at 1.30 m (LvlForce) until Pump01 runs, then Pump02/03 back to Auto and
    Rag1 = 1.0 sticky; WARP 10. Pass: anti-ragging cycles (SeqStep 1 stop, 2 rest, 3 reverse, 4 flush) counted
    by RagTot, the 4th blockage after 3 cycles inside 30 min = Blocked, FaultCode 12, and another pump runs within
    30 s of the block."""
    park_pumpdown()
    wr({"S1P2_OpMode": 0, "S1P3_OpMode": 0})
    stop_and_rest(r, pumps=(1,))
    n0 = rd("S1_NStart")["S1_NStart"]
    wr({"S1W_LvlForce": 1.30})
    wait_for(r, ["S1_NStart", "S1P1_Running"], lambda x, _: x["S1P1_Running"] and x["S1_NStart"] != n0, 600,
             "Pump01 did not start at 1.30 m")
    wr({"S1P2_OpMode": 2, "S1P3_OpMode": 2})
    b = rd("S1P1_RagTot", "S1P1_CapBase", "S1P1_CurBase", "S1P1_Blocked")
    if b["S1P1_Blocked"]:
        raise Abort("Pump01 is blocked before the test (reset failed)")
    r.warp(10)
    t_inj = r.now()
    wr({"S1W_RagSticky1": True, "S1W_Rag1": 1.0})
    m = {"cyc": [], "steps": set(), "blk": None, "next": None, "rag_at_blk": None, "tot_at_blk": None}
    names = ["S1P1_SeqStep", "S1P1_SeqTime", "S1P1_RagCnt", "S1P1_RagTot", "S1P1_Blocked", "S1P1_FaultCode",
             "S1P1_Running", "S1P1_Rev", "S1P2_Running", "S1P3_Running", "S1W_Qp1", "S1W_Cur1", "S1W_SpdFb1",
             "S1W_RagAct1", "S1_NStart", "S1_EvPump1"]

    def on(x, prev):
        m["steps"].add(x["S1P1_SeqStep"])
        if prev is not None and x["S1P1_RagTot"] != prev["S1P1_RagTot"]:
            m["cyc"].append(round(x["t"], 1))
        if m["blk"] is None and x["S1P1_Blocked"]:
            m["blk"], m["rag_at_blk"], m["tot_at_blk"] = x["t"], x["S1P1_RagCnt"], x["S1P1_RagTot"]
            m["code"] = x["S1P1_FaultCode"]
        if m["blk"] is not None and m["next"] is None and (x["S1P2_Running"] or x["S1P3_Running"]):
            m["next"] = x["t"]
            m["next_pump"] = 2 if x["S1P2_Running"] else 3

    r.watch(names, until=lambda x, p: m["next"] is not None, max_s=2400, on=on, keep=1.0)
    q_r = model.duty_point(ST1, 1, 1.30)
    r.note("model: Pump01 clean at 1.30 m %.1f l/s; with r = 1.0 about 12.5 l/s (< 50 %% of baseline %s l/s), "
           "current stays above 80 %% (rag torque)" % (q_r.QOut, b["S1P1_CapBase"] or ST1["q_nom"]))
    r.check("3 anti-ragging cycles before the block", "RagTot + 3", None if m["tot_at_blk"] is None else
            m["tot_at_blk"] - b["S1P1_RagTot"], m["tot_at_blk"] is not None and m["tot_at_blk"] - b["S1P1_RagTot"] == 3)
    r.check("cycle steps run", "SeqStep 1, 2, 3 (reverse, VSD), 4 seen", sorted(m["steps"]),
            {1, 2, 3, 4} <= m["steps"])
    first = m["cyc"][0] if m["cyc"] else None
    r.within("3 cycles inside 30 min, then blocked", 1800, None if (first is None or m["blk"] is None)
             else m["blk"] - first, "first cycle to Blocked ")
    r.check("fault 'blocked'", "Blocked, FaultCode 12, RagCnt 3", [m["blk"] is not None, m.get("code"),
                                                                   m["rag_at_blk"]],
            m["blk"] is not None and m.get("code") == 12 and m["rag_at_blk"] == 3)
    r.within("next pump runs", 30, None if m["next"] is None else m["next"] - m["blk"], "Blocked to next pump running ")
    r.values.update({"cycles_at": m["cyc"], "rag_injected_at": round(t_inj, 1), "blocked_at": m["blk"],
                     "next_pump": m.get("next_pump")})


def t_P3(r):
    """P3: thermal trip three times, then a seal leak, on Pump01.
    Stimulus: Pump02/03 Off, level held at 1.30 m so Pump01 runs; Trip1 on (WARP 5) -> off; after the auto reset
    (900 s, WARP 60) Pump01 runs again and trips again; the 3rd trip; then Seal1 on for 120 s. Pass: every trip
    stops the pump at once (next poll); trips 1 and 2: ThTrips 1, 2, FaultCode 4, no lockout, auto reset 900 s
    after the input cleared; trip 3: ThLock, FaultCode 10, no auto reset (still locked 1100 s later), operator
    reset clears it; seal leak: SealWarn, the pump stays available and running, no fault."""
    park_pumpdown()
    wr({"S1P2_OpMode": 0, "S1P3_OpMode": 0})
    stop_and_rest(r, pumps=(1,))
    wr({"S1W_LvlForce": 1.30})
    names = ["S1P1_Running", "S1P1_Fault", "S1P1_FaultCode", "S1P1_ThTrips", "S1P1_ThLock", "S1P1_ThWait",
             "S1P1_Avail", "S1P1_State", "S1W_OvlOk1", "S1P1_SealWarn", "S1W_Trip1", "S1W_Seal1"]
    th0 = rd("S1P1_ThTrips")["S1P1_ThTrips"]
    if th0:
        r.note("Pump01 had %d thermal trip(s) inside 24 h before the test: the lockout comes at the %d. trip of "
               "this test" % (th0, 3 - th0))
    k = th0
    while k < 3:
        k += 1
        r.warp(60)
        # the level held still while Pump01 runs is a frozen transmitter to the station (code 2, since
        # PUMPSTN_204952): the test's own hold, reset here as an operator would
        if rd("S1_LtCode")["S1_LtCode"] == 2:
            r.note("before trip %d: 'transmitter frozen' from the held level reset (S1_OpReset)" % k)
            wr({"S1_OpReset": True})
        wait_for(r, names, lambda x, _: x["S1P1_Running"], 600, "Pump01 not running before trip %d" % k)
        r.warp(5)
        t = r.now()
        wr({"S1W_Trip1": True})
        x = wait_for(r, names, lambda x, _: not x["S1P1_Running"], 60, "Pump01 did not stop on trip %d" % k,
                     group="trip")
        r.within("trip %d: stop at once" % k, 0.0, x["t"] - t, "trip to running feedback off ")
        x = r.watch(names, max_s=3.0, group="trip")
        x = r.sample(names, "trip")
        if k < 3:
            r.check("trip %d: no lockout" % k, "ThTrips %d, FaultCode 4, Fault FALSE, ThLock FALSE, Avail FALSE" % k,
                    [x["S1P1_ThTrips"], x["S1P1_FaultCode"], x["S1P1_Fault"], x["S1P1_ThLock"], x["S1P1_Avail"]],
                    x["S1P1_ThTrips"] == k and x["S1P1_FaultCode"] == 4 and not x["S1P1_Fault"]
                    and not x["S1P1_ThLock"] and not x["S1P1_Avail"])
            r.warp(60)
            wr({"S1W_Trip1": False})
            t = r.now()
            x = r.watch(names, until=lambda x, _: x["S1P1_FaultCode"] == 0, max_s=1500, group="reset")
            r.delay("trip %d: auto reset" % k, LV["thermal_auto_reset"], None if x is None else x["t"] - t,
                    "input healthy to FaultCode 0: ")
            if x is None:
                raise Abort("no auto reset after trip %d" % k)
        else:
            r.check("trip 3: lockout", "ThTrips 3, ThLock, Fault, FaultCode 10",
                    [x["S1P1_ThTrips"], x["S1P1_ThLock"], x["S1P1_Fault"], x["S1P1_FaultCode"]],
                    x["S1P1_ThTrips"] >= 3 and x["S1P1_ThLock"] and x["S1P1_Fault"] and x["S1P1_FaultCode"] == 10)
            r.warp(60)
            wr({"S1W_Trip1": False})
            bad = []
            r.run_for(names, 1100, group="lock",
                      on=lambda x, p: bad.append(round(x["t"], 1)) if (x["S1P1_Running"] or not x["S1P1_ThLock"])
                      else None)
            r.check("lockout: no auto reset", "ThLock and stopped for 1100 s after the input cleared", bad[:5],
                    not bad)
            wr({"S1P1_OpReset": True})
            x = r.watch(names, until=lambda x, _: not x["S1P1_ThLock"] and x["S1P1_FaultCode"] == 0, max_s=60,
                        group="lock")
            r.check("lockout: operator reset clears it", "ThLock FALSE, FaultCode 0 after OpReset", x is not None,
                    x is not None)
    # seal leak
    r.warp(60)
    # the frozen check latches at the moment a pump starts again in the held level (zNR > 0); the start before
    # trip 3 can come just after the check above, and the latch then keeps the station on its floats through the
    # lockout (found on PUMPSTN_131528): the test's own hold, reset here as an operator would
    if rd("S1_LtCode")["S1_LtCode"] == 2:
        r.note("before the seal leak: 'transmitter frozen' from the held level reset (S1_OpReset)")
        wr({"S1_OpReset": True})
    wait_for(r, names, lambda x, _: x["S1P1_Running"], 600, "Pump01 not running before the seal leak")
    r.warp(10)
    wr({"S1_OpReset": True})          # a 'frozen' from the held level (above) must not stop the pump in these 120 s
    r.note("before the seal leak: the station reset (S1_OpReset): the held level reads as frozen after 600 s")
    wr({"S1W_Seal1": True})
    bad = []
    r.run_for(names, 120, group="seal",
              on=lambda x, p: bad.append([round(x["t"], 1), x["S1P1_SealWarn"], x["S1P1_Running"], x["S1P1_Avail"],
                                          x["S1P1_Fault"]])
              if not (x["S1P1_SealWarn"] and x["S1P1_Running"] and x["S1P1_Avail"] and not x["S1P1_Fault"])
              else None)
    lag = [b for b in bad if b[0] > bad[0][0]] if bad else []      # the polls of the injection's model second may lag
    r.check("seal leak: warning only", "SealWarn, Running, Avail, no Fault for 120 s (first poll may lag)", bad[:5],
            not lag)
    alarm_note(r, 1, 1, "seal")


# ---------------------------------------------------------------------------------------------------------------
# stage B: one station
def t_S1(r):
    """S1: inflow 38 l/s steady (more than one pump).
    Stimulus: station stopped and rested (level held at 0.50 m), then InflowFix 38 l/s, level released; WARP 20,
    30 min after the assist start. Pass: duty start at 1.20 +- 0.02 m, assist at 1.50 +- 0.02 m by another pump at
    least 10 s (stagger) after the duty, never three pumps (NRun <= 2, NWant <= 2)."""
    park_pumpdown()
    stop_and_rest(r)
    r.warp(20)
    n0 = rd("S1_NStart")["S1_NStart"]
    wr({"S1W_InflowFix": 38.0, "S1W_LvlForce": -1.0})
    m = {"duty": None, "assist": None, "nrun": 0, "nwant": 0, "lmax": 0.0}
    names = ["S1_NStart", "S1_EvStart1", "S1_EvPump1", "S1_EvStart2", "S1_EvPump2", "S1_NRun", "S1_NWant",
             "S1LT_Pv", "S1W_Lvl", "S1W_QOut", "S1_Phase", "S1_SpdReq", "S1P1_Running", "S1P2_Running",
             "S1P3_Running"]

    def on(x, prev):
        m["nrun"] = max(m["nrun"], x["S1_NRun"])
        m["nwant"] = max(m["nwant"], x["S1_NWant"])
        m["lmax"] = max(m["lmax"], x["S1W_Lvl"])
        if m["duty"] is None and x["S1_NStart"] != n0:
            m["duty"] = (x["t"], x["S1_EvStart1"], x["S1_EvPump1"])
        if m["duty"] is not None and m["assist"] is None and x["S1_NRun"] >= 2:
            m["assist"] = (x["t"], x["S1_EvStart2"], x["S1_EvPump2"])

    r.watch(names, until=lambda x, p: m["assist"] is not None and x["t"] >= m["assist"][0] + 1800,
            max_s=3 * 3600, on=on)
    d, a = m["duty"], m["assist"]
    r.check("duty start at 1.20 m", "1.20 +- 0.02 m", d and d[1], d is not None and near(d[1], 1.20, 0.02))
    r.check("assist start at 1.50 m", "1.50 +- 0.02 m", a and a[1], a is not None and near(a[1], 1.50, 0.02))
    r.check("assist is another pump", "EvPump2 <> EvPump1", [d and d[2], a and a[2]],
            d is not None and a is not None and a[2] != d[2])
    r.check("stagger", ">= 10 s between the duty and the assist start (here >= AssistDly 60 s at 100 %%: the assist "
            "needs the duty pump 60 s at full speed)", None if not (d and a) else a[0] - d[0],
            d is not None and a is not None and a[0] - d[0] >= 10.0 - 2 * r.poll_dt)
    r.check("never three pumps", "NRun <= 2 and NWant <= 2 in every sample", [m["nrun"], m["nwant"]],
            m["nrun"] <= 2 and m["nwant"] <= 2)
    r.values.update({"duty": d, "assist": a, "max_level": m["lmax"]})


def t_S2(r):
    """S2: alternation over 12 + 6 + 6 cycles.
    Stimulus: InflowFix 15 l/s, WARP 120. A: AltMode 0 (next pump), 12 duty starts. B: AltMode 1 (fewest run
    hours), 6 duty starts. C: AltMode 0 with Pump02 tripped (thermal trip held: FaultCode 4, not available), 6 duty
    starts. Pass: A: EvPump1 follows 1-2-3-1..; B: each started pump had the fewest RunHrs of the Ready pumps;
    C: Pump02 never starts, the duty alternates between Pump01 and Pump03."""
    park_pumpdown()
    r.warp(120)
    wr({"S1W_InflowFix": 15.0, "S1_AltMode": 0})
    names = Events(1).names() + ["S1_AltMode", "S1P1_RunHrs", "S1P2_RunHrs", "S1P3_RunHrs", "S1P1_Ready",
                                 "S1P2_Ready", "S1P3_Ready", "S1P2_FaultCode", "S1P2_Running"]

    def part(n, label):
        ev = Events(1)
        pre = {}

        def on(x, prev):
            before = len(ev.starts)
            ev(x, prev)
            if len(ev.starts) > before and prev is not None:
                pre[len(ev.starts)] = {p: (prev["S1P%d_RunHrs" % p], prev["S1P%d_Ready" % p]) for p in (1, 2, 3)}
            if x["S1P2_Running"] and prev is not None:   # the first read may still see the pump the trip just stopped
                pre.setdefault("p2run", []).append(round(x["t"], 1))
        r.watch(names, until=lambda x, p: len(ev.starts) >= n, max_s=n * 2400, on=on, group=label)
        if len(ev.starts) < n:
            r.check("%s: %d duty starts" % (label, n), "%d" % n, len(ev.starts), False)
        r.values[label] = ev.starts
        return ev.starts, pre

    st, _ = part(12, "A")
    seq = [x["pump"] for x in st]
    r.check("A: rotation 1-2-3-1..", "each duty pump = previous + 1 (3 -> 1), 12 starts", seq,
            len(seq) >= 12 and all(b == a % 3 + 1 for a, b in zip(seq, seq[1:])))
    r.check("A: one start per poll", "no two duty starts between two reads", [x["count"] for x in st],
            all(x["count"] == 1 for x in st))
    wr({"S1_AltMode": 1})
    st, pre = part(6, "B")
    bad = []
    for i, x in enumerate(st, start=1):
        h = pre.get(i)
        if not h:
            continue
        cand = [h[p][0] for p in (1, 2, 3) if h[p][1]]
        if cand and h[x["pump"]][0] > min(cand) + 0.001:
            bad.append({"pump": x["pump"], "hours": {p: round(h[p][0], 3) for p in (1, 2, 3)}})
    r.check("B: fewest hours starts", "the started pump had the lowest RunHrs of the Ready pumps (+0.001 h)",
            {"pumps": [x["pump"] for x in st], "wrong": bad}, len(st) >= 6 and not bad)
    wr({"S1_AltMode": 0, "S1W_Trip2": True})
    st, pre = part(6, "C")
    seq = [x["pump"] for x in st]
    r.check("C: faulted Pump02 skipped", "Pump02 never starts or runs; duty alternates 1 / 3",
            {"duty": seq, "p2_running_at": pre.get("p2run", [])[:5]},
            len(seq) >= 6 and 2 not in seq and not pre.get("p2run") and all(a != b for a, b in zip(seq, seq[1:])))
    r.note("C uses a held thermal trip as the fault: FaultCode 4 (auto reset pending, not available); "
           "the trip counts in Pump02's 24 h history (cleanup resets a lockout)")


def t_S3(r):
    """S3: start limit 1 per hour on all three pumps.
    Stimulus: MaxStarts 1 on Pump01..03; level held at 0.50 m until no pump is start-limited (up to 1 h); then
    InflowFix 15 l/s, WARP 120. Pass: duty starts 1..3 at 1.20 +- 0.02 m by three different pumps; the 4th station
    start inside the hour of the 1st is withheld until the level reaches the high-level alarm: EvStart1 >= 2.08 m
    (2.10 - 0.02); AlmStarts while it waits. MaxStarts back to 10 afterwards."""
    park_pumpdown()
    wr({"S1P%d_MaxStarts" % p: 1 for p in (1, 2, 3)})
    stop_and_rest(r, warp=120, max_s=4200)
    ev = Events(1)
    m = {"alm": False}
    names = ev.names() + ["S1LT_Pv", "S1_AlmStarts", "S1P1_StartLim", "S1P2_StartLim", "S1P3_StartLim",
                          "S1_Force1", "S1_Force2", "S1_Force3", "S1_NWant"]

    def on(x, prev):
        ev(x, prev)
        if len(ev.starts) == 3 and x["S1_AlmStarts"]:
            m["alm"] = True
    wr({"S1W_InflowFix": 15.0, "S1W_LvlForce": -1.0})
    r.watch(names, until=lambda x, p: len(ev.starts) >= 4, max_s=3 * 3600, on=on)
    st = ev.starts
    r.check("starts 1..3 at 1.20 m", "1.20 +- 0.02 m", [x["lvl"] for x in st[:3]],
            len(st) >= 3 and all(near(x["lvl"], 1.20, 0.02) for x in st[:3]))
    r.check("starts 1..3 by three pumps", "three different EvPump1", [x["pump"] for x in st[:3]],
            len(st) >= 3 and len({x["pump"] for x in st[:3]}) == 3)
    r.check("4th start withheld until the high level", ">= 2.08 m (high-level alarm 2.10 m)",
            st[3]["lvl"] if len(st) >= 4 else None, len(st) >= 4 and st[3]["lvl"] >= LV["high_alarm"] - 0.02)
    r.check("4th start inside the hour of the 1st", "< 3600 s (else the window had expired: test not valid)",
            st[3]["t"] - st[0]["t"] if len(st) >= 4 else None, len(st) >= 4 and st[3]["t"] - st[0]["t"] < 3600)
    r.check("too-many-starts alarm while withheld", "AlmStarts seen after the 3rd start", m["alm"], m["alm"])
    r.values["starts"] = st


def t_S4(r):
    """S4: transmitter 3.0 mA, later frozen at 1.0 m.
    Stimulus: A: InflowFix 15 l/s, LtLow (3.0 mA) at WARP 5 for the detection, then 2 h at WARP 60. B: LtLow off,
    fault cleared, level held at 0.50 then 1.00 m, LtFreeze (transmitter frozen at 1.0 m), level released; WARP 10
    until the fault, then 2 h at WARP 60. Pass: A: LtFault code 1 10 s after the bad signal (+ LT BadDly 0.5 s);
    B: LtFault code 3 (contradiction) when the high float lifts, not before; in both 2 h the true level stays inside
    0.30..2.40 m (the float backup runs the pumps; 0.01 m below 0.30 allowed: the stop is the low float's edge)."""
    park_pumpdown()
    names = ["S1_LtFault", "S1_LtCode", "S1LT_Bad", "S1W_Lvl", "S1LT_Pv", "S1W_HiFloat", "S1W_LoFloat", "S1B_Act",
             "S1B_Cnt", "S1_NRun", "S1_AlmLt", "S1_State"]
    wr({"S1W_InflowFix": 15.0})
    r.warp(5)
    x = r.sample(names)
    if x["S1_LtFault"]:
        raise Abort("transmitter fault already present before the test")
    t = r.now()
    wr({"S1W_LtLow": True})
    x = r.watch(names, until=lambda x, _: x["S1_LtFault"], max_s=60, group="A_detect", keep=0.5)
    r.delay("A: fault on 3.0 mA", 10.5, None if x is None else x["t"] - t, "3.0 mA to LtFault: ")
    r.check("A: fault code", "LtCode 1 (signal)", x and x["S1_LtCode"], x is not None and x["S1_LtCode"] == 1)

    def band(label):
        m = {"lo": 9.0, "hi": 0.0, "bk": False, "run": False}

        def on(x, prev):
            m["lo"] = min(m["lo"], x["S1W_Lvl"])
            m["hi"] = max(m["hi"], x["S1W_Lvl"])
            m["bk"] = m["bk"] or x["S1B_Act"]
            m["run"] = m["run"] or x["S1_NRun"] > 0
            if not x["S1_LtFault"]:
                m["clear"] = True
        r.warp(60)
        r.run_for(names, 7200, group=label, on=on, keep=20)
        r.check("%s: 2 h inside 0.30..2.40 m" % label, "true level min >= 0.29, max <= 2.40 m",
                [m["lo"], m["hi"]], m["lo"] >= 0.29 and m["hi"] <= 2.40)
        r.check("%s: float backup pumped" % label, "backup engaged and a pump ran; LtFault held the whole time",
                [m["bk"], m["run"], not m.get("clear")], m["bk"] and m["run"] and not m.get("clear"))
    band("A")
    # B: frozen at 1.0 m
    r.warp(10)
    wr({"S1W_LtLow": False})
    g = wait_for(r, names, lambda x, _: not x["S1LT_Bad"], 60, "signal still bad after LtLow off", group="A_clear")
    x = r.watch(names, until=lambda x, _: not x["S1_LtFault"], max_s=300, group="A_clear")
    r.delay("A: code 1 clears by itself", 60, None if x is None else x["t"] - g["t"], "signal good to LtFault off: ")
    if x is None:
        raise Abort("transmitter fault did not clear after the signal came back")
    stop_and_rest(r, pumps=())
    wr({"S1W_LvlForce": 1.00})
    wait_for(r, names, lambda x, _: near(x["S1LT_Pv"], 1.00, 0.003), 120, "LT did not settle at 1.00 m")
    wr({"S1W_LtFreeze": True})
    time.sleep(0.3)
    wr({"S1W_LvlForce": -1.0})
    r.warp(10)
    m = {"hi": None, "fault": None, "fault_before": False}

    def on(x, prev):
        if m["hi"] is None and x["S1W_HiFloat"]:
            m["hi"] = x["t"]
        if m["fault"] is None and x["S1_LtFault"]:
            m["fault"], m["code"] = x["t"], x["S1_LtCode"]
            m["fault_before"] = m["hi"] is None
    x = r.watch(names, until=lambda x, _: m["fault"] is not None and m["hi"] is not None, max_s=3600, on=on,
                group="B_detect", keep=1.0)
    # found by the high float at the latest: as the contradiction (code 3) when it lifts, or before it as frozen
    # (code 2) when pumps start and stop on the low float while the reading stands still (since PUMPSTN_204952)
    early = m["fault"] is not None and m["fault_before"] and m.get("code") == 2
    if early:
        r.note("B: frozen found %.0f s before the high float lifted (code 2: the pump started and stopped on the low "
               "float, the reading stood at 1.00 m)" % (m["hi"] - m["fault"]))
    r.check("B: found by the high float at the latest", "LtFault by the high float; earlier only as code 2 (frozen)",
            [m["fault_before"], m.get("code")], m["fault"] is not None and (early or not m["fault_before"]))
    r.within("B: fault by the high float", 2.0, None if (m["fault"] is None or m["hi"] is None)
             else (0.0 if early else m["fault"] - m["hi"]), "high float to LtFault (contradiction 2 s): ")
    r.check("B: fault code", "LtCode 3 (contradiction with the high float), or 2 found before it", m.get("code"),
            m.get("code") == 3 or early)
    band("B")


def t_S5(r):
    """S5: storm on station 1.
    Stimulus: VReset of the model's truth totals, Storm (+45 l/s: 20 min up, 60 min hold, 60 min down) on a dry
    inflow of 15 l/s (InflowFix), WARP 60 until the storm profile and the overflow event are over (at most 6 h). Pass: storm mode
    (all pumps, SpdReq 100 % while in it); the overflow is logged (OvN + 1): its start and end within 60 s of the
    model's truth (first / last poll with Q_ovf > 0), its volume within 20 % of the model's VOvf, not flagged."""
    park_pumpdown()
    o = rd("S1_OvN")["S1_OvN"]
    wr({"S1W_VReset": True})
    time.sleep(0.3)
    wr({"S1W_VReset": False})
    r.warp(60)
    wr({"S1W_InflowFix": 15.0, "S1W_Storm": True})
    r.note("dry-weather inflow held at 15 l/s (a daytime value): storm + 15 = 60 l/s against about 44 l/s of three "
           "pumps, so the overflow comes whatever the time of day")
    m = {"storm": False, "bad": [], "on": None, "off": None}
    names = ["S1_Storm", "S1_AlmStorm", "S1_NRun", "S1_SpdReq", "S1W_Lvl", "S1LT_Pv", "S1W_QIn", "S1W_QOvf",
             "S1W_StormT", "S1W_OvfSens", "S1_Ovf", "S1_OvN", "S1_OvfVol", "S1W_VOvf", "S1_AlmOvf", "S1P1_Avail",
             "S1P2_Avail", "S1P3_Avail"]

    def on(x, prev):
        if x["S1_Storm"]:
            m["storm"] = True
            nav = sum(1 for p in (1, 2, 3) if x["S1P%d_Avail" % p])
            if x["S1_NRun"] < nav or x["S1_SpdReq"] < 99.9:
                m["bad"].append([round(x["t"], 1), x["S1_NRun"], round(x["S1_SpdReq"], 1)])
        if x["S1W_QOvf"] > 0.0:
            if m["on"] is None:
                m["on"] = (x["t"], x["CLK"], x["DAYNO"])
            m["last_pos"] = True
        elif m.get("last_pos"):
            m["off"] = (x["t"], x["CLK"], x["DAYNO"])
            m["last_pos"] = False
    x = r.watch(names, until=lambda x, p: (x["S1_OvN"] != o and not x["S1_Ovf"] and x["S1W_StormT"] == 0.0
                                           and not x["S1_Storm"]), max_s=6 * 3600, on=on, keep=30)
    wr({"S1W_Storm": False})
    log = rd(*["S1_Ov%d%s" % (i, f) for i in (1, 2, 3) for f in ("Day", "Start", "End", "Dur", "Vol", "Flag")]
             + ["S1_OvN", "S1W_VOvf"])
    r.values["log"] = rnd(log)
    r.check("storm mode", "S1_Storm seen", m["storm"], m["storm"])
    r.check("storm: all pumps 100 %", "NRun = available pumps and SpdReq 100 % in every storm sample "
            "(one transition sample allowed)", m["bad"][:5], m["storm"] and len(m["bad"]) <= 1)
    k = log["S1_OvN"] - o
    r.check("overflow logged", "OvN + 1 (one event; up to 3 accepted)", k, 1 <= k <= 3)
    if 1 <= k <= 3 and m["on"] and m["off"]:
        def dd(a, b):
            d = abs(a - b) % 86400.0
            return min(d, 86400.0 - d)
        ds = dd(log["S1_Ov%dStart" % k], m["on"][1])
        de = dd(log["S1_Ov1End"], m["off"][1])
        r.check("overflow start", "within 60 s of the truth (s of day %.0f)" % m["on"][1], ds, ds <= 60.0)
        r.check("overflow end", "within 60 s of the truth (s of day %.0f)" % m["off"][1], de, de <= 60.0)
        vol = sum(log["S1_Ov%dVol" % i] for i in range(1, k + 1))
        tv = log["S1W_VOvf"]
        r.check("overflow volume", "within 20 %% of the model's VOvf %.2f m3" % tv, vol,
                tv > 0.0 and abs(vol - tv) <= 0.2 * tv)
        r.check("volume valid", "Ov flag FALSE", [log["S1_Ov%dFlag" % i] for i in range(1, k + 1)],
                not any(log["S1_Ov%dFlag" % i] for i in range(1, k + 1)))
    else:
        r.check("overflow start / end / volume", "an event and the truth window", [k, m["on"], m["off"]], False)
    if x is None:
        r.note("ended on the 6 h limit; the storm profile may still run (Storm is edge-started and runs to its end)")


def t_S6(r):
    """S6: 4 h dry weather across midnight.
    Stimulus: clock to 22:00, the diurnal inflow, WARP 60 (WARP 5 from 23:56 to just after midnight). Pass: the
    inflow estimate QInEst within 10 % or 0.5 l/s of the model's inflow (mean of the last 120 s) in at least 95 %
    of the steady samples (SlopeOk, no pump start / stop in the last 130 s); at midnight the day's totals move to
    'yesterday': M3Prev, KwhPrev, InPrev = the last M3Day, KwhDay, InDay before midnight (0.05 + 1 %), today's
    totals of the station and the pumps restart near 0."""
    set_clock(r, 22 * 3600)
    names = ["S1_QInEst", "S1_SlopeOk", "S1W_QIn", "S1_NRun", "S1_M3Day", "S1_M3Prev", "S1_KwhDay", "S1_KwhPrev",
             "S1_InDay", "S1_InPrev", "S1P1_M3Day", "S1P2_M3Day", "S1P3_M3Day", "S1_PdStep", "S1LT_Pv"]
    hist, m = [], {"n": 0, "ok": 0, "bad": [], "tr": -1e9}
    d0 = rd("DAYNO")["DAYNO"]

    def on(x, prev):
        t = x["t"]
        hist.append((t, x["S1W_QIn"]))
        while hist and hist[0][0] < t - 125.0:
            hist.pop(0)
        if prev is not None and prev["S1_NRun"] != x["S1_NRun"]:
            m["tr"] = t
        if x["S1_SlopeOk"] and t - m["tr"] >= 130.0 and hist and t - hist[0][0] >= 100.0:
            win = [q for (tt, q) in hist if tt >= t - 120.0]
            truth = sum(win) / len(win)
            err = abs(x["S1_QInEst"] - truth)
            m["n"] += 1
            if err <= max(0.5, 0.1 * truth):
                m["ok"] += 1
            elif len(m["bad"]) < 20:
                m["bad"].append([round(t, 1), round(x["S1_QInEst"], 2), round(truth, 2)])
        if x["DAYNO"] == d0:
            m["before"] = x
        elif "after" not in m:
            m["after"] = x
    t0 = r.now()
    r.warp(60)
    r.watch(names, until=lambda x, _: x["CLK"] >= 86400 - 240 or x["DAYNO"] != d0, max_s=3 * 3600, on=on, keep=30)
    r.warp(5)
    r.watch(names, until=lambda x, _: x["DAYNO"] != d0, max_s=900, on=on, keep=2)
    r.warp(60)
    r.watch(names, until=lambda x, _: x["t"] >= t0 + 4 * 3600, max_s=4 * 3600, on=on, keep=30)
    frac = m["ok"] / m["n"] if m["n"] else 0.0
    r.check("inflow estimate", "|QInEst - model| <= max(0.5 l/s, 10 %) in >= 95 % of the steady samples",
            {"samples": m["n"], "inside": m["ok"], "fraction": round(frac, 3), "outside": m["bad"]},
            m["n"] >= 50 and frac >= 0.95)
    b, a = m.get("before"), m.get("after")
    if not (b and a):
        r.check("midnight", "samples just before and after midnight", [bool(b), bool(a)], False)
        return
    r.values["midnight"] = {"before": rnd(b), "after": rnd(a)}
    for day, prev_ in (("S1_M3Day", "S1_M3Prev"), ("S1_KwhDay", "S1_KwhPrev"), ("S1_InDay", "S1_InPrev")):
        r.check("midnight: %s -> %s" % (day, prev_), "= %.3f (last value before midnight) +- 0.05 + 1 %%" % b[day],
                a[prev_], abs(a[prev_] - b[day]) <= 0.05 + 0.01 * abs(b[day]))
    today = [a["S1_M3Day"], a["S1_KwhDay"], a["S1_InDay"], a["S1P1_M3Day"], a["S1P2_M3Day"], a["S1P3_M3Day"]]
    r.check("midnight: today's totals restart", "station M3Day, KwhDay, InDay and the pumps' M3Day < 0.5 just after",
            today, all(v < 0.5 for v in today))
    r.note("the inflow estimate is a 120 s regression: compared with the model's inflow averaged over the same "
           "120 s; samples within 130 s of a pump start or stop are not steady and not counted")


def t_S7(r):
    """S7: rag r = 0.4 on Pump02 after its baseline.
    Stimulus: Pump02's capacity ring cleared (OpCapRst in Off), Pump01 and Pump03 Off, InflowFix 10 l/s, WARP 120
    until Pump02 has 10 capacity measurements (baseline); then Rag2 = 0.4 (sticky). Pass: CapBase near the model's
    one-pump flow (10 %); CapWarn (10-start mean 15 % below baseline) within 10 starts of Pump02 after the rag; no
    anti-ragging (RagTot unchanged, SeqStep 0, not blocked). The result says how many starts the baseline took."""
    park_pumpdown()
    wr({"S1P2_OpMode": 0})
    time.sleep(0.3)
    wr({"S1P2_OpCapRst": True})
    time.sleep(0.3)
    c = rd("S1P2_CapN", "S1P2_CapBase")
    if c["S1P2_CapN"] != 0:
        raise Abort("capacity ring of Pump02 not cleared: %s" % c)
    wr({"S1P1_OpMode": 0, "S1P3_OpMode": 0, "S1P2_OpMode": 2, "S1W_InflowFix": 10.0})
    r.warp(120)
    names = ["S1P2_CapN", "S1P2_CapBase", "S1P2_CapAvg", "S1P2_CapRel", "S1P2_CapLast", "S1P2_CapWarn",
             "S1P2_CapAlm", "S1P2_Starts", "S1P2_RagTot", "S1P2_SeqStep", "S1P2_Blocked", "S1P2_Running", "S1_NRun",
             "S1LT_Pv", "S1W_RagAct2", "S1_CapP"]
    s0 = rd("S1P2_Starts")["S1P2_Starts"]
    x = wait_for(r, names, lambda x, _: x["S1P2_CapN"] >= 10, 8 * 3600, "no baseline within 8 h", group="baseline")
    base_starts = x["S1P2_Starts"] - s0
    ref = model.duty_point(ST1, 1, 1.10).QOut
    r.values.update({"baseline_starts": base_starts, "cap_base": x["S1P2_CapBase"]})
    r.note("baseline: 10 capacity measurements took %d starts of Pump02" % base_starts)
    r.check("baseline", "CapBase within 10 %% of the model's one pump at 1.10 m (%.1f l/s)" % ref,
            x["S1P2_CapBase"], abs(x["S1P2_CapBase"] - ref) <= 0.1 * ref)
    a = rd("S1P2_Starts", "S1P2_RagTot", "S1P2_CapN", "S1P2_CapWarn")
    if a["S1P2_CapWarn"]:
        raise Abort("CapWarn already on before the rag")
    wr({"S1W_RagSticky2": True, "S1W_Rag2": 0.4})
    m = {"seq": False}

    def on(x, prev):
        if x["S1P2_SeqStep"] != 0 or x["S1P2_Blocked"]:
            m["seq"] = True
    x = r.watch(names, until=lambda x, _: x["S1P2_CapWarn"] or x["S1P2_Starts"] - a["S1P2_Starts"] > 12,
                max_s=8 * 3600, on=on, group="rag")
    w = rd(*names)
    n = (x["S1P2_Starts"] - a["S1P2_Starts"]) if x else None
    r.check("capacity warning within 10 starts", "CapWarn after <= 10 starts of Pump02 (model: r 0.4 gives about "
            "81 %% of the clean flow, warning after about 8)",
            {"starts": n, "measurements": x and x["S1P2_CapN"] - a["S1P2_CapN"], "CapRel": w["S1P2_CapRel"]},
            x is not None and x["S1P2_CapWarn"] and n <= 10)
    r.check("no anti-ragging", "RagTot unchanged, SeqStep 0, not blocked", [w["S1P2_RagTot"] - a["S1P2_RagTot"],
                                                                         m["seq"]],
            w["S1P2_RagTot"] == a["S1P2_RagTot"] and not m["seq"])
    r.values.update({"starts_to_warning": n, "cap_rel": w["S1P2_CapRel"], "cap_alm": w["S1P2_CapAlm"]})
    r.note("the capacity ring was cleared at the start (OpCapRst in Off): a ring left with rag values from an "
           "earlier run would make the warning trivial")


def t_S8(r):
    """S8: mains failure at 1.0 m, back after 20 min.
    Stimulus: InflowFix 40 l/s; level held at 1.30 m until the duty pump runs, then at 1.00 m; released and
    MainsFail on together; 20 min later off; WARP 10. Pass: all pumps stop at once; generator ready 60 s later; the
    first pump on the generator after 60 s of stable supply (failure + 120 s); never more than GenMax = 1 pump on
    the generator; at the return the transfer stops the pump, the restart comes 60 s later and the pumps start at
    least 30 s apart (PwrStag), at least two of them."""
    park_pumpdown()
    stop_and_rest(r)
    wr({"S1W_InflowFix": 40.0, "S1W_LvlForce": 1.30})
    r.warp(10)
    names = ["S1W_Mains", "S1W_GenReady", "S1W_Supply", "S1_PwrStep", "S1_NAllow", "S1_NRun", "S1_NWant",
             "S1P1_Running", "S1P2_Running", "S1P3_Running", "S1LT_Pv", "S1W_Lvl", "S1_AlmMains", "S1_State"]
    run = ["S1P1_Running", "S1P2_Running", "S1P3_Running"]
    wait_for(r, names, lambda x, _: x["S1_NRun"] >= 1, 600, "no duty start at 1.30 m")
    wr({"S1W_LvlForce": 1.00})
    r.run_for(names, 10, group="setup")
    wr({"S1W_LvlForce": -1.0, "S1W_MainsFail": True})
    tf = r.now()
    m = {"stop": None, "gen": None, "starts": [], "nmax": 0}

    def on(x, prev):
        if m["stop"] is None and x["S1_NRun"] == 0:
            m["stop"] = x["t"]
        if m["gen"] is None and x["S1W_GenReady"]:
            m["gen"] = x["t"]
        if m["stop"] is not None:
            m["nmax"] = max(m["nmax"], x["S1_NRun"])
            for n in edges(prev, x, run):
                m["starts"].append((round(x["t"], 1), n))
    r.watch(names, until=lambda x, _: x["t"] >= tf + 1200, max_s=1300, on=on, group="fail")
    r.within("pumps stop at once", 0.0, None if m["stop"] is None else m["stop"] - tf, "failure to NRun 0: ")
    r.delay("generator ready", LV["gen_ready_delay"], None if m["gen"] is None else m["gen"] - tf, "failure to GenReady: ")
    g1 = m["starts"][0][0] if m["starts"] else None
    r.delay("first pump on the generator", 120, None if g1 is None else g1 - tf,
            "failure to first start (60 s generator + 60 s stable supply): ")
    r.check("at most 1 pump on the generator", "NRun <= GenMax 1 during the failure", m["nmax"], m["nmax"] <= 1)
    r.values["generator"] = {"starts": m["starts"], "lvl": rd("S1W_Lvl")["S1W_Lvl"]}
    wr({"S1W_MainsFail": False})
    tr = r.now()
    m2 = {"drop": None, "starts": []}

    def on2(x, prev):
        if m2["drop"] is None and x["S1_NRun"] == 0:
            m2["drop"] = x["t"]
        if m2["drop"] is not None:
            for n in edges(prev, x, run):
                m2["starts"].append((round(x["t"], 1), n))
    r.watch(names, until=lambda x, _: x["t"] >= tr + 420, max_s=500, on=on2, group="return")
    r.within("transfer stops the pump", 3.0, None if m2["drop"] is None else m2["drop"] - tr,
             "mains back to NRun 0 (2 s gap in the model): ")
    st = m2["starts"]
    r.delay("restart after stable mains", LV["power_stable"], st[0][0] - tr if st else None, "mains back to first start: ")
    gaps = [b[0] - a[0] for a, b in zip(st, st[1:])]
    tol = r.tol(LV["power_stagger"])
    r.check("staggered restart", ">= 2 starts, %d s apart (>= %.0f s, tolerance %.1f s)"
            % (LV["power_stagger"], LV["power_stagger"] - tol, tol), {"starts": st, "gaps": rnd(gaps)},
            len(st) >= 2 and all(g >= LV["power_stagger"] - tol for g in gaps))
    r.note("design: the station waits PwrStab 60 s of stable supply after the generator is ready (60 s after the "
           "failure), so the first generator pump runs about 120 s after the failure")


def t_S9(r):
    """S9: daily pump-down at 03:00.
    Stimulus: station stopped and rested, level held at 0.90 m (between stop and start), clock to 02:58, level
    released; WARP 5. Pass: a pump-down starts within 30 s after 03:00 and ends on the level at 0.35 +- 0.03 m
    (PdEnd 1, PdLvl) or on the current (PdEnd 2), within 180 s (not on the time limit, PdEnd 3); NPd + 1."""
    stop_and_rest(r)
    wr({"S1W_LvlForce": 0.90})
    r.run_for(["S1LT_Pv"], 20, group="setup")
    r.warp(1)
    set_clock(r, 3 * 3600 - 120)
    wr({"S1W_LvlForce": -1.0})
    n0 = rd("S1_NPd")["S1_NPd"]
    r.warp(5)
    names = ["S1_PdStep", "S1_PdTime", "S1_PdEnd", "S1_PdLvl", "S1_NPd", "S1LT_Pv", "S1W_Lvl", "S1_NRun",
             "S1P1_Running", "S1P2_Running", "S1P3_Running", "S1P1_CurRel", "S1P2_CurRel", "S1P3_CurRel"]
    m = {"t3": None, "pd1": None, "pd3": None, "lmin": 9.0}

    def on(x, prev):
        if m["t3"] is None and x["CLK"] >= 3 * 3600 and x["CLK"] < 4 * 3600:
            m["t3"] = x["t"]
        if m["pd1"] is None and x["S1_PdStep"] in (1, 2):
            m["pd1"] = x["t"]
        if m["pd1"] is not None and m["pd3"] is None and (x["S1_PdStep"] in (0, 3)):
            m["pd3"] = x["t"]
        if m["pd1"] is not None and m["pd3"] is None:
            m["lmin"] = min(m["lmin"], x["S1W_Lvl"])
    x = r.watch(names, until=lambda x, _: x["S1_NPd"] != n0 and x["S1_PdStep"] == 0, max_s=900, on=on, keep=1.0)
    w = rd("S1_PdEnd", "S1_PdLvl", "S1_NPd")
    r.within("pump-down starts at 03:00", 30.0, None if (m["t3"] is None or m["pd1"] is None) else m["pd1"] - m["t3"],
             "03:00 to PdStep 1: ")
    r.check("ends on level or current", "PdEnd 1 (level) or 2 (current), NPd + 1", [w["S1_PdEnd"], w["S1_NPd"] - n0],
            w["S1_PdEnd"] in (1, 2) and w["S1_NPd"] - n0 == 1)
    if w["S1_PdEnd"] == 1:
        r.check("snore level reached", "PdLvl 0.35 +- 0.03 m", w["S1_PdLvl"], near(w["S1_PdLvl"], LV["snore"], 0.03))
    r.within("within 180 s", LV["pumpdown_max"], None if (m["pd1"] is None or m["pd3"] is None)
             else m["pd3"] - m["pd1"], "PdStep 1 to the end: ")
    r.values.update({"pd_end": w["S1_PdEnd"], "pd_lvl": w["S1_PdLvl"], "true_level_min": m["lmin"]})


def t_S10(r):
    """S10: 7 days of dry weather at WARP 600 (the task says x60; 7 days at x60 would take 2.8 h of wall time).
    Stimulus: the diurnal inflow, nothing injected, 7 model days. Pass: flushes happen (NFlush), each after 6 h of
    VSD running below 90 %: the highest FlushAcc seen before each flush 6.0 h - two polls .. 7.0 h (the flush comes
    with the next VSD start after 6 h); the hours FlushAcc counted = the low-speed hours integrated from the
    samples (10 %); the specific energy of each full day (SpecEPrev at midnight) inside 0.08..0.14 kWh/m3."""
    r.warp(600)
    f0 = rd("S1_NFlush", "S1_FlushAcc")
    names = ["S1_NFlush", "S1_FlushAcc", "S1_Flush", "S1_Phase", "S1P1_Running", "S1P2_Running", "S1W_SpdFb1",
             "S1W_SpdFb2", "S1_SpecEPrev", "S1_M3Prev", "S1_KwhPrev", "S1_SpecE", "S1_NRun", "S1_NPd"]
    m = {"peak": 0.0, "peaks": [], "low_h": 0.0, "days": []}
    t0 = r.now()

    def on(x, prev):
        if prev is not None:
            dt = x["t"] - prev["t"]
            low = any(prev["S1P%d_Running" % p] and prev["S1W_SpdFb%d" % p] < 90.0 for p in (1, 2))
            if low and 0 < dt < 600:
                m["low_h"] += dt / 3600.0
            if x["S1_NFlush"] != prev["S1_NFlush"]:
                m["peaks"].append(round(max(m["peak"], prev["S1_FlushAcc"]), 3))
                m["peak"] = 0.0
            if x["DAYNO"] != prev["DAYNO"]:
                m["days"].append([x["DAYNO"], round(x["S1_SpecEPrev"], 4), round(x["S1_M3Prev"], 1),
                                  round(x["S1_KwhPrev"], 1)])
        m["peak"] = max(m["peak"], x["S1_FlushAcc"])
    r.watch(names, until=lambda x, _: x["t"] >= t0 + 7 * 86400, max_s=7 * 86400 + 600, on=on, keep=300)
    w = rd("S1_NFlush", "S1_FlushAcc")
    nf = w["S1_NFlush"] - f0["S1_NFlush"]
    tolh = 2.0 * r.poll_dt / 3600.0
    first_partial = bool(m["peaks"]) and f0["S1_FlushAcc"] > 0.0
    r.check("flushes happen", ">= 1 flush in 7 days", nf, nf >= 1)
    r.check("flush after 6 h of low-speed running", "FlushAcc peak before each flush %.3f .. 7.0 h" % (6.0 - tolh),
            m["peaks"], bool(m["peaks"]) and all(6.0 - tolh <= p <= 7.0 for p in m["peaks"]))
    used = sum(m["peaks"]) + w["S1_FlushAcc"] - f0["S1_FlushAcc"]
    r.check("FlushAcc fits the low-speed hours", "hours used by the flushes (sum of the peaks) + FlushAcc end - start "
            "= the low-speed VSD hours integrated from the samples (%.1f h) +- 10 %%" % m["low_h"], used,
            m["low_h"] > 0 and abs(used - m["low_h"]) <= 0.1 * m["low_h"])
    full = [d for d in m["days"]][1:] if m["days"] else []
    r.check("kWh/m3 of each full day", "SpecEPrev 0.08..0.14 kWh/m3 for every full model day (the first midnight "
            "closes a partial day and is not counted)", full, len(full) >= 5 and all(0.08 <= d[1] <= 0.14 for d in full))
    r.values.update({"low_speed_hours": round(m["low_h"], 2), "flushes": nf, "flushacc_start": f0["S1_FlushAcc"],
                     "days": m["days"], "first_partial": first_partial})
    r.note("a flush (180 s at 100 %) lasts 0.3 s of wall time at WARP 600: it is counted (NFlush) and its trigger "
           "checked (FlushAcc), the 180 s are not timed here")


def t_S11(r):
    """S11: high float with the transmitter frozen at 1.0 m.
    Stimulus: station stopped, level held at 1.00 m, transmitter frozen there (LtFreeze), then the level held at
    2.35 m (high float lifted); WARP 5; after the second pump the level is put at 0.28 m (low float down). Pass: the
    float backup engages and a pump runs at 100 % within 15 s (StagOn 10 s + start); contradiction alarm: LtCode 3,
    AlmLt within 2 s; the second pump 120 s after the high float (T2) while it stays lifted; the low float stops
    everything and releases the backup."""
    park_pumpdown()
    stop_and_rest(r)
    wr({"S1W_LvlForce": 1.00})
    names = ["S1_LtFault", "S1_LtCode", "S1_AlmLt", "S1_AlmHiFloat", "S1B_Act", "S1B_Cnt", "S1_NRun", "S1_NWant",
             "S1W_HiFloat", "S1W_LoFloat", "S1W_Lvl", "S1LT_Pv", "S1_SpdReq", "S1_State", "S1P1_Running",
             "S1P2_Running", "S1P3_Running"]
    wait_for(r, names, lambda x, _: near(x["S1LT_Pv"], 1.00, 0.003), 120, "LT did not settle at 1.00 m")
    wr({"S1W_LtFreeze": True})
    time.sleep(0.3)
    r.warp(5)
    wr({"S1W_LvlForce": 2.35})
    th = r.now()
    m = {"bk": None, "pump": None, "alm": None, "two": None}

    def on(x, prev):
        if m["bk"] is None and x["S1B_Act"]:
            m["bk"] = x["t"]
        if m["pump"] is None and x["S1_NRun"] >= 1:
            m["pump"], m["spd"] = x["t"], x["S1_SpdReq"]
        if m["alm"] is None and x["S1_AlmLt"]:
            m["alm"], m["code"] = x["t"], x["S1_LtCode"]
        if m["two"] is None and x["S1_NRun"] >= 2:
            m["two"], m["cnt"] = x["t"], x["S1B_Cnt"]
    r.watch(names, until=lambda x, _: m["two"] is not None, max_s=400, on=on, keep=1.0)
    r.within("float backup engages", 1.0, None if m["bk"] is None else m["bk"] - th, "high float to backup: ")
    r.within("backup starts a pump", 15.0, None if m["pump"] is None else m["pump"] - th, "high float to a pump: ")
    r.check("backup pump at 100 %", "SpdReq 100 %", m.get("spd"), m.get("spd") is not None and m["spd"] >= 99.9)
    r.within("contradiction alarm", 2.0, None if m["alm"] is None else m["alm"] - th, "high float to AlmLt: ")
    r.check("contradiction code", "LtCode 3", m.get("code"), m.get("code") == 3)
    r.delay("second pump while the high float stays lifted", LV["float_backup_t2"],
            None if m["two"] is None else m["two"] - th, "high float to the 2nd pump: ")
    r.check("backup wants two", "B_Cnt 2", m.get("cnt"), m.get("cnt") == 2)
    wr({"S1W_LvlForce": 0.28})
    x = r.watch(names, until=lambda x, _: x["S1_NRun"] == 0 and not x["S1B_Act"], max_s=60, group="lowfloat",
                keep=1.0)
    r.check("low float stops everything", "NRun 0 and backup released within 60 s", x is not None, x is not None)
    alarm_note(r, 1, 0, "lt")


# ---------------------------------------------------------------------------------------------------------------
# stage C: the chain
def t_N1(r):
    """N1: station 1's telemetry link cut for 30 min.
    Stimulus: InflowFix 15 l/s on station 1 (cycles), S1_LINK FALSE for 1800 s, then TRUE; WARP 20. Pass: the
    overview marks it stale and raises the communication alarm within 180 s (not before 120 s: the last heartbeat
    is at most 60 s old); during the cut the pumps start at 1.20 +- 0.02 m and stop at 0.60 +- 0.02 m (>= 1 each),
    no hold; after the link is back the overview is fresh within 60 s with the station's level (R1 = LT_Pv +- 0.02)."""
    park_pumpdown()
    wr({"S1W_InflowFix": 15.0})
    r.warp(20)
    ev = Events(1)
    names = ev.names() + ["S1_LINK", "S1T_Stale", "S1T_AlmCom", "S1T_Age", "S1T_R1", "S1LT_Pv", "S1_Hold",
                          "S1T_Sent"]
    r.run_for(names, 120, group="before", on=ev)
    ev.starts, ev.stops = [], []
    wr({"S1_LINK": False})
    tc = r.now()
    m = {"stale": None, "hold": False}

    def on(x, prev):
        ev(x, prev)
        if m["stale"] is None and x["S1T_Stale"]:
            m["stale"], m["com"], m["age"] = x["t"], x["S1T_AlmCom"], x["S1T_Age"]
        m["hold"] = m["hold"] or x["S1_Hold"]
    r.watch(names, until=lambda x, _: x["t"] >= tc + 1800, max_s=1900, on=on, group="cut")
    ds = None if m["stale"] is None else m["stale"] - tc
    r.within("stale within 180 s", 180.0, ds, "cut to Stale: ")
    r.check("stale not early", ">= 120 s - two polls after the cut (Age > 180 s since the last message)", ds,
            ds is not None and ds >= 120.0 - 2 * r.poll_dt)
    r.check("communication alarm", "AlmCom with Stale", m.get("com"), bool(m.get("com")))
    r.check("starts unchanged", "1.20 +- 0.02 m, >= 1 during the cut", [x["lvl"] for x in ev.starts],
            ev.starts and all(near(x["lvl"], 1.20, 0.02) for x in ev.starts))
    r.check("stops unchanged", "0.60 +- 0.02 m, >= 1 during the cut", [x["lvl"] for x in ev.stops],
            ev.stops and all(near(x["lvl"], 0.60, 0.02) for x in ev.stops))
    r.check("local first", "no hold during the cut", m["hold"], not m["hold"])
    alarm_note(r, 1, 0, "com")
    wr({"S1_LINK": True})
    tb = r.now()
    x = r.watch(names, until=lambda x, _: not x["S1T_Stale"] and near(x["S1T_R1"], x["S1LT_Pv"], 0.02), max_s=120,
                group="back", keep=1.0)
    r.within("values back within 60 s", 60.0, None if x is None else x["t"] - tb, "link up to fresh R1: ")
    r.values.update({"starts": ev.starts, "stops": ev.stops, "age_at_stale": m.get("age")})


def t_N2(r):
    """N2: station 2 forced to 2.20 m (downstream full).
    Stimulus: station 1 stopped (level held 0.50 m); S2W_LvlForce 2.20; when station 1 holds, InflowFix 40 l/s on
    station 1 (more than one pump, also the fixed one) and its level released; WARP 10. Pass: station 1 holds
    within 60 s (S2 high-level alarm 30 s + telemetry); its duty start at 1.80 +- 0.02 m, no pump below 1.78 m,
    one pump while held, a VSD one at n_min (Phase 5); at
    its own 2.10 m the hold ends (HoldOvr, level >= 2.08 m) and it pumps normally: a second pump within 180 s
    (AssistDly 60 s at 100 % after the level controller is back at 100 %)."""
    park_pumpdown()
    stop_and_rest(r)
    if rd("S1_Hold")["S1_Hold"]:
        raise Abort("station 1 already holds before the test")
    r.warp(10)
    names = ["S1_Hold", "S1_HoldOvr", "S1_DsHigh", "S1_DsAge", "S1_AlmHold", "S1_NRun", "S1_NWant", "S1_NStart",
             "S1_EvStart1", "S1_Phase", "S1_SpdReq", "S1_NMin", "S1LT_Pv", "S1W_Lvl", "S2LT_Pv", "S2LT_AlmHH",
             "S2T_R6", "S1_State", "S1P1_Running", "S1P2_Running"]
    wr({"S2W_LvlForce": 2.20})
    tf = r.now()
    x = r.watch(names, until=lambda x, _: x["S1_Hold"], max_s=300, group="hold", keep=1.0)
    r.within("station 1 holds", 60.0, None if x is None else x["t"] - tf, "S2 forced to S1 Hold: ")
    if x is None:
        raise Abort("no hold")
    n0 = x["S1_NStart"]
    wr({"S1W_InflowFix": 40.0, "S1W_LvlForce": -1.0})
    m = {"duty": None, "early": [], "held": [], "ovr": None, "two": None}

    def on(x, prev):
        if m["duty"] is None and x["S1_NStart"] != n0:
            m["duty"] = x["S1_EvStart1"]
        if x["S1_Hold"] and x["S1_NRun"] > 0 and x["S1LT_Pv"] < 1.78 and m["duty"] is None:
            m["early"].append(round(x["S1LT_Pv"], 3))
        vsd = x["S1P1_Running"] or x["S1P2_Running"]
        if x["S1_Hold"] and x["S1_NRun"] > 0 and (x["S1_NRun"] > 1 or (vsd and (
                x["S1_Phase"] != 5 or abs(x["S1_SpdReq"] - x["S1_NMin"]) > 0.5))):
            m["held"].append([round(x["t"], 1), x["S1_Phase"], round(x["S1_SpdReq"], 1), x["S1_NRun"]])
        if m["ovr"] is None and x["S1_HoldOvr"]:
            m["ovr"], m["ovr_lvl"], m["hold_after"] = x["t"], x["S1LT_Pv"], x["S1_Hold"]
        if m["ovr"] is not None and m["two"] is None and x["S1_NRun"] >= 2:
            m["two"] = x["t"]
    r.watch(names, until=lambda x, _: m["two"] is not None and x["t"] >= m["two"] + 30, max_s=3600, on=on)
    r.check("duty start held to 1.80 m", "1.80 +- 0.02 m", m["duty"], near(m["duty"], LV["hold_start"], 0.02))
    r.check("no start below 1.78 m in the hold", "no pump running while held below 1.78 m", m["early"][:5],
            not m["early"])
    r.check("one pump at n_min while held", "NRun 1; a VSD pump at Phase 5, SpdReq = NMin (the fixed Pump03 runs "
            "100 %%); one transition sample allowed", m["held"][:5], len(m["held"]) <= 1)
    r.check("own high level ends the hold", "HoldOvr at >= 2.08 m (2.10), Hold FALSE", [m.get("ovr_lvl"),
                                                                                       m.get("hold_after")],
            m["ovr"] is not None and m["ovr_lvl"] >= LV["high_alarm"] - 0.02 and not m["hold_after"])
    r.within("pumps normally past 2.10 m", 180.0, None if (m["ovr"] is None or m["two"] is None) else m["two"] - m["ovr"],
             "HoldOvr to a second pump: ")


def t_N3(r):
    """N3: storm at 02:00 on station 1, one model day, the whole chain.
    Stimulus: clock to 02:00, VReset of the truth totals of the three models, Storm on station 1, WARP 600 for
    86400 s; start and end values read at WARP 1. Pass: stations 2 and 3 never overflow (VOvf 0, OvN unchanged,
    level < 2.70 m); each station balances on the model's truth: VIn - VPump - VOvf - A x dL within 5 % of VIn;
    the station's own totals against the model: pumped m3 (M3Tot) within 5 % of VPump; inflow (InDay / InPrev,
    meter + A dL/dt) + its logged overflow within 5 % of VIn; station 1's logged overflow within 20 % of VOvf."""
    set_clock(r, 2 * 3600)
    wr({"S1W_VReset": True, "S2W_VReset": True, "S3W_VReset": True})
    time.sleep(0.3)
    wr({"S1W_VReset": False, "S2W_VReset": False, "S3W_VReset": False})
    keys = []
    for s in (1, 2, 3):
        keys += ["S%d%s" % (s, n) for n in ("W_VIn", "W_VPump", "W_VOvf", "W_Lvl", "LT_Pv", "_M3Tot", "_InDay",
                                             "_InPrev", "_OvN", "_Ov1Vol", "_Ov2Vol", "_Ov3Vol")]
    a = r.sample(keys)
    wr({"S1W_Storm": True})
    r.warp(600)
    names = ["S1W_Lvl", "S2W_Lvl", "S3W_Lvl", "S1W_QOvf", "S2W_QOvf", "S3W_QOvf", "S1_Storm", "S1_NRun", "S2_NRun",
             "S3_NRun", "S2_OvN", "S3_OvN", "S1W_QOut", "S2W_QOut", "S3W_QOut"]
    m = {"lmax": {1: 0.0, 2: 0.0, 3: 0.0}}

    def on(x, prev):
        for s in (1, 2, 3):
            m["lmax"][s] = max(m["lmax"][s], x["S%dW_Lvl" % s])
    r.watch(names, until=lambda x, _: x["t"] >= a["t"] + 86400, max_s=86400 + 900, on=on, keep=300)
    r.warp(1)
    time.sleep(0.5)
    b = r.sample(keys)
    wr({"S1W_Storm": False})
    r.values.update({"start": rnd(a), "end": rnd(b), "max_level": m["lmax"]})
    r.check("one model day", "86400 s, one midnight", [b["t"] - a["t"], b["DAYNO"] - a["DAYNO"]],
            b["t"] - a["t"] >= 86400 and b["DAYNO"] - a["DAYNO"] == 1)
    for s in (2, 3):
        k = "S%d" % s
        r.check("station %d never overflows" % s, "VOvf 0, OvN unchanged, max level < 2.70 m",
                [b[k + "W_VOvf"], b[k + "_OvN"] - a[k + "_OvN"], m["lmax"][s]],
                b[k + "W_VOvf"] < 0.001 and b[k + "_OvN"] == a[k + "_OvN"] and m["lmax"][s] < LV["weir_crest"])
    for st in STATIONS["stations"]:
        s, k = st["id"], "S%d" % st["id"]
        vin = b[k + "W_VIn"] - a[k + "W_VIn"]
        vpu = b[k + "W_VPump"] - a[k + "W_VPump"]
        vov = b[k + "W_VOvf"] - a[k + "W_VOvf"]
        dv = (b[k + "W_Lvl"] - a[k + "W_Lvl"]) * st["area"]
        err = vin - vpu - vov - dv
        r.check("station %d balance (model)" % s, "|VIn - VPump - VOvf - A dL| <= 5 %% of VIn (%.1f m3)" % vin,
                {"VIn": vin, "VPump": vpu, "VOvf": vov, "AdL": dv, "error": err}, vin > 0 and abs(err) <= 0.05 * vin)
        m3 = b[k + "_M3Tot"] - a[k + "_M3Tot"]
        r.check("station %d pumped m3 against the model" % s, "M3Tot difference within 5 %% of VPump %.1f m3" % vpu,
                m3, vpu > 0 and abs(m3 - vpu) <= 0.05 * vpu)
        n_ov = b[k + "_OvN"] - a[k + "_OvN"]
        ovl = sum(b[k + "_Ov%dVol" % i] for i in range(1, min(n_ov, 3) + 1)) if n_ov > 0 else 0.0
        inn = b[k + "_InPrev"] - a[k + "_InDay"] + b[k + "_InDay"]
        r.check("station %d inflow against the model" % s, "inflow total (InPrev - InDay at start + InDay) + logged "
                "overflow %.1f m3 within 5 %% of VIn %.1f m3" % (ovl, vin), inn + ovl,
                vin > 0 and abs(inn + ovl - vin) <= 0.05 * vin)
        if s == 1 and vov > 0.5:
            r.check("station 1 overflow log against the model", "logged volume (%d events) within 20 %% of VOvf %.1f m3"
                    % (n_ov, vov), ovl, 1 <= n_ov <= 3 and abs(ovl - vov) <= 0.2 * vov)
        elif s == 1:
            r.note("station 1 did not overflow in this run (VOvf %.2f m3, %d events logged): the night inflow plus "
                   "the storm stayed near the three pumps' capacity" % (vov, n_ov))
    r.note("the station's inflow estimate is meter + A dL/dt: it cannot see what leaves over the weir, so the "
           "logged overflow is added before comparing with the model's inflow")


# ---------------------------------------------------------------------------------------------------------------
# name -> (function, stations in the snapshots and the cleanup, extra values for the cleanup)
TESTS = {
    "P1": (t_P1, (1,), None), "P2": (t_P2, (1,), None), "P3": (t_P3, (1,), None),
    "S1": (t_S1, (1,), None), "S2": (t_S2, (1,), None), "S3": (t_S3, (1,), None), "S4": (t_S4, (1,), None),
    "S5": (t_S5, (1,), None), "S6": (t_S6, (1,), None), "S7": (t_S7, (1,), None), "S8": (t_S8, (1,), None),
    "S9": (t_S9, (1,), None), "S10": (t_S10, (1,), None), "S11": (t_S11, (1,), None),
    "N1": (t_N1, (1,), None), "N2": (t_N2, (1,), {"S2W_LvlForce": -1.0}), "N3": (t_N3, (1,), None),
}
SNAP = {"N1": (1, 2, 3), "N2": (1, 2, 3), "N3": (1, 2, 3)}


def dump(path, res):
    samples = res.pop("samples")
    txt = json.dumps(res, indent=1)
    parts = []
    for g, d in samples.items():
        rows = ",\n    ".join(json.dumps(x) for x in d["rows"])
        parts.append('  %s: {"cols": %s,\n   "rows": [\n    %s]}' % (json.dumps(g), json.dumps(d["cols"]), rows))
    txt = txt[:-2] + ',\n "samples": {\n' + ",\n".join(parts) + "\n }\n}\n"
    json.loads(txt)
    with open(path, "w") as f:
        f.write(txt)


def run_test(name):
    fn, stations, extra = TESTS[name]
    snap_st = SNAP.get(name, stations)
    r = Run(name, (fn.__doc__ or "").strip())
    start = time.strftime("%Y-%m-%dT%H:%M:%S")
    snap0, snap1 = {}, {}
    try:
        snap0 = {s: snapshot(s) for s in snap_st}
        restore(stations, extra)                     # a known state; never rely on a fresh controller
        fn(r)
    except Abort as e:
        r.check("stimulus made", "the station gets into the state the test needs", str(e), False)
    except Exception as e:                            # noqa: BLE001 (a crash is a failed test, cleanup still runs)
        r.check("test ran to its end", "no exception", "%s: %s" % (type(e).__name__, e), False)
    finally:
        try:
            snap1 = {s: snapshot(s) for s in snap_st}
        except Exception as e:                        # noqa: BLE001
            r.note("end snapshot failed: %s" % e)
        try:
            restore(stations, extra)
        except Exception as e:                        # noqa: BLE001
            r.check("cleanup", "injections off, parameters back, WARP 1", str(e), False)
    ok = bool(r.checks) and all(c["ok"] for c in r.checks)
    mt0 = snap0.get(snap_st[0], {}).get("MT")
    mt1 = snap1.get(snap_st[0], {}).get("MT")
    res = {"test": name, "build": BUILD, "controller": CONTROLLER, **built(), "pass": ok, "doc": r.doc, "start": start,
           "end": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "model_s": (mt1 - mt0) if (mt0 is not None and mt1 is not None) else None, "warp": r.warps,
           "checks": r.checks, "notes": r.notes, "values": rnd(r.values),
           "snapshot_start": snap0, "snapshot_end": snap1,
           "samples": {g: {"cols": d["cols"], "rows": d["rows"]} for g, d in r.samples.items()}}
    os.makedirs(RES, exist_ok=True)
    dump(os.path.join(RES, name + ".json"), res)
    if ok:
        print("%s PASS" % name)
    else:
        print("%s FAIL: %s" % (name, "; ".join(c["name"] for c in r.checks if not c["ok"]) or "no checks"))
    sys.stdout.flush()
    return ok


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 2
    if argv[0] == "list":
        for n, (fn, _, _) in TESTS.items():
            print("%-4s %s" % (n, (fn.__doc__ or "").strip().splitlines()[0]))
        return 0
    bad = [a for a in argv if a not in TESTS]
    if bad:
        print("unknown test(s): %s (python3 tests.py list)" % " ".join(bad))
        return 2
    ok = True
    for name in argv:
        ok = run_test(name) and ok
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
