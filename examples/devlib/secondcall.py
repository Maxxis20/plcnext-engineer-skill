#!/usr/bin/env python3
"""The first steps after a start, and a step that would be negative: rows of the true time (TS 0, the default),
offline on the blocks of src/ (the ST runner of the pump station). Each expectation is the plain law of the true time,
written down by hand below, not taken from the port (commonport.py): a reference of the same version cannot show a
fault it shares with the blocks.

  K1  LibPid, a 0.1 s task, the first 20 calls: the step counted (zCyc) is 0 in the first call (no time measured yet),
      then 0.1 s in every call; ParLim never
  K2  the same in a 0.06 s task (just above the 50 ms below which no step is a pause), a 0.5 s task, a 1 s task and a
      2 s task: 0, then the task's step in every call, but the second call counts 1 s at most (a 2 s task: 0, 1, then
      2 s from the third call on); until 2.1.0 the second call counted the true time up to 30 s
  K3  the second call long after the first (5 s, 40 s), in a block that has measured no step yet: it counts 1 s (the
      true time, at most 1 s, as the CODESYS, TwinCAT and TIA builds: with no step measured the block cannot tell a
      slow task from a late call); until 2.1.0 the true time, at most 30 s
  K8  the same for every time of the blocks: the second call 5 s or 30 s after the first (then a 0.1 s task): every
      one of the seven blocks counts at most 1 s in it (zCyc); LibTotal at a flow of 10 units/s adds at most 10 units
      in it; the run hours of LibMotor and LibMotorVsd (running, feedback on) add at most 1 s; a delay of LibAnalog
      (LimH 80, DlyHL 5 s, the value at 90 % from the first call on) takes at most 1 s from the second call: H comes
      no earlier than 4 s of calls after it (0.1 s task) and no later than 4.2 s. GUARD, passes on every build:
      LibAnalog's filter (FiltT 2 s, 20 -> 80 % at the second call) does not use the step of the second call: the
      first calls after a start show the signal as it is, so Pv is the same as with that call counted 1 s
  K4  LibMotor, AutoCmd from the first call, no feedback, FbTime 1.0 s, a 0.1 s and a 0.5 s task: the feedback fault
      comes no earlier than FbTime and no later than FbTime plus one step after the command (the block counts from
      the cycle after the edge; that is 1.1 s in the 0.1 s task and 1.5 s in the 0.5 s task, the time of the published
      1.x block with TS = the task, by the same count from the command; a reader's 1.2 s was its own count); ParLim never (FbLoss 0.5 s in the 0.1 s task, FbLoss 1.0 s in the 0.5 s task)
  K6  a pause counts the usual step, at least 1 s, but never more than the true time (a delay may be late after a
      pause, never early): a 0.1 s task, a pause of 0.4 s counts 0.4 s, a pause of 5 s counts 1 s; a 2 s task, a pause
      of 9 s counts 2 s; LibMotor in a 0.1 s task, AutoCmd, 0.3 s later a pause of 0.4 s, FbTime 1.0 s: the feedback
      fault comes no earlier than 1.0 s of true time after the command
  K7  run hours (LibMotor, LibMotorVsd, running in Auto with its feedback): 100 calls in a 1 s, a 2 s and a 5 s task,
      after the second call (that one counts 1 s at most, K3), add the true run time, 100, 200 and 500 s, within one second (whole seconds are paid, a remainder below one
      second waits); a 2 s task with one call 9 s after the one before: that pause call adds 2 s (the pause rule:
      MIN(true time, MAX(usual step, 1 s))), exactly (whole steps leave no remainder)
  K5  both copies of the time of the last call (zCEtOld, zCEtOl2) written 10 days ahead in one call:
      a step is never negative: LibPid in Auto (Kp 2, Ti 60, steady) counts no negative step and its output moves no
      more than in one usual call; LibTotal at a steady flow of 10 units/s: Total and TotalDay never go down and
      grow by no more than 30 s of flow in that call (the longest step a call may count)

    python3 secondcall.py [src folder]        exit 0 when all pass; prints every row with what it got
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "pumpstn", "offline"))
import stsim  # noqa: E402

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "src")
fails = []
EPS = 1e-4                                  # REAL of a step: 0.1 s is 0.100000001


def check(name, ok, got=""):
    print("  %s %s %s" % ("ok  " if ok else "FAIL", name, got))
    if not ok:
        fails.append(name)


def steps_of(p, steps_ms, read="zCyc"):
    """call the block once per given step (ms of real time before the call; the first call at once), read after each"""
    zc, par = [], []
    for i, ms in enumerate(steps_ms):
        stsim.NOW_MS += ms
        p.run()
        zc.append(round(float(getattr(p, read.lower())), 6))
        par.append(bool(p.v("ParLim")))
    return zc, par


def pid(**kw):
    p = stsim.load(SRC, "LibPid")
    p.set(Kp=2.0, Ti=60.0, Td=0.0, Dir=True, PvLo=0.0, PvHi=100.0, SpLo=0.0, SpHi=100.0, SpRate=0.0,
          OutLo=0.0, OutHi=100.0, OpSp=50.0, OpMode=2, OpOut=50.0, Pv=50.0, BadAct=0)
    p.set(**kw)
    return p


def q1_q2():
    for task in (0.1, 0.06, 0.5, 1.0, 2.0):
        ms = int(round(task * 1000))
        p = pid()
        zc, par = steps_of(p, [0] + [ms] * 19)
        want = [0.0, min(task, 1.0)] + [task] * 18       # the second call: 1 s at most
        ok = all(abs(a - b) < EPS for a, b in zip(zc, want))
        check("K%s LibPid %g s task: zCyc 0, %g, then %g in every call" % ("1" if task == 0.1 else "2", task,
                                                                         min(task, 1.0), task),
              ok, "got %s" % zc[:6])
        check("K%s LibPid %g s task: ParLim never" % ("1" if task == 0.1 else "2", task), not any(par),
              "got %s" % [int(x) for x in par[:6]])


def q3():
    for late, want in ((5000, 1.0), (40000, 1.0)):
        p = pid()
        zc, _ = steps_of(p, [0, late, 100, 100])
        check("K3 LibPid second call %g s after the first: counts %g s" % (late / 1000.0, want),
              abs(zc[1] - want) < EPS, "got %s" % zc)


def q8():
    blocks = ("LibAnalog", "LibMotor", "LibMotorVsd", "LibPid", "LibTotal", "LibValve", "LibValvePos")
    for late in (5000, 30000):
        for blk in blocks:
            b = pid() if blk == "LibPid" else stsim.load(SRC, blk)
            zc, _ = steps_of(b, [0, late])
            check("K8 %s second call %g s after the first: counts at most 1 s" % (blk, late / 1000.0),
                  zc[1] <= 1.0 + EPS, "got %s" % zc)
        t = stsim.load(SRC, "LibTotal")
        t.set(Flow=10.0)
        steps_of(t, [0])
        a0 = t.v("Total")
        steps_of(t, [late])
        check("K8 LibTotal flow 10/s, second call %g s after the first: adds at most 10 units" % (late / 1000.0),
              t.v("Total") - a0 <= 10.0 + 1e-3, "got %.2f" % (t.v("Total") - a0))
        for blk in ("LibMotor", "LibMotorVsd"):
            m = stsim.load(SRC, blk)
            m.set(OvlOk=True, OpMode=2, AutoCmd=True, RunFb=True, MaxStarts=0)
            steps_of(m, [0])
            h0 = m.v("RunHrs")
            steps_of(m, [late])
            got = (m.v("RunHrs") - h0) * 3600.0
            check("K8 %s running, second call %g s after the first: run hours add at most 1 s" % (blk, late / 1000.0),
                  got <= 1.0 + 1e-3, "got %.2f s" % got)
        a = stsim.load(SRC, "LibAnalog")
        a.set(Raw=18.4, LimH=80.0, LimHH=95.0, DlyHL=5.0)   # 90 % of 4..20 mA from the first call on
        steps_of(a, [0, late])
        t, h_t = 0, None
        for i in range(80):
            stsim.NOW_MS += 100
            t += 100
            a.run()
            if h_t is None and a.v("H"):
                h_t = t / 1000.0
        check("K8 LibAnalog DlyHL 5 s, above LimH from the first call, second call %g s late: H 4.0..4.2 s after it"
              % (late / 1000.0), h_t is not None and 4.0 - 1e-6 <= h_t <= 4.2 + 1e-6, "got %s s" % h_t)
        pv = []
        for form in ("as built", "1 s"):
            a = stsim.load(SRC, "LibAnalog")
            a.set(Raw=7.2, FiltT=2.0)
            steps_of(a, [0])
            a.set(Raw=16.8)
            if form == "1 s":                             # the time of the last call 1 s before the second call
                et = getattr(a, "zcet") + late - 1000
                setattr(a, "zcetold", et)
                setattr(a, "zcetol2", et)
            steps_of(a, [late] + [100] * 10)
            pv.append(round(a.v("Pv"), 4))
        check("K8 GUARD LibAnalog FiltT 2, 20 -> 80 %% at the second call %g s late: Pv as with that call counted 1 s"
              % (late / 1000.0), pv[0] == pv[1], "got %s / %s" % tuple(pv))


def q4():
    for task_ms, fbloss in ((100, 0.5), (500, 1.0)):
        p = stsim.load(SRC, "LibMotor")
        p.set(OvlOk=True, OpMode=2, AutoCmd=True, RunFb=False, FbTime=1.0, FbLoss=fbloss, MaxStarts=0)
        t, fault_t, par = 0, None, []
        for i in range(40):
            stsim.NOW_MS += 0 if i == 0 else task_ms
            t += 0 if i == 0 else task_ms
            p.run()
            par.append(bool(p.v("ParLim")))
            if fault_t is None and p.v("Fault"):
                fault_t = t / 1000.0
        hi = 1.0 + task_ms / 1000.0
        check("K4 LibMotor %g s task, FbTime 1.0: fault %g..%g s after the command" % (task_ms / 1000.0, 1.0, hi),
              fault_t is not None and 1.0 - 1e-6 <= fault_t <= hi + 1e-6, "got %s s" % fault_t)
        check("K4 LibMotor %g s task, FbLoss %g: ParLim never" % (task_ms / 1000.0, fbloss), not any(par),
              "got ParLim in calls %s" % [i + 1 for i, x in enumerate(par) if x])


def ahead(p):
    """both copies of the time of the last call 10 days ahead of the block's timer"""
    et = getattr(p, "zcet")
    setattr(p, "zcetold", et + 864000000)
    setattr(p, "zcetol2", et + 864000000)


def q6():
    for task, pause, want in ((100, 400, 0.4), (100, 5000, 1.0), (2000, 9000, 2.0)):
        p = pid()
        zc, _ = steps_of(p, [0] + [task] * 10 + [pause, task])
        check("K6 LibPid %g s task, a pause of %g s counts %g s" % (task / 1000.0, pause / 1000.0, want),
              abs(zc[11] - want) < EPS, "got %s" % zc[10:13])
    p = stsim.load(SRC, "LibMotor")
    p.set(OvlOk=True, OpMode=2, AutoCmd=False, RunFb=False, FbTime=1.0, FbLoss=1.0, MaxStarts=0)
    steps_of(p, [0] + [100] * 20)
    p.set(AutoCmd=True)
    t, fault_t = 0, None
    for ms in [100, 100, 100, 100, 400] + [100] * 20:   # the command, 0.3 s later a pause of 0.4 s
        stsim.NOW_MS += ms
        p.run()
        if fault_t is None and p.v("Fault"):
            fault_t = t / 1000.0
        t += ms
    check("K6 LibMotor 0.1 s task, a pause of 0.4 s 0.3 s after the command, FbTime 1.0: fault not before 1.0 s",
          fault_t is not None and fault_t >= 1.0 - 1e-6, "got %s s" % fault_t)


def q5():
    p = pid(Pv=48.0)
    steps_of(p, [0] + [100] * 50)
    o0 = p.v("Out")
    stsim.NOW_MS += 100
    p.run()
    usual = abs(p.v("Out") - o0)
    o1 = p.v("Out")
    ahead(p)
    zc, _ = steps_of(p, [100])
    o2 = p.v("Out")
    check("K5 LibPid both copies ahead: the step is not negative", zc[0] >= 0.0, "got zCyc %s" % zc[0])
    check("K5 LibPid both copies ahead: Out moves no more than in one usual call (%.4f)" % usual,
          math.isfinite(o2) and abs(o2 - o1) <= usual + 1e-3, "got %.4f -> %.4f" % (o1, o2))
    zc, _ = steps_of(p, [100] * 5)
    check("K5 LibPid after it: 0.1 s per call again", all(abs(a - 0.1) < EPS for a in zc), "got %s" % zc)

    t = stsim.load(SRC, "LibTotal")
    t.set(Flow=10.0)                           # Run: TRUE by default
    steps_of(t, [0] + [100] * 50)
    a0, d0 = t.v("Total"), t.v("TotalDay")
    ahead(t)
    steps_of(t, [100])
    a1, d1 = t.v("Total"), t.v("TotalDay")
    for name, x0, x1 in (("Total", a0, a1), ("TotalDay", d0, d1)):
        check("K5 LibTotal both copies ahead: %s does not go down and grows at most 300 units" % name,
              math.isfinite(x1) and x0 - 1e-3 <= x1 <= x0 + 300.0 + 1e-3, "got %.3f -> %.3f" % (x0, x1))


def q7():
    for blk in ("LibMotor", "LibMotorVsd"):
        for task in (1000, 2000, 5000):
            m = stsim.load(SRC, blk)
            m.set(OvlOk=True, OpMode=2, AutoCmd=True, RunFb=True, MaxStarts=0)
            steps_of(m, [0, task])                 # the first and the second call: the second counts 1 s at most
            h0 = m.v("RunHrs")
            steps_of(m, [task] * 100)
            got = (m.v("RunHrs") - h0) * 3600.0
            want = 100 * task / 1000.0
            check("K7 %s %g s task, 100 calls running: run hours add %g s" % (blk, task / 1000.0, want),
                  abs(got - want) <= 1.0 + 1e-3, "got %.1f s" % got)
        m = stsim.load(SRC, blk)
        m.set(OvlOk=True, OpMode=2, AutoCmd=True, RunFb=True, MaxStarts=0)
        steps_of(m, [0] + [2000] * 20)
        h0 = m.v("RunHrs")
        steps_of(m, [9000])
        got = (m.v("RunHrs") - h0) * 3600.0
        check("K7 %s 2 s task, one call 9 s late: the pause call adds 2 s" % blk, abs(got - 2.0) <= 0.01,
              "got %.1f s" % got)


if __name__ == "__main__":
    sys.path.insert(0, HERE)
    from tests import srcid
    print("made from: sources %s, blocks %s (%s)" % (srcid(SRC), srcid(SRC, "Lib"), os.path.relpath(SRC, HERE)))
    print("secondcall.py on %s" % os.path.relpath(SRC, HERE))
    q1_q2()
    q3()
    q4()
    q6()
    q7()
    q8()
    q5()
    print("%d failed" % len(fails))
    sys.exit(1 if fails else 0)
