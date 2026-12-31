#!/usr/bin/env python3
"""A fan fault stops BOTH fans at the device, beside the step chain, also when the chain is held.
Offline, the air handling unit's MAIN (confroom or ahu01) in the program's own ST. Before, the other fan stopped only
through the chain: the step-6 supervision (5 s), SQ_ALARM, step 7; in the start steps after the step's TMAX (20 to
120 s); and one client write (SUP_T := -1E9, or SQ_STEP := 4) held the chain and the other fan ran on for good.

Cases: a fault of each fan in each step it runs in; the same in run with the chain held in four ways (SUP_T := 0
every 1 s, a value in range: the supervision never expires; SUP_T := -1E9 once; SQ_STEP := 4 once and every 1 s);
SUP_T := -1E9 with a fan fault still raises SQ_ALARM (the lower bound); a write into SQ_STEP without a fault does
not reach the chain (step 6 in the next call); controls: the stop command and a trip still stop both. Pass: the other fan's command off within 0.3 s (3 calls) of the
faulted fan's FAULT, and still off at the end (150 s). Every case but the three controls must FAIL on the sources
before (the published version 5a46fc4: git REV or a folder BEFORE; record checks/fancheck-before.txt).

    python3 fancheck.py [src folder]          (default: this example's src; ../ahu01/src for the plain unit)
    python3 fancheck.py old [confroom|ahu01]     the same cases on the published version before (REV=<commit> or BEFORE=<examples folder>)"""
import os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "pumpstn", "offline"))
import stsim

TS = 0.1
STEPS = {2: "extract fan", 3: "supply fan", 4: "pressure up", 5: "pre-heat", 6: "run"}


def published(ex, names=None):
    """the src folder of the example `ex` as PUBLISHED before this version: BEFORE=<an examples folder of that version>
    (e.g. unpacked from the public repository), else git REV (default 5a46fc4, the public commit before this version)
    in the repository this file is in, the path taken relative to its top (works in the public repository)"""
    b = os.environ.get("BEFORE")
    if b:
        return os.path.join(b, ex, "src"), os.environ.get("BEFORE_NAME", "the version before")
    rev = os.environ.get("REV", "5a46fc4")
    top = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=HERE, text=True).strip()
    rel = os.path.relpath(os.path.join(HERE, "..", ex, "src"), top)
    d = tempfile.mkdtemp(prefix="before-")
    tar = subprocess.run(["git", "archive", rev, rel], cwd=top, capture_output=True)
    if tar.returncode:
        raise SystemExit("the version before (%s:%s) is not in this repository: set REV=<commit> or BEFORE=<folder>"
                         % (rev, rel))
    subprocess.run(["tar", "-x", "-C", d], input=tar.stdout, check=True)
    return os.path.join(d, rel), rev


def source():
    if len(sys.argv) > 1 and sys.argv[1] == "old":
        ex = sys.argv[2] if len(sys.argv) > 2 else "confroom"
        src, name = published(ex)
        return src, "%s at %s" % (ex, name)
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "src")
    return src, src


class Ladder:
    """the ladder sheet (src/<POU>/Code.ld.py, scripts/pxld.py) as ST for the offline runner: rungs in order, a
    series is AND, a parallel OR, /X a closed contact, S: / R: set and reset coils"""
    OPS = {"LE": "<=", "GE": ">=", "LT": "<", "GT": ">", "EQ": "=", "NE": "<>"}

    def __init__(self):
        self.st = []

    def network(self, title):
        self.st.append("(* %s *)" % title)

    def fn(self, name, a, b):
        return "(%s %s %s)" % (a, self.OPS[name], b)

    def term(self, x):
        if isinstance(x, list):
            return "(" + " AND ".join(self.term(y) for y in x) + ")"
        if isinstance(x, tuple):
            return x[1]
        if x.startswith("/"):
            return "(NOT %s)" % x[1:]
        return x

    def par(self, *items):
        return ("par", "(" + " OR ".join(self.term(y) for y in items) + ")")

    def out(self, var, expr):
        self.st.append("%s := %s;" % (var, expr))

    def rung(self, *contacts, coils=()):
        e = " AND ".join(self.term(c) for c in contacts)
        for c in coils:
            if c.startswith("S:"):
                self.st.append("IF %s THEN %s := TRUE; END_IF;" % (e, c[2:]))
            elif c.startswith("R:"):
                self.st.append("IF %s THEN %s := FALSE; END_IF;" % (e, c[2:]))
            else:
                self.st.append("%s := %s;" % (c, e))


def with_ladder(src):
    """a copy of src with every ladder POU also as Code.st"""
    import runpy, shutil
    d = tempfile.mkdtemp(prefix="fancheck-st-")
    dst = os.path.join(d, "src")
    shutil.copytree(src, dst)
    import re
    keep, todo = set(), ["MAIN"]                       # only MAIN and the types it uses (FLOOR reads RTC: not here)
    while todo:
        n = todo.pop()
        if n in keep or not os.path.isdir(os.path.join(dst, n)):
            continue
        keep.add(n)
        v = open(os.path.join(dst, n, "Variables.var")).read()
        todo += [t for t in re.findall(r":\s*(\w+)\s*;", v) if os.path.isdir(os.path.join(dst, t))]
    for n in os.listdir(dst):
        if n not in keep:
            shutil.rmtree(os.path.join(dst, n))
    c = os.path.join(dst, "MAIN", "Code.st")           # the controller clock as two plain numbers (hour 10)
    t = open(c).read().replace("RTC.HOURS", "RTC_HOURS").replace("RTC.MINUTES", "RTC_MINUTES")
    open(c, "w").write(t)
    v = os.path.join(dst, "MAIN", "Variables.var")
    t = open(v).read()
    open(v, "w").write(t.replace("    RTC : RTC_TYPE;", "    RTC_HOURS : INT := 10;\n    RTC_MINUTES : INT;", 1))
    for n in os.listdir(dst):
        ld = os.path.join(dst, n, "Code.ld.py")
        if os.path.exists(ld) and not os.path.exists(os.path.join(dst, n, "Code.st")):
            lad = Ladder()
            runpy.run_path(ld)["code"](lad)
            open(os.path.join(dst, n, "Code.st"), "w").write("\n".join(lad.st) + "\n")
    return dst


SRC, LABEL = source()
SRC = with_ladder(SRC)


def to_step(step, extra):
    p = stsim.load(SRC, "MAIN")
    p.set(AOM=1, TOUT=5.0)
    p.run()
    k = 1
    while p.v("SQ_STEP") != step and k < 20000:
        p.run()
        k += 1
    assert p.v("SQ_STEP") == step, "step %d not reached" % step
    for _ in range(int(extra / TS)):
        p.run()
    return p


def case(fan, step=6, write=None, every=None, stop_at=None, trip=None, secs=150.0):
    """fault of `fan`; returns (s from the faulted fan's FAULT to the other fan's command off, other fan command at
    the end, SQ_ALARM seen, last step)"""
    other = "EF" if fan == "SF" else "SF"
    p = to_step(step, 1.0 if step != 6 else 600.0)
    p.set(**{"INJ_" + fan: True})
    t_flt = t_off = None
    alarm = False
    nxt = write[0] if write else None
    for k in range(int(secs / TS)):
        t = k * TS
        if nxt is not None and t >= nxt - 1e-9:
            p.set(**write[1])
            nxt = (nxt + every) if every else None
        if stop_at is not None and abs(t - stop_at) < TS / 2:
            p.set(AOM=0)
        if trip is not None and abs(t - trip[0]) < TS / 2:
            p.set(**{trip[1]: True})
        p.run()
        if t_flt is None and p.v(fan + "_FLT"):
            t_flt = t + TS
        if t_flt is not None and t_off is None and not p.v(other + "_CMD"):
            t_off = t + TS
        alarm = alarm or bool(p.v("SQ_ALARM"))
    dt = None if (t_flt is None or t_off is None) else round(t_off - t_flt, 1)
    return dt, bool(p.v(other + "_CMD")), alarm, p.v("SQ_STEP")


RES = []


def check(label, ok, got):
    RES.append(ok)
    print("%s %s: %s" % ("ok  " if ok else "FAIL", label, got), flush=True)


def stops(label, r):
    dt, on, alarm, step = r
    check(label + ": other fan command off within 0.3 s, still off at the end", dt is not None and dt <= 0.3
          and not on, "off after %s s, on at the end %s, SQ_ALARM %s, step %s" % (dt, on, alarm, step))


print("sources:", LABEL)
for fan, steps in (("EF", (2, 3, 4, 5, 6)), ("SF", (3, 4, 5, 6))):
    for st in steps:
        stops("%s fault in step %d (%s)" % (fan, st, STEPS[st]), case(fan, st))
for fan in ("SF", "EF"):
    stops("%s fault in run, chain held: SUP_T := 0 every 1 s" % fan, case(fan, write=(1.0, {"SUP_T": 0.0}), every=1.0))
stops("SF fault in run, SUP_T := -1E9 once at 16 s (after the fault, before the alarm)", case("SF", write=(16.0, {"SUP_T": -1.0e9})))
stops("SF fault in run, SQ_STEP := 4 once at 16 s", case("SF", write=(16.0, {"SQ_STEP": 4})))
stops("SF fault in run, SQ_STEP := 4 every 1 s", case("SF", write=(1.0, {"SQ_STEP": 4}), every=1.0))
r = case("SF", write=(16.0, {"SUP_T": -1.0e9}))
check("SF fault, SUP_T := -1E9 once at 16 s: SQ_ALARM still raised (the lower bound)", r[2], "SQ_ALARM %s" % r[2])
r = case("SF", write=(1.0, {"SUP_T": 0.0}), every=1.0, stop_at=20.0, secs=80.0)
check("control: chain held, stop command at 20 s: other fan off", not r[1], "on at the end %s" % r[1])
r = case("SF", write=(1.0, {"SUP_T": 0.0}), every=1.0, trip=(20.0, "INJ_FREEZE"), secs=60.0)
check("control: chain held, freeze at 20 s: other fan off", not r[1], "on at the end %s" % r[1])
p = to_step(6, 600.0)
p.set(SQ_STEP=4)
p.run()
first = p.v("SQ_STEP")
for _ in range(600):
    p.run()
check("SQ_STEP := 4 in run without a fault: step 6 in the next call and 60 s later, no alarm, both fans on",
      first == 6 and p.v("SQ_STEP") == 6 and not p.v("SQ_ALARM") and p.v("SF_CMD") and p.v("EF_CMD"),
      "step %s then %s, SQ_ALARM %s, SF_CMD %s, EF_CMD %s" % (first, p.v("SQ_STEP"), p.v("SQ_ALARM"), p.v("SF_CMD"), p.v("EF_CMD")))
print("fancheck: %d of %d passed" % (sum(RES), len(RES)))
sys.exit(0 if all(RES) else 1)
