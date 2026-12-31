#!/usr/bin/env python3
"""The room block's two loops at a release: one wrong temperature at the moment a loop is let go must not
set its integral or shut its valve. The room block (src/FB_ROOM) on its plant model (src/FB_ROOM_SIM) in stsim, TS
0.1 s, beside a TWIN (the same block on its own copy of the model) that sees no wrong value; heating at about 40 %.
Pass: the heating valve more than 1 % away from the twin's for at most 1 s.

Cases (each must FAIL on the block published before, 5a46fc4, except where marked):
  S1/S2  the sensor fails for 30 s (safe position), and its FIRST good value is 10 K too high / too low (S2 passes
         before: a low value asks for more heat and the valve's rate limit hides it; a control)
  M1/M2  the heating valve by hand at its own value for 60 s, released; the LAST manual call reads 10 K too high / low
  M3     the same, the RELEASE call reads 10 K too high (before: "no demand", the valve shut and the integral 0)
  N1     the temperature NaN for 30 s: a sensor fault (frost-safe heating 30 %) within T_BAD_D + 1 s, no valve NaN
  W1     rT1 := NaN written in the last manual call (the guard of the new memory; cannot fail before: it is new;
         fails without the guard: 361 s, checks/roomstart-noguard.txt)

    python3 roomstart.py [src folder]        python3 roomstart.py old (REV=<commit> or BEFORE=<examples folder>)"""
import os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "pumpstn", "offline"))
import stsim                                         # noqa: E402

TS, KP, TI = 0.1, 20.0, 300.0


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
    names = ("FB_ROOM", "FB_ROOM_SIM")
    d = tempfile.mkdtemp(prefix="roomstart-")
    if len(sys.argv) > 1 and sys.argv[1] == "old":
        src, name = published("confroom")
        for n in names:
            shutil.copytree(os.path.join(src, n), os.path.join(d, n))
        return d, "FB_ROOM at %s" % name
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "src")
    for n in names:
        shutil.copytree(os.path.join(src, n), os.path.join(d, n))
    return d, src


SRC, LABEL = source()


def model():
    m = stsim.load(SRC, "FB_ROOM_SIM")
    m.set(T_SUP=18.0, P_DUCT=80.0, P_REF=80.0, OT=0.0, AREA=24.0, Q_MAX=100.0, PEOPLE=0, GAIN_W=0.0, TS=TS)
    return m


def room():
    r = stsim.load(SRC, "FB_ROOM")
    r.set(SCHED=True, KP=KP, TI=TI, VLV_RATE=2.0, T_CHW=15.0, DEW_MARGIN=2.0, T_BAD_D=5.0, PIR_HOLD=900.0,
          H_OCC=21.0, C_OCC=24.0, H_STBY=19.0, C_STBY=26.0, H_UNOCC=16.0, C_UNOCC=28.0, CO2_SP=800.0,
          CO2_LIM=1000.0, RH_LIM=70.0, Q_MAX=100.0, Q_OCC=40.0, Q_STBY=20.0, Q_UNOCC=0.0, TS=TS)
    return r


class One:
    def __init__(self):
        self.m, self.r = model(), room()
        self.hv = self.cv = 0.0

    def step(self, dt=0.0, bad=False, nan=False, man=None, mem=None):
        m, r = self.m, self.r
        m.set(HV=self.hv, CV=self.cv, VAV_SP=r.v("VAV_SP") if hasattr(r, "vav_sp") else 0.0)
        m.run()
        rt = float("nan") if nan else m.v("RT") + dt
        r.set(RT=rt, RT_BAD=bad, RH=m.v("RH"), CO2=m.v("CO2"), PIR=m.v("PIR"), FLOW=m.v("FLOW"),
              DAMPER=m.v("DAMPER"), MODE_OVR=0)
        if man is not None:
            r.set(HV_MAN_EN=True, HV_MAN=man)
        else:
            r.set(HV_MAN_EN=False)
        if mem:
            r.set(**{mem[0]: mem[1]})
        r.run()
        self.hv, self.cv = r.v("HV"), r.v("CV")


def pair(script):
    """script(k) -> dict of step arguments for the block under test (the twin gets the same without dt / mem /
    nan); returns seconds with |HV - twin| > 1 % and the largest difference after the script ends"""
    a, b = One(), One()
    for _ in range(int(7200 / TS)):
        a.step()
        b.step()
    hv0 = a.hv
    k, secs, worst = 0, 0.0, 0.0
    while True:
        s = script(k)
        if s is None:
            break
        a.step(**s)
        b.step(**{x: y for x, y in s.items() if x not in ("dt", "mem", "nan")})
        k += 1
    for _ in range(int(1800 / TS)):
        a.step()
        b.step()
        d = abs(a.hv - b.hv) if (a.hv == a.hv and b.hv == b.hv) else 1e9
        worst = max(worst, d)
        secs += TS if d > 1.0 else 0.0
    return hv0, secs, worst


def sensor(first):
    n = int(30 / TS)
    return lambda k: {"bad": True} if k < n else ({"dt": first} if k == n else None)


def manual(dt_last=0.0, dt_rel=0.0, mem=None):
    n = int(60 / TS)

    def f(k):
        if k < n - 1:
            return {"man": 40.0}
        if k == n - 1:
            return {"man": 40.0, "dt": dt_last, **({"mem": mem} if mem else {})}
        if k == n:
            return {"dt": dt_rel}
        return None
    return f


RES = []


def check(label, ok, got):
    RES.append(ok)
    print("%s %s: %s" % ("ok  " if ok else "FAIL", label, got), flush=True)


print("sources:", LABEL)
for name, script in (("S1 sensor back, first value +10 K", sensor(10.0)), ("S2 sensor back, first value -10 K", sensor(-10.0)),
                     ("M1 hand valve released, last manual call +10 K", manual(dt_last=10.0)),
                     ("M2 hand valve released, last manual call -10 K", manual(dt_last=-10.0)),
                     ("M3 hand valve released, release call +10 K", manual(dt_rel=10.0)),
                     ("W1 rT1 := NaN in the last manual call", manual(mem=("rT1", float("nan"))))):
    hv0, secs, worst = pair(script)
    check(name, secs <= 1.0 + 1e-9, "valve at start %.1f %%, more than 1 %% off the twin for %.1f s, at most %.1f %%"
          % (hv0, secs, worst))
# N1: NaN for 30 s
a = One()
for _ in range(int(7200 / TS)):
    a.step()
t_flt, nanv = None, False
for k in range(int(30 / TS)):
    a.step(nan=True)
    if t_flt is None and a.r.v("T_FLT"):
        t_flt = (k + 1) * TS
    nanv = nanv or not (a.hv == a.hv)
check("N1 temperature NaN for 30 s: sensor fault within 6 s, valve always a number", t_flt is not None and t_flt <= 6.0
      and not nanv, "T_FLT after %s s, valve NaN %s, valve now %s" % (t_flt, nanv, a.hv))
print("roomstart: %d of %d passed" % (sum(RES), len(RES)))
sys.exit(0 if all(RES) else 1)
