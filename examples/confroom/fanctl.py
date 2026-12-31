#!/usr/bin/env python3
"""A fan fault on the controller: the cases of fancheck.py that a client can make over the page's
REST interface, on the running unit (confroom: instance M; ahu01 alone: FANCTL_INST=<instance>). Each case: start in
Auto to the run step, then the supply fan's running feedback is lost (INJ_SF); the module faults after its 15 s
supervision. Pass: the extract fan's command off within 0.5 s of the supply fan's FAULT (REST is read every 0.2 s),
and still off at the end. Cases: no write; SUP_T := -1E9 at 16 s; SQ_STEP := 4 at 16 s; SUP_T := 0 every 1 s; with
SUP_T := 0 every 1 s the stop command at 60 s (control). On the version before, the extract fan stopped 5 s after the
fault at best, and never with SUP_T written (see the README).

    PXC_URL=https://<controller> python3 fanctl.py         record: checks/fanctl-<build>.txt (by hand: > file)"""
import os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import px

M = os.environ.get("FANCTL_INST", "M") + "."
SIG = ["SQ_STEP", "SQ_ALARM", "SF_FLT", "EF_FLT", "SF_CMD", "EF_CMD", "TRIP", "SUP_T"]


def rd():
    d = px.read(*[M + s for s in SIG])
    return {k.split(".", 1)[1]: v for k, v in d.items()}


def wr(**kv):
    px.write(**{M + k: v for k, v in kv.items()})


def ready():
    wr(INJ_SF=False, INJ_EF=False, INJ_FREEZE=False, INJ_FIRE=False, INJ_ESTOP=False)
    time.sleep(1)
    wr(RESET_CMD=True)
    time.sleep(1)
    wr(AOM=1)
    t0 = time.time()
    while rd()["SQ_STEP"] != 6:
        if time.time() - t0 > 400:
            raise SystemExit("no step 6: %s" % rd())
        time.sleep(1)
    time.sleep(30)


RES = []


def case(label, write=None, every=None, stop_at=None, secs=90.0):
    ready()
    wr(INJ_SF=True)
    t0 = time.time()
    t_flt = t_off = None
    nxt = write[0] if write else None
    stopped = False
    while time.time() - t0 < secs:
        t = time.time() - t0
        if nxt is not None and t >= nxt:
            wr(**write[1])
            nxt = (nxt + every) if every else None
        if stop_at and not stopped and t >= stop_at:
            wr(AOM=0)
            stopped = True
        r = rd()
        if t_flt is None and r["SF_FLT"]:
            t_flt = t
        if t_flt is not None and t_off is None and not r["EF_CMD"]:
            t_off = t
        time.sleep(0.2)
    r = rd()
    dt = None if (t_flt is None or t_off is None) else round(t_off - t_flt, 1)
    ok = dt is not None and dt <= 0.5 and not r["EF_CMD"]
    RES.append(ok)
    print("%s %s: supply fan FAULT at %s s, extract fan command off %s s after it, on at the end %s, SQ_ALARM %s, "
          "step %s" % ("ok  " if ok else "FAIL", label, t_flt and round(t_flt, 1), dt, r["EF_CMD"], r["SQ_ALARM"],
                       r["SQ_STEP"]), flush=True)


print("instance", M[:-1])
case("no write")
case("SUP_T := -1E9 once at 16 s", (16.0, {"SUP_T": -1.0e9}))
case("SQ_STEP := 4 once at 16 s", (16.0, {"SQ_STEP": 4}))
case("SUP_T := 0 every 1 s", (1.0, {"SUP_T": 0.0}), every=1.0)
case("SUP_T := 0 every 1 s, stop command at 60 s (control)", (1.0, {"SUP_T": 0.0}), every=1.0, stop_at=60.0)
wr(INJ_SF=False, AOM=2)
time.sleep(1)
wr(RESET_CMD=True)
print("fanctl: %d of %d passed" % (sum(RES), len(RES)))
sys.exit(0 if all(RES) else 1)
