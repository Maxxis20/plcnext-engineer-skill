#!/usr/bin/env python3
"""Tests F1..F20: F1..F15 are the fifteen faults another build of the same task held after its tests had passed,
F16..F20 five checks found in a third build (README, "Fifteen faults found in another build"). Each test makes the
stimulus and checks what is wanted; it fails while the fault is present.

    python3 faults.py --offline F3 F4          the sources in the offline ST runner (offline/stsim.py), seconds
    PXC_URL=https://<controller> PUMPSTN_BUILD=<build> python3 faults.py F3     on the controller, over REST

Offline: a fresh program for each test, one call = 1 s of model time (WARP 10); F15 emulates the warm start
(a fresh program with only VAR RETAIN copied over). On the controller: each test starts from restore() (as in
tests.py), runs at a WARP that suits it, polls; F15 uses a real warm start (pxe.sh warmstart). Each test writes
results/<test>.json like tests.py and prints `<test> PASS` or `<test> FAIL: ...`.

Stimuli the plant model gives for this (FB_WELL, test switches): FlowZero (meter reads 0), PumpVLoss (supply at
the pumps lost, mains signal on), HiFlStick (high float hangs), LoFlBroken (low float wire broken: reads down),
SpdStick1 (speed feedback of Pump01 hangs), NanAt (a NaN into one signal); S<s>_TNanSet in MAIN puts a NaN into a
set value (the REST interface refuses to write one)."""
import json, math, os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))


def srcid(folder, only=None):
    """a fingerprint of the ST sources a result was made with: sha256 over the names and contents of the .st and .var
    files (only: folder names starting so, e.g. "Lib" for the library blocks), 12 hex digits"""
    import hashlib
    h = hashlib.sha256()
    for root, dirs, files in sorted(os.walk(folder)):
        dirs.sort()
        if only and os.path.relpath(root, folder).split(os.sep)[0][:len(only)] != only:
            continue
        for f in sorted(files):
            if f.endswith((".st", ".var")):
                p = os.path.join(root, f)
                h.update(os.path.relpath(p, folder).encode() + b"\0" + open(p, "rb").read())
    return h.hexdigest()[:12]
sys.path.insert(0, HERE)
import gen                                                     # noqa: E402  (KINDS, ALARMS; main() not run)

RES = os.environ.get("PUMPSTN_RES") or os.path.join(HERE, "results")
SRC = os.environ.get("PUMPSTN_SRC") or os.path.join(HERE, "src")   # offline: another copy of the sources (old blocks)
BUILD = os.environ.get("PUMPSTN_BUILD", "offline")
KIND = [k[0] for k in gen.KINDS]
PRIO = {k[0]: k[1] for k in gen.KINDS}
CFG = json.load(open(os.path.join(HERE, "stations.json")))
LV = CFG["levels"]


def st_expr(e):
    """an ALARMS condition (ST) as Python over v()"""
    import re
    e = e.replace("<>", "!=")
    e = re.sub(r"(?<![<>!=])=(?!=)", "==", e)
    e = re.sub(r"\bAND\b", " and ", e)
    e = re.sub(r"\bOR\b", " or ", e)
    e = re.sub(r"\bNOT\b", " not ", e)
    return re.sub(r"\b(S\{s\}\w*)", r"v('\1')", e)


ALARM_PY = [(k, p, compile(st_expr(c), "alarm", "eval"), c) for k, p, c in gen.ALARMS]


# ---------------------------------------------------------------------------------------------------------------
class Offline:
    def __init__(self):
        sys.path.insert(0, os.path.join(HERE, "offline"))
        import stsim
        self.stsim = stsim
        self.p = stsim.load(SRC, "MAIN")
        self.p.set(WARP=10)                                    # one call of 1.0 s
        self.t = 0
        self.watch = []

    def v(self, n):
        return self.p.v(n)

    def many(self, names):
        return {n: self.p.v(n) for n in names}

    def set(self, **kv):
        self.p.set(**kv)

    def inj(self, st=1, **kv):
        self.p.set(**{"S%dW_%s" % (st, k): x for k, x in kv.items()})

    def run(self, sec, until=None, warp=None):
        for _ in range(int(sec)):
            self.p.run()
            self.t += 1
            for f in self.watch:
                f(self)
            if until and until(self):
                return self.t
        return None

    def warmstart(self):
        """a fresh program with only VAR RETAIN copied over (recursively through the instances); RSTMARK proves it
        as on the controller (sources older than RSTMARK: the fresh program is the proof itself)"""
        mark = hasattr(self.p, "rstmark")
        if mark:
            self.p.set(RSTMARK=7)
        decl = {}
        src = SRC
        for n in os.listdir(src):
            f = os.path.join(src, n, "Variables.var")
            if os.path.exists(f):
                decl[n.upper()] = self.stsim.parse_vars(open(f).read())
        new = self.stsim.load(src, "MAIN")

        def walk(o, nobj, pou):
            for d in decl[pou]:
                a = d.name.lower()
                if d.typ in decl:
                    walk(getattr(o, a), getattr(nobj, a), d.typ)
                elif d.section and "RETAIN" in d.section:
                    x = getattr(o, a)
                    if hasattr(x, "d"):
                        getattr(nobj, a).d = list(x.d)
                    else:
                        setattr(nobj, a, x)
        walk(self.p, new, "MAIN")
        new.set(WARP=10)
        self.p = new
        if mark and self.p.v("RSTMARK") != 0:
            raise SystemExit("warmstart: RSTMARK still 7: the program did not restart")


class Rest:
    """the same interface over REST; time = model time M.MT; watchers run once per poll"""

    def __init__(self):
        import px
        import tests
        self.px, self.tests = px, tests
        self.names = {"MT"}
        self.cache = {}
        self.watch = []
        self.cur = 10
        self.restore()
        self.refresh()
        self.settle()
        self.t_start = self.t

    def settle(self):
        """level below the stop until no pump runs and all are Ready (rested, no start limit); pump-down parked"""
        self.set(S1_PdHour=25.0, S2_PdHour=25.0, S3_PdHour=25.0)
        if self.v("S1B_Act"):                          # a float backup left engaged lets go only on the low float
            self.inj(1, LvlForce=0.25)
            self.run(600, until=lambda s: not s.v("S1B_Act"), warp=60)
        self.inj(1, LvlForce=0.5)
        ok = self.run(3600, until=lambda s: s.v("S1_NRun") == 0 and all(s.v("S1P%d_Ready" % p) for p in (1, 2, 3)),
                      warp=60)
        self.inj(1, LvlForce=-1.0)
        if ok is None:
            raise RuntimeError("station 1 did not come to rest with all pumps Ready in 3600 s (a start limit lasts an hour)")

    def restore(self):
        extra = {}
        for s in (1, 2, 3):
            extra.update({"S%dW_%s" % (s, k): False for k in ("FlowZero", "PumpVLoss", "HiFlStick", "LoFlBroken",
                                                                 "SpdStick1", "DipHid", "LoFlStick")})
            extra.update({"S%dW_ImpLost" % s: 0})
            extra.update({"S%dW_%s%d" % (s, k, p): False for k in ("RunStick", "Weld", "DrvFail") for p in (1, 2, 3)})
            extra.update({"S%dW_NanAt" % s: 0, "S%d_TNanSet" % s: 0, "S%dW_MainK" % s: 0.0})
        self.tests.restore((1, 2, 3), extra)

    def refresh(self):
        self.cache.update(self.tests.rd(*sorted(self.names)))
        self.t = int(self.cache["MT"])

    def many(self, names):
        """one read of many names, not added to the polled set"""
        out = {}
        names = list(names)
        for i in range(0, len(names), 100):
            for k, x in self.tests.rd(*names[i:i + 100]).items():
                out[k] = float(x) if isinstance(x, str) and x.lower() == "nan" else x
        return out

    def v(self, n):
        if n not in self.cache:
            self.names.add(n)
            self.cache.update(self.tests.rd(n))
        x = self.cache[n]
        return float(x) if isinstance(x, str) else x

    def set(self, **kv):
        self.tests.wr(kv)

    def inj(self, st=1, **kv):
        self.tests.wr({"S%dW_%s" % (st, k): x for k, x in kv.items()})

    def warp(self, n):
        self.tests.wr({"WARP": int(n)})
        self.cur = int(n)

    def run(self, sec, until=None, warp=None):
        if warp:
            self.warp(warp)
        self.refresh()
        end = self.t + sec
        stall = (self.t, time.time())
        while self.t < end:
            time.sleep(0.02)
            self.refresh()
            if self.t != stall[0]:
                stall = (self.t, time.time())
            elif time.time() - stall[1] > 20:
                raise RuntimeError("model clock stands still for 20 s wall: program stopped?")
            for f in self.watch:
                f(self)
            if until and until(self):
                return self.t
        return None

    def warmstart(self):
        """a real warm start from the cockpit; it must have happened: pxe.sh ends well and RSTMARK (not retained,
        never written by the program) is back at 0 (before: a test passed as well when no restart came)"""
        self.tests.wr({"RSTMARK": 7})
        if int(self.tests.rd("RSTMARK")["RSTMARK"]) != 7:
            raise SystemExit("warmstart: RSTMARK could not be set before the restart")
        sk = os.path.join(HERE, "..", "..", "scripts", "pxe.sh")
        out = subprocess.run([sk, "warmstart"], capture_output=True, text=True, timeout=600)
        print(out.stdout.strip().splitlines()[-1:] if out.stdout else out.stderr[-200:])
        if out.returncode != 0:
            raise SystemExit("warmstart: pxe.sh warmstart failed")
        time.sleep(5)
        if int(self.tests.rd("RSTMARK")["RSTMARK"]) != 0:
            raise SystemExit("warmstart: RSTMARK still 7: the program did not restart")
        self.cache = {}
        self.refresh()


OFFLINE = "--offline" in sys.argv


def Sim():
    return Offline() if OFFLINE else Rest()


def alarms(s, st=1):
    """active alarms of station st: [(kind, pump, prio)], from the same conditions gen.py puts in the list"""
    out = []
    for k, p, code, c in ALARM_PY:
        try:
            on = eval(code, {"v": lambda n: s.v(n.format(s=st))})
        except AttributeError:                         # an alarm the sources under test do not have (old blocks)
            continue
        if on:
            out.append((k, p, PRIO[k]))
    return out


def counts(s, st=1):
    return [int(s.v("S%dP%d_Starts" % (st, p))) for p in (1, 2, 3)]


# ---------------------------------------------------------------------------------------------------------------
def rnd(x):
    """what a result file holds: numbers to 4 decimals, also inside texts (a REAL 1.2 reads back with 16 digits:
    it is written as 1.2), as tests.py writes them"""
    import re
    if isinstance(x, float):
        return x if x != x or x in (float("inf"), float("-inf")) else round(x, 4)
    if isinstance(x, str):
        return re.sub(r"-?\d+\.\d{5,}", lambda m: repr(round(float(m.group()), 4)), x)
    if isinstance(x, (list, tuple)):
        return [rnd(v) for v in x]
    if isinstance(x, dict):
        return {k: rnd(v) for k, v in x.items()}
    return x


class Result:
    def __init__(self, name, doc):
        self.name, self.doc, self.checks, self.notes, self.t0 = name, doc, [], [], time.time()

    def check(self, what, expected, got, ok):
        self.checks.append({"name": what, "expected": expected, "got": got, "ok": bool(ok)})

    def note(self, x):
        self.notes.append(x)

    def done(self, s):
        ok = all(c["ok"] for c in self.checks) and self.checks
        os.makedirs(RES, exist_ok=True)
        # the sources a record names: offline the tree it ran; on the controller what the running program was built
        # from (SRCID / LIBID, written at build time), never the tree at test time
        ids = {"library": "blocks %s" % srcid(SRC, "Lib"), "sources": srcid(SRC)} if OFFLINE else __import__("tests").built()
        json.dump({"test": self.name, "doc": self.doc, "build": BUILD, "backend": "offline" if OFFLINE else "controller",
                   "controller": None if OFFLINE else os.environ.get("PUMPSTN_CONTROLLER", ""),
                   "date": time.strftime("%Y-%m-%d %H:%M"), **ids,
                   "wall_s": round(time.time() - self.t0, 1), "model_s": (s.t - getattr(s, "t_start", 0)) if s else None, "pass": bool(ok),
                   "checks": rnd(self.checks), "notes": rnd(self.notes)},
                  open(os.path.join(RES, self.name + (".offline" if OFFLINE else "") + ".json"), "w"), indent=1,
                  default=str)
        bad = [c["name"] for c in self.checks if not c["ok"]]
        print("%s %s%s" % (self.name, "PASS" if ok else "FAIL", (": " + "; ".join(bad)) if bad else ""), flush=True)
        for c in self.checks:
            print("   %s %s: expected %s, got %s" % ("ok " if c["ok"] else "BAD", c["name"], rnd(c["expected"]),
                                                     rnd(c["got"])))   # as the record holds them
        return ok


def to_level(s, lvl, inflow, st=1):
    s.inj(st, LvlForce=lvl)
    s.run(5, warp=10)
    s.inj(st, LvlForce=-1.0, InflowFix=inflow)


def nan(x):
    return isinstance(x, float) and x != x


def notnum(x):
    """NaN, +-infinity or beyond 1.1E12: what the guards refuse"""
    return isinstance(x, float) and not (-1.1e12 < x < 1.1e12)


def page_reals(st=1):
    """every REAL page variable of a station's control (not the plant model's own signals, not the test hooks)"""
    import re
    out = []
    for line in open(os.path.join(SRC, "MAIN", "Variables.var")):
        m = re.match(r"\s+(S%d(?!W_)\w+)\s*:\s*REAL\b.*\{\s*EHMI" % st, line)
        if m and "_TNan" not in m.group(1) and "_TNeg" not in m.group(1) and "_TBig" not in m.group(1):
            out.append(m.group(1))
    return out


# ---------------------------------------------------------------------------------------------------------------
def F1():
    """five dry days of the chain, all pumps healthy: no capacity warning or alarm at any time; each single
    capacity reading within 15 % of the pump's true flow at 100 %"""
    r, s = Result("F1", F1.__doc__), Sim()
    alm, caps, last = set(), [], {}

    def f(s):
        for st in (1, 2, 3):
            for p in (1, 2, 3):
                k = "S%dP%d_" % (st, p)
                n = int(s.v(k + "CapN"))
                if last.get((st, p)) is not None and n != last[(st, p)]:
                    caps.append((st, p, s.t, round(s.v(k + "CapLast"), 2)))
                last[(st, p)] = n
                if s.v(k + "CapWarn") or s.v(k + "CapAlm"):
                    alm.add((st, p, "alarm" if s.v(k + "CapAlm") else "warning"))
    s.watch.append(f)
    s.run(5 * 86400, warp=600)
    span = {}
    for st, p, t, c in caps:
        q = CFG["stations"][st - 1]["q_nom"]
        span.setdefault(st, [q, 9e9, -9e9, 0])
        span[st][1] = min(span[st][1], c)
        span[st][2] = max(span[st][2], c)
        span[st][3] += 1
    r.check("capacity warning or alarm in 5 dry days", "none", sorted(alm), not alm)
    for st, (q, lo, hi, n) in sorted(span.items()):
        r.check("Station %d single readings (q_nom %.1f l/s)" % (st, q), "%.1f..%.1f" % (0.85 * q, 1.15 * q),
                "%.1f..%.1f (%d)" % (lo, hi, n), 0.85 * q <= lo and hi <= 1.15 * q)
    r.note("readings (station, pump, t, l/s): %s" % caps[:400])
    return r.done(s)


def F2():
    """storm, then the inflow equal to the pumped flow (the level stands still with every pump at 100 %): no
    'transmitter frozen' in 2 h; a transmitter frozen while the pumped flow changes is still found"""
    r, s = Result("F2", F2.__doc__), Sim()
    to_level(s, 1.9, 60.0)
    t = s.run(3600, until=lambda s: s.v("S1_Storm") and s.v("S1W_Lvl") >= 2.2, warp=30)
    r.check("storm reached", "within 1 h", t, t is not None)
    s.inj(1, InflowFix=0.97 * s.v("S1W_QOut"))
    s.run(4 * 3600, until=lambda s: s.v("S1W_Lvl") <= 2.2, warp=30)
    q = s.v("S1W_QOut")
    s.inj(1, InflowFix=q)
    t0 = s.t
    lt = s.run(2 * 3600, until=lambda s: s.v("S1_LtCode") == 2, warp=60)
    r.check("inflow = pumped flow %.1f l/s at %.2f m for 2 h: frozen" % (q, s.v("S1W_Lvl")), "never",
            lt and lt - t0, lt is None)
    s.inj(1, InflowFix=20.0, LtFreeze=True)                    # now the level falls and the pumped flow changes
    lt = s.run(3600, until=lambda s: s.v("S1_LtCode") in (2, 3, 4), warp=30)
    r.check("transmitter frozen while the level falls: found", "code 2, 3 or 4 within 1 h",
            (s.v("S1_LtCode"), lt and lt - t0), lt is not None)
    s.inj(1, LtFreeze=False)
    return r.done(s)


def F3():
    """a VSD pump beside the fixed-speed pump: it runs at 100 % (at a lower speed it gives no flow), no dry run"""
    r, s = Result("F3", F3.__doc__), Sim()
    s.set(S1P2_OpMode=0)
    to_level(s, 1.19, 38.0)
    w = {"spd": 200.0, "q": 0.0, "both": None, "seen": 0}

    def f(s):
        if s.v("S1P1_Running") and s.v("S1P3_Running"):
            if w["both"] is None:
                w["both"] = s.t
            sp = s.v("S1W_SpdFb1")
            if s.t - w["both"] >= 10 and sp < w["spd"]:          # past the start ramp (20 %/s)
                w["spd"], w["q"] = sp, s.v("S1W_Qp1")
            w["seen"] += 1
        else:
            w["both"] = None
    s.watch.append(f)
    s.run(3 * 3600, warp=10)
    r.check("Pump01 and Pump03 ran together", "yes", w["seen"], w["seen"] > 10)
    r.check("lowest speed of Pump01 beside Pump03, 10 s after both run", ">= 99 %", round(w["spd"], 1), w["spd"] >= 99.0)
    r.check("Pump01 dry-run stops", 0, int(s.v("S1P1_DryCnt")), int(s.v("S1P1_DryCnt")) == 0 and not s.v("S1P1_DryRun"))
    return r.done(s)


def F4():
    """Man pressed during the reverse run of a cleaning: the pump stops; the operator's next start is forwards"""
    r, s = Result("F4", F4.__doc__), Sim()
    s.set(S1P2_OpMode=0, S1P3_OpMode=0)                # Pump01 the only one in Auto: the duty after a download varies
    s.inj(1, Rag1=1.0, RagSticky1=True)
    to_level(s, 1.19, 15.0)            # more than the ragged pump gives (about 12 l/s): it stays at 100 %, the search
    t = s.run(1800, until=lambda s: s.v("S1P1_SeqStep") in (1, 2), warp=5)   # needs >= 95 %   # the cleaning began; the reverse
    if t is not None:                                                        # step is short: catch it at x1
        t = s.run(120, until=lambda s: s.v("S1P1_SeqStep") == 3 and s.v("S1P1_Rev") and s.v("S1P1_Running"), warp=1)
    r.check("Pump01 runs in reverse", "within 1800 s", t, t is not None)
    s.set(S1P1_OpMode=1)
    s.run(10, warp=5)
    g = [s.v("S1P1_Running"), s.v("S1P1_Rev")]
    r.check("Man in the reverse run, 10 s later: running, reverse", [False, False], g, g == [False, False])
    s.inj(1, Rag1=0.0, RagSticky1=False)
    s.run(200, warp=10)
    s.set(S1P1_OpSpd=100.0)
    s.set(S1P1_OpStart=True)
    s.run(20, warp=5)
    g = [s.v("S1P1_Running"), s.v("S1P1_Rev"), round(s.v("S1W_SpdFb1"))]
    r.check("operator's start in Man: running, reverse, speed", [True, False, 100], g, g[0] and not g[1] and g[2] > 90)
    return r.done(s)


def F5():
    """the high float hangs: the start limit holds (at most 10 starts per pump in the hour)"""
    r, s = Result("F5", F5.__doc__), Sim()
    s.inj(1, LvlForce=0.5)
    s.run(400, warp=10)
    s.inj(1, LvlForce=-1.0)
    c0 = counts(s)
    s.inj(1, HiFlStick=True)
    s.run(3600, warp=30)
    d = [a - b for a, b in zip(counts(s), c0)]
    r.check("starts per pump in 1 h with the high float stuck", "<= 10 each", d, max(d) <= 10)
    lv = s.v("S1W_Lvl")
    r.check("level stays below the weir", "< 2.70 m", round(lv, 2), lv < 2.70)
    a = [x for x in alarms(s) if x[0] == "hifloat"]
    r.check("high float alarm", "active", a, bool(a))
    s.inj(1, HiFlStick=False)
    return r.done(s)


def F6():
    """the flow meter reads 0: no cleaning of healthy pumps, none blocked; an alarm for the meter; it clears"""
    r, s = Result("F6", F6.__doc__), Sim()
    to_level(s, 1.0, 17.0)
    rag0 = [int(s.v("S1P%d_RagTot" % p)) for p in (1, 2, 3)]
    s.inj(1, FlowZero=True)
    seen = set()
    s.watch.append(lambda s: seen.update(k for k, p, pr in alarms(s)))
    s.run(4 * 3600, warp=120)
    rag = [int(s.v("S1P%d_RagTot" % p)) - a for p, a in zip((1, 2, 3), rag0)]
    blk = [bool(s.v("S1P%d_Blocked" % p)) for p in (1, 2, 3)]
    r.check("meter 0 for 4 h at 17 l/s: cleaning cycles, blocked", [[0, 0, 0], [False] * 3], [rag, blk],
            sum(rag) == 0 and not any(blk))
    r.check("meter alarm", "fm among the alarms", sorted(seen), "fm" in seen)
    s.inj(1, FlowZero=False)
    s.run(1800, warp=60)
    a = [k for k, p, pr in alarms(s)]
    r.check("meter back 30 min: its alarm", "gone", a, "fm" not in a)
    return r.done(s)


def F7():
    """supply at the pumps lost, mains signal on: an alarm; when it is back: 60 s wait, then 30 s apart"""
    r, s = Result("F7", F7.__doc__), Sim()
    s.inj(1, LvlForce=1.9)
    s.run(900, until=lambda s: s.v("S1_NRun") == 3, warp=10)
    s.inj(1, PumpVLoss=True)
    s.run(60, warp=10)
    a = alarms(s)
    r.check("alarm after 60 s without supply at the pumps", "a priority 1 or 2 alarm", a, any(x[2] <= 2 for x in a))
    # the controller's run of the earlier build had a flow meter alarm here too: the 5 s rule (meter at 0 while the
    # pressure expects flow, pumps still reported running for a moment) raised the alarm then; now only a latch does
    r.check("no flow meter alarm for the supply loss", "no fm", [x[0] for x in a], all(x[0] != "fm" for x in a))
    s.run(240, warp=10)
    t0 = s.t
    old = {p: s.v("S1P%d_Running" % p) for p in (1, 2, 3)}
    st = []

    def f(s):
        for p in (1, 2, 3):
            x = s.v("S1P%d_Running" % p)
            if x and not old[p]:
                st.append(s.t - t0)
            old[p] = x
    s.watch.append(f)
    s.inj(1, PumpVLoss=False)
    s.run(300, warp=2)
    st.sort()
    r.check("starts after the supply is back, s", "3 starts, first >= 55, then >= 25 apart", st,
            len(st) == 3 and st[0] >= 55 and all(b - a >= 25 for a, b in zip(st, st[1:])))
    return r.done(s)


def F8():
    """on the generator with gen_max_pumps 1: pumps in Man count; a second pump is not started by hand"""
    r, s = Result("F8", F8.__doc__), Sim()
    s.inj(1, LvlForce=1.3, MainsFail=True)
    s.run(900, until=lambda s: s.v("S1_NRun") == 1, warp=10)
    s.run(5, warp=5)
    for p in (1, 2, 3):
        if not s.v("S1P%d_Running" % p):
            s.set(**{"S1P%d_OpMode" % p: 1, "S1P%d_OpSpd" % p: 100.0})
            s.run(2, warp=5)
            s.set(**{"S1P%d_OpStart" % p: True})
            s.run(10, warp=5)
    s.run(30, warp=5)
    g = [bool(s.v("S1P%d_Running" % p)) for p in (1, 2, 3)]
    r.check("pumps running on the generator after two starts by hand", "1", g, sum(g) == 1)
    # B: nothing running, Pump02 and Pump03 in Man, both started in one write (the same call); offline also one
    # call apart: the permissive must count commands, not running feedback, which comes two calls later
    for gap in ((0, 1) if OFFLINE else (0,)):
        s.set(S1P1_OpMode=0, S1P2_OpMode=0, S1P3_OpMode=0)
        s.run(120, until=lambda s: s.v("S1_NRun") == 0 and not any(s.v("S1P%d_Running" % p) for p in (1, 2, 3)),
              warp=5)
        s.run(30, warp=5)
        s.set(S1P2_OpMode=1, S1P3_OpMode=1, S1P2_OpSpd=100.0, S1P3_OpSpd=100.0)
        s.run(2, warp=1)
        if gap == 0:
            s.set(S1P2_OpStart=True, S1P3_OpStart=True)
        else:
            s.set(S1P2_OpStart=True)
            s.run(1, warp=1)
            s.set(S1P3_OpStart=True)
        s.run(30, warp=5)
        g = [bool(s.v("S1P%d_Running" % p)) for p in (1, 2, 3)]
        r.check("two hand starts %s on the generator for one pump" % ("in one call" if gap == 0 else "one call apart"),
                "1 running", g, sum(g) == 1)
    s.set(S1P1_OpMode=2, S1P2_OpMode=2, S1P3_OpMode=2)
    return r.done(s)


def F9():
    """the wire of the low float breaks at a normal level: a priority-1 alarm within 10 s"""
    r, s = Result("F9", F9.__doc__), Sim()
    s.inj(1, LvlForce=1.0)
    s.run(60, warp=10)
    t0 = s.t
    s.inj(1, LoFlBroken=True)
    t = s.run(60, until=lambda s: any(pr == 1 for k, p, pr in alarms(s)), warp=2)
    r.check("priority-1 alarm", "within 10 s", t and t - t0, t is not None and t - t0 <= 12)
    r.note("alarms: %s" % alarms(s))
    s.inj(1, LoFlBroken=False)
    return r.done(s)


def F10():
    """(a) a pump in Man at 100 % beside a VSD pump on level control, (b) a downstream hold beside the running fixed
    pump: no dry-run stop"""
    r, s = Result("F10", F10.__doc__), Sim()
    s.set(S1P3_OpMode=0, S1P1_OpMode=1, S1P1_OpSpd=100.0)
    to_level(s, 1.21, 17.0)
    s.run(60, until=lambda s: s.v("S1P2_Running"), warp=5)
    s.set(S1P1_OpStart=True)
    s.run(5, warp=5)
    s.inj(1, LvlForce=0.75)
    d0 = int(s.v("S1P2_DryCnt"))
    s.run(240, warp=5)
    g = [bool(s.v("S1P1_Running")), bool(s.v("S1P2_Running")), int(s.v("S1P2_DryCnt")) - d0]
    r.check("(a) P1 Man 100 %, P2 level control 240 s: P1, P2 running, P2 dry-run stops", [True, True, 0], g,
            g == [True, True, 0])
    if not OFFLINE:
        s.restore()
        s.inj(1, LvlForce=0.5)
        s.run(400, warp=10)
    else:
        s = Sim()
    s.set(S1P1_OpMode=0)
    to_level(s, 1.55, 34.0)
    t = s.run(900, until=lambda s: s.v("S1P2_Running") and s.v("S1P3_Running"), warp=10)
    s.run(10, warp=5)
    d0 = int(s.v("S1P2_DryCnt"))
    s.inj(2, LvlForce=2.3)                                     # station 2 in high level: its telemetry starts the hold
    s.run(240, until=lambda s: s.v("S1_Hold"), warp=10)
    s.run(60, warp=5)
    g = [t is not None, bool(s.v("S1_Hold")), bool(s.v("S1P3_Running")), int(s.v("S1P2_DryCnt")) - d0]
    r.check("(b) hold while P2 (VSD) and P3 (fixed) run: both ran, hold, P3 runs, P2 dry-run stops",
            [True, True, True, 0], g, g == [True, True, True, 0])
    s.inj(2, LvlForce=-1.0)
    return r.done(s)


def F11():
    """the speed feedback hangs during a cleaning: the cleaning is given up within 60 s, the pump is locked with a
    fault, another pump takes over"""
    r, s = Result("F11", F11.__doc__), Sim()
    s.inj(1, Rag1=1.0, RagSticky1=True)
    to_level(s, 1.19, 4.0)
    s.run(600, until=lambda s: s.v("S1P1_Running") and s.v("S1W_SpdFb1") > 99, warp=5)
    s.run(5, warp=5)
    s.inj(1, SpdStick1=True)
    c0 = counts(s)
    s.run(300, warp=10)
    g = [bool(s.v("S1P1_Busy")), int(s.v("S1P1_FaultCode"))]
    r.check("cleaning given up, fault code", "not busy, fault 13", g, not g[0] and g[1] == 13)
    d = [a - b for a, b in zip(counts(s), c0)]
    r.check("another pump started", "P2 or P3", d, d[1] + d[2] > 0)
    s.inj(1, SpdStick1=False, Rag1=0.0, RagSticky1=False)
    return r.done(s)


def F12():
    """a NaN in a signal or a set value: the program runs on, the set value keeps its last number, a signal NaN is
    refused as a bad value with an alarm and nothing downstream becomes NaN"""
    r, s = Result("F12", F12.__doc__), Sim()
    s.set(S1P2_OpMode=0, S1P3_OpMode=0)          # Pump01 (on its drive) runs: current, speed and pressure are read
    s.inj(1, LvlForce=1.4)
    t = s.run(600, until=lambda s: s.v("S1P1_Running"), warp=10)
    r.check("Pump01 runs", "within 600 s", t, t is not None)
    s.run(60, warp=10)
    names = page_reals(1)
    sig = {2: "flow meter", 3: "pressure", 4: "current Pump01", 5: "speed Pump01", 1: "transmitter"}
    for k, what in sig.items():
        s.inj(1, NanAt=k)
        bad = set()
        for _ in range(3):
            s.run(10, warp=5)
            bad.update(n for n, x in s.many(names).items() if nan(x))
        run = bool(s.v("S1P1_Running")) or k == 1     # a dead transmitter hands the pumps to the floats
        r.check("NaN in the %s for 30 s%s: NaN in any of %d page values of Station 1"
                % (what, "" if k == 1 else ", Pump01 running on", len(names)), ["none", True], [sorted(bad), run],
                not bad and run)
        s.inj(1, NanAt=0)
        s.run(30, warp=5)
    s.set(S1_OpReset=True)                       # the transmitter's NaN was a signal fault: latched, reset
    s.inj(1, LvlForce=-1.0)
    s.set(S1P2_OpMode=2, S1P3_OpMode=2)
    sets = ["S1_LStart1", "S1_LStop", "S1LIC_OpSp", "S1P1_OpSpd", "S1_PdHour", "S1_LHigh"]
    for n in sets:
        before = s.v(n)
        s.set(S1_TNanK=1, S1_TNanSet=gen.SETV(1).index(n) + 1)
        s.run(5, warp=5)
        x = s.v(n)
        r.check("NaN written into %s" % n, "keeps %s" % before, x, not nan(x) and abs(x - before) < 1e-4)
    s.run(3600, warp=60)
    g = {n: s.v(n) for n in ("S1_M3Tot", "S1_KwhDay", "S1_InDay", "S1_QInEst", "S1LT_Pv", "S1LIC_Out")}
    r.check("an hour later: totals and signals are numbers", "no NaN", g, not any(nan(x) for x in g.values()))
    r.check("an hour later: pumps available", 3, int(s.v("S1P1_Avail")) + int(s.v("S1P2_Avail")) + int(s.v("S1P3_Avail")),
            s.v("S1P1_Avail") and s.v("S1P2_Avail") and s.v("S1P3_Avail"))
    return r.done(s)


def F13():
    """a pump rests (no start allowed now): its place is not kept, a pump put to Auto takes it within the stagger"""
    r, s = Result("F13", F13.__doc__), Sim()
    s.set(S1P2_OpMode=0, S1P3_OpMode=0)
    s.inj(1, LvlForce=1.3)
    s.run(120, until=lambda s: s.v("S1P1_Running"), warp=5)
    s.run(150, warp=10)
    s.inj(1, LvlForce=0.5)
    s.run(20, until=lambda s: not s.v("S1P1_Running"), warp=5)
    s.run(5, warp=5)
    s.inj(1, LvlForce=1.3)
    s.run(20, warp=5)
    r.check("Pump01 rests, level 1.3 m", "not running", bool(s.v("S1P1_Running")), not s.v("S1P1_Running"))
    t0 = s.t
    s.set(S1P2_OpMode=2)
    t = s.run(40, until=lambda s: s.v("S1P2_Running"), warp=2)
    r.check("Pump02 set to Auto: runs", "within 15 s", t and t - t0, t is not None and t - t0 <= 15)
    return r.done(s)


def F14():
    """two pump-downs one after the other: each runs to the snore level"""
    r, s = Result("F14", F14.__doc__), Sim()
    s.set(S1P1_OpMode=0, S1P2_OpMode=0)
    to_level(s, 0.8, 2.0)
    s.run(5, warp=5)
    ends = []
    for i in range(2):
        n0 = int(s.v("S1_NPd"))
        s.set(S1_OpPdNow=True)
        s.run(300, until=lambda s: int(s.v("S1_NPd")) > n0 or s.v("S1_PdEnd") == 4 and s.v("S1_PdStep") == 0, warp=5)
        ends.append((int(s.v("S1_PdEnd")), round(s.v("S1_PdLvl"), 3)))
        s.inj(1, LvlForce=0.8)
        s.run(400, warp=10)
        s.inj(1, LvlForce=-1.0)
    r.check("two pump-downs: (end code, level)", "(1, 0.35 +- 0.03) twice", ends,
            all(e[0] == 1 and abs(e[1] - 0.35) <= 0.03 for e in ends))
    return r.done(s)


def F15():
    """a warm start of the controller during an overflow: the model clock goes on where it stood, the running
    overflow event is kept and logged with its true start and volume"""
    r, s = Result("F15", F15.__doc__), Sim()
    s.run(3600, warp=600)
    s.inj(1, InflowFix=80.0)
    t = s.run(3 * 3600, until=lambda s: s.v("S1_Ovf"), warp=30)
    r.check("overflow event running", "within 3 h", t, t is not None)
    s.run(300, warp=10)
    b = {"CLK": round(s.v("CLK")), "DAYNO": int(s.v("DAYNO")), "Ovf": bool(s.v("S1_Ovf")),
         "OvfVol": round(s.v("S1_OvfVol"), 1), "OvN": int(s.v("S1_OvN"))}
    if OFFLINE:
        lvl = s.v("S1W_Lvl")
        s.warmstart()
        s.set(S1W_LvlInit=lvl)
    else:
        s.warp(1)
        s.warmstart()
    s.inj(1, InflowFix=0.0)
    s.run(3, warp=1)
    a = {"CLK": round(s.v("CLK")), "DAYNO": int(s.v("DAYNO")), "Ovf": bool(s.v("S1_Ovf")),
         "OvfVol": round(s.v("S1_OvfVol"), 1), "OvN": int(s.v("S1_OvN"))}
    r.check("model clock after the warm start", "%d s of day %d (+- 120 s)" % (b["CLK"], b["DAYNO"]), a,
            a["DAYNO"] == b["DAYNO"] and abs(a["CLK"] - b["CLK"]) <= 120)
    r.check("overflow event after the warm start", "running, volume >= %.1f" % b["OvfVol"], a,
            a["Ovf"] and a["OvfVol"] >= b["OvfVol"] - 0.1)
    s.run(1800, warp=30)
    log = [int(s.v("S1_OvN")), round(s.v("S1_Ov1Start")), round(s.v("S1_Ov1Vol"), 1)]
    r.check("logged once, start before the warm start, volume", "count %d, start < %d, m3 >= %.1f"
            % (b["OvN"] + 1, b["CLK"], b["OvfVol"]), log,
            log[0] == b["OvN"] + 1 and log[1] < b["CLK"] and log[2] >= b["OvfVol"])
    return r.done(s)


def F16():
    """the flow meter stuck at 0 with a good status while the inflow is near one pump's capacity (the well does not
    fall): found from the pressure of the rising main"""
    r, s = Result("F16", F16.__doc__), Sim()
    to_level(s, 1.0, 30.0)
    s.run(600, warp=10)
    rag0 = [int(s.v("S1P%d_RagTot" % p)) for p in (1, 2, 3)]
    seen = set()
    s.watch.append(lambda s: seen.update(k for k, p, pr in alarms(s)))
    t0 = s.t
    s.inj(1, FlowZero=True)
    t = s.run(600, until=lambda s: not s.v("S1_FlowOk"), warp=10)
    r.check("meter at 0, inflow 30 l/s: not trusted", "within 120 s", None if t is None else t - t0,
            t is not None and t - t0 <= 120)
    s.run(1800, warp=60)
    rag = [int(s.v("S1P%d_RagTot" % p)) - a for p, a in zip((1, 2, 3), rag0)]
    r.check("meter alarm; no cleaning", ["fm", [0, 0, 0]], [sorted(seen), rag], "fm" in seen and sum(rag) == 0)
    r.check("level held, no transmitter fault", "LtFault FALSE, 0.5..1.6 m", [s.v("S1_LtFault"), s.v("S1W_Lvl")],
            not s.v("S1_LtFault") and 0.5 <= s.v("S1W_Lvl") <= 1.6)
    s.inj(1, FlowZero=False)
    s.run(1800, warp=60)
    a = [k for k, p, pr in alarms(s)]
    r.check("meter back 30 min: its alarm", "gone", a, "fm" not in a)
    return r.done(s)


def F17():
    """a valve on the rising main almost shut, then half shut (friction x 4), the meter healthy: the pressure must not
    blame the meter (the pump curve is the upper limit); with the main half shut a meter at 0 is still found"""
    r, s = Result("F17", F17.__doc__), Sim()
    # a transmitter fault latched by the test before (codes 2, 3, 4 latch until a reset) puts the station on its float
    # backup, and the meter is then never judged: F16 ends with code 2 when its meter comes back while the level is
    # held still (found on the controller, where the tests run on one program; offline/f16f17chain.py). Reset first.
    r.note("transmitter code at the start, before the reset: %d" % int(s.v("S1_LtCode")))
    s.set(S1_OpReset=True)
    s.run(2, warp=10)
    to_level(s, 1.3, 17.0)
    s.inj(1, MainK=5000.0)                      # a valve on the main almost shut: under 1 l/s, the pressure near the
    seen = set()                                # shut-off head; the main's friction alone would explain 40 l/s
    s.watch.append(lambda s: seen.update(k for k, p, pr in alarms(s)))
    s.run(600, until=lambda s: s.v("S1W_Lvl") > 2.0, warp=10)
    q = round(float(s.v("S1W_Flow")), 2)
    r.check("main almost shut 10 min (meter %.2f l/s, true): meter alarm" % q, "never", sorted(seen),
            "fm" not in seen)
    s.inj(1, MainK=4.0)
    to_level(s, 1.0, 17.0)
    seen.clear()
    seen = set()
    s.watch.append(lambda s: seen.update(k for k, p, pr in alarms(s)))
    s.run(2 * 3600, warp=60)
    r.check("main half shut 2 h, meter healthy: meter alarm", "never", sorted(seen), "fm" not in seen)
    r.check("meter trusted", True, s.v("S1_FlowOk"), bool(s.v("S1_FlowOk")))
    t0 = s.t
    s.inj(1, FlowZero=True)
    t = s.run(1200, until=lambda s: not s.v("S1_FlowOk") and s.v("S1_NRun") > 0, warp=10)
    r.check("then the meter at 0: not trusted", "within 20 min", None if t is None else t - t0, t is not None)
    s.inj(1, FlowZero=False, MainK=0.0)
    return r.done(s)


def F18():
    """a steady overflow (level at the weir, all pumps at full speed), then a pump trips: no 'transmitter frozen'"""
    r, s = Result("F18", F18.__doc__), Sim()
    s.inj(1, InflowFix=80.0)
    t = s.run(3 * 3600, until=lambda s: s.v("S1_Ovf"), warp=30)
    r.check("overflow, level at the weir", "within 3 h", t, t is not None)
    s.run(900, warp=30)
    s.inj(1, Trip2=True)
    codes = set()
    s.watch.append(lambda s: codes.add(int(s.v("S1_LtCode"))))
    s.run(3600, warp=30)
    r.check("Pump02 tripped in the overflow, 1 h: transmitter fault codes", "none (0 only)", sorted(codes),
            codes <= {0})
    s.inj(1, Trip2=False, InflowFix=0.0)
    return r.done(s)


def rows(s):
    """the page's alarm rows: [(station, pump, kind, unacknowledged, active, hh, mm)]"""
    out = []
    for i in range(1, 9):
        if int(s.v("SL%dN" % i)):
            out.append((int(s.v("SL%dS" % i)), int(s.v("SL%dP" % i)), KIND[int(s.v("SL%dK" % i)) - 1],
                        bool(s.v("SL%dU" % i)), bool(s.v("SL%dA" % i)), int(s.v("SL%dH" % i)), int(s.v("SL%dM" % i))))
    return out


def F19():
    """alarms still on over a warm start keep their time and their acknowledgement; they are not cleared and raised
    again as new (the telemetry link's alarm, 180 s delay, and the transmitter's)"""
    r, s = Result("F19", F19.__doc__), Sim()
    s.set(S1_LINK=False)
    s.inj(1, LtLow=True)
    t = s.run(900, until=lambda s: {"com", "lt"} <= {x[2] for x in rows(s) if x[0] == 1}, warp=10)
    r.check("link and transmitter alarms on", "within 900 s", t, t is not None)
    s.set(ACK_ALL=True)
    s.run(30, warp=10)
    b = sorted(x for x in rows(s) if x[0] == 1 and x[2] in ("com", "lt"))
    r.check("acknowledged", "both rows not unacknowledged", b, len(b) == 2 and not any(x[3] for x in b))
    if OFFLINE:
        lvl = s.v("S1W_Lvl")
        s.warmstart()
        s.set(S1W_LvlInit=lvl)
    else:
        s.warp(1)
        s.warmstart()
    s.set(S1_LINK=False)                        # the outside conditions persist: the link is still down, the
    s.inj(1, LtLow=True)                        # transmitter still dead (page and model switches start again)
    bad = []

    def f(s):
        a = sorted(x for x in rows(s) if x[0] == 1 and x[2] in ("com", "lt"))
        if a != b:
            bad.append((s.t, a))
    s.watch.append(f)
    s.run(400, warp=5)
    r.check("400 s after the warm start: the same two rows (time, acknowledged, active) at every poll", b,
            bad[:3], not bad)
    s.set(S1_LINK=True)
    s.inj(1, LtLow=False)
    return r.done(s)


def F20():
    """a dead transmitter and an almost shut main together: the flow meter is not blamed from the pressure"""
    r, s = Result("F20", F20.__doc__), Sim()
    to_level(s, 1.3, 17.0)
    s.inj(1, LtLow=True, MainK=5000.0)
    seen = set()
    s.watch.append(lambda s: seen.update(k for k, p, pr in alarms(s)))
    s.run(900, warp=10)
    r.check("transmitter dead, main almost shut, 15 min: transmitter alarm, no meter alarm", ["lt", "no fm"],
            sorted(seen), "lt" in seen and "fm" not in seen)
    r.check("meter trusted", True, s.v("S1_FlowOk"), bool(s.v("S1_FlowOk")))
    s.inj(1, LtLow=False, MainK=0.0)
    s.set(S1_OpReset=True)
    # B: the transmitter dies at 2.0 m and holds it; the true level is then 0.6 m, Pump01 runs by hand into the almost
    # shut main. The pump curves at a head worked out from the held 2.0 m would expect about 15 l/s: the meter would be
    # blamed without the level-bad gate
    s.set(S1P2_OpMode=0, S1P3_OpMode=0)
    s.inj(1, LvlForce=2.0)
    s.run(120, warp=10)
    s.inj(1, LtLow=True)
    s.run(30, warp=5)
    s.inj(1, LvlForce=0.6, MainK=5000.0)
    s.set(S1P1_OpMode=1, S1P1_OpSpd=100.0)
    s.run(int(s.v("S1P1_MinRest")) + 30, warp=10)     # Pump01's minimum rest after the float backup's run
    s.run(900, until=lambda s: s.v("S1P1_DryWait") <= 0.0 and s.v("S1P1_RestWait") <= 0.0, warp=10)   # and a dry-run
    s.run(2, warp=1)                                 # stop of the backup's pump when the held level dropped to 0.6 m
    seen.clear()
    ran, distrust = [0], [0]

    def look(s):
        if s.v("S1P1_Running"):
            ran[0] += 1
            if not s.v("S1_FlowOk"):
                distrust[0] += 1
    s.watch.append(look)
    s.set(S1P1_OpStart=True)
    s.run(120, warp=1)                           # one call per poll: the 5 s rule is seen (the pump trips dry after 10 s)
    s.watch.remove(look)
    r.check("held 2.0 m, true 0.6 m, Pump01 by hand into the almost shut main: polls while it ran, polls of them "
            "the meter not trusted, meter alarm", ["> 5", 0, "no fm"], [ran[0], distrust[0], sorted(seen)],
            ran[0] > 5 and distrust[0] == 0 and "fm" not in seen)
    s.inj(1, LtLow=False, MainK=0.0, LvlForce=-1.0)
    s.set(S1P1_OpMode=2, S1P2_OpMode=2, S1P3_OpMode=2, S1_OpReset=True)
    return r.done(s)


def F21():
    """NaN, +infinity, -infinity and 3E38 written into every REAL parameter of Station 1 in turn (a field bus or OPC
    UA client can, REST and the page cannot): each keeps its last number in the same call, the program runs on and no
    page value of the station becomes no number; then one into a retained set value right before a warm start"""
    r, s = Result("F21", F21.__doc__), Sim()
    if os.environ.get("PUMPSTN_RUNNOTE"):
        r.note(os.environ["PUMPSTN_RUNNOTE"])
    s.run(120, warp=10)
    names, kinds = gen.SETV(1), {1: "NaN", 2: "+inf", 3: "-inf", 4: "3E38"}
    bad, t0 = [], s.t
    for i, n in enumerate(names, 1):
        for k, what in kinds.items():
            # an in-out that follows in Auto (a pump's OpSpd follows its Auto speed, a PID's OpOut its output) moves
            # by itself: its own drift in the 2 s before the write is allowed twice; a parameter that stands has
            # drift 0 and the strict check (first run on PUMPSTN_225537 failed on S1P1_OpSpd following 84.50 -> 84.00
            # in Auto: results/failed/F21-PUMPSTN_225537.json)
            b0 = s.v(n)
            s.run(2, warp=1)
            before = s.v(n)
            drift = 0.0 if notnum(b0) or notnum(before) else abs(before - b0)
            s.set(S1_TNanK=k, S1_TNanSet=i)
            s.run(2, warp=1)
            x = s.v(n)
            if notnum(x) or abs(x - before) > 2.0 * drift + 1e-4 * max(1.0, abs(before)):
                bad.append([n, what, before, x])
    r.check("%d parameters x 4: each kept its number" % len(names), "none changed", bad[:8], not bad)
    r.check("the program ran on (model time)", "> %d s" % (4 * 4 * len(names) - 1), s.t - t0,
            s.t - t0 >= 4 * 4 * len(names) - 1)
    s.run(60, warp=10)
    pv = {n: x for n, x in s.many(page_reals(1)).items() if notnum(x)}
    r.check("then 60 s: page values of Station 1 that are no number", "none", sorted(pv), not pv)
    before = s.v("S1_LStart1")
    s.set(S1_TNanK=1, S1_TNanSet=names.index("S1_LStart1") + 1)
    s.run(1, warp=1)
    s.warmstart()
    s.run(30, warp=5)
    x = s.v("S1_LStart1")
    r.check("NaN into the retained LStart1, then a warm start: runs, LStart1", before, x,
            not notnum(x) and abs(x - before) < 1e-4)
    return r.done(s)


TESTS = ["F%d" % i for i in range(1, 22)]
if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args or args == ["list"]:
        for n in TESTS:
            print(n, globals()[n].__doc__.split("\n")[0])
        sys.exit(0)
    bad = 0
    for n in args:
        try:
            if not globals()[n]():
                bad += 1
        finally:
            if not OFFLINE:                                    # leave the plant as tests.py does
                x = Rest.__new__(Rest)
                import tests
                x.tests = tests
                x.restore()
    sys.exit(1 if bad else 0)
