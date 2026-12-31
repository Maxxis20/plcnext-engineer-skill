"""Library lessons of the device library reader, run on the blocks of any example (default: this one's src):

  M3  motors: StartWin 5E6 s (above the 1E6 "no start yet" mark of the start history): a first start is taken
      (before: inhibited for ever), ParLim shows the window is worked as 1E6 s (StartInh after it: that start)
  M4  motors: starts in simulation (Out held 0) are not in the start history: MaxStarts 1 per hour, three Sim
      starts, Sim off: the real start is taken
  M5  PID, Kp -2: ParLim shows (Dir sets the action), and after ONE HOUR at the high limit the output comes down when Kp*e
      turns negative (before: the anti-windup tested e alone and held the integral at the limit)

python3 libcheck.py [src folder]   (blocks not in the folder are skipped)"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "pumpstn", "offline"))
import stsim

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "src")
fails = []


def check(name, ok, got=""):
    print("%s %s %s" % ("ok  " if ok else "FAIL", name, got))
    if not ok:
        fails.append(name)


def block(name, **kw):
    b = stsim.load(SRC, name)
    b.set(**kw)
    return b


# ---- M3: a window at or above the "no start yet" mark (1E6) still lets a start through; M4: Sim starts --------
for typ in [b for b in ("LibMotor", "LibMotorVsd") if os.path.isdir(os.path.join(SRC, b))]:
    m = block(typ, OvlOk=True, DrvReady=True, DrvOk=True, AutoSpd=80.0, TS=0.1, OpMode=2, MaxStarts=1, StartWin=5.0e6, AutoCmd=True)
    for _ in range(5):
        m.set(RunFb=m.v("RunCmd"))
        m.run()
    check("M3 %s StartWin 5E6 s (above the 1E6 mark), never started: the start is taken, ParLim shows" % typ,
          m.v("RunCmd") and m.v("ParLim"), (m.v("RunCmd"), m.v("ParLim")))
    m = block(typ, OvlOk=True, DrvReady=True, DrvOk=True, AutoSpd=80.0, TS=0.1, OpMode=2, MaxStarts=1, StartWin=3600.0, Sim=True)
    for k in range(6):                                # six starts in simulation, 20 s apart
        m.set(AutoCmd=(k % 2 == 0))
        for _ in range(200):
            m.run()
    m.set(Sim=False, AutoCmd=False)
    for _ in range(20):
        m.set(RunFb=m.v("RunCmd"))
        m.run()
    m.set(AutoCmd=True)
    for _ in range(5):
        m.set(RunFb=m.v("RunCmd"))
        m.run()
    check("M4 %s three starts in simulation, MaxStarts 1 per hour, Sim off: the real start is taken" % typ,
          m.v("RunCmd"), m.v("RunCmd"))

if os.path.isdir(os.path.join(SRC, "LibPid")):
    # ---- M5: a negative Kp shows ParLim, and the integral unwinds from the high limit ---------------------------
    p = block("LibPid", TS=0.1, OpMode=2, Kp=-2.0, Ti=10.0, Td=0.0, Dir=True, Pv=40.0, OpSp=50.0)
    for _ in range(36000):                                # one hour at the high limit: e = -10 %, Kp -2
        p.run()
    hi = p.v("Out")
    p.set(Pv=60.0)                                        # e = +10 %: Kp * e < 0, the output must come down
    for _ in range(100):
        p.run()
    check("M5 LibPid Kp -2: ParLim shows; at the high limit (Out %.1f) with Kp*e < 0 the output leaves it within 10 s"
          % hi, p.v("ParLim") and hi > 99.9 and p.v("Out") < 50.0, (p.v("ParLim"), hi, p.v("Out")))

# ---- M6: every parameter that cannot work shows ParLim, also a negative one ---------------------------------
NEG = (("LibMotor", dict(StartWin=-1.0)), ("LibMotor", dict(MaintHrs=-1.0)),
       ("LibMotorVsd", dict(StartWin=-1.0)), ("LibMotorVsd", dict(MaintHrs=-1.0)),
       ("LibPid", dict(SpRate=-1.0)), ("LibPid", dict(DevLim=-1.0)),
       ("LibValvePos", dict(DevLim=-1.0)),
       ("LibAnalog", dict(Hyst=-1.0)), ("LibAnalog", dict(BadLo=21.0, BadHi=3.0)))
for typ, kw in NEG:
    if not os.path.isdir(os.path.join(SRC, typ)):
        continue
    m = block(typ, TS=0.1, **kw)
    for _ in range(3):
        m.run()
    check("M6 %s %s: ParLim" % (typ, kw), m.v("ParLim"), m.v("ParLim"))
    m = block(typ, TS=0.1)
    for _ in range(3):
        m.run()
    check("M6 %s defaults: no ParLim" % typ, not m.v("ParLim"), m.v("ParLim"))

# ---- M7: the PID's output after a restart: in Auto it goes on from the last output -------------------------
def retained(typ):
    import re
    v = open(os.path.join(SRC, typ, "Variables.var")).read()
    out = []
    for sec in re.findall(r"VAR RETAIN(.*?)END_VAR", v, re.S):
        out += re.findall(r"^\s+(\w+)\s*:", re.sub(r"\(\*.*?\*\)", "", sec, flags=re.S), re.M)
    return out


if os.path.isdir(os.path.join(SRC, "LibPid")):
    kw = dict(TS=0.1, Kp=1.0, Ti=60.0, Td=0.0, Dir=False, PvLo=0.0, PvHi=100.0, SpRate=0.0)
    p = block("LibPid", OpMode=2, Pv=50.0, OpSp=50.0, **kw)
    p.set(OpOut=40.0)
    p.set(OpMode=1)
    for _ in range(5):
        p.run()
    p.set(OpMode=2)                                   # Man 40 %, then Auto at e = 0: the output stays at 40
    for _ in range(50):
        p.run()
    before = p.v("Out")
    keep = {n: p.v(n) for n in retained("LibPid")}
    caller = dict(OpMode=p.v("OpMode"), OpSp=p.v("OpSp"), OpOut=p.v("OpOut"))   # the caller's retained in-outs
    q = block("LibPid", Pv=50.0, **kw)                # warm start: a fresh instance, the retained values put back
    q.set(**keep)
    q.set(**caller)
    q.run()
    first = q.v("Out")
    for _ in range(100):
        q.run()
    check("M7 LibPid warm start in Auto at %.1f %%: the first output and the output 10 s later within 0.5 %% of it"
          % before, abs(first - before) < 0.5 and abs(q.v("Out") - before) < 0.5, (round(first, 3), round(q.v("Out"), 3)))

# ---- M8: the integral starts from the clamped output (an output below OutLo) ---------------------------------
if os.path.isdir(os.path.join(SRC, "LibPid")):
    p = block("LibPid", TS=0.1, Kp=1.0, Ti=60.0, Td=0.0, Dir=False, PvLo=0.0, PvHi=100.0, SpRate=0.0, SpLo=0.0,
              SpHi=100.0, OutLo=20.0, OutHi=100.0, Pv=50.0, OpSp=80.0, OpMode=1, OpOut=0.0)
    for _ in range(5):
        p.run()
    man = p.v("Out")
    p.set(OpMode=2)                                   # Auto, e = Sp - Pv = +30 %: the output must rise at once
    for _ in range(50):
        p.run()
    check("M8 LibPid Man %.1f %% below OutLo 20, Auto with e +30 %%: above OutLo within 5 s" % man,
          p.v("Out") > 21.0, round(p.v("Out"), 3))


# ---- M9: leaving Sim with the command on is a start: the same gate as any start ------------------------------
def simrun(typ, **kw):
    """a motor in Auto running in Sim (feedback simulated), the real feedback following the command"""
    m = block(typ, OvlOk=True, DrvReady=True, DrvOk=True, AutoSpd=80.0, TS=0.1, OpMode=2, StartWin=3600.0, **kw)
    return m


def go(m, n):
    for _ in range(n):
        m.set(RunFb=m.v("RunCmd"), SpdFb=80.0 if m.v("RunCmd") else 0.0)
        m.run()


for typ in [b for b in ("LibMotor", "LibMotorVsd") if os.path.isdir(os.path.join(SRC, b))]:
    m = simrun(typ, MaxStarts=5, Sim=True, AutoCmd=True)
    go(m, 30)
    m.set(Perm1=False)                                # a permissive goes while it runs in Sim (no stop: a permissive
    go(m, 5)                                          # only blocks a start)
    m.set(Sim=False)
    go(m, 10)
    check("M9 %s running in Sim, permissive gone, Sim off: refused, the motor stops" % typ, not m.v("RunCmd"),
          m.v("RunCmd"))
    m = simrun(typ, MaxStarts=2, Sim=False, AutoCmd=True)
    go(m, 30)                                         # one real start, counted
    m.set(AutoCmd=False)
    go(m, 30)
    m.set(Sim=True, AutoCmd=True)
    go(m, 30)                                         # runs in Sim (not counted, one of two used)
    m.set(MaxStarts=1)                                # now the limit says no
    go(m, 5)
    m.set(Sim=False)
    go(m, 10)
    check("M9 %s running in Sim, start limit reached, Sim off: refused, the motor stops" % typ,
          not m.v("RunCmd") and m.v("StartInh"), (m.v("RunCmd"), m.v("StartInh")))
    m = simrun(typ, MaxStarts=1, Sim=True, AutoCmd=True)
    go(m, 30)
    m.set(Sim=False)
    go(m, 10)
    check("M9 %s running in Sim, gate free, Sim off: the real start is taken and counted (limit 1 then reached)"
          % typ, m.v("RunCmd") and m.v("StartInh"), (m.v("RunCmd"), m.v("StartInh")))

# ---- M10: a FINITE number out of the range of its function in the PID's Sp and integral ----------
def pid21(**kw):
    p = block("LibPid", TS=0.1, Kp=1.0, Ti=60.0, Td=0.0, Dir=False, PvLo=0.0, PvHi=100.0, SpLo=10.0, SpHi=90.0,
              OutLo=0.0, OutHi=100.0, Pv=50.0, OpSp=50.0, OpMode=1, OpOut=40.0, **kw)
    for _ in range(5):
        p.run()
    p.set(OpMode=2)
    for _ in range(300):
        p.run()
    return p


if os.path.isdir(os.path.join(SRC, "LibPid")):
    for sr in (10.0, 0.0):
        p = pid21(SpRate=sr)
        p.set(Sp=1.0e11)
        p.run()
        sp1 = p.v("Sp")
        for _ in range(50):
            p.run()
        check("M10 LibPid SpRate %g, Sp 1E11 written: in SpLo..SpHi after one call, output at 40 5 s later" % sr,
              10.0 <= sp1 <= 90.0 and abs(p.v("Out") - 40.0) < 1.0, (sp1, p.v("Out")))
    for z in (1.0e11, -1.0e11):
        p = pid21(SpRate=10.0)
        p.set(zI=z)
        for _ in range(50):
            p.run()
        check("M10 LibPid integral %g written: the output at 40 again within 5 s" % z, abs(p.v("Out") - 40.0) < 1.0,
              p.v("Out"))

if os.path.isdir(os.path.join(SRC, "LibPid")):
    # ---- M11: limits tightened below the running set value; values JUST outside the right range ----------
    p = pid21(SpRate=600.0)                              # 600 per minute: 1 per call
    p.set(OpSp=80.0, Pv=70.0)
    for _ in range(150):
        p.run()
    sp0 = p.v("Sp")
    p.set(SpHi=60.0)
    p.run()
    sp1 = p.v("Sp")
    for _ in range(25):
        p.run()
    check("M11 LibPid Sp {:.1f}, PV 70, SpHi tightened to 60: the ramp carries it down (one call: {:.2f}, not the PV), "
          "2.5 s later at 60".format(sp0, sp1), abs(sp0 - 80.0) < 0.01 and 78.9 < sp1 < 80.0 and abs(p.v("Sp") - 60.0) < 0.01,
          (sp0, sp1, p.v("Sp")))
    for bad in (100.5, -0.5):
        p = pid21(SpRate=600.0)
        p.set(Sp=bad)
        p.run()
        check("M11 LibPid Sp %g written (just outside the measuring span 0..100): back inside in one call (%.2f), output at "
              "40" % (bad, p.v("Sp")), 0.0 <= p.v("Sp") <= 100.0 and abs(p.v("Out") - 40.0) < 1.0, (p.v("Sp"), p.v("Out")))
    for bad, name in ((101.0, "above"), (-1.0, "below")):
        p = pid21(SpRate=10.0)
        p.set(zI=bad)                                     # e 0, Out 40: the integral may lie in 0..100
        p.run()
        o1 = p.v("Out")
        for _ in range(50):
            p.run()
        check("M11 LibPid integral %g written (1 %s what the output range allows, e 0): the second copy differs, the "
              "integral is worked out again: the output stays at 40 (one call %.2f, 5 s %.2f)" % (bad, name, o1, p.v("Out")),
              abs(o1 - 40.0) < 1.0 and abs(p.v("Out") - 40.0) < 1.0, (o1, p.v("Out")))


# ---- M12: a derivative kick does not wind the integral (controller test P11 found it on the blocks of an earlier version) ----
if os.path.isdir(os.path.join(SRC, "LibPid")):
    for ti in (0.0, 600.0):
        p = block("LibPid", TS=0.1, Kp=2.0, Ti=ti, Td=0.0, Dir=True, PvLo=0.0, PvHi=100.0, SpLo=0.0, SpHi=100.0,
                  OutLo=0.0, OutHi=100.0, Pv=50.0, OpSp=50.0, OpMode=1, OpOut=40.0, SpRate=10.0)
        for _ in range(5):
            p.run()
        p.set(Td=10.0, OpMode=2)
        for _ in range(20):
            p.run()
        a = p.v("Out")
        p.set(Pv=55.0)
        o = []
        for _ in range(120):
            p.run()
            o.append(p.v("Out"))
        check("M12 LibPid Ti %g, Td 10, PV step +5 (Kp 2: P step +10 %%): a kick above +12, back near +10 after 12 s "
              "(peak %+.1f, end %+.1f)" % (ti, max(o) - a, o[-1] - a), max(o) - a > 12.0 and abs(o[-1] - a - 10.0) < 1.5,
              (max(o) - a, o[-1] - a))

# ---- M13: side by side with the plain law (the correction of the range rules): the block against the same block
# WITHOUT any integral limit (the LibPid before the range rules, shipped as <example>/ref/LibPid, devlib's for an example
# without one; LIBCHECK_REF to name another folder),
# the same inputs: Man 40 % to Auto with an error of +45 / -45 %, then ONE sample of the measurement 60 % off, Td 0
# and Td 5 s. After the D filter time the outputs must agree (a limit worked out from P or P + D pulled the
# integral in on that sample and the output was wrong by up to the range for the time of Ti) ---------------------
def ref_dir():
    """the folder holding the reference LibPid: the example's own ref/ (beside its src), else devlib's"""
    if os.environ.get("LIBCHECK_REF"):
        return os.environ["LIBCHECK_REF"]
    own = os.path.join(os.path.dirname(os.path.abspath(SRC)), "ref")
    return own if os.path.isdir(os.path.join(own, "LibPid")) else os.path.join(HERE, "ref")


if os.path.isdir(os.path.join(SRC, "LibPid")):
    REF = ref_dir()
    for e in (45.0, -45.0):
        for td in (0.0, 5.0):
            pair = []
            for src in (SRC, REF):
                p = stsim.load(src, "LibPid")
                p.set(TS=0.1, Kp=2.0, Ti=60.0, Td=td, Dir=False, PvLo=0.0, PvHi=100.0, SpLo=0.0, SpHi=100.0,
                      OutLo=0.0, OutHi=100.0, Pv=50.0 - e, OpSp=50.0, OpMode=1, OpOut=40.0, SpRate=0.0)
                pair.append(p)
            out = []
            for k in range(400):                     # 40 s: Man 1 s, Auto, the bad sample at 10 s
                for p in pair:
                    if k == 10:
                        p.set(OpMode=2)
                    pv = 50.0 - e                    # the measurement: 5 % or 95 %
                    p.set(Pv=pv + (60.0 if pv < 50.0 else -60.0) if k == 100 else pv)   # one sample 60 % off
                    p.run()
                out.append((k, pair[0].v("Out"), pair[1].v("Out")))
            after = [abs(a - b) for k, a, b in out if k >= 110]   # 1 s after the sample (D filter Td / 10 = 0.5 s)
            before = [abs(a - b) for k, a, b in out if k < 100]
            check("M13 LibPid side by side with the plain law: Man 40 %% to Auto, error %+g %%, Td %g, one sample 60 %% "
                  "off: outputs agree before (max %.3f) and 1 s after the sample (max %.3f; at 40 s %.2f / %.2f)"
                  % (e, td, max(before), max(after), out[-1][1], out[-1][2]),
                  max(before) < 0.01 and max(after) < 0.5, (max(before), max(after)))

# ---- M14: a jump of the measurement shortly before the integral is set. The filter of D runs in every
# mode, so a jump 0.3 s before the way to Auto (also: the end of tracking, the end of a held output) left a
# kick in D; an integral set from Out - P - D cancelled it and kept it when D died away. The block that saw the jump
# against its twin that had the new measurement all along (a step) or never saw it (one sample): the two outputs must
# agree from the call the integral is set on --------------------------------------------------------------------------
def entry(p, way, k0, k):
    if way == "Man to Auto" and k == k0:
        p.set(OpMode=2)
    if way == "end of tracking":
        p.set(TrkOn=k < k0)
    if way == "held output":
        p.set(PvBad=k < k0)


if os.path.isdir(os.path.join(SRC, "LibPid")):
    for way in ("Man to Auto", "end of tracking", "held output"):
        for td in (0.0, 10.0):
            for d in (False, True):
                for kind, jump in (("step", 20.0), ("step", -20.0), ("one sample", 60.0), ("one sample", -60.0)):
                    pair = []
                    for seen in (True, False):
                        p = stsim.load(SRC, "LibPid")
                        p.set(TS=0.1, Kp=2.0, Ti=60.0, Td=td, Dir=d, PvLo=0.0, PvHi=100.0, SpLo=0.0, SpHi=100.0,
                              OutLo=0.0, OutHi=100.0, Pv=40.0, OpSp=50.0, OpOut=40.0, SpRate=0.0, TrkVal=40.0,
                              OpMode=2 if way != "Man to Auto" else 1, TrkOn=way == "end of tracking",
                              BadAct=0, PvBad=way == "held output")
                        pair.append((seen, p))
                    k0, worst, kick = 100, 0.0, 0.0
                    for k in range(1000):
                        outs = []
                        for seen, p in pair:
                            base = 40.0 + (jump if kind == "step" and (k >= k0 - 3 or not seen) else 0.0)
                            p.set(Pv=base + (jump if kind == "one sample" and seen and k == k0 - 3 else 0.0))
                            entry(p, way, k0, k)
                            p.run()
                            outs.append(p.v("Out"))
                        if k >= k0:
                            worst = max(worst, abs(outs[0] - outs[1]))
                    check("M14 LibPid %s 0.3 s after a jump (%s %+g), Td %g, Dir %s: the output as the twin's that had no "
                          "jump, from the call the integral is set (worst %.3f; at 90 s %.2f / %.2f)"
                          % (way, kind, jump, td, d, worst, outs[0], outs[1]), worst < 0.05, round(worst, 3))

# ---- M15: a written integral IN Auto, where working it back from the output fails: the output AT its
# limit (Man 95 % to Auto at error +45 %, Kp 2: 100 % after 3 s, then the error 55 %: P alone 110 %; the error
# gone 30 s after the write), and 0.3 s after a jump whose right output is 10 % (not at a limit: 30 % had
# agreed with a wrong form by chance), Td 0 and 10. One copy of the integral written (5 above, 1E11 below, and the
# values that are no number: NaN, +infinity, 2E12 beyond the guard band; each copy the block keeps), and the output
# Out written with those three (the copy rule: a guard that threw the vote away for them), against the twin
# without the write: the outputs agree in every call after the write ------------------------------------------------
if os.path.isdir(os.path.join(SRC, "LibPid")):
    copies = [c for c in ("zI", "zI2", "zI3") if c.upper() in open(os.path.join(SRC, "LibPid", "Variables.var")).read().upper()]
    for case in ("at the limit", "jump to 10 %"):
        for td in (0.0, 10.0):
            for c in copies + ["Out"]:
                for bad in ((5.0, -1e11) if c != "Out" else ()) + (float("nan"), float("inf"), 2e12):
                    pair = [stsim.load(SRC, "LibPid") for _ in range(2)]
                    for p in pair:
                        p.set(TS=0.1, Kp=2.0, Ti=60.0, Td=td, Dir=False, PvLo=0.0, PvHi=100.0, SpLo=0.0, SpHi=100.0,
                              OutLo=0.0, OutHi=100.0, Pv=5.0 if case == "at the limit" else 50.0, OpSp=50.0,
                              OpOut=95.0 if case == "at the limit" else 40.0, SpRate=0.0, OpMode=1)
                    worst = 0.0
                    for k in range(1300):
                        for i, p in enumerate(pair):
                            if k == 10:
                                p.set(OpMode=2)
                            if case == "jump to 10 %" and k == 297:
                                p.set(Pv=65.0)       # e -15 %: P -30, the output 40 -> 10
                            if case == "at the limit" and k == 200:
                                p.set(Pv=-5.0)       # at 100 % since 3 s; the error grows to 55 %: P alone 110
                            if case == "at the limit" and k == 600:
                                p.set(Pv=50.0)       # the error goes away: the integral decides the output
                            if i == 0 and k == 300:
                                p.set(**{c: (p.v(c) + bad) if bad == 5.0 else bad})
                            p.run()
                        if k >= 300:
                            d = abs(pair[0].v("Out") - pair[1].v("Out"))
                            worst = max(worst, d if d == d else float("inf"))    # a NaN output fails
                    check("M15 LibPid %s written (%s) in Auto, %s, Td %g: the output as the twin's in every "
                          "call after (worst %.3f; at 100 s %.2f / %.2f)" % ("copy " + c if c != "Out" else "output Out", {5.0: "+5", -1e11: "1E11 below", 2e12: "2E12"}.get(bad, str(bad)), case,
                                                                          td, worst, pair[0].v("Out"), pair[1].v("Out")),
                          worst < 0.001, round(worst, 3))

    # two copies spoiled at once: a copy that is no number, infinite or beyond the band has
    # no vote; two equal infinities or two equal 2E12 must not win as a pair, two NaN must not drop the good third.
    # 3 pairs x (NaN, +infinity, 2E12) x (at the limit; free: 0.3 s after the jump to 10 %, Td 10; at the limit with
    # a jump 0.3 s before, Td 10), against the twin
    if len(copies) == 3:
        for case in ("at the limit", "free", "at the limit with a jump"):
            td = 0.0 if case == "at the limit" else 10.0
            for pr in (("zI", "zI2"), ("zI", "zI3"), ("zI2", "zI3")):
                for bad in (float("nan"), float("inf"), 2e12):
                    pair = [stsim.load(SRC, "LibPid") for _ in range(2)]
                    lim = case != "free"
                    for p in pair:
                        p.set(TS=0.1, Kp=2.0, Ti=60.0, Td=td, Dir=False, PvLo=0.0, PvHi=100.0, SpLo=0.0, SpHi=100.0,
                              OutLo=0.0, OutHi=100.0, Pv=5.0 if lim else 50.0, OpSp=50.0, OpOut=95.0 if lim else 40.0,
                              SpRate=0.0, OpMode=1)
                    worst = 0.0
                    for k in range(1300):
                        for i, p in enumerate(pair):
                            if k == 10:
                                p.set(OpMode=2)
                            if case == "free" and k == 297:
                                p.set(Pv=65.0)
                            if lim and k == 200:
                                p.set(Pv=-5.0)
                            if case == "at the limit with a jump" and k == 297:
                                p.set(Pv=-25.0)      # still at 100 %, a kick in D
                            if lim and k == 600:
                                p.set(Pv=50.0)
                            if i == 0 and k == 300:
                                p.set(**{pr[0]: bad, pr[1]: bad})
                            p.run()
                        if k >= 300:
                            d = abs(pair[0].v("Out") - pair[1].v("Out"))
                            worst = max(worst, d if d == d else float("inf"))
                    check("M15 LibPid copies %s and %s both %s in Auto, %s, Td %g: the output as the twin's in every call "
                          "after (worst %.3f)" % (pr[0], pr[1], {2e12: "2E12"}.get(bad, str(bad)), case, td, worst),
                          worst < 0.001, round(worst, 3))

    # all three copies spoiled at once (NaN), 0.3 s after the jump to 10 %: none is left, so the integral starts again
    # from the output (bumpless: the output of the next call as the one before, 10 %); three copies set to 0 by
    # their guards must not win the vote (the output would drop to P alone, -30 -> 0 %)
    if len(copies) == 3:
        for td in (0.0, 10.0):
            p = stsim.load(SRC, "LibPid")
            p.set(TS=0.1, Kp=2.0, Ti=60.0, Td=td, Dir=False, PvLo=0.0, PvHi=100.0, SpLo=0.0, SpHi=100.0, OutLo=0.0,
                  OutHi=100.0, Pv=50.0, OpSp=50.0, OpOut=40.0, SpRate=0.0, OpMode=1)
            for k in range(300):
                if k == 10:
                    p.set(OpMode=2)
                if k == 297:
                    p.set(Pv=65.0)
                p.run()
            before = p.v("Out")
            p.set(zI=float("nan"), zI2=float("nan"), zI3=float("nan"))
            p.run()
            after = p.v("Out")
            check("M15 LibPid all three integral copies NaN in Auto, 0.3 s after the jump to 10 %%, Td %g: the output "
                  "goes on from the last one (%.2f -> %.2f)" % (td, before, after),
                  after == after and abs(after - before) < 0.5, round(after - before, 3))

print("%d failed" % len(fails))
sys.exit(1 if fails else 0)
