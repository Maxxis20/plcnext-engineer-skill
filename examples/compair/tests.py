#!/usr/bin/env python3
"""Scripted tests of the compressed air station (the task's tests T1..T19) over the controller's page REST
interface (px.py; every pin of every block instance is a program variable M.<prefix>_<Pin> flagged { EHMI }).

    PXC_URL=https://<controller> COMPAIR_BUILD=<build> python3 tests.py T1       one test
    python3 tests.py T6 T7                                                       several, in this order
    python3 tests.py list                                                        the tests and what they do
    python3 tests.py check                                                       every variable name the tests
                                                                                 can build, against the program

There is no "all" mode on purpose: a test takes minutes to an hour of wall time and drives the plant model; run
them one at a time and read the result. Each test writes results/<test>.json (build, wall and model times, the
warps it used, checks {name, expected, got, ok}, notes, compact samples, a snapshot of the station at the start and
the end) and prints one line `<test> PASS` or `<test> FAIL: <failed checks>`; the exit code is 1 when a test failed.
T11 needs the 4-machine build (python3 gen.py compressors-4.json); on the 3-machine build it refuses to run and
writes no result file.

Rules every test keeps:
- Times are MODEL time: t = M.MT + the fraction of M.CLK (s since the program start). One REST read costs about
  50 ms of wall time, so at WARP w one poll covers 0.05 x w model seconds. Long waits run at a high WARP (up to
  600), moments the script must catch at a low one (1..10). Event outputs of the blocks (EvRunOn, EvIlkT, EvChgT,
  MinLoadSeen, band statistics StT / StIn / StMin / StMax, AbortT, ...) are preferred over catching a moment by
  polling.
- A delay check only shows that the delay exists and roughly fits: tolerance = the larger of 20 % and two polling
  intervals + 1 s of model time; the check's `expected` says the tolerance.
- Every test starts from a defined still state (still(): WARP 1, every injection off, every machine and device in
  auto, faults reset, alarms acknowledged, then the test's own demand, leak factor and production input) and ends
  with the same cleanup in a finally block (demand profile back, leak factor 1, production input off, remote set
  value on, the baseline plant on, WARP 1).
- The cascade baseline plant (BL_ON) is switched off in every test but T19 to save controller time.
- The production input M_ProdIn is held TRUE in every test that does not test the schedule (all but T12, T17, T18,
  T19): the set value is then the production one, and the automatic Saturday hall leak test cannot start in the
  middle of another test.
- Only inputs that gen.py does NOT wire are written (a wired input is overwritten every cycle)."""
import ast, json, os, re, sys, time
import urllib.error

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import px                                            # noqa: E402
from gen import KINDS                                # noqa: E402  (alarm kinds; the list's kind number = index + 1)

RES = os.environ.get("COMPAIR_RES") or os.path.join(HERE, "results")
BUILD = os.environ.get("COMPAIR_BUILD", "unknown")
CONTROLLER = os.environ.get("COMPAIR_CONTROLLER", "")  # the controller of the run: model, firmware (every record names it)
CLOCK = ["MT", "CLK", "CLKS", "DAYNO"]
PAUSE = 0.02                                          # s wall between two reads
POLL_WALL = 0.05                                      # s wall of one REST read (first guess; sample() measures it)
STATION = json.load(open(os.path.join(HERE, "station.json")))
CP = STATION["compressor"]                            # minimum times, run-on, temperatures
MS = STATION["master"]                                # set values, band
DR = STATION["dryers"]
HALLS = [h["id"] for h in json.load(open(os.path.join(HERE, "halls.json")))["halls"]]
BAND = MS["band"]                                     # +- kPa around the set value
KIND = {k[0]: n for n, k in enumerate(KINDS, start=1)}


class Abort(Exception):
    """the stimulus could not be made (the plant did not get into the state the test needs)"""


# ---------------------------------------------------------------------------------------------------------------
# controller access
def rd(*names):
    """values of program variables (names without the instance prefix M.)"""
    d = px.read(*["M." + n for n in names])
    low = {k.split(".", 1)[-1].lower(): v for k, v in d.items()}
    return {n: low.get(n.lower()) for n in names}


def built():
    """what the running program was built from: SRCID and LIBID, which pxproj.py writes into the project at build
    time (the fingerprint of src and of src/Lib*); a record names these, never the tree at test time"""
    try:
        d = rd("SRCID", "LIBID")
    except Exception as e:                            # noqa: BLE001
        return {"sources": "not read: %s" % e, "library": "not read"}
    return {"sources": d["SRCID"] or "build without a fingerprint", "library": "blocks %s" % (d["LIBID"] or "unknown")}


def wr(kv):
    """write program variables, at most 30 in one request"""
    items = [("M." + k, v) for k, v in kv.items()]
    for i in range(0, len(items), 30):
        px.put(dict(items[i:i + 30]))


def has_c4():
    """the 4-machine build (compressors-4.json) has a compressor C4"""
    try:
        px.read("M.C4_State")
        return True
    except (KeyError, urllib.error.HTTPError):
        return False


_IDS = []


def machines():
    """compressor ids of the build on the controller: 1, 2, 3 (+ 4 in the 4-machine build)"""
    if not _IDS:
        _IDS.extend([1, 2, 3] + ([4] if has_c4() else []))
    return _IDS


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
        return round(v, 3)
    return v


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


def diff(a, b):
    """b - a, or None when either is missing"""
    return None if (a is None or b is None) else b - a


def hhmm(sec):
    sec = int(sec) % 86400
    return "%02d:%02d:%02d" % (sec // 3600, sec % 3600 // 60, sec % 60)


class Run:
    """one test run: samples, checks, notes, warps"""

    def __init__(self, name, doc):
        self.name, self.doc = name, doc
        self.checks, self.notes, self.values, self.samples = [], [], {}, {}
        self.warps, self.cur_warp = [], 1
        self.poll_dt = POLL_WALL
        self._pt = None
        self._stall = (None, time.time())

    # ---- time base ----
    def warp(self, n):
        n = int(max(1, min(600, n)))
        wr({"WARP": n})
        self.cur_warp = n
        if n not in self.warps:
            self.warps.append(n)
        self.poll_dt = POLL_WALL * n                  # first guess; sample() measures it
        self._pt = None

    def tol(self, delay):
        """tolerance rule: the larger of 20 % and two polling intervals + 1 s"""
        return max(0.2 * abs(delay), 2.0 * self.poll_dt + 1.0)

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
        """poll for model_s model seconds; returns the last sample"""
        last = {}

        def keep_last(x, prev):
            last["x"] = x
        on = kw.pop("on", None)
        self.watch(names, until=None, max_s=model_s,
                   on=(lambda x, p: (on(x, p), keep_last(x, p))) if on else keep_last, **kw)
        return last.get("x")

    # ---- verdicts ----
    def check(self, name, expected, got, ok):
        self.checks.append({"name": name, "expected": expected, "got": rnd(got), "ok": bool(ok)})

    def delay(self, name, nominal, got, what=""):
        """a delay: exists and roughly fits"""
        tol = self.tol(nominal)
        ok = got is not None and abs(got - nominal) <= tol
        self.check(name, "%s%.0f s +- %.1f s model time (larger of 20 %% and two polls of %.2f s + 1 s)"
                   % (what, nominal, tol, self.poll_dt), got, ok)

    def within(self, name, limit, got, what=""):
        """at most limit s (plus two polling intervals)"""
        tol = 2.0 * self.poll_dt
        ok = got is not None and got <= limit + tol
        self.check(name, "%s<= %.1f s + %.2f s model time (two polls)" % (what, limit, tol), got, ok)

    def note(self, text):
        self.notes.append(text)

    def pace(self, label, wall0, mt0, wall1, mt1):
        """the real model pace of a long run against the WARP asked for"""
        p = (mt1 - mt0) / max(wall1 - wall0, 1e-6)
        self.values["pace_" + label] = round(p, 1)
        self.note("%s: WARP %d asked, real pace %.0f model s per wall s (%.0f model s in %.0f wall s)"
                  % (label, self.cur_warp, p, mt1 - mt0, wall1 - wall0))


# ---------------------------------------------------------------------------------------------------------------
# station helpers
def snapshot():
    """the most telling variables of the station (plus the clock)"""
    names = ["MT", "CLK", "DAYNO", "WDAY", "WARP", "PT01_Pv", "PT02_Pv", "FT01_Pv", "DEW_Pv", "M_Sp", "M_RemSp",
             "M_Base", "M_Comb", "M_Ctl", "M_PwrStep", "M_Prod", "TR_Duty", "TR_ChStep", "LK_TStep", "LK_NWeeks",
             "N_DemFix", "N_LeakK", "M_ProdIn", "M_OpRemEn", "BL_ON", "NA_ALL", "SUM_Q", "SUM_PWR"]
    for i in machines():
        names += ["C%d_State" % i, "C%d_StartsHr" % i, "C%d_HrsLoad" % i]
    v = rd(*names)
    return {n: compact(x) for n, x in v.items()}


def restore(dem=-1.0, leak=1.0, prod=False, remen=True, bl=True):
    """the defined still state: WARP 1, every injection off, everything in auto, faults reset, alarms acknowledged;
    then demand (N_DemFix, -1 = the weekday profile), leak factor, production input, remote set value, baseline"""
    wr({"WARP": 1})
    st = rd("LK_TStep")
    kv = {}
    for i in machines():
        kv.update({"C%dW_InjFault" % i: False, "C%dW_InjWarn" % i: False, "C%dW_InjSvc" % i: False,
                   "C%dW_InjNotRdy" % i: False, "C%dW_InjFoul" % i: False, "C%dW_InjLocal" % i: False,
                   "C%d_OpMode" % i: 2, "C%d_OpSpd" % i: 50.0})
    for d in (1, 2):
        kv.update({"N_InjDryFlt%d" % d: False, "N_InjDrift%d" % d: 0.0, "N_InjFoul%d" % d: 1.0,
                   "D%d_OpMode" % d: 2, "DV%d_OpMode" % d: 2})
    for h in HALLS:
        kv.update({"N_InjLeak%d" % h: 0.0, "N_InjStuck%d" % h: False, "ZV%d_OpMode" % h: 2})
    for n in range(1, 6):
        kv["N_InjDrain%d" % n] = False
    kv.update({"N_InjPt02Bad": False, "N_InjPwrFail": False, "BV_OpMode": 2, "TR_IsoEn1": False,
               "TR_IsoEn2": False, "TR_IsoEn3": True, "N_DemFix": float(dem), "N_LeakK": float(leak),
               "M_ProdIn": bool(prod), "M_OpRemEn": bool(remen), "BL_ON": bool(bl)})
    wr(kv)
    if st["LK_TStep"]:
        wr({"LK_OpAbort": True})                      # a hall leak test left running: abort it (valves reopen)
    time.sleep(0.5)                                  # the machines' own fault must be gone before the reset
    rs = {"C%d_OpReset" % i: True for i in machines()}
    rs.update({"D1_OpReset": True, "D2_OpReset": True, "RST_ALL": True, "TR_OpBypClose": True})
    rs.update({"TR_OpIsoRst%d" % h: True for h in HALLS})
    wr(rs)
    time.sleep(0.5)
    wr({"ACK_ALL": True})
    time.sleep(0.3)


def still(r, dem=-1.0, leak=1.0, prod=True, remen=False, bl=False):
    """a test's start: the still state with the test's own demand, leak factor and production input"""
    restore(dem, leak, prod, remen, bl)
    r.values["start"] = {"DemFix": dem, "LeakK": leak, "ProdIn": prod, "OpRemEn": remen, "BL_ON": bl}
    if prod and not remen:
        # right after a download the set value starts at the night value and ramps at 2 kPa/min: a test of the
        # production band must not start on that ramp
        x = rd("M_Sp")
        if x["M_Sp"] < MS["sp_prod"] - 1.0:
            r.warp(60)
            wait_for(r, ["M_Sp"], lambda x, _: x["M_Sp"] >= MS["sp_prod"] - 1.0, 3600, "set value not at the "
                     "production value", group="setup", keep=60)
            r.note("set value was %.0f kPa (ramping after a download): waited for %.0f" % (x["M_Sp"], MS["sp_prod"]))
            r.warp(1)
    if leak == 0.0:
        r.note("run with N_LeakK = 0 (a tight network): the demand IS the station flow, so the numbers of the "
               "selection table apply directly")


def wait_for(r, names, cond, max_s, what, group="setup", **kw):
    x = r.watch(names, until=cond, max_s=max_s, group=group, **kw)
    if x is None:
        raise Abort(what)
    return x


def settle(r, warp=10, hold=60.0, base_hold=0.0, base=None, max_s=2400.0, group="settle"):
    """wait until PT01 has been inside the band (set value +- 20 kPa) for `hold` model s, the row (M_Base) has not
    changed for `base_hold` s and, if given, is `base`"""
    r.warp(warp)
    names = ["PT01_Pv", "M_Sp", "M_Base", "M_Comb", "FT01_Pv"]
    m = {"in": None, "b": None, "bt": None}

    def ok(x, _):
        if abs(x["PT01_Pv"] - x["M_Sp"]) <= BAND:
            m["in"] = x["t"] if m["in"] is None else m["in"]
        else:
            m["in"] = None
        if x["M_Base"] != m["b"]:
            m["b"], m["bt"] = x["M_Base"], x["t"]
        return (m["in"] is not None and x["t"] - m["in"] >= hold and x["t"] - m["bt"] >= base_hold
                and (base is None or abs(x["M_Base"] - base) < 0.5))
    return wait_for(r, names, ok, max_s, "station not settled in the band within %.0f s (row %s wanted)"
                    % (max_s, base), group=group, keep=30)


def rest(r, i, empty_hour=False):
    """compressor i out of service until its minimum stop is over and its start budget is free (no start in the
    last hour with empty_hour, else not BudgetLow so the run-on is the normal 240 s)"""
    wr({"C%d_OpMode" % i: 0})
    r.warp(120)
    names = ["C%d_State" % i, "C%d_StartWait" % i, "C%d_StartsHr" % i, "C%d_BudgetLow" % i]

    def ok(x, _):
        free = x["C%d_StartsHr" % i] == 0 if empty_hour else not x["C%d_BudgetLow" % i]
        return x["C%d_State" % i] == 5 and x["C%d_StartWait" % i] <= 0.0 and free
    return wait_for(r, names, ok, 4000, "C%d did not come to rest (minimum stop, start budget)" % i)


def local_setup(r, i, dem=0.0, empty_hour=False):
    """T1..T5: machine i alone in local mode, the others out of service, a tight network"""
    still(r, dem=dem, leak=0.0)
    wr({"C%d_OpMode" % j: 0 for j in machines()})
    rest(r, i, empty_hour)
    wr({"C%d_OpMode" % i: 1})
    time.sleep(0.3)
    r.note("C%d alone in local mode, the other machines out of service; N_DemFix %.0f l/s, N_LeakK 0" % (i, dem))


def settle_dew(r, max_s=7200.0):
    """dryers steady: no changeover running, dew point below the changeover limit and within 0.2 K over 300 s"""
    r.warp(60)
    hist = []

    def ok(x, _):
        hist.append((x["t"], x["DEW_Pv"]))
        while hist and hist[0][0] < x["t"] - 300.0:
            hist.pop(0)
        vals = [v for _, v in hist]
        return (x["TR_ChStep"] == 0 and x["DEW_Pv"] < DR["dew_change"] and x["t"] - hist[0][0] >= 280.0
                and max(vals) - min(vals) < 0.2)
    x = wait_for(r, ["DEW_Pv", "TR_ChStep", "TR_Duty", "D1_Running", "D2_Running", "TR_AlmDew"],
                 lambda x, p: ok(x, p) and not x["TR_AlmDew"], max_s, "dew point not settled within %.0f s" % max_s,
                 group="dew_settle", keep=60)
    # a hall isolated on wet air by an earlier test reopens only by the operator, and only with no dew alarm:
    # now is the moment (restore() sent the reset while the alarm may still have been on)
    wr({"TR_OpIsoRst%d" % h: True for h in HALLS})
    time.sleep(0.3)
    return x


def edges(prev, x, names):
    """names that went FALSE -> TRUE between two samples"""
    if prev is None:
        return []
    return [n for n in names if x[n] and not prev[n]]


def alarm_rows():
    """the alarm list on the page: [(unit, kind, prio, active, unack)] of the 8 rows (sorted by priority)"""
    names = []
    for row in range(1, 9):
        names += ["SL%dN" % row, "SL%dS" % row, "SL%dK" % row, "SL%dPR" % row, "SL%dA" % row, "SL%dU" % row]
    v = rd(*names)
    return [(v["SL%dS" % row], v["SL%dK" % row], v["SL%dPR" % row], v["SL%dA" % row], v["SL%dU" % row])
            for row in range(1, 9) if v["SL%dN" % row]]


def alarm_check(r, kind, unit, what=""):
    """the alarm list shows an active row of this kind for this unit (unit: compressor id, 11 / 12 dryer,
    20 + hall, 31 / 32 filter)"""
    rows = alarm_rows()
    hit = any(x[0] == unit and x[1] == KIND[kind] and x[3] for x in rows)
    r.check("alarm row '%s' unit %d%s" % (kind, unit, what), "an active row: unit %d, kind %d (%s)"
            % (unit, KIND[kind], kind), {"rows (unit, kind, prio, active, unack)": rows}, hit)
    return hit


def slope(points):
    """least-squares slope of [(t, v)]"""
    n = len(points)
    if n < 3:
        return None
    mt = sum(p[0] for p in points) / n
    mv = sum(p[1] for p in points) / n
    den = sum((p[0] - mt) ** 2 for p in points)
    return None if den <= 0.0 else sum((p[0] - mt) * (p[1] - mv) for p in points) / den


# ---------------------------------------------------------------------------------------------------------------
# stage 1: one compressor
def t_T1(r):
    """T1: C1 start -> load -> unload -> stop, in local.
    Stimulus: C1 local, C2 / C3 out of service, tight network (N_LeakK 0, N_DemFix 0; 80 l/s while C1 is loaded);
    OpStart and OpLoad at once (WARP 1), OpUnl as soon as it is loaded (WARP 2), OpStop after 70 s of running
    (WARP 10). Pass: LoadCmd stays FALSE through the 10 s star-delta step (Step 1), loaded 10 s after the start;
    unloaded only after the 20 s minimum loaded; after the stop it runs on unloaded 240 s (RunOnLeft near 240,
    EvRunOn 240 +- 2 s; the 300 s minimum run is over by then), then State 0."""
    local_setup(r, 1)
    names = ["C1_State", "C1_Step", "C1_StepTime", "C1_StartCmd", "C1_LoadCmd", "C1W_Running", "C1W_Loaded",
             "C1_RunOnLeft", "PT01_Pv"]
    m = {"start": None, "load": None, "star": False, "ld_in_star": []}

    def on(x, prev):
        if x["C1_StartCmd"] and m["start"] is None:
            m["start"] = x["t"]
        if x["C1_Step"] == 1:
            m["star"] = True
            if x["C1_LoadCmd"]:
                m["ld_in_star"].append(round(x["t"], 1))
        if x["C1_LoadCmd"] and m["load"] is None:
            m["load"] = x["t"]
    r.warp(1)
    wr({"C1_OpStart": True, "C1_OpLoad": True})
    wait_for(r, names, lambda x, _: x["C1_State"] == 3, 60, "C1 not loaded within 60 s of OpStart + OpLoad",
             group="start", on=on, keep=0.5)
    wr({"N_DemFix": 80.0})                            # keeps the pressure near the band while C1 delivers
    r.check("star-delta step seen", "Step 1 in the samples", m["star"], m["star"])
    r.check("no loading during the star-delta start", "LoadCmd FALSE in every Step 1 sample", m["ld_in_star"][:5],
            m["star"] and not m["ld_in_star"])
    r.delay("loads after the star-delta start", CP["star_delta"], diff(m["start"], m["load"]),
            "StartCmd to LoadCmd (load asked at once): ")
    r.warp(2)
    wr({"C1_OpUnl": True})
    x = r.watch(names, until=lambda x, _: x["C1_State"] == 2, max_s=60, group="unload", keep=0.5)
    r.delay("minimum loaded", CP["min_load"], None if x is None else x["t"] - m["load"],
            "LoadCmd to unloaded (OpUnl sent right after loading): ")
    wr({"N_DemFix": 0.0})
    r.warp(5)
    wait_for(r, names, lambda x, _: x["t"] - m["start"] >= 70.0, 120, "C1 did not run 70 s", group="run")
    r.warp(10)
    t_stop = r.now()
    wr({"C1_OpStop": True})
    first, bad = {}, []

    def on2(x, prev):
        if "rol" not in first and x["C1_RunOnLeft"] > 0.0:
            first["rol"] = x["C1_RunOnLeft"]
        if x["C1_State"] != 0 and not (x["C1_State"] == 2 and x["C1W_Running"] and not x["C1_LoadCmd"]):
            bad.append([round(x["t"], 1), x["C1_State"]])
    x = r.watch(names, until=lambda x, _: x["C1_State"] == 0, max_s=600, on=on2, group="runon", keep=5)
    ev = rd("C1_EvRunOn")["C1_EvRunOn"]
    lo = CP["run_on"] - r.tol(CP["run_on"])
    r.check("run-on starts at 240 s", "first RunOnLeft after OpStop in %.0f..240 s (roughly 240, not 900)" % lo,
            first.get("rol"), first.get("rol") is not None and lo <= first["rol"] <= CP["run_on"] + 0.5)
    r.check("runs on unloaded", "State 2, running, LoadCmd FALSE in every sample until State 0", bad[:5], not bad)
    r.delay("stops after the run-on", CP["run_on"], None if x is None else x["t"] - t_stop, "OpStop to State 0: ")
    r.check("run-on 4 min (+-2 s)", "EvRunOn 240 +- 2 s (the block's own measurement)", ev,
            near(ev, CP["run_on"], 2.0))


def t_T2(r):
    """T2: C1 load / unload toggled every 5 s for 2 min.
    Stimulus: C1 local and started (unloaded), tight network with N_DemFix 40; EvRst, then OpLoad / OpUnl
    alternately every 5 model s for 120 model s (WARP 5). Pass: no loaded and no unloaded period shorter than its
    20 s minimum: MinLoadSeen and MinUnlSeen >= 19.5 s (20 s less one call of 0.5 s at WARP 5); NLoad grew by at
    least 2 (the toggling did load the machine)."""
    local_setup(r, 1, dem=40.0)
    names = ["C1_State", "C1_Step", "C1_StepTime", "C1_LoadCmd", "C1W_Loaded", "C1_NLoad", "C1_MinLoadSeen",
             "C1_MinUnlSeen"]
    r.warp(20)
    wr({"C1_OpStart": True})
    wait_for(r, names, lambda x, _: x["C1_State"] == 2, 60, "C1 did not start")
    wr({"C1_EvRst": True})
    time.sleep(0.3)
    n0 = rd("C1_NLoad")["C1_NLoad"]
    r.warp(5)
    st = {"next": None, "end": None, "load": True, "cmds": []}

    def on(x, prev):
        if st["next"] is None:
            st["next"], st["end"] = x["t"], x["t"] + 120.0
        if st["next"] <= x["t"] < st["end"]:
            wr({"C1_OpLoad" if st["load"] else "C1_OpUnl": True})
            st["cmds"].append([round(x["t"], 1), "load" if st["load"] else "unload"])
            st["load"] = not st["load"]
            st["next"] += 5.0
    r.run_for(names, 120.0, on=on, group="toggle", keep=0.5)
    wr({"C1_OpUnl": True})                            # end unloaded: the last loaded period is counted
    wait_for(r, names, lambda x, _: x["C1_State"] == 2 and x["C1_StepTime"] >= 1.0, 60, "C1 did not unload",
             group="toggle")
    v = rd("C1_MinLoadSeen", "C1_MinUnlSeen", "C1_NLoad")
    lim = CP["min_load"] - 0.5
    r.check("no loaded period below 20 s", "MinLoadSeen >= %.1f s" % lim, v["C1_MinLoadSeen"],
            v["C1_MinLoadSeen"] >= lim and v["C1_MinLoadSeen"] < 9000.0)
    r.check("no unloaded period below 20 s", "MinUnlSeen >= %.1f s" % (CP["min_unload"] - 0.5), v["C1_MinUnlSeen"],
            v["C1_MinUnlSeen"] >= CP["min_unload"] - 0.5 and v["C1_MinUnlSeen"] < 9000.0)
    r.check("the toggling loaded the machine", "NLoad + 2 or more", v["C1_NLoad"] - n0, v["C1_NLoad"] - n0 >= 2)
    r.values["commands"] = st["cmds"]
    r.note("%d commands sent in 120 s, %d load cycles made: the block held each state for its minimum"
           % (len(st["cmds"]), v["C1_NLoad"] - n0))
    wr({"C1_OpStop": True})


def t_T3(r):
    """T3: seven start requests in 60 min on C1.
    Stimulus: C1 local, no start in its last hour; five quick starts (OpStart, wait running unloaded, out of
    service = stop at once, back to local, wait for the 120 s minimum stop; WARP 20 / 60), a sixth start, OpStop,
    then after the minimum stop the seventh OpStart (WARP 5); waits at WARP 120. Pass: after the 6th start
    BudgetLow and the run-on starts near 900 s (the machine runs on unloaded), EvRunOn roughly 900 s; the 7th start
    is refused: StepCond 3, AlmRefused, NRefused + 1, StartWait > 0, an alarm row 'crefused' for C1; the request
    stays and the machine starts by itself when the first start leaves the hour (after about StartWait)."""
    local_setup(r, 1, empty_hour=True)
    names = ["C1_State", "C1_Step", "C1_StepCond", "C1_StartsHr", "C1_StartsTot", "C1_StartWait", "C1_BudgetLow",
             "C1_RunOnLeft", "C1_NRefused", "C1_AlmRefused", "C1_EvRunOn", "C1W_Running"]
    tot0 = rd("C1_StartsTot")["C1_StartsTot"]
    starts = []
    for k in range(1, 7):
        r.warp(20)
        wr({"C1_OpStart": True})
        x = wait_for(r, names, lambda x, _: x["C1_State"] == 2 or x["C1_StepCond"] == 3, 120,
                     "start %d: C1 did not get to running unloaded" % k, group="starts")
        if x["C1_State"] != 2:
            raise Abort("start %d refused already (StartsHr %s)" % (k, x["C1_StartsHr"]))
        starts.append(x["t"] - CP["star_delta"])
        if k == 6:
            break
        wr({"C1_OpMode": 0})                          # out of service: stops at once (no run-on)
        time.sleep(0.3)
        wr({"C1_OpMode": 1})
        r.warp(60)
        wait_for(r, names, lambda x, _: x["C1_State"] == 0 and x["C1_StartWait"] <= 0.0, 600,
                 "C1 did not rest after start %d" % k, group="starts")
    x = r.sample(names, "starts")
    r.check("six starts counted", "StartsHr 6, StartsTot + 6, BudgetLow TRUE",
            [x["C1_StartsHr"], x["C1_StartsTot"] - tot0, x["C1_BudgetLow"]],
            x["C1_StartsHr"] == 6 and x["C1_StartsTot"] - tot0 == 6 and x["C1_BudgetLow"])
    r.warp(10)
    wr({"C1_OpStop": True})
    x = wait_for(r, names, lambda x, _: x["C1_RunOnLeft"] > 0.0, 30, "no run-on after OpStop", group="runon")
    lo = CP["run_on_max"] - r.tol(CP["run_on_max"])
    r.check("budget nearly spent: long run-on", "first RunOnLeft in %.0f..900 s (RunOnMax, not 240)" % lo,
            x["C1_RunOnLeft"], lo <= x["C1_RunOnLeft"] <= CP["run_on_max"] + 0.5)
    r.warp(60)
    x = wait_for(r, names, lambda x, _: x["C1_State"] == 0, 1300, "C1 did not stop after the run-on",
                 group="runon", keep=30)
    ev = rd("C1_EvRunOn")["C1_EvRunOn"]
    r.delay("runs on unloaded 15 min", CP["run_on_max"], ev, "EvRunOn (the block's own measurement): ")
    r.run_for(names, CP["min_stop"] + 5.0, group="minstop")
    x = r.sample(names, "minstop")
    if x["C1_StartsHr"] < 6 or x["t"] - starts[0] > 3600.0 - 120.0:
        raise Abort("the first start is about to leave the hour (StartsHr %s, %.0f s since it): the 7th request "
                    "would not be refused" % (x["C1_StartsHr"], x["t"] - starts[0]))
    nref = x["C1_NRefused"]
    r.warp(5)
    wr({"C1_OpStart": True})
    x = r.watch(names, until=lambda x, _: x["C1_StepCond"] == 3 and x["C1_AlmRefused"], max_s=20,
                group="refused", keep=0.5)
    r.check("7th start refused", "StepCond 3, AlmRefused, State 0",
            None if x is None else [x["C1_StepCond"], x["C1_AlmRefused"], x["C1_State"]],
            x is not None and x["C1_State"] == 0)
    if x is None:
        return
    r.check("refusal counted", "NRefused + 1", x["C1_NRefused"] - nref, x["C1_NRefused"] - nref == 1)
    r.check("start wait shown", "StartWait > 0 (s until the first start leaves the hour)", x["C1_StartWait"],
            x["C1_StartWait"] > 0.0)
    alarm_check(r, "crefused", 1)
    sw, t_ref = x["C1_StartWait"], x["t"]
    r.values.update({"starts_at": [round(s, 1) for s in starts], "refused_at": round(t_ref, 1), "start_wait": sw})
    r.warp(120)
    y = r.watch(names, until=lambda x, _: x["C1_State"] in (1, 2, 3), max_s=sw + 900.0, group="later", keep=60)
    r.delay("starts by itself when the first start leaves the hour", sw, None if y is None else y["t"] - t_ref,
            "refusal to the start (the request stayed): ")
    r.note("expected start: first start %.0f s + 3600 s = %.0f s model time" % (starts[0], starts[0] + 3600.0))
    wr({"C1_OpStop": True})


def t_T4(r):
    """T4: fault while loaded, then a fouled cooler, on C1.
    Stimulus: C1 local and loaded (N_DemFix 80), C1W_InjFault at WARP 1; OpStart and OpReset while the fault
    is there; injection off, OpStop, OpReset. Then loaded again with C1W_InjFoul (+30 K) at WARP 10. Pass: StartCmd
    FALSE and State 4 within 1 s, an alarm row 'cfault' for C1; neither OpStart nor OpReset with the fault present
    restarts it; with the fault gone the reset brings State 0. Fouled cooler: AlmTempW at TOut >= 100 degC (not
    below), AlmTempA and the stop (State 4, FaultCode 2) at TOut >= 105 degC."""
    local_setup(r, 1)
    names = ["C1_State", "C1_Step", "C1_StartCmd", "C1_LoadCmd", "C1_Fault", "C1_FaultCode", "C1W_Running",
             "C1W_Fault", "C1W_TOut", "C1_AlmTempW", "C1_AlmTempA", "C1_StartWait"]
    r.warp(10)
    wr({"C1_OpStart": True, "C1_OpLoad": True})
    wait_for(r, names, lambda x, _: x["C1_State"] == 3, 120, "C1 not loaded")
    wr({"N_DemFix": 80.0})
    r.run_for(names, 30.0, group="loaded")
    r.warp(1)
    t0 = r.now()
    wr({"C1W_InjFault": True})
    x = r.watch(names, until=lambda x, _: not x["C1_StartCmd"] and x["C1_State"] == 4, max_s=10, group="fault",
                keep=0.2)
    r.within("stopped within 1 s", 1.0, None if x is None else x["t"] - t0, "fault to StartCmd FALSE, State 4: ")
    alarm_check(r, "cfault", 1)
    wr({"C1_OpStart": True})
    bad = []
    r.run_for(names, 5.0, group="fault", on=lambda x, p: bad.append(round(x["t"], 1))
              if (x["C1_StartCmd"] or x["C1_State"] != 4) else None)
    r.check("no restart on OpStart", "State 4, StartCmd FALSE for 5 s after OpStart", bad[:5], not bad)
    wr({"C1_OpReset": True})
    bad = []
    r.run_for(names, 5.0, group="fault", on=lambda x, p: bad.append(round(x["t"], 1))
              if (x["C1_StartCmd"] or x["C1_State"] != 4) else None)
    r.check("no reset while the fault is there", "State 4 for 5 s after OpReset (injection on)", bad[:5], not bad)
    wr({"C1_OpStop": True})                           # drop the local start request OpStart left
    time.sleep(0.2)
    wr({"C1W_InjFault": False})
    time.sleep(0.3)
    wr({"C1_OpReset": True})
    x = r.watch(names, until=lambda x, _: x["C1_State"] == 0, max_s=10, group="fault")
    r.check("operator reset with the fault gone", "State 0, StartCmd FALSE",
            None if x is None else [x["C1_State"], x["C1_StartCmd"]], x is not None and not x["C1_StartCmd"])
    wr({"ACK_ALL": True})
    # fouled cooler
    r.warp(60)
    wait_for(r, names, lambda x, _: x["C1_State"] == 0 and x["C1_StartWait"] <= 0.0, 600, "C1 did not rest")
    r.warp(10)
    wr({"C1_OpStart": True, "C1_OpLoad": True})
    wait_for(r, names, lambda x, _: x["C1_State"] == 3, 120, "C1 not loaded again")
    wr({"N_DemFix": 80.0, "C1W_InjFoul": True})
    m = {"w": None, "a": None}

    def on(x, prev):
        if m["w"] is None and x["C1_AlmTempW"]:
            m["w"] = (x["C1W_TOut"], None if prev is None else prev["C1W_TOut"])
        if m["a"] is None and (x["C1_AlmTempA"] or x["C1_State"] == 4):
            m["a"] = (x["C1W_TOut"], None if prev is None else prev["C1W_TOut"], x["C1_State"], x["C1_StartCmd"],
                      x["C1_FaultCode"], x["C1_AlmTempA"])
    r.watch(names, until=lambda x, _: m["a"] is not None, max_s=1800, on=on, group="foul", keep=5)
    w, a = m["w"], m["a"]
    r.check("temperature warning at 100 degC", "TOut >= 99.9 at the first sample with AlmTempW, < 100.1 at the "
            "sample before", w, w is not None and w[0] >= CP["t_warn"] - 0.1
            and (w[1] is None or w[1] < CP["t_warn"] + 0.1))
    r.check("temperature alarm and stop at 105 degC", "TOut >= 104.9 at the first sample with AlmTempA (and < "
            "105.1 before), State 4, StartCmd FALSE, FaultCode 2, AlmTempA", a,
            a is not None and a[0] >= CP["t_alarm"] - 0.1 and (a[1] is None or a[1] < CP["t_alarm"] + 0.1)
            and a[2] == 4 and not a[3] and a[4] == 2 and a[5])
    alarm_check(r, "ctempa", 1)
    # cool down and reset here (the latch clears only below 105 degC)
    wr({"C1W_InjFoul": False, "C1_OpStop": True, "N_DemFix": 0.0})
    r.warp(60)
    wait_for(r, names, lambda x, _: x["C1W_TOut"] < CP["t_warn"] - 5.0, 1800, "C1 did not cool down")
    wr({"C1_OpReset": True})


def t_T5(r):
    """T5: C3 speed 25 -> 100 %.
    Stimulus: C3 local at OpSpd 25 %, C1 / C2 out of service, tight network with N_DemFix = 1.3 x speed (the
    pressure stays put); OpSpd 100 at WARP 1, sampled against M.MT; then steady at 25, 50, 75, 100 % (WARP 10).
    Pass: the speed follows a 5 %/s ramp (least-squares slope between 30 and 95 %: 5 +- 0.5 %/s); at each steady
    speed C3W_Q within 1 % of 1.3 x Spd and C3W_Pwr within 1 % of (4 + 0.354 x Q) x (1 + 0.00065 x (N_PDis - 650)),
    all from one read."""
    local_setup(r, 3, dem=32.5)
    names = ["C3_State", "C3W_Spd", "C3W_Q", "C3W_Pwr", "N_PDis", "PT01_Pv"]
    wr({"C3_OpSpd": 25.0})
    r.warp(10)
    wr({"C3_OpStart": True})
    wait_for(r, names, lambda x, _: x["C3_State"] == 3 and near(x["C3W_Spd"], 25.0, 0.1), 120,
             "C3 not running at 25 %")
    r.run_for(names, 10.0, group="ramp")
    r.warp(1)
    pts = []
    wr({"C3_OpSpd": 100.0, "N_DemFix": 130.0})
    r.watch(names, until=lambda x, _: x["C3W_Spd"] >= 99.9, max_s=40, group="ramp", keep=0.2,
            on=lambda x, p: pts.append((x["t"], x["C3W_Spd"])) if 30.0 <= x["C3W_Spd"] <= 95.0 else None)
    k = slope(pts)
    r.check("speed ramp 5 %/s", "least-squares slope 30..95 %%: 5.0 +- 0.5 %%/s (%d samples)" % len(pts), k,
            k is not None and abs(k - 5.0) <= 0.5)
    pc = STATION.get("model", {})
    r.values["ramp_points"] = len(pts)
    for spd in (25.0, 50.0, 75.0, 100.0):
        r.warp(10)
        wr({"C3_OpSpd": spd, "N_DemFix": 1.3 * spd})
        wait_for(r, names, lambda x, _: near(x["C3W_Spd"], spd, 0.05), 120, "C3 not at %.0f %%" % spd,
                 group="steady")
        r.run_for(names, 10.0, group="steady")
        r.warp(1)
        x = r.sample(names, "steady")
        q_exp = 1.3 * x["C3W_Spd"]
        p_exp = (4.0 + 0.354 * x["C3W_Q"]) * (1.0 + 0.00065 * (x["N_PDis"] - 650.0))
        r.check("flow at %.0f %%" % spd, "C3W_Q within 1 %% of 1.3 x Spd = %.2f l/s" % q_exp, x["C3W_Q"],
                abs(x["C3W_Q"] - q_exp) <= 0.01 * q_exp)
        r.check("power at %.0f %%" % spd, "C3W_Pwr within 1 %% of (4 + 0.354 Q)(1 + 0.00065 (PDis %.1f - 650)) = "
                "%.2f kW" % (x["N_PDis"], p_exp), x["C3W_Pwr"], abs(x["C3W_Pwr"] - p_exp) <= 0.01 * p_exp)
    del pc
    wr({"C3_OpStop": True})


# ---------------------------------------------------------------------------------------------------------------
# stage 2: the station under the master
MASTER = ["PT01_Pv", "PT02_Pv", "M_Sp", "M_Dem", "M_Base", "M_Comb", "M_Ctl", "FT01_Pv", "M_AlmLow", "C1W_Loaded",
          "C2W_Loaded", "C3W_Spd", "C3_State"]


def t_T6(r):
    """T6: demand ramp 50 -> 350 -> 50 l/s over 60 min.
    Stimulus: production input on (set value 650 kPa, remote set value off), N_LeakK 0, settled at N_DemFix 50;
    M_StatRst, then N_DemFix written every 0.5 s of wall time along the ramp (30 min up, 30 min down), WARP 20.
    Pass: band statistics of the master: StIn / StT >= 0.98 (inside 630..670 kPa) and StMin >= 615 kPa."""
    still(r, dem=50.0, leak=0.0)
    settle(r, warp=20, hold=120, base_hold=180)
    r.warp(20)
    wr({"M_StatRst": True})
    t0 = r.now()
    w = {"wall": 0.0}

    def dem(t):
        return 50.0 + 300.0 * t / 1800.0 if t <= 1800.0 else max(50.0, 350.0 - 300.0 * (t - 1800.0) / 1800.0)

    def on(x, prev):
        if time.time() - w["wall"] >= 0.5:
            wr({"N_DemFix": round(dem(x["t"] - t0), 2)})
            w["wall"] = time.time()
    r.watch(MASTER + ["N_DemFix"], until=lambda x, _: x["t"] >= t0 + 3600.0, max_s=3700, on=on, group="ramp",
            keep=10)
    v = rd("M_StT", "M_StIn", "M_StMin", "M_StMax", "M_Sp", "M_NUp", "M_NDn")
    frac = v["M_StIn"] / v["M_StT"] if v["M_StT"] else None
    r.check("statistics cover the ramp", "StT >= 3600 s", v["M_StT"], v["M_StT"] >= 3590.0)
    r.check("in the band >= 98 % of the time", "StIn / StT >= 0.98 (set value %.0f +- %.0f kPa)"
            % (v["M_Sp"], BAND), frac, frac is not None and frac >= 0.98)
    r.check("never below 615 kPa", "StMin >= 615", v["M_StMin"], v["M_StMin"] >= 615.0)
    r.values["stats"] = rnd(v)


def t_T7(r):
    """T7: demand steps of +-80 l/s across each boundary of the selection table.
    Stimulus: production input on, N_LeakK 0; N_DemFix 100 -> 180 -> 260 -> 340 -> 260 -> 180 -> 100 (up across
    125, 210, 290; down across the down points, 284, 200, 120 with the data as shipped), each from a settled state, M_StatRst at the step, 300 s at WARP 5.
    Pass per step: excursion |p - Sp| <= 35 kPa (StMin / StMax), back in the band within 60 s and staying (the
    last sample outside the band <= 60 s after the step), no low pressure alarm M_AlmLow."""
    still(r, dem=100.0, leak=0.0)
    seq = [100.0, 180.0, 260.0, 340.0, 260.0, 180.0, 100.0]
    res = []
    for a, b in zip(seq, seq[1:]):
        wr({"N_DemFix": a})
        x0 = settle(r, warp=10, hold=120, base_hold=180, group="settle_%.0f" % a)
        r.warp(5)
        sp = x0["M_Sp"]
        t0 = r.now()
        wr({"M_StatRst": True, "N_DemFix": b})
        m = {"out": None, "alm": False}

        def on(x, prev):
            if abs(x["PT01_Pv"] - x["M_Sp"]) > BAND:
                m["out"] = x["t"]
            m["alm"] = m["alm"] or x["M_AlmLow"]
        r.run_for(MASTER, 300.0, on=on, group="step_%.0f_%.0f" % (a, b), keep=1.0)
        v = rd("M_StMin", "M_StMax", "M_Base", "M_Sp")
        exc = max(sp - v["M_StMin"], v["M_StMax"] - sp)
        back = 0.0 if m["out"] is None else m["out"] - t0
        lab = "%.0f -> %.0f" % (a, b)
        r.check("%s: excursion" % lab, "|p - Sp| <= 35 kPa (StMin %.1f, StMax %.1f)" % (v["M_StMin"], v["M_StMax"]),
                exc, exc <= 35.0)
        r.check("%s: back in the band" % lab, "last sample outside %.0f +- %.0f kPa <= 60 s after the step "
                "(+ two polls)" % (sp, BAND), back, back <= 60.0 + 2.0 * r.poll_dt)
        r.check("%s: no low alarm" % lab, "M_AlmLow never TRUE", m["alm"], not m["alm"])
        res.append({"step": lab, "base_before": x0["M_Base"], "base_after": v["M_Base"], "excursion": exc,
                    "back_s": back})
    r.values["steps"] = rnd(res)


def t_T8(r):
    """T8: demand held 20 min each at 20, 80, 170, 250, 340 l/s.
    Stimulus: production input on, N_LeakK 0, settled at 100 l/s, then N_DemFix 20, 80, 170, 250, 340 for 1200
    model s each (WARP 60). Pass: M_Base at the end of each = 0, 0, 85, 165, 250 (combinations A, A, B, C, D); at
    20 l/s (below C3's 32.5 l/s minimum) C3 stops and starts at least once and starts at most 4 times in the
    20 min (10 per hour)."""
    still(r, dem=100.0, leak=0.0)
    settle(r, warp=10, hold=120, base_hold=180, base=0.0)
    names = MASTER + ["C3_StartsTot", "C3W_Running", "C1_State", "C2_State"]
    res = []
    for dem, base in ((20.0, 0.0), (80.0, 0.0), (170.0, 85.0), (250.0, 165.0), (340.0, 250.0)):
        r.warp(60)
        s0 = r.sample(names)
        wr({"N_DemFix": dem})
        m = {"stops": 0}

        def on(x, prev):
            if prev is not None and prev["C3W_Running"] and not x["C3W_Running"]:
                m["stops"] += 1
        x = r.run_for(names, 1200.0, on=on, group="d%.0f" % dem, keep=30)
        r.check("%.0f l/s: row" % dem, "M_Base %.0f at the end" % base, x["M_Base"], near(x["M_Base"], base, 0.5))
        ns = x["C3_StartsTot"] - s0["C3_StartsTot"]
        if dem == 20.0:
            r.check("20 l/s: C3 stops and starts", "C3 stopped >= 1 time and StartsTot + 1..4 in 20 min",
                    [m["stops"], ns], m["stops"] >= 1 and 1 <= ns <= 4)
        res.append({"dem": dem, "base": x["M_Base"], "comb": x["M_Comb"], "c3_starts": ns, "c3_stops": m["stops"]})
    r.values["levels"] = rnd(res)


def t_T9(r):
    """T9: demand 100 <-> 140 l/s every 90 s for 1 h.
    Stimulus: production input on, N_LeakK 0, settled at 100 l/s (C3 alone); C1_EvRst; N_DemFix 140 / 100
    alternately every 90 model s for 3600 s (WARP 10). Pass: C1 StartsTot grows by at most 6 (expected 1: the
    90 s at 100 l/s are shorter than the 120 s down delay, so C1 stays in); if C1 cycled, MinLoadSeen and
    MinUnlSeen >= 19.5 s; C1 idles rather than stops (no stop in the hour). Noted: how often C1 loaded."""
    still(r, dem=100.0, leak=0.0)
    settle(r, warp=10, hold=120, base_hold=180, base=0.0)
    # C1 may still run on from the settling (its run-on outlasts base_hold): start the hour with it stopped
    wait_for(r, ["C1_State"], lambda x, _: x["C1_State"] in (0, 5), 900, "C1 did not stop after the settling")
    wr({"C1_EvRst": True})
    time.sleep(0.3)
    b = rd("C1_StartsTot", "C1_NLoad")
    names = MASTER + ["N_DemFix", "C1_State", "C1_StartsTot", "C1_NLoad"]
    r.warp(10)
    t0 = r.now()
    m = {"dem": None, "stops": 0}

    def on(x, prev):
        d = 140.0 if int((x["t"] - t0) // 90.0) % 2 == 0 else 100.0
        if d != m["dem"]:
            wr({"N_DemFix": d})
            m["dem"] = d
        if prev is not None and prev["C1_State"] in (1, 2, 3) and x["C1_State"] == 0:
            m["stops"] += 1
    r.run_for(names, 3600.0, on=on, group="toggle", keep=5)
    v = rd("C1_StartsTot", "C1_NLoad", "C1_MinLoadSeen", "C1_MinUnlSeen")
    ns, nl = v["C1_StartsTot"] - b["C1_StartsTot"], v["C1_NLoad"] - b["C1_NLoad"]
    r.check("C1 at most 6 starts", "StartsTot + <= 6 (expected 1)", ns, ns <= 6)
    ml, mu = v["C1_MinLoadSeen"], v["C1_MinUnlSeen"]
    r.check("minimum times kept", "MinLoadSeen / MinUnlSeen >= 19.5 s where measured (9999 = no such period)",
            [ml, mu], ml >= 19.5 and mu >= 19.5)
    r.check("C1 idles rather than stops", "no C1 stop in the hour (the 90 s at 100 l/s are shorter than the "
            "120 s down delay plus the 240 s run-on)", m["stops"], m["stops"] == 0)
    r.note("C1 in the hour: %d start(s), %d load cycle(s), %d stop(s)" % (ns, nl, m["stops"]))
    r.values.update({"c1_starts": ns, "c1_loads": nl, "c1_stops": m["stops"]})


def t_T10(r):
    """T10: C2 fault at 200 l/s (combination C).
    Stimulus: production input on, N_LeakK 0, settled at N_DemFix 230 (M_Base 165: C2 + C3), then N_DemFix 200
    and 30 model s later, still inside the 120 s down delay, M_StatRst and C2W_InjFault at WARP 1 (200 l/s is
    at or below the row's down point, 200 l/s with the data as shipped, 203 in the task's table; row C is held for
    at least the down delay after a step from above); then 300 s at
    WARP 5; injection off, C2_OpReset, N_DemFix 230 (WARP 10). Pass: C1 asked to load at once (M_ReqLoad1 within
    2 s), StMin >= 600 kPa, in the band again within 90 s and staying, an alarm row 'cfault' for C2; after the
    reset C2 comes back by the table: M_Base 165 with C2 loaded, and C1 unloads only after C2 is loaded
    (make-before-break)."""
    still(r, dem=230.0, leak=0.0)
    settle(r, warp=10, hold=120, base_hold=180, base=165.0)
    names = MASTER + ["M_ReqLoad1", "M_ReqLoad2", "C1_State", "C2_State", "C1_StartCmd", "M_DnT", "M_DnAt"]
    r.warp(5)
    wr({"N_DemFix": 200.0})
    x = r.run_for(names, 30.0, group="to200", keep=1.0)
    if x is None or not near(x["M_Base"], 165.0, 0.5) or not x["C2W_Loaded"]:
        raise Abort("row C (M_Base 165, C2 loaded) not held 30 s after the step to 200 l/s: %s"
                    % (None if x is None else [x["M_Base"], x["C2W_Loaded"], x["M_DnT"]]))
    r.note("fault injected 30 model s after the step 230 -> 200 l/s, M_Dem %.1f, M_DnT %.1f s of 120 (row C, "
           "down point M_DnAt %.0f l/s)" % (x["M_Dem"], x["M_DnT"], x["M_DnAt"]))
    r.warp(1)
    wr({"M_StatRst": True})
    t0 = r.now()
    wr({"C2W_InjFault": True})
    x = r.watch(names, until=lambda x, _: x["M_ReqLoad1"], max_s=10, group="fault", keep=0.2)
    r.within("C1 asked to load at once", 2.0, None if x is None else x["t"] - t0, "fault to M_ReqLoad1: ")
    r.warp(5)
    m = {"out": None}

    def on(x, prev):
        if abs(x["PT01_Pv"] - x["M_Sp"]) > BAND:
            m["out"] = x["t"]
    r.run_for(names, 300.0, on=on, group="fault", keep=1.0)
    v = rd("M_StMin", "M_StMax", "M_Base", "M_Comb")
    back = 0.0 if m["out"] is None else m["out"] - t0
    r.check("never below 600 kPa", "StMin >= 600", v["M_StMin"], v["M_StMin"] >= 600.0)
    r.check("in the band within 90 s", "last sample outside the band <= 90 s after the fault (+ two polls)", back,
            back <= 90.0 + 2.0 * r.poll_dt)
    alarm_check(r, "cfault", 2)
    r.note("after the fault the row is M_Base %.0f, M_Comb %d: the table keeps C1 + C3 at 200 l/s (C1 + C3 covers "
           "118..215 l/s), so C2 comes back only when the demand asks for row C" % (v["M_Base"], v["M_Comb"]))
    wr({"C2W_InjFault": False})
    time.sleep(0.5)
    wr({"C2_OpReset": True, "N_DemFix": 230.0})
    r.warp(10)
    m = {"c2": None, "c1": None}

    def on2(x, prev):
        if m["c2"] is None and x["C2W_Loaded"]:
            m["c2"] = x["t"]
        if m["c1"] is None and prev is not None and prev["C1W_Loaded"] and not x["C1W_Loaded"]:
            m["c1"] = x["t"]
    x = r.watch(names, until=lambda x, _: near(x["M_Base"], 165.0, 0.5) and x["C2W_Loaded"]
                and not x["C1W_Loaded"], max_s=900, on=on2, group="back", keep=2)
    r.check("C2 back by the table", "M_Base 165, C2 loaded, C1 unloaded at 230 l/s",
            None if x is None else [x["M_Base"], x["C2W_Loaded"], x["C1W_Loaded"]], x is not None)
    r.check("make-before-break", "C1 unloads after C2 is loaded", [m["c2"], m["c1"]],
            m["c2"] is not None and m["c1"] is not None and m["c1"] >= m["c2"])


def t_T11(r):
    """T11: rotation of the twins C1 / C4 (4-machine build).
    Stimulus: production input on, N_LeakK 0, N_DemFix 170 settled (M_Base 85); 24 model h at WARP 600 so the
    once-per-24 h rotation lock is over; instead of warping 150 h the loaded hours of the lead are preset to the
    other twin's + 60 h (C1_SetHrs, pulse C1_OpHrsSet; on a fresh build C1 1000 h leads against C4 1100 h, after
    an earlier T11 C4 leads and the roles swap); N_DemFix 80 until M_Base 0 and the lead stopped (WARP 60), then
    170 again (WARP 10). Pass: at the start the twin with fewer hours leads (Rank 1, loaded); after the preset and
    the next natural switch the other loads and the old lead does not start; M_NSwap + 1, its Rank 1."""
    still(r, dem=170.0, leak=0.0)
    x = settle(r, warp=10, hold=120, base_hold=180, base=85.0)
    names = MASTER + ["C4W_Loaded", "C1_State", "C4_State", "M_Rank1", "M_Rank4", "M_NSwap", "C1_HrsLoad",
                      "C4_HrsLoad", "C1_StartsTot", "C4_StartsTot"]
    # the rotation swaps at most once per 24 model h (RotEvery; its timer is retained and has no pin): 24 h at
    # WARP 600 first, so a rerun (or a run after an earlier swap) is not blocked. Nothing switches at a steady
    # 170 l/s, so no swap happens in this time.
    r.warp(600)
    r.run_for(names, 86400.0, group="rot_lock", keep=600)
    r.warp(10)
    x = r.sample(names, "start")
    # which twin leads: C1 on a fresh build (1000 h against C4 1100 h); C4 after an earlier T11 swapped them
    ld, ot = (1, 4) if x["M_Rank1"] == 1 else (4, 1)
    if ld != 1:
        r.note("C4 leads at the start (an earlier T11 swapped the twins): the roles are reversed, C4 gets the "
               "hour preset and C1 must take over")
    r.check("the twin with fewer loaded hours leads", "M_Rank%d = 1, C%d loaded, C%d %.1f h <= C%d %.1f h"
            % (ld, ld, ld, x["C%d_HrsLoad" % ld], ot, x["C%d_HrsLoad" % ot]),
            [x["M_Rank%d" % ld], x["C%dW_Loaded" % ld]],
            x["M_Rank%d" % ld] == 1 and x["C%dW_Loaded" % ld] and x["C%d_HrsLoad" % ld] <= x["C%d_HrsLoad" % ot])
    nsw = x["M_NSwap"]
    preset = round(x["C%d_HrsLoad" % ot] + 60.0, 1)
    wr({"C%d_SetHrs" % ld: preset})
    time.sleep(0.3)
    wr({"C%d_OpHrsSet" % ld: True})
    time.sleep(0.5)
    h = rd("C1_HrsLoad", "C4_HrsLoad")
    r.note("hour preset instead of warping 150 h: C%d_SetHrs %.1f, C%d_OpHrsSet; loaded hours now C1 %.1f h, C4 "
           "%.1f h (gap above the 50 h rotation gap)" % (ld, preset, ld, h["C1_HrsLoad"], h["C4_HrsLoad"]))
    r.warp(60)
    wr({"N_DemFix": 80.0})
    x = wait_for(r, names, lambda x, _: near(x["M_Base"], 0.0, 0.5) and x["C%d_State" % ld] == 0, 1800,
                 "row A and C%d stopped not reached at 80 l/s" % ld, group="down", keep=10)
    st1 = x["C%d_StartsTot" % ld]
    r.warp(10)
    wr({"N_DemFix": 170.0})
    x = r.watch(names, until=lambda x, _: near(x["M_Base"], 85.0, 0.5) and (x["C4W_Loaded"] or x["C1W_Loaded"]),
                max_s=900, group="up", keep=2)
    r.run_for(names, 60.0, group="up")
    x = r.sample(names, "up")
    r.check("C%d leads after the switch" % ot, "C%d loaded, C%d not started (StartsTot unchanged), M_Rank%d = 1"
            % (ot, ld, ot), [x["C%dW_Loaded" % ot], x["C%d_StartsTot" % ld] - st1, x["M_Rank%d" % ot]],
            x["C%dW_Loaded" % ot] and x["C%d_StartsTot" % ld] == st1 and x["M_Rank%d" % ot] == 1)
    r.check("one lead change", "M_NSwap + 1", x["M_NSwap"] - nsw, x["M_NSwap"] - nsw == 1)


def t_T12(r):
    """T12: set-back, morning ramp, remote set value, PT02 bad.
    Stimulus: demand profile (N_DemFix -1), N_LeakK 1; first M_Sp to 650 with the production input on and the
    remote set value off; then Monday 21:55 (DAY_SET 0, CLK_SET), production input off, WARP 20; then 05:15 the
    next morning (same model day) with the remote set value on, WARP 20 through 06:40; then N_InjPt02Bad (WARP 5).
    Pass: M_Sp starts to fall at 22:00 (+-60 s), 2 kPa/min (+-20 %) to 580; the up-ramp starts at 05:20
    (+-60 s); at 06:00 M_Sp = M_RemSp and PT01 within +-5 kPa of it; after 40 min of production PT02 >= 600 and
    RemSp <= 650 (the walk of RemSp is recorded); PT02 bad: RemSp = 650 and M_AlmP2Bad."""
    # a defined start from any plant state: production input on, remote set value off (RemSp = 650) until M_Sp
    # is 650 (it may come from a set-back: 35 min at 2 kPa/min); the remote set value stays off through the
    # set-back so that its walk cannot move M_Sp before 22:00
    still(r, dem=-1.0, leak=1.0, prod=True, remen=False)
    names = ["PT01_Pv", "PT02_Pv", "M_Sp", "M_SpTgt", "M_RemSp", "M_Prod", "M_Base", "FT01_Pv", "M_AlmP2Bad",
             "WDAY"]
    r.warp(20)
    wait_for(r, names, lambda x, _: near(x["M_Sp"], MS["sp_prod"], 0.1), 2400,
             "M_Sp not at 650 kPa with the production input on", group="pre")
    r.warp(1)
    wr({"DAY_SET": 0, "CLK_SET": 21 * 3600.0 + 55 * 60.0, "M_ProdIn": False})
    time.sleep(0.5)
    r.note("M_Sp brought to 650 with the production input; then clock set to day 0 (Monday) 21:55, production "
           "input off, remote set value off until the morning")
    r.warp(20)
    x0 = r.sample(names, "setback")
    sp0, pts, m = x0["M_Sp"], [], {"fall": None}
    rate = MS["ramp_kpa_min"] / 60.0

    def on(x, prev):
        if m["fall"] is None and x["M_Sp"] < sp0 - 0.3:
            m["fall"] = x["CLK"] - 0.3 / rate                # back to where the ramp left sp0
        if MS["sp_night"] + 5.0 <= x["M_Sp"] <= sp0 - 5.0:
            pts.append((x["t"], x["M_Sp"]))
    x = r.watch(names, until=lambda x, _: x["M_Sp"] <= MS["sp_night"] + 0.5, max_s=3600 + 300, on=on,
                group="setback", keep=20)
    k = slope(pts)
    r.check("set-back starts at 22:00", "first fall of M_Sp (ramp traced back) at 22:00:00 +- 60 s",
            None if m["fall"] is None else hhmm(m["fall"]), m["fall"] is not None and abs(m["fall"] - 79200.0) <= 60.0)
    r.check("set-back ramp 2 kPa/min", "slope -2.0 +- 0.4 kPa/min (from %.1f kPa)" % sp0,
            None if k is None else k * 60.0, k is not None and abs(k * 60.0 + 2.0) <= 0.4)
    r.check("set-back reaches 580", "M_Sp <= 580.5", None if x is None else x["M_Sp"], x is not None)
    # the morning
    wr({"CLK_SET": 5 * 3600.0 + 15 * 60.0, "M_OpRemEn": True})
    time.sleep(0.5)
    r.note("clock set to 05:15 of the same day 0 (Monday); remote set value on (RemSp walks only in production)")
    r.warp(20)
    m = {"rise": None, "six": None}

    def on2(x, prev):
        if m["rise"] is None and x["M_Sp"] > MS["sp_night"] + 0.2:
            m["rise"] = x["CLK"] - 0.2 / (MS["ramp_kpa_min"] / 60.0)   # back to where the ramp left 580
        if m["six"] is None and x["CLK"] >= 6 * 3600.0:
            m["six"] = x
    r.watch(names, until=lambda x, _: m["six"] is not None, max_s=3600, on=on2, group="morning", keep=20)
    pre = 6 * 3600.0 - MS["pre_min"] * 60.0
    r.check("up-ramp starts 40 min before the shift", "05:20:00 +- 60 s", None if m["rise"] is None
            else hhmm(m["rise"]), m["rise"] is not None and abs(m["rise"] - pre) <= 60.0)
    s6 = m["six"]
    r.check("06:00: set value = remote set value", "M_Sp = M_RemSp +- 0.5 kPa",
            None if s6 is None else [s6["M_Sp"], s6["M_RemSp"]],
            s6 is not None and abs(s6["M_Sp"] - s6["M_RemSp"]) <= 0.5)
    r.check("06:00: pressure at the set value", "PT01 within +-5 kPa of M_Sp",
            None if s6 is None else [s6["PT01_Pv"], s6["M_Sp"]],
            s6 is not None and abs(s6["PT01_Pv"] - s6["M_Sp"]) <= 5.0)
    # 40 min of production: the remote set value walks
    walk = []

    def on3(x, prev):
        if not walk or walk[-1][1] != round(x["M_RemSp"], 1):
            walk.append([hhmm(x["CLK"]), round(x["M_RemSp"], 1), round(x["PT02_Pv"], 1)])
    x = r.watch(names, until=lambda x, _: x["CLK"] >= 6 * 3600.0 + 40 * 60.0, max_s=3000, on=on3,
                group="remote", keep=20)
    r.values["remsp_walk"] = walk
    r.check("remote set value keeps PT02 >= 600", "PT02 >= 600 and RemSp <= 650 at 06:40",
            None if x is None else [x["PT02_Pv"], x["M_RemSp"]],
            x is not None and x["PT02_Pv"] >= 600.0 and x["M_RemSp"] <= 650.0)
    # PT02 bad
    r.warp(5)
    wr({"N_InjPt02Bad": True})
    x = r.watch(names, until=lambda x, _: x["M_AlmP2Bad"] and near(x["M_RemSp"], MS["sp_prod"], 0.1), max_s=120,
                group="pt02bad", keep=1)
    r.check("PT02 bad: set value back to 650", "M_AlmP2Bad and M_RemSp = 650",
            None if x is None else [x["M_AlmP2Bad"], x["M_RemSp"]], x is not None)


def t_T13(r):
    """T13: every machine faulted in production; power failure 60 s.
    Stimulus: production input on, N_LeakK 0, N_DemFix 150 settled; InjFault on C1..C3 at WARP 1, then WARP 5;
    faults cleared and reset, band again; N_DemFix 100 settled, N_InjPwrFail for 60 model s (WARP 2), then off.
    Pass: M_AlmNoComp within 1 s; the interlock M_Ilk comes with EvIlkT about 5 s and PT01 < 550 then; after the
    mains return C3 starts first (PwrWait 10 s, or later while its 120 s minimum stop still runs: expected =
    max(10, C3_StartWait at the return)), further starts at least 15 s apart; PT01 back in the band within 180 s."""
    still(r, dem=150.0, leak=0.0)
    settle(r, warp=10, hold=120, base_hold=180)
    names = ["PT01_Pv", "M_Sp", "M_AlmNoComp", "M_Ilk", "M_EvIlkT", "M_PwrStep", "M_Base", "N_Supply"] + \
        ["C%d_StartCmd" % i for i in (1, 2, 3)] + ["C%d_State" % i for i in (1, 2, 3)] + ["C3_StartWait"]
    r.warp(1)
    t0 = r.now()
    wr({"C1W_InjFault": True, "C2W_InjFault": True, "C3W_InjFault": True})
    x = r.watch(names, until=lambda x, _: x["M_AlmNoComp"], max_s=10, group="nocomp", keep=0.2)
    r.within("all-unavailable alarm at once", 1.0, None if x is None else x["t"] - t0, "faults to M_AlmNoComp: ")
    r.warp(5)
    m = {"below": None, "ilk": None}

    def on(x, prev):
        if m["below"] is None and x["PT01_Pv"] < MS["ilk_p"]:
            m["below"] = x["t"]
        if m["ilk"] is None and x["M_Ilk"]:
            m["ilk"] = (x["t"], x["PT01_Pv"])
    r.watch(names, until=lambda x, _: x["M_Ilk"], max_s=600, on=on, group="ilk", keep=1)
    ev = rd("M_EvIlkT")["M_EvIlkT"]
    r.check("interlock output", "M_Ilk TRUE with PT01 < 550 kPa", m["ilk"],
            m["ilk"] is not None and m["ilk"][1] < MS["ilk_p"])
    r.delay("interlock 5 s after PT01 < 550 (block)", MS["ilk_delay"], ev, "EvIlkT: ")
    r.delay("interlock 5 s after PT01 < 550 (polled)", MS["ilk_delay"],
            None if (m["ilk"] is None or m["below"] is None) else m["ilk"][0] - m["below"], "first poll below 550 "
            "to the first poll with M_Ilk: ")
    alarm_check(r, "ilk", 0)
    wr({"C1W_InjFault": False, "C2W_InjFault": False, "C3W_InjFault": False})
    time.sleep(0.5)
    wr({"C1_OpReset": True, "C2_OpReset": True, "C3_OpReset": True})
    time.sleep(0.5)
    wr({"ACK_ALL": True})
    settle(r, warp=10, hold=60, group="recover")
    # power failure
    wr({"N_DemFix": 100.0})
    settle(r, warp=10, hold=120, base_hold=180, base=0.0, group="settle_100")
    r.warp(2)
    wr({"N_InjPwrFail": True})
    r.run_for(names, 60.0, group="mains", keep=1)
    x = r.sample(names, "mains")
    t_back, sw3 = x["t"], x["C3_StartWait"]
    wr({"N_InjPwrFail": False})
    m = {"starts": [], "in": None, "pmin": x["PT01_Pv"]}

    def on2(x, prev):
        for n in edges(prev, x, ["C%d_StartCmd" % i for i in (1, 2, 3)]):
            m["starts"].append((n[:2], round(x["t"] - t_back, 1)))
        m["pmin"] = min(m["pmin"], x["PT01_Pv"])
        if abs(x["PT01_Pv"] - x["M_Sp"]) <= BAND:
            m["in"] = x["t"] if m["in"] is None else m["in"]
        else:
            m["in"] = None
    r.watch(names, until=lambda x, _: x["M_PwrStep"] == 0 and m["in"] is not None and x["t"] - m["in"] >= 30.0,
            max_s=600, on=on2, group="return", keep=1)
    st = m["starts"]
    exp3 = max(MS["pwr_wait"], sw3)
    r.check("C3 starts first", "the first StartCmd rising edge after the return is C3", st[:4],
            bool(st) and st[0][0] == "C3")
    r.delay("C3 start after the mains return", exp3, st[0][1] if st and st[0][0] == "C3" else None,
            "mains back to C3 StartCmd (max of PwrWait 10 s and C3_StartWait %.0f s at the return): " % sw3)
    gaps = [b[1] - a[1] for a, b in zip(st, st[1:])]
    r.check("starts staggered", ">= 15 s between two starts (- two polls; vacuous with one start)", gaps,
            all(g >= MS["pwr_stagger"] - 2.0 * r.poll_dt for g in gaps))
    tin = None if m["in"] is None else m["in"] - t_back
    r.check("in the band within 3 min", "PT01 inside the band (and staying 30 s) <= 180 s after the mains return",
            tin, tin is not None and tin <= 180.0)
    r.note("power return: C3_StartWait at the return %.0f s (its 120 s minimum stop counts from the failure, the "
           "outage was 60 s), so C3 could start %.0f s after the return; PT01 fell to %.1f kPa; starts (machine, s "
           "after the return): %s; back in the band after %s s" % (sw3, exp3, m["pmin"], st, tin))


# ---------------------------------------------------------------------------------------------------------------
# stage 3: dryers, leak and energy
TREAT = ["DEW_Pv", "TR_Duty", "TR_Req1", "TR_Req2", "TR_ChStep", "TR_ChCause", "TR_NChg", "TR_EvChgT",
         "TR_AlmDew", "TR_DewPeak", "D1_Running", "D2_Running", "D1_Fault", "D2_Fault", "FT01_Pv"]


def t_T14(r):
    """T14: duty dryer fault at 250 l/s; dew point drift on the duty.
    Stimulus: production input on, N_DemFix 250, N_LeakK 1, dew point settled; TR_StatRst, N_InjDryFlt of the duty
    (WARP 1, then WARP 10) for 15 min; restore, settle; N_InjDrift of the (new) duty +5 K (WARP 20). Pass: the
    standby's run request within 5 s (EvChgT), the changeover completes (Duty swaps, NChg + 1, ChCause 2); the
    task's "dew point peak <= +10" and "<= +5 within 15 min" are kept as honest checks and are expected to FAIL
    (see the note); drift: changeover about 600 s after the dew point passes +7 degC, ChCause 1."""
    still(r, dem=250.0, leak=1.0)
    settle_dew(r)
    x = r.sample(TREAT)
    d = x["TR_Duty"]
    s = 3 - d
    n0 = x["TR_NChg"]
    wr({"TR_StatRst": True})
    r.warp(1)
    t0 = r.now()
    wr({"N_InjDryFlt%d" % d: True})
    y = r.watch(TREAT, until=lambda x, _: x["TR_Req%d" % s], max_s=30, group="fault", keep=0.5)
    r.within("standby asked within 5 s", 5.0, None if y is None else y["t"] - t0, "fault to TR_Req%d: " % s)
    r.warp(10)
    y = r.watch(TREAT, until=lambda x, _: x["TR_NChg"] > n0 and x["t"] >= t0 + 900.0, max_s=1500, group="fault",
                keep=5)
    v = rd("TR_Duty", "TR_NChg", "TR_ChCause", "TR_EvChgT", "TR_DewPeak", "DEW_Pv")
    r.check("changeover completes", "Duty %d, NChg + 1, ChCause 2 (duty fault)" % s,
            [v["TR_Duty"], v["TR_NChg"] - n0, v["TR_ChCause"]],
            v["TR_Duty"] == s and v["TR_NChg"] - n0 == 1 and v["TR_ChCause"] == 2)
    r.check("EvChgT", "<= 5 s from the fault to the standby's run request", v["TR_EvChgT"], v["TR_EvChgT"] <= 5.0)
    r.check("peak <= +10 (task)", "TR_DewPeak <= 10 degC", v["TR_DewPeak"], v["TR_DewPeak"] <= 10.0)
    r.check("<= +5 within 15 min (task)", "DEW_Pv <= 5 degC 15 min after the fault", v["DEW_Pv"],
            v["DEW_Pv"] <= 5.0)
    r.note("the dew point checks of the task cannot pass with the task's own dryer model (dryer: running "
           "tau 300 s towards 3 + 2 Q/400, stopped or faulted tau 600 s towards 30; changeover: the air stays on "
           "the old duty through the 300 s cool-down). At about 285 l/s (250 + 35 leak) the duty sits at 4.4 degC, "
           "the standby at 30. Fault at t = 0: the air path stays on the faulted dryer for ~303 s, its dew point "
           "30 - 25.6 x e^(-303/600) = 14.6 degC; the standby, started at once without flow, is then at "
           "3 + 27 x e^(-303/300) = 12.8 degC. The outlet (mean of the open paths, 30 s lag) peaks near 13..14 "
           "degC > 10. At 900 s the new duty is at 4.4 + 8.4 x e^(-597/300) = 5.6 degC > 5. Both checks are kept "
           "as the task wrote them and fail for that reason, not for the control (DewPeak %.1f, DEW_Pv %.1f at "
           "15 min)" % (v["TR_DewPeak"], v["DEW_Pv"]))
    # drift on the duty: restore first
    wr({"N_InjDryFlt%d" % d: False})
    time.sleep(0.5)
    wr({"D%d_OpReset" % d: True})
    time.sleep(0.5)
    wr({"ACK_ALL": True})
    settle_dew(r)
    x = r.sample(TREAT)
    d2, n1 = x["TR_Duty"], x["TR_NChg"]
    s2 = 3 - d2
    r.warp(20)
    # +5 K: the duty's target 3 + 2 x 285/400 + 5 = 9.4 degC passes the 7 degC changeover limit but stays below
    # the 10 degC alarm (+6 K would reach 10.4 and could raise the dew alarm and isolate Hall C on the way)
    wr({"N_InjDrift%d" % d2: 5.0})
    m = {"t7": None, "req": None}

    def on(x, prev):
        if m["t7"] is None and x["DEW_Pv"] > DR["dew_change"]:
            m["t7"] = x["t"]
        if m["req"] is None and x["TR_Req%d" % s2] and m["t7"] is not None:
            m["req"] = x["t"]
    y = r.watch(TREAT, until=lambda x, _: x["TR_NChg"] > n1, max_s=3600, on=on, group="drift", keep=10)
    r.delay("changeover after 10 min above +7 degC", DR["dew_change_delay"], diff(m["t7"], m["req"]),
            "DEW_Pv > 7 to the standby's run request: ")
    r.check("changeover by the dew point", "NChg + 1, ChCause 1, Duty %d" % s2,
            None if y is None else [y["TR_NChg"] - n1, y["TR_ChCause"], y["TR_Duty"]],
            y is not None and y["TR_ChCause"] == 1 and y["TR_Duty"] == s2)
    wr({"N_InjDrift%d" % d2: 0.0})


def t_T15(r):
    """T15: Hall C isolates on a dew point alarm; the dryer bypass.
    Stimulus: production input on, N_DemFix 250, N_LeakK 1, dew point settled; N_InjDryFlt on the standby (not
    available, no changeover possible), N_InjDrift +12 K on the duty (WARP 20); TR_OpByp (WARP 1); then the duty
    faulted too, TR_OpByp + TR_OpBypCfm. Cleanup: bypass closed, faults off and reset, dew point below 9 degC,
    TR_OpIsoRst3. Pass: TR_AlmDew about 300 s after the dew point passes +10 degC; Hall C isolates (TR_HallOk3
    FALSE, ZV3_Closed, alarm row 'hiso' unit 23), halls A and B stay open; no changeover; the bypass is refused
    while the duty is available (NBypRef + 1, BV stays closed); with both dryers out OpByp arms and OpBypCfm opens
    it (BV not closed, TR_AlmByp); ZV3 stays closed until the operator reopens it, then opens."""
    still(r, dem=250.0, leak=1.0)
    settle_dew(r)
    names = TREAT + ["TR_HallOk1", "TR_HallOk2", "TR_HallOk3", "ZV1_Opened", "ZV2_Opened", "ZV3_Closed",
                     "ZV3_Opened", "BV_Closed", "TR_BypArm", "TR_BypOk", "TR_NBypRef", "TR_AlmByp"]
    x = r.sample(names)
    d, n0 = x["TR_Duty"], x["TR_NChg"]
    s = 3 - d
    wr({"TR_IsoEn3": True, "N_InjDryFlt%d" % s: True})
    r.warp(1)
    wait_for(r, names, lambda x, _: x["D%d_Fault" % s], 30, "standby dryer D%d not faulted" % s)
    r.warp(20)
    wr({"N_InjDrift%d" % d: 12.0})
    m = {"t10": None, "alm": None}

    def on(x, prev):
        if m["t10"] is None and x["DEW_Pv"] > DR["dew_alarm"]:
            m["t10"] = x["t"]
        if m["alm"] is None and x["TR_AlmDew"]:
            m["alm"] = x["t"]
    x = r.watch(names, until=lambda x, _: x["ZV3_Closed"], max_s=3600, on=on, group="wet", keep=10)
    r.delay("dew point alarm after 5 min above +10 degC", DR["dew_alarm_delay"], diff(m["t10"], m["alm"]),
            "DEW_Pv > 10 to TR_AlmDew: ")
    r.check("Hall C isolated", "TR_HallOk3 FALSE, ZV3_Closed",
            None if x is None else [x["TR_HallOk3"], x["ZV3_Closed"]], x is not None and not x["TR_HallOk3"])
    r.check("halls A and B stay open", "TR_HallOk1 / 2 TRUE, ZV1 / ZV2 opened",
            None if x is None else [x["TR_HallOk1"], x["TR_HallOk2"], x["ZV1_Opened"], x["ZV2_Opened"]],
            x is not None and x["TR_HallOk1"] and x["TR_HallOk2"] and x["ZV1_Opened"] and x["ZV2_Opened"])
    r.check("no changeover", "NChg unchanged (the standby is not available)",
            None if x is None else x["TR_NChg"] - n0, x is not None and x["TR_NChg"] == n0)
    alarm_check(r, "hiso", 23)
    # bypass refused while the duty is available
    r.warp(1)
    nb = rd("TR_NBypRef")["TR_NBypRef"]
    wr({"TR_OpByp": True})
    x = r.run_for(names, 3.0, group="bypass")
    r.check("bypass refused while a dryer is available", "NBypRef + 1, BV_Closed, BypArm FALSE",
            [x["TR_NBypRef"] - nb, x["BV_Closed"], x["TR_BypArm"]],
            x["TR_NBypRef"] - nb == 1 and x["BV_Closed"] and not x["TR_BypArm"])
    # both dryers out: the bypass may open, by hand, with confirmation
    wr({"N_InjDryFlt%d" % d: True})
    wait_for(r, names, lambda x, _: x["D%d_Fault" % d] and x["TR_BypOk"], 30, "both dryers out: BypOk not TRUE",
             group="bypass")
    wr({"TR_OpByp": True})
    x = r.watch(names, until=lambda x, _: x["TR_BypArm"], max_s=5, group="bypass")
    r.check("bypass armed", "TR_BypArm after OpByp", x is not None, x is not None)
    wr({"TR_OpBypCfm": True})
    x = r.watch(names, until=lambda x, _: not x["BV_Closed"] and x["TR_AlmByp"], max_s=30, group="bypass")
    r.check("bypass opens on the confirmation", "BV not closed, TR_AlmByp",
            None if x is None else [x["BV_Closed"], x["TR_AlmByp"]], x is not None)
    # back: close the bypass, clear the dryers, wait for dry air, reopen Hall C by hand
    wr({"TR_OpBypClose": True})
    wait_for(r, names, lambda x, _: x["BV_Closed"], 30, "bypass did not close", group="back")
    wr({"N_InjDryFlt1": False, "N_InjDryFlt2": False, "N_InjDrift%d" % d: 0.0})
    time.sleep(0.5)
    wr({"D1_OpReset": True, "D2_OpReset": True})
    time.sleep(0.5)
    wr({"ACK_ALL": True})
    r.warp(60)
    x = wait_for(r, names, lambda x, _: x["DEW_Pv"] < DR["dew_alarm"] - 1.0 and not x["TR_AlmDew"], 7200,
                 "dew point not back below 9 degC", group="back", keep=30)
    r.check("Hall C stays isolated until the operator", "TR_HallOk3 FALSE, ZV3 closed with dry air again",
            [x["TR_HallOk3"], x["ZV3_Closed"]], not x["TR_HallOk3"] and x["ZV3_Closed"])
    r.warp(1)
    wr({"TR_OpIsoRst3": True})
    x = r.watch(names, until=lambda x, _: x["ZV3_Opened"], max_s=30, group="back")
    r.check("operator reopens Hall C", "ZV3_Opened after TR_OpIsoRst3", x is not None, x is not None)


def t_T16(r):
    """T16: filter 1 differential pressure 40 kPa.
    Stimulus: production input on, N_DemFix 250, N_LeakK 1, settled; N_InjFoul1 = 40 / (5 x (SUM_Q / 400)^2) so
    that DPF1 reads about 40 kPa (WARP 5, then a read at WARP 1). Pass: DPF1_Pv 40 +- 3 kPa, DPF1_AlmH TRUE,
    DPF1_AlmHH FALSE, an alarm row 'fwarn' unit 31, read after 120 s in which the delivery held within 2 % (a row
    change in them: the fouling set again and 120 s again, at most three times); TR_Cost1 within 2 % of EN_PAvg x 0.00065 x (DPF1_Pv -
    TR_DpClean) x 4000 h x 0.15 EUR/kWh, all values from the same read."""
    still(r, dem=250.0, leak=1.0)
    settle(r, warp=10, hold=120, base_hold=120)
    q = rd("SUM_Q")["SUM_Q"]
    foul = 40.0 / (5.0 * (q / 400.0) ** 2)
    r.note("SUM_Q %.1f l/s: N_InjFoul1 = 40 / (5 x (%.1f / 400)^2) = %.2f" % (q, q, foul))
    names = ["DPF1_Pv", "DPF1_AlmH", "DPF1_AlmHH", "TR_Cost1", "EN_PAvg", "TR_DpClean", "SUM_Q", "PT01_Pv"]
    r.warp(5)
    wr({"N_InjFoul1": round(foul, 3)})
    # the drop goes with the square of the delivery, which swings while the master settles: correct the
    # fouling factor from the measured dp (at most four times) until it reads 40 +- 2 kPa
    for _ in range(4):
        r.run_for(names, 60.0, group="foul")
        dp = r.sample(names, "foul")["DPF1_Pv"]
        if abs(dp - 40.0) <= 2.0 or dp <= 0.5:
            break
        foul = foul * 40.0 / dp
        r.note("DPF1 %.1f kPa: N_InjFoul1 -> %.2f" % (dp, foul))
        wr({"N_InjFoul1": round(foul, 3)})
    wait_for(r, names, lambda x, _: x["DPF1_AlmH"], 300, "DPF1_AlmH did not come", group="foul")
    # the 1 min power average settles on the new pressure; the read counts only if the delivery HELD over those
    # 120 s: a row change of the master in them moves the dp with the square of the delivery (a run on DevLib 2.1.0
    # read 30 kPa 3 s after a row change, the alarm TRUE the 120 s before). If it did not hold, the fouling is set
    # again from the measured dp and the 120 s begin again (at most three times); the alarm is judged in the read
    for k in range(3):
        qs = []
        r.run_for(names, 120.0, group="foul", on=lambda x, _: qs.append(x["SUM_Q"]))
        if qs and max(qs) - min(qs) <= 0.02 * max(qs):
            break
        r.note("delivery did not hold over the 120 s (SUM_Q %.1f..%.1f l/s): fouling set again, 120 s again"
               % (min(qs), max(qs)))
        dp = r.sample(names, "foul")["DPF1_Pv"]
        if dp > 0.5:
            foul = foul * 40.0 / dp
            wr({"N_InjFoul1": round(foul, 3)})
    r.warp(1)
    x = r.sample(names, "foul")
    cost = x["EN_PAvg"] * 0.00065 * (x["DPF1_Pv"] - x["TR_DpClean"]) * 4000.0 * 0.15
    r.check("dp about 40 kPa", "DPF1_Pv 40 +- 3 kPa", x["DPF1_Pv"], near(x["DPF1_Pv"], 40.0, 3.0))
    r.check("warning, no alarm", "DPF1_AlmH TRUE, DPF1_AlmHH FALSE", [x["DPF1_AlmH"], x["DPF1_AlmHH"]],
            x["DPF1_AlmH"] and not x["DPF1_AlmHH"])
    alarm_check(r, "fwarn", 31)
    r.check("cost note", "TR_Cost1 within 2 %% of PAvg %.2f x 0.00065 x (dp %.2f - clean %.2f) x 4000 x 0.15 = "
            "%.1f EUR/year" % (x["EN_PAvg"], x["DPF1_Pv"], x["TR_DpClean"], cost), x["TR_Cost1"],
            cost > 0.0 and abs(x["TR_Cost1"] - cost) <= 0.02 * cost)


LEAK = ["LK_W1", "LK_WP1", "LK_NWeeks", "LK_Median4", "LK_AlmThr", "LK_AlmLeak", "LK_LeakNow", "LK_LeakOk",
        "LK_NSamp", "LK_NTest", "LK_TStep", "N_QLeak650", "FT01_Pv", "PT01_Pv", "WDAY"]


def t_T17(r):
    """T17: two model weeks of leak measurement; +10 l/s in Hall B in the second.
    Stimulus: demand profile, N_LeakK 1, production input off, Monday 00:00 (DAY_SET 0, CLK_SET 0), WARP 600
    until DAYNO 7; then N_InjLeak2 = 10 l/s and on to DAYNO 14. Pass: week 1: LK_W1 within +-10 % of the model's
    true leak N_QLeak650 (35 l/s); week 2: LK_W1 within +-10 % of the truth (about 45) and LK_AlmLeak TRUE. The
    Saturday hall tests that run by themselves are noted."""
    still(r, dem=-1.0, leak=1.0, prod=False, remen=True)
    v = rd(*LEAK + ["LK_W2", "LK_W3", "LK_W4", "LK_W5"])
    r.values["leak_history_before"] = rnd(v)
    if v["LK_NSamp"]:
        wr({"LK_OpWeek": True})                       # close the running week: samples from earlier tests out
        time.sleep(0.5)
        r.note("the running week had %d samples from before the test (other demand and leak settings): closed it "
               "with LK_OpWeek, so it stands in the weekly history (W2.. of the results)" % v["LK_NSamp"])
    r.note("weekly history at the start: %d weeks (W1..W5 %s)" % (v["LK_NWeeks"],
           [round(v[n], 1) for n in ("LK_W1", "LK_W2", "LK_W3", "LK_W4", "LK_W5")]))
    wr({"DAY_SET": 0, "CLK_SET": 0.0})
    time.sleep(0.5)
    r.warp(600)
    x0 = r.sample(LEAK)
    w0 = time.time()
    x = wait_for(r, LEAK, lambda x, _: x["DAYNO"] >= 7, 8 * 86400, "week 1 did not end", group="week1", keep=900)
    r.pace("week 1", w0, x0["t"], time.time(), x["t"])
    time.sleep(1.0)
    v = rd(*LEAK + ["LK_HLeak1", "LK_HLeak2", "LK_HLeak3", "LK_MainLeak"])
    r.check("week 1: leak rate", "LK_W1 within +-10 %% of the truth N_QLeak650 %.1f l/s" % v["N_QLeak650"],
            v["LK_W1"], v["N_QLeak650"] > 0 and abs(v["LK_W1"] - v["N_QLeak650"]) <= 0.1 * v["N_QLeak650"])
    r.note("week 1: W1 %.1f l/s (%.1f %% of the production mean); hall tests so far %d, last results A %.1f, B %.1f, "
           "C %.1f, main %.1f l/s" % (v["LK_W1"], v["LK_WP1"], v["LK_NTest"], v["LK_HLeak1"], v["LK_HLeak2"],
                                     v["LK_HLeak3"], v["LK_MainLeak"]))
    r.values["week1"] = rnd(v)
    wr({"N_InjLeak2": 10.0})
    w0, t0 = time.time(), x["t"]
    x = wait_for(r, LEAK, lambda x, _: x["DAYNO"] >= 14, 8 * 86400, "week 2 did not end", group="week2", keep=900)
    r.pace("week 2", w0, t0, time.time(), x["t"])
    time.sleep(1.0)
    v = rd(*LEAK + ["LK_HLeak1", "LK_HLeak2", "LK_HLeak3", "LK_MainLeak"])
    r.check("week 2: leak rate with +10 l/s in Hall B", "LK_W1 within +-10 %% of the truth N_QLeak650 %.1f l/s"
            % v["N_QLeak650"], v["LK_W1"],
            v["N_QLeak650"] > 0 and abs(v["LK_W1"] - v["N_QLeak650"]) <= 0.1 * v["N_QLeak650"])
    r.check("leak-rise alarm", "LK_AlmLeak TRUE (threshold %.1f l/s from the median %.1f)"
            % (v["LK_AlmThr"], v["LK_Median4"]), v["LK_AlmLeak"], v["LK_AlmLeak"])
    r.note("week 2: W1 %.1f l/s; hall tests %d, last results A %.1f, B %.1f, C %.1f, main %.1f l/s"
           % (v["LK_W1"], v["LK_NTest"], v["LK_HLeak1"], v["LK_HLeak2"], v["LK_HLeak3"], v["LK_MainLeak"]))
    r.values["week2"] = rnd(v)


def t_T18(r):
    """T18: hall leak test with +10 l/s in Hall B; abort by the production input.
    Stimulus: Saturday 09:00 (DAY_SET 5, CLK_SET), demand profile (none on a Saturday), N_LeakK 1, production
    input off, N_InjLeak2 = 10; pulse LK_OpTest (the chain first raises the pressure from the set-back to the
    production set value, about 35 model min: WARP 20). Then a second test, and when it logs a hall (TStep 4)
    M_ProdIn TRUE at WARP 1. Pass: HLeak1 / 2 / 3 = 12 / 18 / 5 l/s within +-15 % or +-2 l/s; the abort: TEnd 2,
    every zone valve opened, LK_AbortT <= 5 s."""
    still(r, dem=-1.0, leak=1.0, prod=False, remen=True)
    wr({"DAY_SET": 5, "CLK_SET": 9 * 3600.0, "N_InjLeak2": 10.0})
    time.sleep(0.5)
    r.note("clock set to day 5 (Saturday) 09:00; N_InjLeak2 = 10 l/s")
    names = ["LK_TStep", "LK_THall", "LK_TEnd", "LK_TIlk", "LK_NTest", "LK_AbortT", "PT02_Pv", "M_Sp", "M_ProdIn"] + \
        ["PH%d_Pv" % h for h in HALLS] + ["ZV%d_Opened" % h for h in HALLS]
    r.warp(5)                                         # a test aborted by restore() first reopens its valve
    x = r.watch(names, until=lambda x, _: x["LK_TIlk"] == 0 and x["LK_TStep"] == 0, max_s=300, group="test")
    if x is None:
        x = r.sample(names)
        raise Abort("hall test start interlocked for 300 s: LK_TIlk %d (1 production, 2 a test runs, 3 a zone "
                    "valve not open), LK_TStep %d" % (x["LK_TIlk"], x["LK_TStep"]))
    n0 = x["LK_NTest"]
    wr({"LK_OpTest": True})
    r.warp(20)
    x = wait_for(r, names, lambda x, _: x["LK_NTest"] > n0, 3 * 3600, "hall test did not finish", group="test",
                 keep=5)
    v = rd("LK_HLeak1", "LK_HLeak2", "LK_HLeak3", "LK_MainLeak", "LK_TEnd", "N_HLeakT1", "N_HLeakT2", "N_HLeakT3")
    r.check("test done", "LK_TEnd 1", v["LK_TEnd"], v["LK_TEnd"] == 1)
    for h, ref in ((1, 12.0), (2, 18.0), (3, 5.0)):
        got = v["LK_HLeak%d" % h]
        r.check("hall %d leak" % h, "%.0f l/s +- max(15 %%, 2 l/s) (model truth %.1f)" % (ref, v["N_HLeakT%d" % h]),
                got, abs(got - ref) <= max(0.15 * ref, 2.0))
    r.note("main leak (total - halls): %.1f l/s (truth of the main at 650 kPa: 10 l/s)" % v["LK_MainLeak"])
    # the abort: a second test, the production input while a hall is logged
    r.warp(20)
    x = wait_for(r, names, lambda x, _: (x["LK_TStep"] == 0 and x["LK_TIlk"] == 0) or x["LK_TStep"] in (1, 2, 3, 4),
                 600, "hall test chain not free for a second test", group="abort")
    if x["LK_TStep"] == 0:
        wr({"LK_OpTest": True})
    else:
        r.note("a hall test was running already (the automatic one at 10:00): it is aborted instead")
    wait_for(r, names, lambda x, _: x["LK_TStep"] == 4, 3 * 3600, "second hall test did not reach a hall log",
             group="abort", keep=5)
    r.warp(1)
    h = rd("LK_THall")["LK_THall"]
    t0 = r.now()
    wr({"M_ProdIn": True})
    m = {"open": None}

    def on(x, prev):
        if m["open"] is None and x["ZV%d_Opened" % h]:
            m["open"] = x["t"]
    x = r.watch(names, until=lambda x, _: x["LK_TStep"] == 0 and all(x["ZV%d_Opened" % k] for k in HALLS),
                max_s=30, on=on, group="abort", keep=0.2)
    v = rd("LK_TEnd", "LK_AbortT")
    r.check("aborted by production", "LK_TEnd 2", v["LK_TEnd"], v["LK_TEnd"] == 2)
    r.check("every zone valve open", "ZV<h>_Opened for every hall",
            None if x is None else [x["ZV%d_Opened" % k] for k in HALLS], x is not None)
    r.check("valve open within 5 s (block)", "LK_AbortT <= 5 s", v["LK_AbortT"], v["LK_AbortT"] <= 5.0)
    r.within("valve open within 5 s (polled)", 5.0, diff(t0, m["open"]), "ProdIn to ZV%d_Opened: " % h)


def t_T19(r):
    """T19: one production day, the master beside the cascade baseline.
    Stimulus: baseline plant on (BL_ON), Monday 00:00 (DAY_SET 0, CLK_SET 0), demand profile, N_LeakK 1, production
    input off; 5 model min for both plants to settle (WARP 60), then EN_OpRst and BE_OpRst together, WARP 300 to
    23:50, WARP 20 to midnight. Pass: EN_SpecTot <= 0.97 x BE_SpecTot (the master's specific power at least 3 %
    lower). Recorded: both plants' kWh, m3, specific power, unloaded kWh."""
    still(r, dem=-1.0, leak=1.0, prod=False, remen=True, bl=True)
    wr({"DAY_SET": 0, "CLK_SET": 0.0})
    time.sleep(0.5)
    names = ["PT01_Pv", "M_Sp", "M_Base", "FT01_Pv", "BN_P1", "BN_Q12", "EN_KwhTot", "EN_M3Tot", "EN_SpecTot",
             "EN_KwhUnlTot", "BE_KwhTot", "BE_M3Tot", "BE_SpecTot", "BE_KwhUnlTot"]
    r.warp(60)
    r.run_for(names, 300.0, group="settle")
    wr({"EN_OpRst": True, "BE_OpRst": True})
    r.warp(300)
    x0 = r.sample(names)
    d0, w0 = x0["DAYNO"], time.time()
    t_end = x0["t"] + 86400.0 - 600.0 - x0["CLK"]     # also by elapsed model time: one run missed the clock
    x = wait_for(r, names, lambda x, _: x["CLK"] >= 86400.0 - 600.0 or x["DAYNO"] != d0 or x["t"] >= t_end, 90000,
                 "the day did not end", group="day", keep=600)
    r.pace("day", w0, x0["t"], time.time(), x["t"])
    r.warp(20)
    wait_for(r, names, lambda x, _: x["DAYNO"] != d0 or x["t"] >= t_end + 600.0, 1200, "midnight not reached",
             group="day")
    r.warp(1)
    v = rd(*names[6:])
    r.values["energy"] = rnd(v)
    r.check("master at least 3 % better", "EN_SpecTot <= 0.97 x BE_SpecTot (%.3f)" % (0.97 * v["BE_SpecTot"]),
            v["EN_SpecTot"], v["BE_SpecTot"] > 0.0 and v["EN_SpecTot"] <= 0.97 * v["BE_SpecTot"])
    r.note("day totals, master / cascade: %.1f / %.1f kWh, %.1f / %.1f m3, %.2f / %.2f kW per m3/min, unloaded "
           "%.1f / %.1f kWh (the cascade's m3 come from its network model, the master's from FT01)"
           % (v["EN_KwhTot"], v["BE_KwhTot"], v["EN_M3Tot"], v["BE_M3Tot"], v["EN_SpecTot"], v["BE_SpecTot"],
              v["EN_KwhUnlTot"], v["BE_KwhUnlTot"]))


# ---------------------------------------------------------------------------------------------------------------
# name -> (function, condition the build must meet or None)
TESTS = {"T%d" % n: (globals()["t_T%d" % n], None) for n in range(1, 20)}
TESTS["T11"] = (t_T11, (has_c4, "needs the 4-machine build (python3 gen.py compressors-4.json): M.C4_State "
                                "does not exist on the controller"))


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
    fn, need = TESTS[name]
    if need and not need[0]():
        print("%s not run: %s" % (name, need[1]))
        return False
    r = Run(name, (fn.__doc__ or "").strip())
    start = time.strftime("%Y-%m-%dT%H:%M:%S")
    wall0 = time.time()
    snap0, snap1 = {}, {}
    try:
        snap0 = snapshot()
        fn(r)
    except Abort as e:
        r.check("stimulus made", "the plant gets into the state the test needs", str(e), False)
    except Exception as e:                            # noqa: BLE001 (a crash is a failed test, cleanup still runs)
        r.check("test ran to its end", "no exception", "%s: %s" % (type(e).__name__, e), False)
    finally:
        try:
            snap1 = snapshot()
        except Exception as e:                        # noqa: BLE001
            r.note("end snapshot failed: %s" % e)
        try:
            restore()
        except Exception as e:                        # noqa: BLE001
            r.check("cleanup", "injections off, defaults back, WARP 1", str(e), False)
    ok = bool(r.checks) and all(c["ok"] for c in r.checks)
    mt0, mt1 = snap0.get("MT"), snap1.get("MT")
    res = {"test": name, "build": BUILD, "controller": CONTROLLER, **built(), "pass": ok, "doc": r.doc, "start": start,
           "end": time.strftime("%Y-%m-%dT%H:%M:%S"), "wall_s": round(time.time() - wall0, 1),
           "model_s":(mt1 - mt0) if (mt0 is not None and mt1 is not None) else None, "warp": r.warps,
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


# ---------------------------------------------------------------------------------------------------------------
# check: every variable name this file can build exists in the program (no controller needed)
VAR_RE = re.compile(r"[A-Z][A-Za-z0-9]*(%d)?[A-Za-z0-9]*_[A-Za-z0-9_%]+|" + "|".join(CLOCK + ["WARP", "WDAY"]))
TWO = ("D%d_", "DV%d_", "DPF%d_", "TR_Req%d", "TR_Cost%d", "N_InjDryFlt%d", "N_InjDrift%d", "N_InjFoul%d")
NOT_VARS = {"COMPAIR_BUILD", "COMPAIR_RES", "COMPAIR_CONTROLLER"}  # environment names, not program variables


def names_in_source():
    """string literals of this file that are variable names, "%d" expanded over the units it stands for"""
    out = set()
    for node in ast.walk(ast.parse(open(os.path.abspath(__file__)).read())):
        if not (isinstance(node, ast.Constant) and isinstance(node.value, str)):
            continue
        s = node.value
        if not VAR_RE.fullmatch(s) or "%s" in s or s.count("%d") > 1 or s in NOT_VARS:
            continue
        if "%d" not in s:
            out.add(s)
            continue
        if s.startswith("SL%d"):
            units = range(1, 9)
        elif s.startswith(TWO):
            units = (1, 2)
        elif s.startswith(("C%d", "M_ReqLoad%d", "M_Rank%d")):
            units = (1, 2, 3)
        elif s.startswith("N_InjDrain%d"):
            units = range(1, 6)
        else:
            units = HALLS
        out.update(s % u for u in units)
    return out


def check_names():
    have = set()
    for line in open(os.path.join(HERE, "src", "MAIN", "Variables.var")):
        mm = re.match(r"\s+(\w+)\s*:.*\{ EHMI \}", line)
        if mm:
            have.add(mm.group(1).lower())
    used = names_in_source()
    miss = sorted(n for n in used if n.lower() not in have and not n.startswith("C4"))
    c4 = sorted(n for n in used if n.startswith("C4"))
    print("%d variable names built by tests.py, %d page variables in src/MAIN/Variables.var" % (len(used), len(have)))
    print("only in the 4-machine build (T11): %s" % ", ".join(c4))
    print("missing: %s" % (", ".join(miss) if miss else "none"))
    return 1 if miss else 0


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 2
    if argv[0] == "list":
        for n, (fn, _) in TESTS.items():
            print("%-4s %s" % (n, (fn.__doc__ or "").strip().splitlines()[0]))
        return 0
    if argv[0] == "check":
        return check_names()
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
