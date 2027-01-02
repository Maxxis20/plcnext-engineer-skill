#!/usr/bin/env python3
"""Scripted tests of the device library over the controller's page REST interface (px.py, variables flagged
{ EHMI }, login off). Each test writes results/<test>.json: stimulus, samples (controller time M.UPMS in ms plus the
values), checks, verdict. Times the test shortens are restored afterwards.

    PXC_URL=https://<controller> python3 tests.py M1 M2 ...     one or more tests
    python3 tests.py all                                         every test in the order of the table
    python3 tests.py stage1 | stage2 | stage3 | stage5           the tests of one stage of the task
    python3 tests.py keep save | keep restore                    LibMotor counters around a download (they are
                                                                 retained in the block, VAR RETAIN: see keep())

STATUS: the results of the runs are in the README's table (results_table.py); the history of failures and changed
checks is in the README.
Single-device tests use the free test instances TM1 / TV1 / TA1 / TP1 and (stage 5) TS1 / TZ1 / TQ1; P1, D1..D5 use
the demo plant. RST and RST5 restart the program: last in `all`, in no stage."""
import json, os, subprocess, sys, time

os.environ.setdefault("PXC_URL", "https://192.168.1.10")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import px                                            # noqa: E402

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
RES = os.environ.get("DEVLIB_RES") or os.path.join(HERE, "results")
from commonbench import CONTROLLER  # noqa: E402  every record names its controller (PXC_CONTROLLER)
PXE = os.environ.get("PXE") or os.path.join(HERE, "../../scripts/pxe.sh")    # the driver, for the restart tests
CYCLE = 0.1                                          # s, the task; tolerances are as the task states plus one cycle
I = "M."


def rd(*names):
    """one sample: controller time in s and the values"""
    v = px.read(I + "UPMS", *[I + n for n in names])
    out = {n: v[I + n] for n in names}
    out["t"] = float(v[I + "UPMS"]) / 1000.0
    return out


def wr(**kv):
    px.put({I + k: v for k, v in kv.items()})


def built():
    """what the running program was built from: SRCID / LIBID, written into the project by pxproj.py at build time
    (the fingerprint srcid gives on a tree); a record names these, never the tree at test time"""
    try:
        v = px.read(I + "SRCID", I + "LIBID")
        s, lib = v[I + "SRCID"], v[I + "LIBID"]
    except Exception as e:                           # noqa: BLE001
        return {"sources": "not read: %s" % e, "library": "not read"}
    return {"sources": s or "build without a fingerprint",
            "library": "devlib %s, blocks %s" % (json.load(open(os.path.join(HERE, "devices.json")))["version"],
                                                 lib or "unknown")}


class Test:
    def __init__(self, name, what):
        self.name, self.what = name, what
        self.stim, self.samples, self.checks, self.saved = [], [], [], {}

    def save(self, *names):
        """remember values to restore at the end (shortened times, modes, test inputs): the first value saved of each
        name; never one that is no number (a NaN test input left over cannot be written back over REST)"""
        for n, v in rd(*names).items():
            left = isinstance(v, float) and notnum(v) or isinstance(v, str) and v.strip().lower().lstrip("+-") in ("nan", "inf", "infinity")
            if n != "t" and n not in self.saved and not left:
                self.saved[n] = v

    def set(self, **kv):
        s = rd()
        self.stim.append({"t": s["t"], "set": kv})
        wr(**kv)

    def watch(self, names, until=None, seconds=10.0, every=0.05):
        """sample until until(sample) is true or the time is up; returns the first sample that met it, else None"""
        end = time.time() + seconds
        while time.time() < end:
            s = rd(*names)
            self.samples.append(s)
            if until and until(s):
                return s
            time.sleep(every)
        return None

    def check(self, label, ok, value=None):
        self.checks.append({"check": label, "ok": bool(ok), "value": value})
        return ok

    def restore(self):
        """write the saved values back (modes first: a mode change makes a block copy its output into OpOut), then
        read them back; a value the block itself drives (OpOut outside Man) is not compared"""
        modes = {k: v for k, v in self.saved.items() if k.endswith("_OpMode")}
        rest = {k: v for k, v in self.saved.items() if k not in modes}
        if modes:
            wr(**modes)
            time.sleep(0.3)
        if rest:
            wr(**rest)
        time.sleep(0.5)
        back = rd(*self.saved)
        bad = {}
        for k, want in self.saved.items():
            if k.endswith("_OpOut") and self.saved.get(k[:-6] + "_OpMode", 1) != 1:
                continue
            got = back[k]
            if (got != want) if isinstance(want, bool) else abs(float(got) - float(want)) > 1e-3:
                bad[k] = [want, got]
        self.check("restored and read back", not bad, bad or sorted(self.saved))

    def finish(self, err=None):
        if self.saved:
            try:
                self.restore()
            except Exception as e:                   # noqa: BLE001
                err = (err or "") + " | restore failed: %s" % e
        verdict = "error" if err else ("pass" if self.checks and all(c["ok"] for c in self.checks) else "fail")
        os.makedirs(RES, exist_ok=True)
        json.dump(rounded({"test": self.name, "what": self.what, "verdict": verdict, "error": err, "checks": self.checks,
                           "stimulus": self.stim, "samples": self.samples, "restored": self.saved,
                           "when": time.strftime("%Y-%m-%d %H:%M:%S"), "build": os.environ.get("DEVLIB_BUILD", ""),
                           "controller": CONTROLLER,
                           **built()}),
                  open(os.path.join(RES, self.name + ".json"), "w"), indent=1)
        print("%-4s %-5s %s" % (self.name, verdict, "; ".join("%s=%s" % (c["check"], c["ok"]) for c in self.checks)))
        return verdict


def rounded(x):
    """floats to 6 decimals for the result file (a REAL read over REST comes with 15 digits of noise)"""
    if isinstance(x, float):
        return round(x, 6)
    if isinstance(x, dict):
        return {k: rounded(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [rounded(v) for v in x]
    return x


def near(a, b, tol):
    return a is not None and abs(a - b) <= tol + CYCLE


MOTOR_FREE = dict(TM1_AutoCmd=False, TM1_RunFb=False, TM1_OvlOk=True, TM1_LocRem=True, TM1_LocStart=False,
                  TM1_LocStop=True, TM1_SafIlk1=True, TM1_PrcIlk1=True, TM1_PrcIlk2=True, TM1_Perm1=True,
                  TM1_Sim=False, TM1_OpMode=0, TM1_FbTime=5.0, TM1_FbLoss=1.0, TM1_MaxStarts=0, TM1_StartWin=3600.0)
# MaxStarts 0 (no start limit) outside M4: the tests start TM1 more than 6 times an hour, M4 sets its own limit


def motor_clean(T):
    T.save(*MOTOR_FREE)
    T.set(**MOTOR_FREE)
    T.set(TM1_OpReset=True)
    time.sleep(0.5)


def _stopwatch(T, sel, what, delay, stimulus):
    T.set(SW_SEL=sel, SW_DONE=False)
    time.sleep(0.3)
    T.set(SW_ARM=True)
    stimulus()
    s = T.watch(["SW_DONE", "SW_N"], lambda s: s["SW_DONE"], delay + 5)
    n = s["SW_N"] if s else None
    lo = int(round(delay / 0.1))
    T.check("%s: %g s = %d cycles, measured in the controller; never early, at most 2 cycles late" % (what, delay, lo),
            s is not None and lo <= n <= lo + 2, n)


def _cycles(T, sel, stimulus, wait=3.0):
    """cycles from the cycle a condition appears to the cycle its effect appears, counted by the stopwatch in MAIN"""
    T.set(SW_SEL=sel, SW_DONE=False)
    time.sleep(0.3)
    T.set(SW_ARM=True)
    stimulus()
    s = T.watch(["SW_DONE", "SW_N"], lambda s: s["SW_DONE"], wait)
    T.set(SW_SEL=0)
    return s["SW_N"] if s else None


# ------------------------------------------------------------------------------------------------ MOTOR
def M1(T):
    """Man start with the feedback blocked: code 1 at 5 s; then run and lose the feedback: code 3 at 1 s; reset: off"""
    motor_clean(T)
    T.set(TM1_OpMode=1)
    T.set(TM1_OpStart=True)
    s0 = T.watch(["TM1_RunCmd", "TM1_Fault", "TM1_FaultCode"], lambda s: s["TM1_RunCmd"], 3)
    s1 = T.watch(["TM1_RunCmd", "TM1_Fault", "TM1_FaultCode"], lambda s: s["TM1_Fault"], 10)
    T.check("code 1", s1 and s1["TM1_FaultCode"] == 1, s1 and s1["TM1_FaultCode"])
    T.check("at 5 s +-0.5", s0 and s1 and near(s1["t"] - s0["t"], 5.0, 0.5), s0 and s1 and s1["t"] - s0["t"])
    T.set(TM1_OpReset=True)
    time.sleep(0.5)
    T.set(TM1_RunFb=True)
    T.set(TM1_OpStart=True)
    T.watch(["TM1_Running"], lambda s: s["TM1_Running"], 3)
    time.sleep(1.0)
    T.set(TM1_RunFb=False)
    s2 = rd()
    s3 = T.watch(["TM1_Fault", "TM1_FaultCode"], lambda s: s["TM1_Fault"], 5)
    T.check("code 3", s3 and s3["TM1_FaultCode"] == 3, s3 and s3["TM1_FaultCode"])
    T.check("at 1 s +-0.2", s3 and near(s3["t"] - s2["t"], 1.0, 0.2), s3 and s3["t"] - s2["t"])
    T.set(TM1_OpReset=True)
    T.watch(["TM1_RunCmd", "TM1_Out", "TM1_Fault"], None, 3)
    T.check("reset: stays off", all(not s["TM1_RunCmd"] for s in T.samples[-10:]))


def M2(T):
    """Auto; PrcIlk2 0, 0.5 s later SafIlk1 0: off in one cycle, FirstOut 6; healed: no start before reset"""
    motor_clean(T)
    T.set(TM1_Sim=True, TM1_OpMode=2, TM1_AutoCmd=True)
    T.watch(["TM1_Running"], lambda s: s["TM1_Running"], 4)
    n = _cycles(T, 4, lambda: T.set(TM1_PrcIlk2=False))
    T.check("off in the cycle the interlock is seen, or the next (cycles counted in the controller)", n is not None and n <= 1, n)
    time.sleep(0.5)
    T.set(TM1_SafIlk1=False)
    T.watch(["TM1_RunCmd", "TM1_FirstOut", "TM1_Tripped"], None, 1)
    T.check("FirstOut 6", T.samples[-1]["TM1_FirstOut"] == 6, T.samples[-1]["TM1_FirstOut"])
    T.set(TM1_PrcIlk2=True, TM1_SafIlk1=True)
    T.watch(["TM1_RunCmd", "TM1_Tripped"], None, 3)
    T.check("healed: no start before reset", all(not s.get("TM1_RunCmd", False) for s in T.samples[-20:]))
    T.set(TM1_OpReset=True)
    s2 = T.watch(["TM1_RunCmd"], lambda s: s["TM1_RunCmd"], 2)
    T.check("reset in Auto restarts", bool(s2))


def M3(T):
    """Auto -> Man stop -> Local start -> PrcIlk1 0 (Local runs on) -> SafIlk1 0 (stops)"""
    motor_clean(T)
    T.set(TM1_Sim=True, TM1_OpMode=2, TM1_AutoCmd=True)
    T.watch(["TM1_Running"], lambda s: s["TM1_Running"], 4)
    T.set(TM1_OpMode=1)
    time.sleep(0.5)
    T.check("Auto -> Man keeps running", rd("TM1_RunCmd")["TM1_RunCmd"])
    T.set(TM1_OpStop=True)
    T.watch(["TM1_RunCmd"], lambda s: not s["TM1_RunCmd"], 2)
    T.set(TM1_LocRem=False)
    T.set(TM1_LocStart=True)
    time.sleep(0.3)
    T.set(TM1_LocStart=False)
    s = T.watch(["TM1_RunCmd", "TM1_Mode"], lambda s: s["TM1_RunCmd"], 2)
    T.check("Local start runs", bool(s) and s["TM1_Mode"] == 3)
    T.set(TM1_PrcIlk1=False)
    T.watch(["TM1_RunCmd"], None, 2)
    T.check("Local runs on PrcIlk1 0", all(x["TM1_RunCmd"] for x in T.samples[-10:]))
    T.set(TM1_SafIlk1=False)
    s = T.watch(["TM1_RunCmd", "TM1_Tripped"], lambda s: not s["TM1_RunCmd"], 2)
    T.check("SafIlk1 stops", bool(s) and s["TM1_Tripped"])


def M4(T):
    """StartWin 120 s, 7 starts in 60 s: the 7th refused (StartInh); accepted once the 1st start is 120 s old"""
    motor_clean(T)
    T.set(TM1_Sim=False, TM1_OpMode=1, TM1_StartWin=120.0, TM1_MaxStarts=6)   # real starts: a start in Sim is not
                                                     # counted; 4 s each, below FbTime 5 s without feedback
    time.sleep(125.0)                                # own stage: the starts of earlier tests leave the 120 s window
    T.check("no start limit at the beginning", not rd("TM1_StartInh")["TM1_StartInh"])
    first = None
    for n in range(1, 8):
        T.set(TM1_OpStart=True)
        s = T.watch(["TM1_RunCmd", "TM1_StartInh", "TM1_StartWait"], lambda s: s["TM1_RunCmd"], 1.5)
        if n == 1 and s:
            first = s["t"]
        if n < 7:
            T.check("start %d accepted" % n, bool(s))
            time.sleep(4.0)
            T.set(TM1_OpStop=True)
            time.sleep(3.0)
        else:
            T.check("7th refused", not s)
            T.check("StartInh", rd("TM1_StartInh")["TM1_StartInh"])
    ok = None
    while first is not None and rd()["t"] < first + 125.0:
        T.set(TM1_OpStart=True)
        ok = T.watch(["TM1_RunCmd", "TM1_StartWait"], lambda s: s["TM1_RunCmd"], 1.0)
        if ok:
            break
    T.check("accepted once the 1st start is 120 s old", ok and near(ok["t"] - first, 120.0, 1.2), ok and ok["t"] - first)
    T.set(TM1_OpStop=True)


def M5(T):
    """since-service hours 3999.95, run 4 min: MaintDue; OpSvcDone resets since-service only"""
    motor_clean(T)
    T.save("TM1_SetHrs", "TM1_SetHrsSvc", "TM1_SetStarts", "TM1_SetStartSvc", "TM1_MaintHrs")
    T.set(TM1_SetHrs=12000.0, TM1_SetHrsSvc=3999.95, TM1_SetStarts=500, TM1_SetStartSvc=40, TM1_MaintHrs=4000.0)
    T.set(TM1_CntSet=True)
    T.set(TM1_OpMode=1, TM1_RunFb=True)
    T.set(TM1_OpStart=True)
    s = T.watch(["TM1_RunHrs", "TM1_RunHrsSvc", "TM1_MaintDue"], lambda s: s["TM1_MaintDue"], 250, every=1.0)
    T.check("MaintDue within 4 min", bool(s), s and s["TM1_RunHrsSvc"])
    T.set(TM1_OpStop=True, TM1_RunFb=False)
    before = rd("TM1_RunHrs", "TM1_Starts")
    T.set(TM1_OpSvcDone=True)
    time.sleep(0.5)
    after = rd("TM1_RunHrs", "TM1_RunHrsSvc", "TM1_Starts", "TM1_StartsSvc", "TM1_MaintDue")
    T.samples.append(after)
    T.check("since-service reset", after["TM1_RunHrsSvc"] == 0 and after["TM1_StartsSvc"] == 0 and not after["TM1_MaintDue"])
    T.check("totals kept", abs(after["TM1_RunHrs"] - before["TM1_RunHrs"]) < 0.01 and after["TM1_Starts"] == before["TM1_Starts"])


def M6(T):
    """fault 2: stopped with the feedback still there for FbTime; reset refused while it is there"""
    motor_clean(T)
    T.set(TM1_OpMode=1, TM1_RunFb=True)
    T.set(TM1_OpStart=True)
    T.watch(["TM1_Running"], lambda s: s["TM1_Running"], 3)
    T.set(TM1_OpStop=True)
    s0 = T.watch(["TM1_RunCmd"], lambda s: not s["TM1_RunCmd"], 2)
    s1 = T.watch(["TM1_Fault", "TM1_FaultCode"], lambda s: s["TM1_Fault"], 8)
    T.check("code 2", s1 and s1["TM1_FaultCode"] == 2, s1 and s1["TM1_FaultCode"])
    T.check("at 5 s +-0.5 after the stop", s0 and s1 and near(s1["t"] - s0["t"], 5.0, 0.5), s0 and s1 and s1["t"] - s0["t"])
    T.set(TM1_OpReset=True)
    time.sleep(0.5)
    T.check("reset refused while the feedback is still there", rd("TM1_Fault")["TM1_Fault"])
    T.set(TM1_RunFb=False)
    T.set(TM1_OpReset=True)
    time.sleep(0.5)
    v = rd("TM1_Fault", "TM1_RunCmd")
    T.check("reset accepted once it is gone, motor stays off", not v["TM1_Fault"] and not v["TM1_RunCmd"], v)


def M7(T):
    """fault 4: overload relay opens while running: off at once; reset refused while it is open; no restart in Man"""
    motor_clean(T)
    T.set(TM1_OpMode=1)                              # not in Sim: a simulated motor has a healthy overload relay
    T.set(TM1_OpStart=True)
    T.set(TM1_RunFb=True)
    T.watch(["TM1_Running"], lambda s: s["TM1_Running"], 4)
    T.set(TM1_OvlOk=False)
    s = T.watch(["TM1_RunCmd", "TM1_Fault", "TM1_FaultCode"], lambda s: s["TM1_Fault"], 2)
    T.check("fault 4, run command off", bool(s) and s["TM1_FaultCode"] == 4 and not s["TM1_RunCmd"], s)
    T.set(TM1_RunFb=False)
    T.set(TM1_OpReset=True)
    time.sleep(0.5)
    T.check("reset refused while the relay is open", rd("TM1_Fault")["TM1_Fault"])
    T.set(TM1_OvlOk=True)
    T.set(TM1_OpReset=True)
    T.watch(["TM1_RunCmd", "TM1_Fault"], None, 3)
    T.check("reset accepted, no restart in Man", not T.samples[-1]["TM1_Fault"] and not any(x["TM1_RunCmd"] for x in T.samples[-20:]))


def M8(T):
    """a missing permissive blocks a start (Man) and does not start by itself when it comes back"""
    motor_clean(T)
    T.set(TM1_Sim=True, TM1_OpMode=1, TM1_Perm1=False)
    T.set(TM1_OpStart=True)
    T.watch(["TM1_RunCmd"], None, 2)
    T.check("no start without the permissive", not any(x["TM1_RunCmd"] for x in T.samples))
    T.set(TM1_Perm1=True)
    T.watch(["TM1_RunCmd"], None, 2)
    T.check("permissive back: still off (the refused start is not remembered)", not any(x["TM1_RunCmd"] for x in T.samples))
    T.set(TM1_OpStart=True)
    T.check("a new start runs", bool(T.watch(["TM1_RunCmd"], lambda s: s["TM1_RunCmd"], 2)))
    T.set(TM1_Perm1=False)
    T.watch(["TM1_RunCmd"], None, 2)
    T.check("a permissive lost while running does not stop", all(x["TM1_RunCmd"] for x in T.samples[-10:]))


def M9(T):
    """Local: the start button acts on its rising edge (held: no restart after a trip reset, after LocStop, on
    entering Local); LocStop stops; the start limit holds a local start too"""
    motor_clean(T)
    T.set(TM1_Sim=True, TM1_LocStart=True)           # the button held while still in remote
    time.sleep(0.5)                                  # two writes inside one cycle would be a press at the switch-over
    T.set(TM1_LocRem=False)
    T.watch(["TM1_RunCmd", "TM1_Mode"], None, 2)
    T.check("entering Local with the start held: no start", T.samples[-1]["TM1_Mode"] == 3 and not any(x["TM1_RunCmd"] for x in T.samples))
    T.set(TM1_LocStart=False)
    time.sleep(0.3)
    T.set(TM1_LocStart=True)                         # pressed and held from here on
    T.check("pressed: runs", bool(T.watch(["TM1_RunCmd"], lambda s: s["TM1_RunCmd"], 2)))
    T.set(TM1_SafIlk1=False)
    T.watch(["TM1_Tripped"], lambda s: s["TM1_Tripped"], 2)
    T.set(TM1_SafIlk1=True)
    T.set(TM1_OpReset=True)
    T.watch(["TM1_RunCmd", "TM1_Tripped"], None, 3)
    T.check("trip reset with the start still held: trip gone, no start",
            not T.samples[-1]["TM1_Tripped"] and not any(x["TM1_RunCmd"] for x in T.samples[-20:]))
    T.set(TM1_LocStart=False)
    time.sleep(0.3)
    T.set(TM1_LocStart=True)
    T.check("pressed again: runs", bool(T.watch(["TM1_RunCmd"], lambda s: s["TM1_RunCmd"], 2)))
    T.set(TM1_LocStop=False)
    T.check("LocStop stops", bool(T.watch(["TM1_RunCmd"], lambda s: not s["TM1_RunCmd"], 2)))
    T.set(TM1_LocStop=True)
    T.watch(["TM1_RunCmd"], None, 2)
    T.check("LocStop let go with the start still held: no start", not any(x["TM1_RunCmd"] for x in T.samples[-10:]))
    # the start limit: starts in Sim are not counted (on build 191538 this row passed only because
    # memtest had left TM1's start ages at "just now"): two real local starts with feedback, then the third
    # a 15 s window, waited out first: real starts of the tests before (M4, the restart) must not count here
    T.set(TM1_LocStart=False, TM1_Sim=False, TM1_StartWin=15.0, TM1_MaxStarts=2)
    time.sleep(15.5)
    for n in (1, 2):
        T.set(TM1_LocStart=True)
        T.check("real local start %d inside the window runs" % n, bool(T.watch(["TM1_RunCmd"], lambda s: s["TM1_RunCmd"], 2)))
        T.set(TM1_RunFb=True)
        time.sleep(0.5)
        T.set(TM1_LocStop=False, TM1_LocStart=False)
        T.watch(["TM1_RunCmd"], lambda s: not s["TM1_RunCmd"], 2)
        T.set(TM1_RunFb=False)
        time.sleep(0.3)
        T.set(TM1_LocStop=True)
        time.sleep(0.3)
    T.set(TM1_LocStart=True)
    T.watch(["TM1_RunCmd", "TM1_StartInh"], None, 2)
    T.check("third local start inside the window: refused, StartInh", T.samples[-1]["TM1_StartInh"] and not any(x["TM1_RunCmd"] for x in T.samples[-10:]))
    T.set(TM1_LocStart=False)


def M10(T):
    """ResetIn acts on its rising edge: resets a healed trip once; held, it does not reset the next one"""
    motor_clean(T)
    T.set(TM1_SafIlk1=False)
    T.watch(["TM1_Tripped"], lambda s: s["TM1_Tripped"], 2)
    T.set(TM1_SafIlk1=True)
    time.sleep(0.5)
    T.check("healed, still tripped", rd("TM1_Tripped")["TM1_Tripped"])
    T.save("TM1_ResetIn")
    T.set(TM1_ResetIn=True)
    T.check("ResetIn: trip cleared", bool(T.watch(["TM1_Tripped"], lambda s: not s["TM1_Tripped"], 2)))
    T.set(TM1_SafIlk1=False)
    time.sleep(0.5)
    T.set(TM1_SafIlk1=True)
    T.watch(["TM1_Tripped"], None, 3)
    T.check("ResetIn still held: the next trip stays", all(x["TM1_Tripped"] for x in T.samples[-10:]))
    T.set(TM1_ResetIn=False)
    T.set(TM1_OpReset=True)


def M11(T):
    """MaxStarts above the history size (20) is limited and shown: ParLim and Status bit 10; 0 = no limit"""
    motor_clean(T)
    def lim():
        time.sleep(0.5)
        v = rd("TM1_ParLim", "TM1_Status")
        T.samples.append(v)
        return bool(v["TM1_ParLim"]) and (int(v["TM1_Status"]) // 1024) % 2 == 1, v
    T.set(TM1_MaxStarts=33)
    T.check("MaxStarts 33: ParLim, Status bit 10", lim()[0])
    T.set(TM1_MaxStarts=32)
    ok, v = lim()
    T.check("MaxStarts 32: not limited", not v["TM1_ParLim"] and (int(v["TM1_Status"]) // 1024) % 2 == 0, v)
    T.set(TM1_MaxStarts=-1)
    T.check("MaxStarts -1: ParLim (acts as 0)", lim()[0])
    T.set(TM1_MaxStarts=0, TM1_FbTime=0.0)
    T.check("FbTime 0 (below one cycle): ParLim", lim()[0])
    T.set(TM1_FbTime=5.0, TM1_FbLoss=0.05)
    T.check("FbLoss 0.05 s (below one cycle): ParLim", lim()[0])
    T.set(TM1_FbLoss=1.0)
    T.check("all back in range: not limited", not lim()[0])
    T.set(TM1_MaxStarts=0, TM1_Sim=True, TM1_OpMode=1)
    for i in range(3):
        T.set(TM1_OpStart=True)
        T.watch(["TM1_RunCmd"], lambda s: s["TM1_RunCmd"], 2)
        T.set(TM1_OpStop=True)
        T.watch(["TM1_RunCmd"], lambda s: not s["TM1_RunCmd"], 2)
    T.check("MaxStarts 0: three starts in a row, never inhibited", not rd("TM1_StartInh")["TM1_StartInh"])


def M12(T):
    """the start limit with 20 starts (the demo pump's setting) and a full history of 32: the 21st / the 33rd refused"""
    motor_clean(T)
    T.set(TM1_Sim=False, TM1_OpMode=1, TM1_StartWin=120.0, TM1_MaxStarts=20)  # real starts (Sim ones are not counted)
    time.sleep(121.0)                                # the starts of the tests before age out of the window: the history
                                                     # cannot be cleared from outside (the first run failed its first check without this wait)

    def starts(n):
        ok = 0
        for i in range(n):
            T.set(TM1_OpStart=True)
            if T.watch(["TM1_RunCmd"], lambda s: s["TM1_RunCmd"], 1.5):
                ok += 1
            T.set(TM1_OpStop=True)
            T.watch(["TM1_RunCmd"], lambda s: not s["TM1_RunCmd"], 1.5)
        return ok
    T.check("MaxStarts 20: 20 starts accepted", starts(20) == 20)
    T.check("the 21st refused, StartInh", starts(1) == 0 and rd("TM1_StartInh")["TM1_StartInh"])
    T.set(TM1_MaxStarts=32)
    time.sleep(0.3)
    T.check("MaxStarts 32: 12 more accepted (32 in the window)", starts(12) == 12)
    T.check("the 33rd refused, StartInh, not ParLim", starts(1) == 0 and rd("TM1_StartInh")["TM1_StartInh"] and not rd("TM1_ParLim")["TM1_ParLim"])
    T.set(TM1_MaxStarts=0)
    time.sleep(0.3)
    T.check("MaxStarts 0: no limit, starts again", starts(1) == 1)


def M13(T):
    """Local -> Man keeps the run state (running stays running, stopped stays stopped)"""
    motor_clean(T)
    T.set(TM1_Sim=True, TM1_OpMode=1)
    T.set(TM1_LocRem=False)
    time.sleep(0.5)
    T.set(TM1_LocStart=True)
    T.watch(["TM1_RunCmd"], lambda s: s["TM1_RunCmd"], 2)
    T.set(TM1_LocStart=False)
    T.samples.clear()
    T.set(TM1_LocRem=True)
    T.watch(["TM1_RunCmd", "TM1_Mode"], None, 2)
    T.check("running in Local -> Man: runs on without a gap", T.samples[-1]["TM1_Mode"] == 1 and all(x["TM1_RunCmd"] for x in T.samples))
    T.set(TM1_OpStop=True)
    T.watch(["TM1_RunCmd"], lambda s: not s["TM1_RunCmd"], 2)
    T.set(TM1_LocRem=False)
    time.sleep(0.5)
    T.samples.clear()
    T.set(TM1_LocRem=True)
    T.watch(["TM1_RunCmd"], None, 2)
    T.check("stopped in Local -> Man: stays stopped", not any(x["TM1_RunCmd"] for x in T.samples))


# ------------------------------------------------------------------------------------------------ VALVE
VALVE_FREE = dict(TV1_AutoCmd=False, TV1_ZSO=False, TV1_ZSC=True, TV1_Ilk1=True, TV1_Ilk2=True, TV1_Sim=False,
                  TV1_OpMode=2, TV1_TravTime=15.0)


def valve_clean(T):
    T.save(*VALVE_FREE)
    T.set(**VALVE_FREE)
    T.set(TV1_OpReset=True)
    time.sleep(0.5)


def V1(T):
    """Auto open, ZSO stuck at 0: FaultCode 1 at 15 s +-1, output to the fail position"""
    valve_clean(T)
    T.set(TV1_AutoCmd=True)
    s0 = T.watch(["TV1_OpenCmd"], lambda s: s["TV1_OpenCmd"], 2)
    T.set(TV1_ZSC=False)
    s1 = T.watch(["TV1_Fault", "TV1_FaultCode", "TV1_Out"], lambda s: s["TV1_Fault"], 20, every=0.1)
    T.check("code 1", s1 and s1["TV1_FaultCode"] == 1)
    T.check("at 15 s +-1", s0 and s1 and near(s1["t"] - s0["t"], 15.0, 1.0), s0 and s1 and s1["t"] - s0["t"])
    T.check("fail position", s1 and not s1["TV1_Out"])


def V2(T):
    """Man open, Ilk2 0, then 1: fail position in one cycle, FirstOut 2; stays until OpOpen"""
    valve_clean(T)
    T.set(TV1_OpMode=1)
    T.set(TV1_OpOpen=True)
    T.watch(["TV1_Out"], lambda s: s["TV1_Out"], 2)
    T.set(TV1_ZSC=False, TV1_ZSO=True)
    time.sleep(1.0)
    n = _cycles(T, 5, lambda: T.set(TV1_Ilk2=False))
    T.check("fail position in the cycle the interlock is seen, or the next (cycles counted in the controller)", n is not None and n <= 1, n)
    T.check("solenoid de-energised", not rd("TV1_Out")["TV1_Out"])
    T.set(TV1_ZSO=False, TV1_ZSC=True)
    T.check("FirstOut 2", rd("TV1_FirstOut")["TV1_FirstOut"] == 2)
    T.set(TV1_Ilk2=True)
    T.watch(["TV1_Out"], None, 3)
    T.check("stays at the fail position", all(not s["TV1_Out"] for s in T.samples[-15:]))
    T.set(TV1_OpOpen=True)
    T.check("OpOpen opens", bool(T.watch(["TV1_Out"], lambda s: s["TV1_Out"], 2)))


def V3(T):
    """both limit switches: fault 3 after 1 s"""
    valve_clean(T)
    s0 = rd()
    T.set(TV1_ZSO=True, TV1_ZSC=True)
    s1 = T.watch(["TV1_Fault", "TV1_FaultCode"], lambda s: s["TV1_Fault"], 4)
    T.check("code 3", s1 and s1["TV1_FaultCode"] == 3)
    T.check("after 1 s", s1 and near(s1["t"] - s0["t"], 1.0, 0.2), s1 and s1["t"] - s0["t"])


# ------------------------------------------------------------------------------------------------ ANALOG
ANALOG_FREE = dict(TA1_Raw=4.0, TA1_Supp=False, TA1_Sim=False, TA1_FiltT=2.0, TA1_LimHH=90.0, TA1_LimH=80.0,
                   TA1_LimL=20.0, TA1_LimLL=10.0, TA1_Hyst=1.0, TA1_DlyHL=5.0, TA1_DlyHHLL=2.0)


def V4(T):
    """FailPos 1 (fail open): closed = energised; an interlock de-energises: the valve goes open"""
    T.save("TV1_FailPos")
    valve_clean(T)
    T.set(TV1_FailPos=True)
    time.sleep(1.0)
    v = rd("TV1_Out", "TV1_OpenCmd", "TV1_Closed")
    T.check("commanded closed: solenoid energised, at the closed end", v["TV1_Out"] and not v["TV1_OpenCmd"] and v["TV1_Closed"], v)
    T.set(TV1_Ilk1=False)
    s = T.watch(["TV1_Out", "TV1_OpenCmd", "TV1_IlkAct"], lambda s: not s["TV1_Out"], 1)
    T.check("interlock: de-energised, commanded open, IlkAct", bool(s) and s["TV1_OpenCmd"] and s["TV1_IlkAct"], s)
    T.set(TV1_ZSC=False, TV1_ZSO=True)               # the valve arrives at its fail position
    T.set(TV1_Ilk1=True)
    time.sleep(1.0)
    T.set(TV1_ZSO=False, TV1_ZSC=True)               # and back to closed in Auto
    time.sleep(1.0)
    v = rd("TV1_Fault", "TV1_Out")
    T.check("interlock healed: back to closed (energised), no fault", v["TV1_Out"] and not v["TV1_Fault"], v)
    T.set(TV1_FailPos=False)


def V5(T):
    """fault 2: commanded closed, ZSO stays: not closed after TravTime (3 s for the test)"""
    valve_clean(T)
    T.set(TV1_TravTime=3.0, TV1_AutoCmd=True)
    T.set(TV1_ZSC=False, TV1_ZSO=True)
    time.sleep(1.0)
    v = rd("TV1_Opened", "TV1_Fault")                # one read (two whole reads differed in their time stamp t)
    T.check("open, no fault", v["TV1_Opened"] and not v["TV1_Fault"], v)
    T.set(TV1_AutoCmd=False)
    s0 = T.watch(["TV1_OpenCmd"], lambda s: not s["TV1_OpenCmd"], 2)
    s1 = T.watch(["TV1_Fault", "TV1_FaultCode"], lambda s: s["TV1_Fault"], 6, every=0.05)
    T.check("code 2", s1 and s1["TV1_FaultCode"] == 2, s1 and s1["TV1_FaultCode"])
    T.check("at 3 s +-0.3", s0 and s1 and near(s1["t"] - s0["t"], 3.0, 0.3), s0 and s1 and s1["t"] - s0["t"])
    T.set(TV1_ZSO=False, TV1_ZSC=True)
    T.set(TV1_OpReset=True)


def V6(T):
    """fault 4: at rest closed, the closed limit is lost without a command: fault after 2 s; and TravTime 0 is limited"""
    valve_clean(T)
    time.sleep(1.0)
    s0 = rd()
    T.set(TV1_ZSC=False)
    s1 = T.watch(["TV1_Fault", "TV1_FaultCode"], lambda s: s["TV1_Fault"], 5, every=0.05)
    T.check("code 4", s1 and s1["TV1_FaultCode"] == 4, s1 and s1["TV1_FaultCode"])
    T.check("at 2 s (2.0 .. 2.4 over REST)", s1 and 1.95 <= s1["t"] - s0["t"] <= 2.4, s1 and s1["t"] - s0["t"])
    T.set(TV1_ZSC=True)
    T.set(TV1_OpReset=True)
    time.sleep(0.5)
    v = rd("TV1_Fault", "TV1_Unack")
    T.check("reset: fault gone, and acknowledged by the reset", not v["TV1_Fault"] and not v["TV1_Unack"], v)
    T.set(TV1_TravTime=0.0)
    time.sleep(0.5)
    v = rd("TV1_ParLim", "TV1_Status")
    T.check("TravTime 0: ParLim, Status bit 10", v["TV1_ParLim"] and (int(v["TV1_Status"]) // 1024) % 2 == 1, v)
    T.set(TV1_TravTime=15.0)
    time.sleep(0.5)
    T.check("TravTime 15: not limited", not rd("TV1_ParLim")["TV1_ParLim"])


def ma(pct):
    return 4.0 + 16.0 * pct / 100.0


def analog_clean(T, **over):
    T.save(*ANALOG_FREE)
    T.set(**dict(ANALOG_FREE, **over))
    T.set(TA1_OpReset=True)
    time.sleep(1.0)


def A1(T):
    """4 / 12 / 20 mA -> 0 / 50 / 100 +-0.1; step 4 -> 20 mA: 63 % after 2 s +-0.2"""
    analog_clean(T)
    for raw, want in ((4.0, 0.0), (12.0, 50.0), (20.0, 100.0)):
        T.set(TA1_Raw=raw)
        time.sleep(20.0)                             # 10 filter time constants: 50 x e^-10 is far below 0.1
        v = rd("TA1_Pv")["TA1_Pv"]
        T.samples.append({"raw": raw, "Pv": v})
        T.check("%g mA -> %g" % (raw, want), abs(v - want) <= 0.1, v)
    T.set(TA1_Raw=4.0)
    time.sleep(20.0)
    s0 = rd()
    T.set(TA1_Raw=20.0)
    s1 = T.watch(["TA1_Pv"], lambda s: s["TA1_Pv"] >= 63.2, 5, every=0.05)
    T.check("63 % after 2 s +-0.2", s1 and near(s1["t"] - s0["t"], 2.0, 0.2), s1 and s1["t"] - s0["t"])


def A2(T):
    """FiltT 0; 81 for 4 s, 79.5, 81 for 6 s, 79.5, 78.9: no H at 4 s, H at 5 s, held, clear at 78.9"""
    analog_clean(T, TA1_FiltT=0.0, TA1_Raw=ma(50.0))
    T.set(TA1_Raw=ma(81.0))
    T.watch(["TA1_H"], None, 4.0)
    T.check("no H at 4 s", not any(s["TA1_H"] for s in T.samples))
    T.set(TA1_Raw=ma(79.5))
    time.sleep(0.5)
    s0 = rd()
    T.set(TA1_Raw=ma(81.0))
    s1 = T.watch(["TA1_H"], lambda s: s["TA1_H"], 7)
    T.check("H at 5 s", s1 and near(s1["t"] - s0["t"], 5.0, 0.2), s1 and s1["t"] - s0["t"])
    time.sleep(1.0)
    T.set(TA1_Raw=ma(79.5))
    T.watch(["TA1_H"], None, 2)
    T.check("held at 79.5", all(s["TA1_H"] for s in T.samples[-10:]))
    T.set(TA1_Raw=ma(78.9))
    T.check("clear at 78.9", bool(T.watch(["TA1_H"], lambda s: not s["TA1_H"], 1)))


def A3(T):
    """91 for 1.5 s: no HH; then Supp 1 and 91 for 3 s: HH 1 without AlmHH"""
    analog_clean(T, TA1_FiltT=0.0, TA1_Raw=ma(50.0))
    T.set(TA1_Raw=ma(91.0))
    T.watch(["TA1_HH"], None, 1.5)
    T.check("no HH after 1.5 s", not any(s["TA1_HH"] for s in T.samples))
    T.set(TA1_Raw=ma(50.0))
    time.sleep(0.5)
    T.set(TA1_Supp=True, TA1_Raw=ma(91.0))
    T.watch(["TA1_HH", "TA1_AlmHH"], None, 3)
    T.check("HH 1", T.samples[-1]["TA1_HH"])
    T.check("no AlmHH", not any(s.get("TA1_AlmHH") for s in T.samples))


def A4(T):
    """3.0 mA (wire break): Bad after 0.5 s +-0.2, Pv held, AlmBad, no limit alarm"""
    analog_clean(T, TA1_FiltT=2.0, TA1_Raw=ma(50.0))
    time.sleep(10.0)
    before = rd("TA1_Pv")["TA1_Pv"]
    s0 = rd()
    T.set(TA1_Raw=3.0)
    s1 = T.watch(["TA1_Bad", "TA1_Pv", "TA1_AlmBad", "TA1_AlmL", "TA1_AlmLL"], lambda s: s["TA1_Bad"], 2, every=0.02)
    T.check("Bad after 0.5 s +-0.2", s1 and near(s1["t"] - s0["t"], 0.5, 0.2), s1 and s1["t"] - s0["t"])
    T.watch(["TA1_Bad", "TA1_Pv", "TA1_AlmBad", "TA1_AlmL", "TA1_AlmLL"], None, 8)
    T.check("Pv held", all(abs(s["TA1_Pv"] - before) < 0.2 for s in T.samples[-50:]), before)
    T.check("AlmBad", T.samples[-1]["TA1_AlmBad"])
    T.check("no limit alarm", not any(s.get("TA1_AlmL") or s.get("TA1_AlmLL") for s in T.samples))


def A5(T):
    """SubstMode 1: while bad the value is SubstVal, marked forced (Status bit 2); back to the measurement after"""
    T.save("TA1_SubstMode", "TA1_SubstVal")
    analog_clean(T, TA1_FiltT=0.0, TA1_Raw=ma(50.0))
    T.set(TA1_SubstMode=1, TA1_SubstVal=33.0)
    T.set(TA1_Raw=3.0)
    s = T.watch(["TA1_Bad", "TA1_Pv", "TA1_Status"], lambda s: s["TA1_Bad"], 2)
    time.sleep(0.5)
    v = rd("TA1_Pv", "TA1_Status", "TA1_Bad")
    T.check("bad: Pv = SubstVal 33, Status bit 1", bool(s) and abs(v["TA1_Pv"] - 33.0) < 0.01 and (int(v["TA1_Status"]) // 2) % 2 == 1, v)
    T.set(TA1_Raw=ma(50.0))
    s = T.watch(["TA1_Bad", "TA1_Pv"], lambda s: not s["TA1_Bad"] and abs(s["TA1_Pv"] - 50.0) < 0.2, 3)
    T.check("good again: Pv = the measurement", bool(s), s)
    T.set(TA1_SubstMode=0)


def A6(T):
    """limited parameters are shown: limits out of order, RawHi = RawLo; OpReset during a wire break keeps the last good value"""
    T.save("TA1_RawHi")
    analog_clean(T, TA1_FiltT=0.0, TA1_Raw=ma(50.0))

    def lim():
        time.sleep(0.5)
        v = rd("TA1_ParLim", "TA1_Status", "TA1_Pv")
        T.samples.append(v)
        return bool(v["TA1_ParLim"]) and (int(v["TA1_Status"]) // 1024) % 2 == 1, v
    T.check("limits in order: not limited", not lim()[0])
    T.set(TA1_LimH=95.0)                             # above LimHH 90
    T.check("LimH above LimHH: ParLim, Status bit 10", lim()[0])
    T.set(TA1_LimH=80.0, TA1_LimLL=25.0)             # above LimL 20
    T.check("LimLL above LimL: ParLim", lim()[0])
    T.set(TA1_LimLL=10.0, TA1_RawHi=4.0)
    ok, v = lim()
    T.check("RawHi = RawLo: ParLim, value = EuLo", ok and abs(v["TA1_Pv"]) < 0.01, v)
    T.set(TA1_RawHi=20.0)
    T.check("back in range: not limited", not lim()[0])
    time.sleep(1.0)
    T.set(TA1_Raw=3.0)
    T.watch(["TA1_Bad"], lambda s: s["TA1_Bad"], 2)
    T.set(TA1_OpReset=True)
    time.sleep(0.5)
    v = rd("TA1_Pv", "TA1_Bad", "TA1_Unack")
    T.check("OpReset during the wire break: Pv still the last good value 50, bad, acknowledged", abs(v["TA1_Pv"] - 50.0) < 0.2 and v["TA1_Bad"] and not v["TA1_Unack"], v)
    T.set(TA1_Raw=ma(50.0))


# ------------------------------------------------------------------------------------------------ PID
PID_FREE = dict(TP1_Pv=50.0, TP1_PvBad=False, TP1_SpExt=50.0, TP1_TrkOn=False, TP1_TrkVal=0.0, TP1_Sim=False,
                TP1_OpMode=1, TP1_OpSp=50.0, TP1_OpOut=0.0, TP1_Kp=2.0, TP1_Ti=120.0, TP1_SpRate=10.0)


def pid_clean(T, **over):
    """own stage for TP1: Man first (entering Man copies the output into OpOut), then the values; the set value
    jumps to OpSp with the ramp off, then the ramp is set"""
    T.save(*PID_FREE)
    T.set(TP1_OpMode=1)
    time.sleep(0.3)
    st = dict(PID_FREE, **over)
    st.pop("TP1_OpMode")
    rate = st.pop("TP1_SpRate")
    T.set(TP1_SpRate=0.0, **st)
    time.sleep(0.5)
    T.set(TP1_SpRate=rate)
    time.sleep(0.5)


def jump(samples, key):
    vals = [s[key] for s in samples if key in s]
    return max([abs(b - a) for a, b in zip(vals, vals[1:])] or [0.0])


def P1(T):
    """demo loop Auto, LT01 wire break, healed: Out = SafeOut in 1 s; resumes, step < 0.5 %"""
    demo_start(T, 1.0)
    s = T.watch(["LT01_Pv", "LIC01_Out", "XV01_Opened"], lambda s: s["LIC01_Out"] > 5.0, 180, every=1.0)
    T.check("in control before the break", bool(s), s and s["LIC01_Out"])
    s0 = rd()
    T.set(T01_HkWire=True)
    s1 = T.watch(["LIC01_Out", "LIC01_Forced", "LT01_Bad"], lambda s: s["LIC01_Out"] <= 0.01, 3, every=0.05)
    T.check("Out = SafeOut in 1 s", s1 and s1["t"] - s0["t"] <= 1.0 + CYCLE, s1 and s1["t"] - s0["t"])
    time.sleep(3.0)
    T.set(T01_HkWire=False)
    n = len(T.samples)
    T.watch(["LIC01_Out", "LIC01_Forced", "LT01_Bad"], None, 6, every=0.05)
    T.check("resumes without a step", jump(T.samples[n:], "LIC01_Out") < 0.5, jump(T.samples[n:], "LIC01_Out"))


def P2(T):
    """Man 40 % with Pv 10 off Sp -> Auto; Auto -> Man: output step < 0.5 % at both"""
    pid_clean(T, TP1_Pv=60.0, TP1_OpOut=40.0)
    T.watch(["TP1_Out"], None, 1)
    n = len(T.samples)
    T.set(TP1_OpMode=2)
    T.watch(["TP1_Out", "TP1_Mode"], None, 2, every=0.05)
    T.check("Man -> Auto step < 0.5", jump(T.samples[n - 1:], "TP1_Out") < 0.5, jump(T.samples[n - 1:], "TP1_Out"))
    n = len(T.samples)
    T.set(TP1_OpMode=1)
    T.watch(["TP1_Out", "TP1_Mode"], None, 2, every=0.05)
    T.check("Auto -> Man step < 0.5", jump(T.samples[n - 1:], "TP1_Out") < 0.5, jump(T.samples[n - 1:], "TP1_Out"))


def P3(T):
    """Out at OutHi 300 s by a fixed error, then reversed: leaves OutHi within 5 s; I frozen at the limit"""
    pid_clean(T, TP1_Pv=80.0, TP1_OpOut=100.0)       # e = +30 %: drives the output up; enter Auto at OutHi
    T.set(TP1_OpMode=2)
    T.watch(["TP1_Out", "TP1_AtLim"], None, 300, every=5.0)
    T.check("at OutHi for 300 s", all(s["TP1_Out"] >= 99.99 and s["TP1_AtLim"] for s in T.samples[1:]))
    s0 = rd()
    T.set(TP1_Pv=20.0)
    s1 = T.watch(["TP1_Out"], lambda s: s["TP1_Out"] < 99.9, 8, every=0.1)
    T.check("leaves OutHi within 5 s (I frozen: without it I would have grown by 150 %)",
            s1 and s1["t"] - s0["t"] <= 5.0, s1 and s1["t"] - s0["t"])


def P4(T):
    """OpSp 50 -> 70: Sp at 70 after 120 s +-6, Out without a jump"""
    pid_clean(T, TP1_Pv=50.0, TP1_OpOut=50.0)
    T.set(TP1_OpMode=2)
    time.sleep(2.0)
    s0 = rd()
    n = len(T.samples)
    T.set(TP1_OpSp=70.0)
    s1 = T.watch(["TP1_Sp", "TP1_Out"], lambda s: s["TP1_Sp"] >= 69.999, 140, every=0.5)
    T.check("Sp at 70 after 120 s +-6", s1 and near(s1["t"] - s0["t"], 120.0, 6.0), s1 and s1["t"] - s0["t"])
    T.check("Out without a jump", jump(T.samples[n:], "TP1_Out") < 0.5, jump(T.samples[n:], "TP1_Out"))
    T.set(TP1_OpMode=1)


def PC(T):
    """cascade: Sp follows SpExt (ramped); leaving Cas copies Sp to OpSp"""
    pid_clean(T, TP1_SpRate=60.0, TP1_OpOut=60.0)    # output in mid range: at a limit it could not jump anyway
    T.set(TP1_OpMode=2)
    time.sleep(2.0)
    T.samples.clear()
    T.set(TP1_OpMode=3, TP1_SpExt=70.0)
    s = T.watch(["TP1_Sp", "TP1_Mode", "TP1_Out"], lambda s: s["TP1_Sp"] >= 69.999, 30, every=0.1)
    T.check("Sp follows SpExt", bool(s))
    T.check("Auto -> Cas and the ramp: output moves, without a jump (largest step %.2f %% between samples, %.1f -> %.1f %%)"
            % (jump(T.samples, "TP1_Out"), T.samples[0]["TP1_Out"], T.samples[-1]["TP1_Out"]),
            jump(T.samples, "TP1_Out") < 1.0 and abs(T.samples[0]["TP1_Out"] - T.samples[-1]["TP1_Out"]) > 5.0)
    T.samples.clear()
    T.set(TP1_OpMode=2)
    T.watch(["TP1_Out"], None, 1.0, every=0.1)
    T.check("Cas -> Auto: output without a jump", jump(T.samples, "TP1_Out") < 0.5)
    v = rd("TP1_OpSp", "TP1_Sp")
    T.samples.append(v)
    T.check("leaving Cas: OpSp = Sp", abs(v["TP1_OpSp"] - v["TP1_Sp"]) < 0.01)
    T.set(TP1_OpMode=1)


def PT(T):
    """tracking: output = TrkVal; back to Auto without a jump"""
    pid_clean(T, TP1_Pv=55.0, TP1_OpOut=40.0)
    T.set(TP1_OpMode=2)
    time.sleep(1.0)
    T.set(TP1_TrkVal=30.0, TP1_TrkOn=True)
    s = T.watch(["TP1_Out", "TP1_Trk"], lambda s: abs(s["TP1_Out"] - 30.0) < 0.01, 2)
    T.check("Out = TrkVal", bool(s))
    n = len(T.samples)
    T.set(TP1_TrkOn=False)
    T.watch(["TP1_Out", "TP1_Trk"], None, 2, every=0.05)
    T.check("back without a jump", jump(T.samples[n - 1:], "TP1_Out") < 0.5, jump(T.samples[n - 1:], "TP1_Out"))
    T.set(TP1_OpMode=1)


def SIM(T):
    """Sim per type: motor feedback after 1 s with Output held 0; valve limits after 5 s; analog = SimVal; PID loop-back"""
    motor_clean(T)
    valve_clean(T)
    analog_clean(T)
    pid_clean(T)
    T.set(TM1_Sim=True, TM1_OpMode=1)
    s0 = rd()
    T.set(TM1_OpStart=True)
    s = T.watch(["TM1_Running", "TM1_Out"], lambda s: s["TM1_Running"], 3)
    T.check("motor: Running after 1 s", s and near(s["t"] - s0["t"], 1.0, 0.2), s and s["t"] - s0["t"])
    T.check("motor: Output held 0", not any(x.get("TM1_Out") for x in T.samples))
    T.set(TM1_OpStop=True, TV1_Sim=True, TV1_AutoCmd=True)
    s0 = rd()
    s = T.watch(["TV1_Opened", "TV1_Out"], lambda s: s["TV1_Opened"], 8)
    T.check("valve: Opened after 5 s", s and near(s["t"] - s0["t"], 5.0, 0.3), s and s["t"] - s0["t"])
    T.set(TA1_Sim=True, TA1_SimVal=42.0)
    time.sleep(0.5)
    T.check("analog: Pv = SimVal", abs(rd("TA1_Pv")["TA1_Pv"] - 42.0) < 0.01)
    T.set(TP1_Sim=True, TP1_OpMode=1, TP1_OpOut=80.0)
    a = rd("TP1_PvUsed")["TP1_PvUsed"]
    time.sleep(10.0)
    b = rd("TP1_PvUsed")["TP1_PvUsed"]
    T.samples.append({"PvUsed_before": a, "PvUsed_after": b})
    T.check("PID: loop-back PV moves", abs(b - a) > 1.0, b - a)


# ------------------------------------------------------------------------------------------------ demo plant
HOOKS = ["T01_HkWire", "T01_HkLshh", "T01_HkOvl", "T01_HkFbBlk", "T01_HkFbStk", "T01_HkXvStk"]


def demo_start(T, level=0.0):
    """own stage of the demo plant: hooks off, every device in Auto and reset, level loaded, then plant run"""
    T.save("RUN", "SupplyOk", "P01_OpMode", "XV01_OpMode", "LIC01_OpMode", "LIC01_OpOut", "LIC01_OpSp", *HOOKS)
    T.set(RUN=False, SupplyOk=True, T01_HkWire=False, T01_HkLshh=False, T01_HkOvl=False, T01_HkFbBlk=False,
          T01_HkFbStk=False, T01_HkXvStk=False, T01_Lvl=level)
    T.set(P01_OpMode=2, XV01_OpMode=2, LIC01_OpMode=2, LIC01_OpSp=50.0, P01_OpReset=True, XV01_OpReset=True,
          LT01_OpReset=True)
    time.sleep(1.0)
    T.set(RUN=True)


def D1(T):
    """empty, plant run: level 50 +-2 % within 15 min, never above 60 %"""
    demo_start(T, 0.0)
    T.watch(["LT01_Pv", "LIC01_Out", "P01_Running", "XV01_Opened"], None, 900, every=2.0)
    peak = max(s["LT01_Pv"] for s in T.samples)
    T.check("never above 60 %", peak <= 60.0, peak)
    T.check("50 +-2 % at 15 min", abs(T.samples[-1]["LT01_Pv"] - 50.0) <= 2.0, T.samples[-1]["LT01_Pv"])


def D2(T):
    """LIC01 Man 0 %: H, then HH stops P01, FirstOut 5; LIC01 Auto: P01 runs again below 89 %"""
    demo_start(T, 1.0)
    time.sleep(30.0)
    T.set(LIC01_OpMode=1)
    T.set(LIC01_OpOut=0.0)
    s = T.watch(["LT01_Pv", "LT01_H", "LT01_HH", "P01_RunCmd", "P01_FirstOut"], lambda s: s["LT01_HH"], 200, every=0.5)
    T.check("H before HH", any(x.get("LT01_H") for x in T.samples))
    s = T.watch(["LT01_Pv", "LT01_HH", "P01_RunCmd", "P01_FirstOut"], lambda s: not s["P01_RunCmd"], 3, every=0.1)
    T.check("HH stops P01, FirstOut 5", s and s["P01_FirstOut"] == 5, s and s["P01_FirstOut"])
    T.set(LIC01_OpMode=2)
    s = T.watch(["LT01_Pv", "LT01_HH", "P01_RunCmd"], lambda s: s["P01_RunCmd"], 300, every=0.5)
    T.check("P01 runs again below 89 %", s and s["LT01_Pv"] < 89.0 + 0.2, s and s["LT01_Pv"])


def D3(T):
    """LSHH01: P01 tripped until reset"""
    demo_start(T, 1.0)
    time.sleep(10.0)
    T.set(T01_HkLshh=True)
    s = T.watch(["P01_Tripped", "P01_RunCmd", "P01_FirstOut"], lambda s: s["P01_Tripped"], 3)
    T.check("tripped, FirstOut 1", bool(s) and not s["P01_RunCmd"] and s["P01_FirstOut"] == 1, s)
    T.set(T01_HkLshh=False)
    T.watch(["P01_Tripped", "P01_RunCmd"], None, 5)
    T.check("stays tripped until reset", all(x["P01_Tripped"] and not x["P01_RunCmd"] for x in T.samples[-20:]))
    T.set(P01_OpReset=True)
    time.sleep(0.5)
    v = rd("P01_Tripped", "P01_StartInh", "P01_StartWait")
    T.samples.append(v)
    T.check("reset clears the trip", not v["P01_Tripped"], v)
    # the pump has just been started by the tests before: its starts-per-hour limit may hold the restart (StartWait)
    wait = 3 + (float(v["P01_StartWait"]) if v["P01_StartInh"] else 0.0)
    T.check("runs after reset (within 3 s, plus the start limit's wait of %.0f s)" % (wait - 3),
            bool(T.watch(["P01_RunCmd"], lambda s: s["P01_RunCmd"], wait)))


def D4(T):
    """LT01 wire break: P01 off, LIC01 0 %"""
    demo_start(T, 1.0)
    time.sleep(30.0)
    T.set(T01_HkWire=True)
    s = T.watch(["LT01_Bad", "P01_RunCmd", "LIC01_Out"], lambda s: s["LT01_Bad"] and not s["P01_RunCmd"], 5)
    T.check("P01 off", bool(s))
    time.sleep(1.0)
    T.check("LIC01 0 %", rd("LIC01_Out")["LIC01_Out"] <= 0.01)
    T.set(T01_HkWire=False)


def P9(T):
    """limited parameters are shown: PvHi = PvLo, SpLo > SpHi, OutLo > OutHi"""
    T.save("TP1_PvHi", "TP1_SpLo", "TP1_OutLo")
    pid_clean(T)

    def lim():
        time.sleep(0.5)
        v = rd("TP1_ParLim", "TP1_Status")
        T.samples.append(v)
        return bool(v["TP1_ParLim"]) and (int(v["TP1_Status"]) // 1024) % 2 == 1
    T.check("in range: not limited", not lim())
    T.set(TP1_PvHi=0.0)
    T.check("PvHi = PvLo: ParLim, Status bit 10", lim())
    T.set(TP1_PvHi=100.0, TP1_SpLo=95.0)
    T.check("SpLo above SpHi: ParLim", lim())
    T.set(TP1_SpLo=10.0, TP1_OutLo=150.0)
    T.check("OutLo above OutHi: ParLim", lim())
    T.set(TP1_OutLo=0.0)
    T.check("back in range: not limited", not lim())


def P10(T):
    """Ti 0: no integral action: a PV step of 5 % moves the output by Kp x 5 = 10 % and it stays there"""
    pid_clean(T, TP1_Ti=0.0, TP1_OpOut=40.0)
    T.set(TP1_OpMode=2)
    time.sleep(2.0)
    a = rd("TP1_Out")["TP1_Out"]
    T.set(TP1_Pv=55.0)
    time.sleep(1.0)
    b = rd("TP1_Out")["TP1_Out"]
    time.sleep(10.0)
    c = rd("TP1_Out")["TP1_Out"]
    T.samples.append({"a": a, "b": b, "c": c})
    T.check("step +5 % PV: output +10 %", abs((b - a) - 10.0) < 0.2, b - a)
    T.check("and no drift in 10 s (no I)", abs(c - b) < 0.05, c - b)
    T.set(TP1_OpMode=1)


def P11(T):
    """Td 10 s (Ti 0): a PV step gives a kick beyond the P step that dies away"""
    T.save("TP1_Td")
    pid_clean(T, TP1_Ti=0.0, TP1_OpOut=40.0)
    T.set(TP1_Td=10.0, TP1_OpMode=2)
    time.sleep(2.0)
    a = rd("TP1_Out")["TP1_Out"]
    T.samples.clear()
    T.set(TP1_Pv=55.0)
    T.watch(["TP1_Out"], None, 12.0, every=0.05)
    peak = max(s["TP1_Out"] for s in T.samples) - a
    end = T.samples[-1]["TP1_Out"] - a
    T.check("peak above the P step of 10 %% (seen +%.1f %%)" % peak, peak > 12.0, peak)
    T.check("settles at the P step: +10 %% (seen +%.1f %%)" % end, abs(end - 10.0) < 0.5, end)
    T.set(TP1_OpMode=1, TP1_Td=0.0)


def P5(T):
    """reverse action (Dir 0): e = Sp - Pv; a PV below the set value drives the output up, above drives it down"""
    T.save("TP1_Dir")
    pid_clean(T, TP1_Pv=40.0, TP1_OpOut=50.0)
    T.set(TP1_Dir=False)
    T.set(TP1_OpMode=2)
    time.sleep(8.0)
    v = rd("TP1_Out", "TP1_Err")
    T.check("Pv 40, Sp 50, reverse: Err +10, output above 50", abs(v["TP1_Err"] - 10.0) < 0.2 and v["TP1_Out"] > 50.5, v)
    T.set(TP1_Pv=60.0)
    time.sleep(1.0)
    a = rd("TP1_Out", "TP1_Err")
    time.sleep(8.0)
    b = rd("TP1_Out", "TP1_Err")
    T.check("Pv 60: Err -10, output falling", abs(b["TP1_Err"] + 10.0) < 0.2 and b["TP1_Out"] < a["TP1_Out"] - 0.5, (a, b))
    T.set(TP1_OpMode=1)
    T.set(TP1_Dir=True)


def P6(T):
    """Out at OutLo 120 s by a fixed error, then reversed: leaves OutLo within 5 s"""
    pid_clean(T, TP1_Pv=20.0, TP1_OpOut=0.0)         # direct: e = -30 %: drives the output down; enter Auto at OutLo
    T.set(TP1_OpMode=2)
    T.watch(["TP1_Out", "TP1_AtLim"], None, 120, every=5.0)
    T.check("at OutLo for 120 s", all(s["TP1_Out"] <= 0.01 and s["TP1_AtLim"] for s in T.samples[1:]))
    s0 = rd()
    T.set(TP1_Pv=80.0)
    s1 = T.watch(["TP1_Out"], lambda s: s["TP1_Out"] > 0.1, 8, every=0.1)
    T.check("leaves OutLo within 5 s", s1 and s1["t"] - s0["t"] <= 5.0, s1 and s1["t"] - s0["t"])


def P7(T):
    """deviation alarm: error 30 % against DevLim 10 %: not before DevDly (5 s for the test), there after; gone inside the limit"""
    T.save("TP1_DevDly", "TP1_DevLim")
    pid_clean(T)
    T.set(TP1_DevDly=5.0, TP1_DevLim=10.0, TP1_OpMode=2)
    time.sleep(1.0)
    s0 = rd()
    T.set(TP1_Pv=80.0)
    T.watch(["TP1_AlmDev"], None, 4.0)
    T.check("no deviation alarm 4 s after", not any(s["TP1_AlmDev"] for s in T.samples))
    s1 = T.watch(["TP1_AlmDev"], lambda s: s["TP1_AlmDev"], 3, every=0.02)
    T.check("alarm at 5 s (5.0 .. 5.4 over REST)", s1 and 4.95 <= s1["t"] - s0["t"] <= 5.4, s1 and s1["t"] - s0["t"])
    T.set(TP1_Pv=52.0)
    T.check("gone inside the limit", bool(T.watch(["TP1_AlmDev"], lambda s: not s["TP1_AlmDev"], 3)))
    T.set(TP1_OpMode=1)


def P8(T):
    """BadAct 0: a bad PV in Auto holds the output (not SafeOut), marked forced; back without a step"""
    T.save("TP1_BadAct", "TP1_SafeOut")
    pid_clean(T, TP1_OpOut=40.0)
    T.set(TP1_BadAct=0, TP1_SafeOut=0.0, TP1_OpMode=2)
    time.sleep(2.0)
    before = rd("TP1_Out")["TP1_Out"]
    T.set(TP1_PvBad=True, TP1_Pv=90.0)               # a bad value that would drive the output if it were used
    T.watch(["TP1_Out", "TP1_Forced"], None, 5)
    T.check("output held at %.1f, Forced" % before, all(abs(s["TP1_Out"] - before) < 0.05 for s in T.samples[-30:]) and T.samples[-1]["TP1_Forced"])
    T.set(TP1_Pv=50.0)
    T.set(TP1_PvBad=False)
    T.watch(["TP1_Out", "TP1_Forced"], None, 3)
    T.check("good again: on from the held output, step < 0.5", jump(T.samples[-25:], "TP1_Out") < 0.5 and not T.samples[-1]["TP1_Forced"])
    T.set(TP1_OpMode=1, TP1_BadAct=1)


def TIM(T):
    """on-delays edge to edge in cycles (controller-side stopwatch): limit H 5 s, motor feedback 5 s, valve travel 15 s"""
    analog_clean(T, TA1_FiltT=0.0, TA1_Raw=ma(50.0))
    _stopwatch(T, 1, "TA1 limit H delay", 5.0, lambda: T.set(TA1_Raw=ma(81.0)))
    T.set(TA1_Raw=ma(50.0))
    motor_clean(T)
    T.set(TM1_OpMode=1)
    _stopwatch(T, 2, "TM1 feedback supervision", 5.0, lambda: T.set(TM1_OpStart=True))
    T.set(TM1_OpReset=True)
    valve_clean(T)
    _stopwatch(T, 3, "TV1 travel supervision", 15.0, lambda: (T.set(TV1_AutoCmd=True), T.set(TV1_ZSC=False)))
    T.set(TV1_AutoCmd=False, TV1_ZSC=True, TV1_OpReset=True)
    T.set(SW_SEL=0)


def RST(T):
    """restart (Stop and warm start from Engineer's cockpit): a latched trip with its first-out, the start history,
    the counters, the operator's mode and a changed parameter are still there; the motor does not run; the trip
    still needs its reset. Needs Engineer connected to this project (as after pxe.sh write)."""
    motor_clean(T)
    T.set(TM1_Sim=False, TM1_OpMode=1, TM1_FbTime=7.0, TM1_StartWin=900.0, TM1_MaxStarts=1)
    T.set(TM1_OpStart=True)                          # a real start (one in Sim is not counted): the test is the contactor
    T.watch(["TM1_RunCmd"], lambda s: s["TM1_RunCmd"], 2)
    T.set(TM1_RunFb=True)
    T.watch(["TM1_Running"], lambda s: s["TM1_Running"], 4)
    T.set(TM1_SafIlk1=False)
    T.watch(["TM1_Tripped"], lambda s: s["TM1_Tripped"], 2)
    T.set(TM1_RunFb=False, TM1_SafIlk1=True)
    T.set(TM1_Sim=True)                              # tripped, no command: Sim on only to show the restart (back to 0)
    time.sleep(1.0)
    # one device of each other type: a latched valve fault, changed limits, a controller in Auto with its own values
    valve_clean(T)
    T.set(TV1_OpMode=1, TV1_TravTime=9.0)
    T.set(TV1_ZSC=False, TV1_ZSO=True)               # both ... no: open without a command = left its end position
    T.watch(["TV1_Fault"], lambda s: s["TV1_Fault"], 5)
    T.set(TV1_ZSO=False, TV1_ZSC=True)
    analog_clean(T, TA1_Raw=ma(50.0))
    T.set(TA1_LimH=77.0, TA1_DlyHL=3.0)
    pid_clean(T)
    T.save("TP1_DevLim")
    T.set(TP1_OpSp=61.0, TP1_Kp=1.5, TP1_DevLim=22.0)
    T.set(TP1_OpMode=2)
    time.sleep(1.0)
    names = ["TM1_Tripped", "TM1_FirstOut", "TM1_StartInh", "TM1_StartWait", "TM1_Starts", "TM1_RunHrs", "TM1_OpMode",
             "TM1_FbTime", "TM1_MaxStarts", "TM1_RunCmd", "TM1_Sim",
             "TV1_Fault", "TV1_FaultCode", "TV1_OpMode", "TV1_TravTime", "TA1_LimH", "TA1_DlyHL",
             "TP1_OpMode", "TP1_OpSp", "TP1_Kp", "TP1_DevLim", "TP1_Out", "TP1_OpOut"]
    before = rd(*names)
    T.samples.append(before)
    T.check("before: tripped, first-out 1, start inhibited, Man, FbTime 7",
            before["TM1_Tripped"] and before["TM1_FirstOut"] == 1 and before["TM1_StartInh"] and before["TM1_OpMode"] == 1 and before["TM1_FbTime"] == 7.0, before)
    out = subprocess.run([PXE, "warmstart"], capture_output=True, text=True)
    T.check("Stop and warm start from the cockpit", out.returncode == 0, (out.stdout + out.stderr).strip().splitlines()[-1:])
    after = None
    for i in range(30):
        try:
            after = rd(*names)
            break
        except Exception:                            # noqa: BLE001
            time.sleep(2)
    T.samples.append(after)
    T.check("the program did restart (a plain test input is back at its initial value: Sim 0)", after is not None and not after["TM1_Sim"], after)
    T.check("after: still tripped, first-out 1", after and after["TM1_Tripped"] and after["TM1_FirstOut"] == 1)
    T.check("after: start history kept (still inhibited, wait not longer than before)",
            after and after["TM1_StartInh"] and 0 < after["TM1_StartWait"] <= before["TM1_StartWait"], after and after["TM1_StartWait"])
    T.check("after: counters kept", after and after["TM1_Starts"] == before["TM1_Starts"] and abs(after["TM1_RunHrs"] - before["TM1_RunHrs"]) < 0.001)
    T.check("after: operator mode Man and the changed parameters kept (FbTime 7, MaxStarts 1)",
            after and after["TM1_OpMode"] == 1 and after["TM1_FbTime"] == 7.0 and after["TM1_MaxStarts"] == 1)
    T.check("after: the motor does not run", after and not after["TM1_RunCmd"])
    T.check("valve: fault and its code still latched, Man and the travel time 9 s kept",
            after and after["TV1_Fault"] and after["TV1_FaultCode"] == before["TV1_FaultCode"] and after["TV1_OpMode"] == 1 and after["TV1_TravTime"] == 9.0,
            after and (after["TV1_Fault"], after["TV1_FaultCode"], after["TV1_OpMode"], after["TV1_TravTime"]))
    T.check("analog: limit H 77 and its delay 3 s kept", after and after["TA1_LimH"] == 77.0 and after["TA1_DlyHL"] == 3.0)
    T.check("PID: Auto, set value 61, gain 1.5, deviation limit 22 kept",
            after and after["TP1_OpMode"] == 2 and abs(after["TP1_OpSp"] - 61.0) < 0.001 and after["TP1_Kp"] == 1.5 and after["TP1_DevLim"] == 22.0,
            after and (after["TP1_OpMode"], after["TP1_OpSp"], after["TP1_Kp"], after["TP1_DevLim"]))
    # repair "PID warm start" (README): Out is not retained; the first call takes it from the caller's OpOut, so Auto
    # goes on from the last output (before: from 0, and at zero error it stayed there). The PV may differ after the
    # restart (a plain test input starts again from its initial value): within 5 %, and not 0
    T.check("PID: the output goes on from the last one (%.1f %% before; within 5 %%, not dropped to 0)" % before["TP1_Out"],
            after and abs(after["TP1_Out"] - before["TP1_Out"]) < 5.0 and (before["TP1_Out"] < 5.0 or after["TP1_Out"] > 1.0),
            after and (before["TP1_Out"], before["TP1_OpOut"], after["TP1_Out"], after["TP1_OpOut"]))
    T.set(TV1_OpReset=True, TP1_OpMode=1)
    T.set(TM1_OpReset=True)
    T.watch(["TM1_Tripped", "TM1_RunCmd"], None, 3)
    T.check("reset: trip gone, no start in Man", not T.samples[-1]["TM1_Tripped"] and not any(x["TM1_RunCmd"] for x in T.samples[-15:]))


def bit(v, n):
    return (int(v) >> n) & 1


def STS(T):
    """Status bits per type as the Status table in the README lists them, read against the outputs in a few states; first-out of a
    safety trip while the motor is stopped"""
    # motor: stopped in Off -> safety interlock 2 opens: tripped, first-out 2 although it never ran
    motor_clean(T)
    T.save("TM1_SafIlk2")
    T.set(TM1_SafIlk2=False)
    s = T.watch(["TM1_Tripped", "TM1_FirstOut", "TM1_RunCmd", "TM1_Status"], lambda s: s["TM1_Tripped"], 2)
    T.check("motor stopped, SafIlk2 opens: Tripped, FirstOut 2", bool(s) and s["TM1_FirstOut"] == 2 and not s["TM1_RunCmd"], s)
    time.sleep(0.5)
    st = rd("TM1_Status")["TM1_Status"]
    T.check("motor tripped in Off: bits 1 (fault / trip), 2 (interlock holds it), 6 (unacknowledged); not 0, 3, 4, 5",
            [bit(st, n) for n in (0, 1, 2, 3, 4, 5, 6)] == [0, 1, 1, 0, 0, 0, 1], st)
    T.set(TM1_SafIlk2=True)
    T.set(TM1_OpReset=True)
    T.set(TM1_Sim=True, TM1_OpMode=1)
    T.set(TM1_OpStart=True)
    T.watch(["TM1_Running"], lambda s: s["TM1_Running"], 4)
    st = rd("TM1_Status")["TM1_Status"]
    T.check("motor running in Man, simulated: bits 0 (feedback), 3 (Man), 5 (Sim); not 1, 2, 4, 6",
            [bit(st, n) for n in (0, 1, 2, 3, 4, 5, 6)] == [1, 0, 0, 1, 0, 1, 0], st)
    T.set(TM1_LocRem=False)
    time.sleep(0.5)
    st = rd("TM1_Status")["TM1_Status"]
    T.check("motor in Local: bit 4, not 3", bit(st, 4) == 1 and bit(st, 3) == 0, st)
    T.set(TM1_LocRem=True, TM1_OpMode=0)
    # valve: open at its limit; between the limits; interlocked
    valve_clean(T)
    T.set(TV1_AutoCmd=True)
    T.set(TV1_ZSC=False)
    time.sleep(0.5)
    st = rd("TV1_Status")["TV1_Status"]
    T.check("valve commanded open, neither limit made: bit 8 (travelling), not 0", bit(st, 8) == 1 and bit(st, 0) == 0, st)
    T.set(TV1_ZSO=True)
    time.sleep(0.5)
    st = rd("TV1_Status")["TV1_Status"]
    T.check("valve open at its limit: bit 0, not 8, not 3 (Auto)", [bit(st, n) for n in (0, 3, 8)] == [1, 0, 0], st)
    T.set(TV1_Ilk1=False)
    time.sleep(0.5)
    st = rd("TV1_Status")["TV1_Status"]
    T.check("valve interlocked: bit 2", bit(st, 2) == 1, st)
    T.set(TV1_Ilk1=True, TV1_AutoCmd=False, TV1_ZSO=False, TV1_ZSC=True)
    T.set(TV1_OpReset=True)
    # analog: suppression, simulation; nothing on bits 0 and 2
    analog_clean(T, TA1_FiltT=0.0, TA1_Raw=ma(50.0))
    T.set(TA1_Supp=True, TA1_Sim=True)
    time.sleep(0.5)
    st = rd("TA1_Status")["TA1_Status"]
    T.check("analog suppressed and simulated: bits 5 and 8; 0, 1, 2 clear", [bit(st, n) for n in (0, 1, 2, 5, 8)] == [0, 0, 0, 1, 1], st)
    T.set(TA1_Supp=False, TA1_Sim=False)
    # PID: Man, Cas, tracking, bad PV forced
    pid_clean(T)
    st = rd("TP1_Status", "TP1_Mode")
    T.check("PID in Man: bit 3, Mode 1; bit 0 clear", bit(st["TP1_Status"], 3) == 1 and bit(st["TP1_Status"], 0) == 0 and st["TP1_Mode"] == 1, st)
    T.set(TP1_OpMode=3)
    time.sleep(0.5)
    st = rd("TP1_Status", "TP1_Mode")
    T.check("PID in Cas: bit 9, not 3, Mode 3", bit(st["TP1_Status"], 9) == 1 and bit(st["TP1_Status"], 3) == 0 and st["TP1_Mode"] == 3, st)
    T.set(TP1_TrkOn=True)
    time.sleep(0.5)
    st = rd("TP1_Status", "TP1_Mode")
    T.check("PID tracking in Cas: bit 8, Mode still 3", bit(st["TP1_Status"], 8) == 1 and st["TP1_Mode"] == 3, st)
    T.set(TP1_TrkOn=False, TP1_PvBad=True)
    time.sleep(0.5)
    st = rd("TP1_Status", "TP1_Mode")
    T.check("PID with a bad PV in Cas: bits 1 and 2 (forced), Mode still 3", bit(st["TP1_Status"], 1) == 1 and bit(st["TP1_Status"], 2) == 1 and st["TP1_Mode"] == 3, st)
    T.set(TP1_PvBad=False, TP1_OpMode=1)


def P02(T):
    """the spare pump from one devices.json entry: there, Off, simulated, its faceplate copies follow"""
    v = rd("P02_Mode", "P02_Sim", "P02_RunCmd")
    T.samples.append(v)
    T.check("P02 exists, Off, Sim", v["P02_Mode"] == 0 and v["P02_Sim"] and not v["P02_RunCmd"])


# ------------------------------------------------------------------------------------------------ stage 5 helpers
def over(T, names, seconds, every=0.05):
    """samples for `seconds`; returns only the samples of this call"""
    n0 = len(T.samples)
    T.watch(names, None, seconds, every)
    return T.samples[n0:]


def parlim(T, tag):
    """ParLim and Status bit 10 of a device, half a second after a parameter was written"""
    time.sleep(0.5)
    v = rd(tag + "_ParLim", tag + "_Status")
    T.samples.append(v)
    return bool(v[tag + "_ParLim"]) and bit(v[tag + "_Status"], 10) == 1


# ------------------------------------------------------------------------------------------------ VSD MOTOR (stage 5)
VSD_FREE = dict(TS1_AutoCmd=False, TS1_RunFb=False, TS1_OvlOk=True, TS1_LocRem=True, TS1_LocStart=False,
                TS1_LocStop=True, TS1_ResetIn=False, TS1_SafIlk1=True, TS1_PrcIlk1=True, TS1_Perm1=True, TS1_Sim=False,
                TS1_OpMode=0, TS1_FbTime=5.0, TS1_FbLoss=1.0, TS1_MaxStarts=0, TS1_StartWin=3600.0, TS1_AutoSpd=100.0,
                TS1_SpdFb=0.0, TS1_DrvOk=True, TS1_DrvReady=True, TS1_SpdMin=20.0, TS1_SpdMax=100.0, TS1_RampUp=10.0,
                TS1_RampDn=10.0, TS1_RampStop=False, TS1_SpdDevLim=10.0, TS1_SpdDevTime=10.0, TS1_AtSpdBand=2.0,
                TS1_OpSpd=50.0)
# the block's defaults (RampStop 0: a stop drops the run command and SpdRef at once; the ramp stop test sets it and
# its restore puts it back). MaxStarts 0: no start limit, the tests start TS1 often. Not in Sim: the tests that do
# not write the feedbacks themselves set Sim
SK = ["TS1_RunCmd", "TS1_Out", "TS1_SpdRef", "TS1_SpdSp", "TS1_Spd", "TS1_AtSpeed", "TS1_Running", "TS1_Stopping",
      "TS1_Fault", "TS1_FaultCode", "TS1_Status"]


def vsd_clean(T):
    T.save(*VSD_FREE)
    T.set(**VSD_FREE)
    time.sleep(0.3)                                  # the inputs are in before the reset looks at them
    T.set(TS1_OpReset=True)
    time.sleep(0.5)


def S1(T):
    """VSD Auto (feedbacks written by the test, SpdDevLim 0): SpdRef ramps to AutoSpd 60 at RampUp 20 %/s (about 3 s), then up to 80 and down to 40; AtSpeed with the feedback at the set value; AutoCmd off: run command, Out and SpdRef 0 at once (RampStop 0)"""
    vsd_clean(T)
    T.set(TS1_SpdDevLim=0.0, TS1_RampUp=20.0, TS1_RampDn=20.0, TS1_AutoSpd=60.0, TS1_OpMode=2)
    T.set(TS1_AutoCmd=True)
    T.set(TS1_RunFb=True)
    s0 = T.watch(SK, lambda s: s["TS1_RunCmd"], 3)
    s1 = T.watch(SK, lambda s: s["TS1_SpdRef"] >= 59.99, 8)
    T.check("Auto start: run command and Out, SpdSp 60", bool(s0) and s0["TS1_Out"] and abs(s0["TS1_SpdSp"] - 60.0) < 0.01, s0)
    T.check("SpdRef 0 -> 60 at 20 %/s: about 3 s (1.5 .. 4.5)", bool(s0 and s1) and 1.5 <= s1["t"] - s0["t"] <= 4.5,
            s0 and s1 and s1["t"] - s0["t"])
    T.check("never above the set value", all(x["TS1_SpdRef"] <= 60.01 for x in T.samples if "TS1_SpdRef" in x))
    T.set(TS1_SpdFb=60.0)
    s = T.watch(SK + ["TS1_OpSpd"], lambda s: s["TS1_AtSpeed"], 2)
    T.check("feedback 60: AtSpeed, Running; Status bit 0, not 3 (Auto), not 5 (Sim); OpSpd follows 60",
            bool(s) and s["TS1_Running"] and [bit(s["TS1_Status"], n) for n in (0, 3, 5)] == [1, 0, 0]
            and abs(s["TS1_OpSpd"] - 60.0) < 0.01, s)
    s0 = rd()
    T.set(TS1_AutoSpd=80.0)
    s = T.watch(SK, lambda s: s["TS1_SpdRef"] >= 79.99, 5)
    T.check("AutoSpd 80: up at 20 %/s, about 1 s (0.5 .. 2.5)", bool(s) and 0.5 <= s["t"] - s0["t"] <= 2.5,
            s and s["t"] - s0["t"])
    s0 = rd()
    T.set(TS1_AutoSpd=40.0)
    s = T.watch(SK, lambda s: s["TS1_SpdRef"] <= 40.01, 6)
    T.check("AutoSpd 40: down at 20 %/s, about 2 s (1.0 .. 3.5)", bool(s) and 1.0 <= s["t"] - s0["t"] <= 3.5,
            s and s["t"] - s0["t"])
    T.set(TS1_SpdFb=40.0)
    time.sleep(0.5)
    s0 = rd()
    T.set(TS1_AutoCmd=False)
    s = T.watch(SK, lambda s: not s["TS1_RunCmd"], 2)
    T.set(TS1_RunFb=False, TS1_SpdFb=0.0)
    T.check("AutoCmd off: run command, Out and SpdRef 0 in the same sample, at once (within 1 s), no Stopping",
            bool(s) and not s["TS1_Out"] and abs(s["TS1_SpdRef"]) < 0.01 and s["t"] - s0["t"] <= 1.0 + CYCLE
            and not any(x["TS1_Stopping"] for x in T.samples if "TS1_Stopping" in x), s)


def S2(T):
    """VSD ramp stop (RampStop 1, Man, RampDn 20 %/s, feedback written by the test): OpStop: Stopping, SpdRef ramps 60 -> 0 with the run command and Out on (about 3 s), then off; a safety trip during the ramp drops everything at once, FirstOut 1"""
    vsd_clean(T)
    T.set(TS1_SpdDevLim=0.0, TS1_RampUp=50.0, TS1_RampDn=20.0, TS1_RampStop=True, TS1_OpSpd=60.0, TS1_OpMode=1)

    def start():
        T.set(TS1_OpStart=True)
        T.set(TS1_RunFb=True)
        return T.watch(SK, lambda s: s["TS1_SpdRef"] >= 59.99, 4)
    T.check("Man start: SpdRef at 60", bool(start()))
    s0 = rd()
    n0 = len(T.samples)
    T.set(TS1_OpStop=True)
    s1 = T.watch(SK, lambda s: not s["TS1_RunCmd"], 8)
    T.set(TS1_RunFb=False)
    ramp = T.samples[n0:]
    mid = [x for x in ramp if 5.0 < x["TS1_SpdRef"] < 55.0]
    T.check("during the ramp: Stopping, run command and Out on", len(mid) >= 3 and all(
        x["TS1_Stopping"] and x["TS1_RunCmd"] and x["TS1_Out"] for x in mid), len(mid))
    T.check("SpdRef only falls and is 0 when the run command drops",
            all(b["TS1_SpdRef"] <= a["TS1_SpdRef"] + 0.01 for a, b in zip(ramp, ramp[1:])) and bool(s1)
            and abs(s1["TS1_SpdRef"]) < 0.01 and not s1["TS1_Out"], s1)
    T.check("ramp stop 60 -> 0 at 20 %/s: about 3 s (1.5 .. 5.0)", bool(s1) and 1.5 <= s1["t"] - s0["t"] <= 5.0,
            s1 and s1["t"] - s0["t"])
    time.sleep(0.5)
    T.check("started again", bool(start()))
    T.set(TS1_OpStop=True)
    s = T.watch(SK, lambda s: s["TS1_Stopping"] and s["TS1_SpdRef"] < 50.0, 3)
    s0 = rd()
    T.set(TS1_SafIlk1=False)
    s1 = T.watch(SK + ["TS1_Tripped", "TS1_FirstOut"], lambda s: not s["TS1_RunCmd"], 2)
    T.set(TS1_RunFb=False)
    T.check("safety trip during the ramp stop: run command, Out and SpdRef 0 at once (within 1 s), Tripped, FirstOut 1",
            bool(s) and bool(s1) and not s1["TS1_Out"] and abs(s1["TS1_SpdRef"]) < 0.01 and s1["TS1_Tripped"]
            and s1["TS1_FirstOut"] == 1 and s1["t"] - s0["t"] <= 1.0 + CYCLE, [s, s1])
    T.set(TS1_SafIlk1=True)
    time.sleep(0.3)
    T.set(TS1_OpReset=True)


def S3(T):
    """VSD limits (Sim, Man, RampUp / RampDn 0 = a step, no ParLim): OpSpd 90 with SpdMax 70 written back as 70, SpdRef 70 at once; OpSpd 10 -> SpdMin 30; Auto 55 -> Man runs on at 55 (OpSpd follows); SpdMax 25 below SpdMin 30: runs at 30, ParLim, Status bit 10; RampUp -1: ParLim"""
    vsd_clean(T)
    T.set(TS1_Sim=True, TS1_SpdMin=30.0, TS1_SpdMax=70.0, TS1_RampUp=0.0, TS1_RampDn=0.0, TS1_OpMode=1)
    T.set(TS1_OpSpd=90.0)
    time.sleep(0.5)
    v = rd("TS1_OpSpd", "TS1_ParLim")
    T.samples.append(v)
    T.check("OpSpd 90: written back as SpdMax 70; ramps 0 are valid (no ParLim)",
            abs(v["TS1_OpSpd"] - 70.0) < 0.01 and not v["TS1_ParLim"], v)
    T.set(TS1_OpStart=True)
    s0 = T.watch(SK, lambda s: s["TS1_RunCmd"], 2)
    s1 = T.watch(SK, lambda s: s["TS1_SpdRef"] >= 69.99, 2)
    T.check("RampUp 0: SpdRef 70 at once (within 0.5 s of the run command; a 10 %/s ramp takes 7 s)",
            bool(s0 and s1) and s1["t"] - s0["t"] <= 0.5 + CYCLE, s0 and s1 and s1["t"] - s0["t"])
    s0 = rd()
    T.set(TS1_OpSpd=10.0)
    s1 = T.watch(SK + ["TS1_OpSpd"], lambda s: s["TS1_SpdRef"] <= 30.01, 2)
    T.check("OpSpd 10: written back as SpdMin 30, SpdRef 30 at once (RampDn 0, within 1 s)",
            bool(s1) and abs(s1["TS1_OpSpd"] - 30.0) < 0.01 and abs(s1["TS1_SpdRef"] - 30.0) < 0.01
            and s1["t"] - s0["t"] <= 1.0 + CYCLE, s1)
    T.set(TS1_AutoSpd=55.0, TS1_AutoCmd=True)
    T.set(TS1_OpMode=2)
    s = T.watch(SK + ["TS1_OpSpd"], lambda s: abs(s["TS1_SpdRef"] - 55.0) < 0.01, 2)
    T.check("Auto: SpdRef = AutoSpd 55, OpSpd follows 55", bool(s) and abs(s["TS1_OpSpd"] - 55.0) < 0.01, s)
    T.set(TS1_OpMode=1)
    xs = over(T, SK + ["TS1_OpSpd", "TS1_Mode"], 1.5)
    T.check("Auto -> Man: runs on at 55, OpSpd 55",
            bool(xs) and xs[-1]["TS1_Mode"] == 1 and all(x["TS1_RunCmd"] and abs(x["TS1_SpdRef"] - 55.0) < 0.01
                                                          and abs(x["TS1_OpSpd"] - 55.0) < 0.01 for x in xs), xs and xs[-1])
    T.set(TS1_SpdMax=25.0)
    time.sleep(0.5)
    v = rd("TS1_SpdRef", "TS1_OpSpd", "TS1_ParLim", "TS1_Status", "TS1_RunCmd")
    T.samples.append(v)
    T.check("SpdMax 25 below SpdMin 30: runs at SpdMin 30 (OpSpd too), ParLim, Status bit 10",
            v["TS1_RunCmd"] and abs(v["TS1_SpdRef"] - 30.0) < 0.01 and abs(v["TS1_OpSpd"] - 30.0) < 0.01
            and v["TS1_ParLim"] and bit(v["TS1_Status"], 10) == 1, v)
    T.set(TS1_SpdMax=70.0)
    T.check("SpdMax 70 again: not limited", not parlim(T, "TS1"))
    T.set(TS1_RampUp=-1.0)
    T.check("RampUp -1: ParLim, Status bit 10", parlim(T, "TS1"))
    T.set(TS1_RampUp=0.0)
    T.set(TS1_OpStop=True, TS1_AutoCmd=False)
    T.watch(["TS1_RunCmd"], lambda s: not s["TS1_RunCmd"], 2)


def S4(T):
    """VSD drive (feedback written by the test, SpdDevLim 0): DrvOk 0 while running: fault 5 at once, Out and SpdRef 0, Status bits 1 and 6; reset refused while DrvOk is 0; healed and reset: no restart in Man, a new start runs; DrvReady 0 refuses a start, no fault"""
    vsd_clean(T)
    T.set(TS1_SpdDevLim=0.0, TS1_RampUp=50.0, TS1_OpMode=1)
    T.set(TS1_OpStart=True)
    T.set(TS1_RunFb=True)
    T.watch(SK, lambda s: s["TS1_Running"] and s["TS1_SpdRef"] >= 30.0, 4)
    s0 = rd()
    T.set(TS1_DrvOk=False)
    s = T.watch(SK, lambda s: s["TS1_Fault"], 2)
    T.set(TS1_RunFb=False)
    T.check("DrvOk 0: fault 5; run command, Out and SpdRef 0 in the same sample; at once (within 1 s)",
            bool(s) and s["TS1_FaultCode"] == 5 and not s["TS1_RunCmd"] and not s["TS1_Out"]
            and abs(s["TS1_SpdRef"]) < 0.01 and s["t"] - s0["t"] <= 1.0 + CYCLE, s)
    time.sleep(0.3)
    st = rd("TS1_Status")["TS1_Status"]
    T.check("Status bits 1 (fault) and 6 (unacknowledged)", bit(st, 1) == 1 and bit(st, 6) == 1, st)
    T.set(TS1_OpReset=True)
    time.sleep(0.5)
    v = rd("TS1_Fault", "TS1_FaultCode")
    T.samples.append(v)
    T.check("reset refused while DrvOk is 0", v["TS1_Fault"] and v["TS1_FaultCode"] == 5, v)
    T.set(TS1_DrvOk=True)
    time.sleep(0.3)
    T.set(TS1_OpReset=True)
    xs = over(T, ["TS1_Fault", "TS1_RunCmd"], 1.5)
    T.check("healed, reset: fault gone, no restart in Man", bool(xs) and not xs[-1]["TS1_Fault"] and not any(x["TS1_RunCmd"] for x in xs))
    T.set(TS1_OpStart=True)
    T.set(TS1_RunFb=True)
    s = T.watch(SK, lambda s: s["TS1_Running"], 3)
    T.check("a new start runs", bool(s) and s["TS1_RunCmd"] and not s["TS1_Fault"], s)
    T.set(TS1_OpStop=True)
    T.watch(["TS1_RunCmd"], lambda s: not s["TS1_RunCmd"], 2)
    T.set(TS1_RunFb=False)
    T.set(TS1_DrvReady=False)
    time.sleep(0.3)
    T.set(TS1_OpStart=True)
    xs = over(T, ["TS1_RunCmd", "TS1_Fault"], 1.5)
    T.check("DrvReady 0: start refused, no fault", bool(xs) and not any(x["TS1_RunCmd"] or x["TS1_Fault"] for x in xs))
    T.set(TS1_DrvReady=True)


def S5(T):
    """VSD speed deviation (feedback written by the test, SpdDevTime 2 s for the test): SpdFb held at 30 against SpdRef 50: fault 6 after about 2 s, off at once; SpdDevLim 0: no supervision (4 s with the feedback at 0)"""
    vsd_clean(T)
    T.set(TS1_SpdDevLim=10.0, TS1_SpdDevTime=2.0, TS1_RampUp=50.0, TS1_SpdFb=50.0, TS1_OpSpd=50.0, TS1_OpMode=1)
    T.set(TS1_OpStart=True)
    T.set(TS1_RunFb=True)
    s = T.watch(SK, lambda s: s["TS1_SpdRef"] >= 49.99 and s["TS1_Running"], 3)
    time.sleep(1.0)
    T.check("running at 50 with the feedback at 50: no fault", bool(s) and not rd("TS1_Fault")["TS1_Fault"], s)
    s0 = rd()
    T.set(TS1_SpdFb=30.0)
    s = T.watch(SK, lambda s: s["TS1_Fault"], 6)
    T.set(TS1_RunFb=False, TS1_SpdFb=0.0)
    T.check("fault 6", bool(s) and s["TS1_FaultCode"] == 6, s and s["TS1_FaultCode"])
    T.check("after about 2 s (1.0 .. 3.5)", bool(s) and 1.0 <= s["t"] - s0["t"] <= 3.5, s and s["t"] - s0["t"])
    T.check("run command, Out and SpdRef 0", bool(s) and not s["TS1_RunCmd"] and not s["TS1_Out"] and abs(s["TS1_SpdRef"]) < 0.01, s)
    T.set(TS1_OpReset=True)
    time.sleep(0.5)
    T.check("reset clears it", not rd("TS1_Fault")["TS1_Fault"])
    T.set(TS1_SpdDevLim=0.0)
    T.set(TS1_OpStart=True)
    T.set(TS1_RunFb=True)
    xs = over(T, SK, 4.0)
    T.check("SpdDevLim 0: 4 s at SpdRef 50 with the feedback at 0: no fault, still running",
            bool(xs) and xs[-1]["TS1_RunCmd"] and xs[-1]["TS1_SpdRef"] >= 49.99 and not any(x["TS1_Fault"] for x in xs), xs and xs[-1])
    T.set(TS1_OpStop=True)
    T.watch(["TS1_RunCmd"], lambda s: not s["TS1_RunCmd"], 2)
    T.set(TS1_RunFb=False)


def S6(T):
    """VSD in Sim (Man, DrvOk 0, no feedback written): running feedback about 1 s after the run command, Out stays 0, Spd follows SpdRef, no fault although DrvOk is 0, Status bits 0 and 5"""
    vsd_clean(T)
    T.set(TS1_Sim=True, TS1_RampUp=50.0, TS1_OpSpd=60.0, TS1_OpMode=1)
    time.sleep(0.3)                                  # Sim first: DrvOk 0 outside Sim would latch fault 5
    T.set(TS1_DrvOk=False)
    time.sleep(0.3)
    T.set(TS1_OpStart=True)
    s0 = T.watch(SK, lambda s: s["TS1_RunCmd"], 2)
    s1 = T.watch(SK, lambda s: s["TS1_Running"], 3)
    T.check("simulated running feedback about 1 s after the run command (0.5 .. 2.0)",
            bool(s0 and s1) and 0.5 <= s1["t"] - s0["t"] <= 2.0, s0 and s1 and s1["t"] - s0["t"])
    xs = over(T, SK, 2.0)
    run = [x for x in T.samples if "TS1_Out" in x and x["TS1_RunCmd"]]
    T.check("Out stays 0 (the real drive is not commanded)", bool(run) and not any(x["TS1_Out"] for x in run), len(run))
    T.check("Spd follows SpdRef (a cycle behind on the ramp: within 6 %), Spd 60 at the end",
            all(abs(x["TS1_Spd"] - x["TS1_SpdRef"]) <= 6.0 for x in run) and bool(xs) and abs(xs[-1]["TS1_Spd"] - 60.0) < 0.01,
            xs and xs[-1])
    T.check("no fault with DrvOk 0; Status bits 0 and 5",
            bool(xs) and not any(x["TS1_Fault"] for x in run) and bit(xs[-1]["TS1_Status"], 0) == 1
            and bit(xs[-1]["TS1_Status"], 5) == 1, xs and xs[-1]["TS1_Status"])
    T.set(TS1_OpStop=True)
    T.watch(["TS1_RunCmd"], lambda s: not s["TS1_RunCmd"], 2)
    T.set(TS1_DrvOk=True)                            # before the restore takes Sim off: DrvOk 0 outside Sim is fault 5
    time.sleep(0.3)


def S7(T):
    """VSD keeps LibMotor's behaviour (Sim): a safety trip latches with FirstOut 1 and needs a reset; a missing permissive refuses a Man start; Local starts on the LocStart edge, LocStop stops"""
    vsd_clean(T)
    T.set(TS1_Sim=True, TS1_RampUp=50.0, TS1_OpMode=1)
    T.set(TS1_OpStart=True)
    T.watch(SK, lambda s: s["TS1_Running"], 3)
    T.set(TS1_SafIlk1=False)
    s = T.watch(SK + ["TS1_Tripped", "TS1_FirstOut"], lambda s: s["TS1_Tripped"], 2)
    T.check("SafIlk1 0: Tripped, run command off, FirstOut 1", bool(s) and not s["TS1_RunCmd"] and s["TS1_FirstOut"] == 1, s)
    T.set(TS1_SafIlk1=True)
    xs = over(T, ["TS1_Tripped", "TS1_RunCmd"], 1.0)
    T.check("healed: still tripped", bool(xs) and all(x["TS1_Tripped"] and not x["TS1_RunCmd"] for x in xs))
    T.set(TS1_OpReset=True)
    xs = over(T, ["TS1_Tripped", "TS1_RunCmd", "TS1_FirstOut"], 1.0)
    T.check("reset: trip and first-out gone, no restart in Man", bool(xs) and not xs[-1]["TS1_Tripped"]
            and xs[-1]["TS1_FirstOut"] == 0 and not any(x["TS1_RunCmd"] for x in xs), xs and xs[-1])
    T.set(TS1_Perm1=False)
    time.sleep(0.3)
    T.set(TS1_OpStart=True)
    xs = over(T, ["TS1_RunCmd"], 1.5)
    T.check("Perm1 0: Man start refused", bool(xs) and not any(x["TS1_RunCmd"] for x in xs))
    T.set(TS1_Perm1=True, TS1_LocRem=False)
    time.sleep(0.5)
    T.set(TS1_LocStart=True)
    s = T.watch(SK + ["TS1_Mode"], lambda s: s["TS1_RunCmd"], 2)
    T.check("Local: LocStart pressed: runs, Mode 3", bool(s) and s["TS1_Mode"] == 3, s)
    T.set(TS1_LocStart=False)
    time.sleep(0.3)
    T.set(TS1_LocStop=False)
    T.check("LocStop stops", bool(T.watch(SK, lambda s: not s["TS1_RunCmd"], 2)))
    T.set(TS1_LocStop=True)
    xs = over(T, ["TS1_RunCmd"], 1.0)
    T.check("LocStop let go: stays off (no new LocStart edge)", bool(xs) and not any(x["TS1_RunCmd"] for x in xs))


# ------------------------------------------------------------------------------------------------ POSITIONING VALVE (stage 5)
VALVEPOS_FREE = dict(TZ1_AutoPos=0.0, TZ1_PosFb=0.0, TZ1_Ilk1=True, TZ1_Ilk2=True, TZ1_ResetIn=False, TZ1_Sim=False,
                     TZ1_OpMode=2, TZ1_FailPos=0.0, TZ1_PosRate=0.0, TZ1_DevLim=10.0, TZ1_DevTime=15.0, TZ1_SimLag=2.0,
                     TZ1_OpenLim=95.0, TZ1_CloseLim=5.0)
# TZ1_OpPos is not saved: outside Man the block writes it (= PosRef), as tests.py skips LibPid's OpOut. TZ1's inputs
# are free: outside Sim a test writes PosFb itself where the valve should follow
ZK = ["TZ1_PosRef", "TZ1_Out", "TZ1_Pos", "TZ1_Track", "TZ1_Fault", "TZ1_FaultCode", "TZ1_Status"]


def valvepos_clean(T):
    T.save(*VALVEPOS_FREE)
    T.set(**VALVEPOS_FREE)
    time.sleep(0.3)
    T.set(TZ1_OpReset=True)
    time.sleep(0.5)


def Z1(T):
    """positioning valve, feedback written by the test: Auto follows AutoPos (PosRef = Out = 60, Track 0, Status bit 0, not 3, not 8); AutoPos 130 / -20 limited to 100 / 0; Man keeps the position (OpPos = PosRef 35, Track 1, bit 3); OpPos 150 / -5 written back as 100 / 0"""
    valvepos_clean(T)

    def at(**kv):
        T.set(**kv)
        time.sleep(0.5)
        v = rd(*(ZK + ["TZ1_OpPos", "TZ1_Mode"]))
        T.samples.append(v)
        return v
    v = at(TZ1_AutoPos=60.0, TZ1_PosFb=60.0)
    T.check("Auto: PosRef and Out = AutoPos 60, Pos 60, Track 0; Status bit 0, not 3, not 8",
            abs(v["TZ1_PosRef"] - 60.0) < 0.01 and abs(v["TZ1_Out"] - 60.0) < 0.01 and abs(v["TZ1_Pos"] - 60.0) < 0.01
            and not v["TZ1_Track"] and [bit(v["TZ1_Status"], n) for n in (0, 3, 8)] == [1, 0, 0], v)
    v = at(TZ1_AutoPos=130.0, TZ1_PosFb=100.0)
    T.check("AutoPos 130: PosRef 100", abs(v["TZ1_PosRef"] - 100.0) < 0.01, v)
    v = at(TZ1_AutoPos=-20.0, TZ1_PosFb=0.0)
    T.check("AutoPos -20: PosRef 0; Status bit 0 clear (Pos 0)", abs(v["TZ1_PosRef"]) < 0.01 and bit(v["TZ1_Status"], 0) == 0, v)
    at(TZ1_AutoPos=35.0, TZ1_PosFb=35.0)
    T.set(TZ1_OpMode=1)
    xs = over(T, ZK + ["TZ1_OpPos", "TZ1_Mode"], 1.0)
    T.check("Auto -> Man: PosRef stays 35, OpPos 35, Track 1, Status bit 3",
            bool(xs) and xs[-1]["TZ1_Mode"] == 1 and abs(xs[-1]["TZ1_OpPos"] - 35.0) < 0.01 and xs[-1]["TZ1_Track"]
            and bit(xs[-1]["TZ1_Status"], 3) == 1 and all(abs(x["TZ1_PosRef"] - 35.0) < 0.01 for x in xs), xs and xs[-1])
    v = at(TZ1_OpPos=150.0, TZ1_PosFb=100.0)
    T.check("Man, OpPos 150: written back as 100, PosRef 100", abs(v["TZ1_OpPos"] - 100.0) < 0.01 and abs(v["TZ1_PosRef"] - 100.0) < 0.01, v)
    v = at(TZ1_OpPos=-5.0, TZ1_PosFb=0.0)
    T.check("Man, OpPos -5: written back as 0, PosRef 0", abs(v["TZ1_OpPos"]) < 0.01 and abs(v["TZ1_PosRef"]) < 0.01, v)
    T.check("no fault on the way", not any(x.get("TZ1_Fault") for x in T.samples))
    T.set(TZ1_AutoPos=0.0)


def Z2(T):
    """positioning valve, Man, PosRate 10 %/s (DevLim 0: the feedback is not written here): OpPos 0 -> 30 ramps PosRef (about 3 s), Out with it; an interlock in the middle of the next ramp: FailPos 0 at once, OpPos 0; healed: waits there"""
    valvepos_clean(T)
    T.set(TZ1_DevLim=0.0, TZ1_PosRate=10.0, TZ1_OpMode=1)
    time.sleep(0.5)
    s0 = rd()
    n0 = len(T.samples)
    T.set(TZ1_OpPos=30.0)
    s1 = T.watch(ZK, lambda s: s["TZ1_PosRef"] >= 29.99, 7)
    mid = [x for x in T.samples[n0:] if 3.0 < x["TZ1_PosRef"] < 27.0]
    T.check("PosRef 0 -> 30 at 10 %/s: about 3 s (1.5 .. 4.5)", bool(s1) and 1.5 <= s1["t"] - s0["t"] <= 4.5,
            s1 and s1["t"] - s0["t"])
    T.check("on the way: Out = PosRef", len(mid) >= 3 and all(abs(x["TZ1_Out"] - x["TZ1_PosRef"]) < 0.01 for x in mid), len(mid))
    T.set(TZ1_OpPos=80.0)
    s = T.watch(ZK, lambda s: s["TZ1_PosRef"] >= 40.0, 3)
    s0 = rd()
    T.set(TZ1_Ilk1=False)
    s1 = T.watch(ZK + ["TZ1_OpPos"], lambda s: s["TZ1_PosRef"] < 0.01, 2)
    T.check("Ilk1 0 in the ramp (at %.0f %%): PosRef and Out at FailPos 0 at once (within 1 s; the rate would take 4 s), OpPos 0, Track"
            % (s["TZ1_PosRef"] if s else -1),
            bool(s and s1) and abs(s1["TZ1_Out"]) < 0.01 and abs(s1["TZ1_OpPos"]) < 0.01 and s1["TZ1_Track"]
            and s1["t"] - s0["t"] <= 1.0 + CYCLE, [s, s1])
    T.set(TZ1_Ilk1=True)
    xs = over(T, ZK + ["TZ1_OpPos"], 1.0)
    T.check("healed in Man: waits at FailPos (PosRef and OpPos 0)", bool(xs) and all(
        abs(x["TZ1_PosRef"]) < 0.01 and abs(x["TZ1_OpPos"]) < 0.01 for x in xs))


def Z3(T):
    """positioning valve, Auto, DevTime 3 s for the test: feedback stuck at 30 with PosRef 50: fault 1 after about 3 s, PosRef and Out to FailPos 0, Unack, Track; reset refused while the feedback is away from FailPos; feedback at 0 + reset: cleared, Auto back at 50"""
    valvepos_clean(T)
    T.set(TZ1_DevTime=3.0, TZ1_AutoPos=50.0, TZ1_PosFb=50.0)
    time.sleep(1.0)
    T.check("feedback at PosRef 50: no fault", not rd("TZ1_Fault")["TZ1_Fault"])
    s0 = rd()
    T.set(TZ1_PosFb=30.0)
    s = T.watch(ZK + ["TZ1_Unack"], lambda s: s["TZ1_Fault"], 7)
    T.check("fault 1", bool(s) and s["TZ1_FaultCode"] == 1, s and s["TZ1_FaultCode"])
    T.check("after about 3 s (1.5 .. 4.5)", bool(s) and 1.5 <= s["t"] - s0["t"] <= 4.5, s and s["t"] - s0["t"])
    T.check("PosRef and Out at FailPos 0, Unack, Track", bool(s) and abs(s["TZ1_PosRef"]) < 0.01 and abs(s["TZ1_Out"]) < 0.01
            and s["TZ1_Unack"] and s["TZ1_Track"], s)
    T.set(TZ1_OpReset=True)
    time.sleep(0.5)
    v = rd("TZ1_Fault", "TZ1_FaultCode")
    T.samples.append(v)
    T.check("reset refused with the feedback at 30 (FailPos 0, DevLim 10)", v["TZ1_Fault"] and v["TZ1_FaultCode"] == 1, v)
    T.set(TZ1_PosFb=0.0)
    time.sleep(0.3)
    T.set(TZ1_OpReset=True)
    s = T.watch(ZK + ["TZ1_Unack"], lambda s: not s["TZ1_Fault"], 2)
    T.set(TZ1_PosFb=50.0)                            # the valve follows again
    T.check("feedback at 0, reset: fault gone, acknowledged, Auto back at 50, Track 0",
            bool(s) and not s["TZ1_Unack"] and abs(s["TZ1_PosRef"] - 50.0) < 0.01 and not s["TZ1_Track"], s)
    T.set(TZ1_AutoPos=0.0, TZ1_PosFb=0.0)


def Z4(T):
    """positioning valve interlocks (feedback written by the test): Auto at 70, Ilk2 0: PosRef and Out at FailPos 0 in the sample IlkAct shows, FirstOut 2, Status bit 2, Track; healed: Auto follows AutoPos again; Man at 40, Ilk1 0 then 1: FirstOut 1, waits at FailPos (OpPos 0)"""
    valvepos_clean(T)
    T.set(TZ1_AutoPos=70.0, TZ1_PosFb=70.0)
    T.watch(ZK, lambda s: abs(s["TZ1_PosRef"] - 70.0) < 0.01, 2)
    T.set(TZ1_Ilk2=False)
    s = T.watch(ZK + ["TZ1_IlkAct", "TZ1_FirstOut"], lambda s: s["TZ1_IlkAct"], 2)
    T.set(TZ1_PosFb=0.0)
    T.check("Ilk2 0: PosRef and Out 0 in the same sample, FirstOut 2, Status bit 2, Track, no fault",
            bool(s) and abs(s["TZ1_PosRef"]) < 0.01 and abs(s["TZ1_Out"]) < 0.01 and s["TZ1_FirstOut"] == 2
            and bit(s["TZ1_Status"], 2) == 1 and s["TZ1_Track"] and not s["TZ1_Fault"], s)
    T.set(TZ1_Ilk2=True)
    s = T.watch(ZK + ["TZ1_IlkAct"], lambda s: s["TZ1_PosRef"] > 69.99, 2)
    T.set(TZ1_PosFb=70.0)
    T.check("healed: Auto back at 70, Track 0, IlkAct 0", bool(s) and not s["TZ1_Track"] and not s["TZ1_IlkAct"], s)
    T.set(TZ1_OpMode=1)
    time.sleep(0.3)
    T.set(TZ1_OpPos=40.0, TZ1_PosFb=40.0)
    T.watch(ZK, lambda s: abs(s["TZ1_PosRef"] - 40.0) < 0.01, 2)
    T.set(TZ1_Ilk1=False)
    s = T.watch(ZK + ["TZ1_FirstOut", "TZ1_OpPos"], lambda s: abs(s["TZ1_PosRef"]) < 0.01, 2)
    T.set(TZ1_PosFb=0.0)
    T.check("Man, Ilk1 0: FailPos 0, OpPos 0, FirstOut 1", bool(s) and abs(s["TZ1_OpPos"]) < 0.01 and s["TZ1_FirstOut"] == 1, s)
    T.set(TZ1_Ilk1=True)
    xs = over(T, ZK + ["TZ1_OpPos"], 1.5)
    T.check("healed in Man: waits at FailPos (PosRef and OpPos 0), no fault", bool(xs) and all(
        abs(x["TZ1_PosRef"]) < 0.01 and abs(x["TZ1_OpPos"]) < 0.01 and not x["TZ1_Fault"] for x in xs))
    T.set(TZ1_AutoPos=0.0)


def Z5(T):
    """positioning valve feedback out of range: PosFb 110: fault 2 after about 1 s (0.5 .. 2.5), Status bit 1; reset refused while out of range; feedback 0 again: reset clears it"""
    valvepos_clean(T)
    s0 = rd()
    T.set(TZ1_PosFb=110.0)
    s = T.watch(ZK, lambda s: s["TZ1_Fault"], 4)
    T.check("fault 2, Status bit 1", bool(s) and s["TZ1_FaultCode"] == 2 and bit(s["TZ1_Status"], 1) == 1, s)
    T.check("after about 1 s (0.5 .. 2.5)", bool(s) and 0.5 <= s["t"] - s0["t"] <= 2.5, s and s["t"] - s0["t"])
    T.set(TZ1_OpReset=True)
    time.sleep(0.5)
    T.check("reset refused while out of range", rd("TZ1_Fault")["TZ1_Fault"])
    T.set(TZ1_PosFb=0.0)
    time.sleep(0.3)
    T.set(TZ1_OpReset=True)
    time.sleep(0.5)
    T.check("in range again: reset accepted", not rd("TZ1_Fault")["TZ1_Fault"])


def Z6(T):
    """positioning valve in Sim (SimLag 2 s, Auto): AutoPos 0 -> 50: Pos lags PosRef (63 % = 31.6 after about 2 s, above 45 after about 6 s), Status bits 5 and 8 while it moves, Out held at FailPos 0, no fault; ParLim (Status bit 10): FailPos 150 (Out in Sim at 100), CloseLim 96 above OpenLim 95"""
    valvepos_clean(T)
    T.set(TZ1_Sim=True)
    time.sleep(0.5)
    s0 = rd()
    n0 = len(T.samples)
    T.set(TZ1_AutoPos=50.0)
    s1 = T.watch(ZK, lambda s: s["TZ1_Pos"] >= 31.6, 6)
    T.check("Pos at 63 % of the step (31.6) after about SimLag 2 s (1.0 .. 3.5)", bool(s1) and 1.0 <= s1["t"] - s0["t"] <= 3.5,
            s1 and s1["t"] - s0["t"])
    xs = over(T, ZK, 4.0)
    T.check("above 45 (90 %) about 6 s after the step", bool(xs) and xs[-1]["TZ1_Pos"] > 45.0, xs and xs[-1]["TZ1_Pos"])
    moving = [x for x in T.samples[n0:] if 1.0 < x["TZ1_Pos"] < 48.0]
    T.check("while it moves: Pos below PosRef 50, Status bits 5 and 8", len(moving) >= 3 and all(
        x["TZ1_Pos"] < x["TZ1_PosRef"] and bit(x["TZ1_Status"], 5) == 1 and bit(x["TZ1_Status"], 8) == 1 for x in moving), len(moving))
    T.check("Out held at FailPos 0, no fault", all(abs(x["TZ1_Out"]) < 0.01 and not x["TZ1_Fault"] for x in T.samples[n0:]))
    T.set(TZ1_FailPos=150.0)
    T.check("FailPos 150: ParLim, Status bit 10", parlim(T, "TZ1"))
    v = rd("TZ1_Out")
    T.samples.append(v)
    T.check("... acts as 100 (Out in Sim is the fail position)", abs(v["TZ1_Out"] - 100.0) < 0.01, v)
    T.set(TZ1_FailPos=0.0, TZ1_CloseLim=96.0)
    T.check("CloseLim 96 at or above OpenLim 95: ParLim", parlim(T, "TZ1"))
    T.set(TZ1_CloseLim=5.0)
    T.check("back in range: not limited", not parlim(T, "TZ1"))
    T.set(TZ1_AutoPos=0.0)


# ------------------------------------------------------------------------------------------------ TOTALISER (stage 5)
TOTAL_FREE = dict(TQ1_Flow=0.0, TQ1_FlowBad=False, TQ1_Run=True, TQ1_ResetIn=False, TQ1_Sim=False, TQ1_SimFlow=0.0,
                  TQ1_TimeBase=1.0, TQ1_Cutoff=0.0, TQ1_BadMode=0, TQ1_SubstVal=0.0, TQ1_Preset=0.0,
                  TQ1_RollOver=1000000, TQ1_PulseQty=10.0)
# Total is the grand total: never reset, it cannot be put back either. The tests work with differences of Total and
# with TotalDay, which the clean-up resets (TotalDay -> TotalPrev)


def total_clean(T):
    T.save(*TOTAL_FREE)
    T.set(**TOTAL_FREE)
    time.sleep(0.3)
    T.set(TQ1_OpReset=True)
    time.sleep(0.5)


def grow(T, seconds):
    """what Total and TotalDay gained over about `seconds`, on the controller's clock (M.UPMS counts the same TS as
    the block): (Total gain, TotalDay gain, dt)"""
    a = rd("TQ1_Total", "TQ1_TotalDay")
    time.sleep(seconds)
    b = rd("TQ1_Total", "TQ1_TotalDay")
    T.samples += [a, b]
    return b["TQ1_Total"] - a["TQ1_Total"], b["TQ1_TotalDay"] - a["TQ1_TotalDay"], b["t"] - a["t"]


def rate_ok(g, dt, rate, tol=0.05):
    return dt > 0 and abs(g - rate * dt) <= tol * rate * dt


def none_added(g, gd):
    return abs(g) < 1e-3 and abs(gd) < 1e-6


def Q1(T):
    """totaliser: Flow 2.5 per s for about 20 s: Total and TotalDay both grow by 2.5 x dt (5 %), FlowAct 2.5, Adding, Status bit 0, not 8; OpReset: TotalDay 0, TotalPrev = TotalDay before, Total unchanged"""
    total_clean(T)
    T.set(TQ1_Flow=2.5)
    time.sleep(0.3)
    g, gd, dt = grow(T, 20.0)
    T.check("Total grows by 2.5 x dt within 5 %", rate_ok(g, dt, 2.5), [g, dt])
    T.check("TotalDay grows by 2.5 x dt within 5 %", rate_ok(gd, dt, 2.5), [gd, dt])
    v = rd("TQ1_FlowAct", "TQ1_Adding", "TQ1_Status")
    T.samples.append(v)
    T.check("FlowAct 2.5, Adding, Status bit 0, not 8", abs(v["TQ1_FlowAct"] - 2.5) < 1e-4 and v["TQ1_Adding"]
            and bit(v["TQ1_Status"], 0) == 1 and bit(v["TQ1_Status"], 8) == 0, v)
    T.set(TQ1_Flow=0.0)
    time.sleep(0.5)
    b = rd("TQ1_Total", "TQ1_TotalDay")
    T.set(TQ1_OpReset=True)
    time.sleep(0.5)
    v = rd("TQ1_Total", "TQ1_TotalDay", "TQ1_TotalPrev", "TQ1_OpReset")
    T.samples += [b, v]
    T.check("OpReset: TotalDay 0, TotalPrev = TotalDay before, OpReset cleared",
            abs(v["TQ1_TotalDay"]) < 1e-6 and abs(v["TQ1_TotalPrev"] - b["TQ1_TotalDay"]) < 1e-3 and not v["TQ1_OpReset"], [b, v])
    T.check("... Total unchanged (the grand total is never reset)", abs(v["TQ1_Total"] - b["TQ1_Total"]) < 1e-3,
            [b["TQ1_Total"], v["TQ1_Total"]])


def Q2(T):
    """totaliser Cutoff 1: Flow 0.5 counts nothing (FlowAct 0, Status bit 8, not 0), Flow 2 counts 2 x dt (5 %); Flow -5 never counts; Run 0 holds (bit 8, not Adding)"""
    total_clean(T)
    T.set(TQ1_Cutoff=1.0, TQ1_Flow=0.5)
    time.sleep(0.3)

    def state():
        v = rd("TQ1_FlowAct", "TQ1_Adding", "TQ1_Status")
        T.samples.append(v)
        return v
    g, gd, dt = grow(T, 3.0)
    v = state()
    T.check("Flow 0.5 below Cutoff 1: nothing added, FlowAct 0, Status bit 8, not 0",
            none_added(g, gd) and abs(v["TQ1_FlowAct"]) < 1e-6 and bit(v["TQ1_Status"], 8) == 1 and bit(v["TQ1_Status"], 0) == 0, [g, gd, v])
    T.set(TQ1_Flow=2.0)
    time.sleep(0.3)
    g, gd, dt = grow(T, 4.0)
    v = state()
    T.check("Flow 2 above it: 2 x dt within 5 %, FlowAct 2, bit 8 clear",
            rate_ok(gd, dt, 2.0) and abs(v["TQ1_FlowAct"] - 2.0) < 1e-4 and bit(v["TQ1_Status"], 8) == 0, [gd, dt, v])
    T.set(TQ1_Flow=-5.0)
    time.sleep(0.3)
    g, gd, dt = grow(T, 3.0)
    v = state()
    T.check("Flow -5: never counted (nothing added, nothing taken off), FlowAct 0", none_added(g, gd) and abs(v["TQ1_FlowAct"]) < 1e-6, [g, gd, v])
    T.set(TQ1_Flow=2.0, TQ1_Run=False)
    time.sleep(0.3)
    g, gd, dt = grow(T, 3.0)
    v = state()
    T.check("Run 0 with Flow 2: held, not Adding, Status bit 8, not 0",
            none_added(g, gd) and not v["TQ1_Adding"] and bit(v["TQ1_Status"], 8) == 1 and bit(v["TQ1_Status"], 0) == 0, [g, gd, v])


def Q3(T):
    """totaliser bad input: FlowBad holds (nothing added, Unack, Status bits 1, 2, 6, not 8); OpAck clears bit 6 only; BadMode 1 counts SubstVal 4 (Subst, bit 2 off); Sim counts SimFlow 3 with FlowBad still 1 (bit 5, bits 1 and 2 off); a new bad input while Run is 0 is unacknowledged too"""
    total_clean(T)
    T.set(TQ1_Flow=2.0)
    time.sleep(0.5)
    T.set(TQ1_FlowBad=True)
    time.sleep(0.3)
    g, gd, dt = grow(T, 3.0)
    v = rd("TQ1_Status", "TQ1_Unack", "TQ1_Subst", "TQ1_FlowAct")
    T.samples.append(v)
    st = v["TQ1_Status"]
    T.check("bad, BadMode 0: nothing added, FlowAct 0", none_added(g, gd) and abs(v["TQ1_FlowAct"]) < 1e-6, [g, gd, v])
    T.check("Unack, not Subst; Status bits 1, 2, 6 set, 8 clear", v["TQ1_Unack"] and not v["TQ1_Subst"]
            and [bit(st, n) for n in (1, 2, 6, 8)] == [1, 1, 1, 0], v)
    T.set(TQ1_OpAck=True)
    time.sleep(0.5)
    v = rd("TQ1_Status", "TQ1_Unack")
    T.samples.append(v)
    T.check("OpAck: Unack and bit 6 gone, bits 1 and 2 stay", not v["TQ1_Unack"]
            and [bit(v["TQ1_Status"], n) for n in (1, 2, 6)] == [1, 1, 0], v)
    T.set(TQ1_BadMode=1, TQ1_SubstVal=4.0)
    time.sleep(0.3)
    g, gd, dt = grow(T, 4.0)
    v = rd("TQ1_Status", "TQ1_Subst", "TQ1_FlowAct")
    T.samples.append(v)
    T.check("BadMode 1: SubstVal 4 x dt within 5 %, Subst, FlowAct 4, bit 1 set, bit 2 clear",
            rate_ok(gd, dt, 4.0) and v["TQ1_Subst"] and abs(v["TQ1_FlowAct"] - 4.0) < 1e-4
            and bit(v["TQ1_Status"], 1) == 1 and bit(v["TQ1_Status"], 2) == 0, [gd, dt, v])
    T.set(TQ1_BadMode=0, TQ1_Sim=True, TQ1_SimFlow=3.0)
    time.sleep(0.3)
    g, gd, dt = grow(T, 4.0)
    v = rd("TQ1_Status", "TQ1_FlowAct", "TQ1_Unack")
    T.samples.append(v)
    T.check("Sim with FlowBad still 1: SimFlow 3 x dt within 5 %, FlowAct 3, Status bit 5, bits 1 and 2 clear",
            rate_ok(gd, dt, 3.0) and abs(v["TQ1_FlowAct"] - 3.0) < 1e-4
            and [bit(v["TQ1_Status"], n) for n in (1, 2, 5)] == [0, 0, 1], [gd, dt, v])
    T.set(TQ1_Sim=False, TQ1_FlowBad=False, TQ1_Run=False)
    time.sleep(0.3)
    T.set(TQ1_OpAck=True)
    time.sleep(0.3)
    T.set(TQ1_FlowBad=True)
    time.sleep(0.5)
    v = rd("TQ1_Unack", "TQ1_Status")
    T.samples.append(v)
    T.check("Run 0, FlowBad 1 again: unacknowledged (bit 6), bit 1", v["TQ1_Unack"] and bit(v["TQ1_Status"], 6) == 1
            and bit(v["TQ1_Status"], 1) == 1, v)
    T.set(TQ1_FlowBad=False)


def Q4(T):
    """totaliser TimeBase 60 (flow per minute): Flow 120 adds 2 x dt (5 %); Preset 10: Done once TotalDay reaches 10, not before; ResetIn rising edge: TotalDay 0, TotalPrev = it, Done off; ResetIn held: resets once"""
    total_clean(T)
    T.set(TQ1_TimeBase=60.0, TQ1_Flow=120.0)
    time.sleep(0.3)
    g, gd, dt = grow(T, 4.0)
    T.check("TimeBase 60, Flow 120 per minute: 2 x dt within 5 %", rate_ok(gd, dt, 2.0), [gd, dt])
    T.set(TQ1_Flow=0.0)
    T.set(TQ1_OpReset=True)
    time.sleep(0.5)
    T.set(TQ1_Preset=10.0, TQ1_TimeBase=1.0)
    time.sleep(0.3)
    T.set(TQ1_Flow=5.0)
    s = T.watch(["TQ1_Done", "TQ1_TotalDay"], lambda s: s["TQ1_Done"], 5)
    T.check("Done with TotalDay at 10 or more (about 2 s at Flow 5)", bool(s) and s["TQ1_TotalDay"] >= 10.0 - 1e-3, s)
    T.check("not Done before 10", all(not x["TQ1_Done"] for x in T.samples if "TQ1_Done" in x and x["TQ1_TotalDay"] < 9.99))
    T.set(TQ1_Flow=0.0)
    time.sleep(0.3)
    b = rd("TQ1_TotalDay")
    T.set(TQ1_ResetIn=True)
    time.sleep(0.5)
    v = rd("TQ1_TotalDay", "TQ1_TotalPrev", "TQ1_Done")
    T.samples += [b, v]
    T.check("ResetIn rising: TotalDay 0, TotalPrev = TotalDay before, Done off", abs(v["TQ1_TotalDay"]) < 1e-6
            and abs(v["TQ1_TotalPrev"] - b["TQ1_TotalDay"]) < 1e-3 and not v["TQ1_Done"], [b, v])
    T.set(TQ1_Flow=5.0)
    time.sleep(1.5)
    v = rd("TQ1_TotalDay")
    T.samples.append(v)
    T.check("ResetIn held: no second reset (TotalDay grows, about 7.5)", v["TQ1_TotalDay"] >= 5.0, v)
    T.set(TQ1_Flow=0.0, TQ1_ResetIn=False)


def Q5(T):
    """totaliser roll-over: RollOver set 3 units above the grand total, Flow 2: Rolls up by one, Total starts again below 3, TotalUnits its whole units; PulseQty 2, Flow 4 for 5 s: Pulses grows by TotalDay added / 2 (+-1.5); ParLim (Status bit 10): TimeBase 0, RollOver 0, BadMode 5, Cutoff -1"""
    total_clean(T)
    v = rd("TQ1_TotalUnits", "TQ1_Rolls")
    T.samples.append(v)
    r0 = v["TQ1_Rolls"]
    T.set(TQ1_RollOver=int(v["TQ1_TotalUnits"]) + 3)
    time.sleep(0.3)
    T.set(TQ1_Flow=2.0)
    s = T.watch(["TQ1_Total", "TQ1_TotalUnits", "TQ1_Rolls"], lambda s: s["TQ1_Rolls"] > r0, 6)
    T.set(TQ1_Flow=0.0)
    T.check("Rolls up by one", bool(s) and s["TQ1_Rolls"] == r0 + 1, s)
    T.check("Total started again below 3, TotalUnits = its whole units",
            bool(s) and s["TQ1_Total"] < 3.0 and 0.0 <= s["TQ1_Total"] - s["TQ1_TotalUnits"] < 1.0, s)
    T.set(TQ1_RollOver=1000000)
    T.set(TQ1_PulseQty=2.0)
    time.sleep(1.0)                                  # what was left below the old PulseQty is given first
    a = rd("TQ1_Pulses", "TQ1_TotalDay")
    T.set(TQ1_Flow=4.0)
    time.sleep(5.0)
    T.set(TQ1_Flow=0.0)
    time.sleep(1.0)                                  # the pulses owed are given (one per two cycles)
    b = rd("TQ1_Pulses", "TQ1_TotalDay")
    T.samples += [a, b]
    want = (b["TQ1_TotalDay"] - a["TQ1_TotalDay"]) / 2.0
    got = b["TQ1_Pulses"] - a["TQ1_Pulses"]
    T.check("Pulses grow by TotalDay added / PulseQty 2 (%.1f), +-1.5" % want, want > 5.0 and abs(got - want) <= 1.5, [got, want])
    T.check("in range: not limited", not parlim(T, "TQ1"))
    for name, bad, good in (("TQ1_TimeBase", 0.0, 1.0), ("TQ1_RollOver", 0, 1000000), ("TQ1_BadMode", 5, 0),
                            ("TQ1_Cutoff", -1.0, 0.0)):
        T.set(**{name: bad})
        T.check("%s %s: ParLim, Status bit 10" % (name[4:], bad), parlim(T, "TQ1"))
        T.set(**{name: good})
    T.check("all back in range: not limited", not parlim(T, "TQ1"))


def Q6(T):
    """totaliser, small additions at a large count: TotalDay brought past 2 200 000 units (Flow 1 000 000 per s, PulseQty 0), then Flow 0.3 per s (0.03 per cycle: a single REAL there has a step of 0.25 and would lose every addition) adds 0.3 x dt over 20 s (5 %, +-0.5 for reading a REAL of that size); OpReset at the end. Total rolls over on the way (RollOver 1 000 000)"""
    total_clean(T)
    T.set(TQ1_PulseQty=0.0)                          # no pulses: 2 200 000 units would be 220 000 pulses owed
    time.sleep(0.3)
    T.set(TQ1_Flow=1000000.0)
    s = T.watch(["TQ1_TotalDay"], lambda s: s["TQ1_TotalDay"] >= 2200000.0, 8)
    T.set(TQ1_Flow=0.3)
    T.check("TotalDay past 2 200 000", bool(s), s and s["TQ1_TotalDay"])
    time.sleep(0.5)
    a = rd("TQ1_TotalDay")
    time.sleep(20.0)
    b = rd("TQ1_TotalDay")
    T.samples += [a, b]
    g, dt = b["TQ1_TotalDay"] - a["TQ1_TotalDay"], b["t"] - a["t"]
    T.check("Flow 0.3 at TotalDay %.0f: 0.3 x dt within 5 %%, +-0.5" % a["TQ1_TotalDay"],
            dt > 0 and abs(g - 0.3 * dt) <= 0.05 * 0.3 * dt + 0.5, [g, dt])
    T.set(TQ1_Flow=0.0)
    time.sleep(0.3)
    T.set(TQ1_OpReset=True)


# ------------------------------------------------------------------------------------------------ demo plant, stage 5
def D5(T):
    """demo plant with the stage 5 devices (level 50 %, plant running, 20 s): FCV01 in Auto follows LIC01 (PosRef = LIC01_Out, Out = PosRef, Pos = T01_FcvPos, no fault, Track 0); FQ01 counts T01_Qout (FlowAct = Qout, TotalDay grows by the integral of Qout within 10 %); P03 stays Off"""
    T.save("FCV01_OpMode", "FQ01_Run")
    T.set(FCV01_OpMode=2, FQ01_Run=True, FCV01_OpReset=True, FQ01_OpAck=True)
    demo_start(T, 1.0)
    time.sleep(20.0)                                 # XV01 open (8 s), LIC01 out of tracking, the outflow there
    keys = ["LIC01_Out", "FCV01_PosRef", "FCV01_Out", "FCV01_Pos", "FCV01_Fault", "FCV01_Track", "FCV01_Mode",
            "T01_FcvPos", "T01_Qout", "FQ01_FlowAct", "FQ01_TotalDay",
            "P03_Mode", "P03_RunCmd", "P03_Running", "P03_Out", "P03_Fault"]
    xs = over(T, keys, 20.0, every=0.5)
    T.check("FCV01: Auto, no fault, Track 0 throughout", bool(xs) and all(
        x["FCV01_Mode"] == 2 and not x["FCV01_Fault"] and not x["FCV01_Track"] for x in xs))
    d = max((abs(x["FCV01_PosRef"] - x["LIC01_Out"]) for x in xs), default=None)
    T.check("FCV01_PosRef = LIC01_Out (within 2 %: they may be a cycle apart), Out = PosRef",
            d is not None and d <= 2.0 and all(abs(x["FCV01_Out"] - x["FCV01_PosRef"]) < 0.01 for x in xs), d)
    d = max((abs(x["FCV01_Pos"] - x["T01_FcvPos"]) for x in xs), default=None)
    T.check("FCV01_Pos = T01_FcvPos (within 2 %)", d is not None and d <= 2.0, d)
    d = max((abs(x["FQ01_FlowAct"] - (x["T01_Qout"] if x["T01_Qout"] >= 0.05 else 0.0)) for x in xs), default=None)
    T.check("FQ01_FlowAct = T01_Qout (0 below Cutoff 0.05; within 0.02 + 2 %)",
            d is not None and all(abs(x["FQ01_FlowAct"] - (x["T01_Qout"] if x["T01_Qout"] >= 0.05 else 0.0))
                                  <= 0.02 + 0.02 * abs(x["T01_Qout"]) for x in xs), d)
    integral = sum((b["t"] - a["t"]) * (a["T01_Qout"] + b["T01_Qout"]) / 2.0 for a, b in zip(xs, xs[1:]))
    gain = xs[-1]["FQ01_TotalDay"] - xs[0]["FQ01_TotalDay"] if xs else 0.0
    T.check("outflow there (integral above 5 l)", integral > 5.0, integral)
    T.check("FQ01_TotalDay gain = the integral of Qout within 10 %", integral > 0 and abs(gain - integral) <= 0.1 * integral,
            [gain, integral])
    T.check("P03 stays Off: Mode 0, no run command, not running, Out 0, no fault", bool(xs) and all(
        x["P03_Mode"] == 0 and not x["P03_RunCmd"] and not x["P03_Running"] and not x["P03_Out"] and not x["P03_Fault"] for x in xs))


def RST5(T):
    """restart of the stage 5 blocks (Stop and warm start from Engineer's cockpit, as RST): TS1 fault 5 latched (DrvOk 0, then 1 again, no reset), OpSpd 33 and SpdMin 25; TZ1 fault 1 latched in Man; TQ1 totals (Total, TotalDay, TotalPrev, Pulses) and Cutoff 0.7: all still there after the restart, the faults still need their reset. Needs Engineer connected to this project (as after pxe.sh write)."""
    vsd_clean(T)
    T.set(TS1_OpSpd=33.0, TS1_SpdMin=25.0)
    T.set(TS1_DrvOk=False)
    T.watch(["TS1_Fault"], lambda s: s["TS1_Fault"], 2)
    T.set(TS1_DrvOk=True)
    valvepos_clean(T)
    T.set(TZ1_DevTime=1.0, TZ1_OpMode=1)
    time.sleep(0.3)
    T.set(TZ1_OpPos=50.0)                            # PosFb stays 0: 50 % away, fault 1 after 1 s
    T.watch(["TZ1_Fault"], lambda s: s["TZ1_Fault"], 4)
    total_clean(T)
    T.set(TQ1_Cutoff=0.7, TQ1_PulseQty=2.0, TQ1_SimFlow=1.5)    # SimFlow (not counted, Sim is 0): back at 0 = restarted
    T.set(TQ1_Flow=5.0)
    time.sleep(2.0)
    T.set(TQ1_OpReset=True)                          # TotalPrev about 10
    time.sleep(2.0)
    T.set(TQ1_Flow=0.0)
    time.sleep(1.0)                                  # the pulses owed are given
    names = ["TS1_Fault", "TS1_FaultCode", "TS1_OpSpd", "TS1_SpdMin", "TS1_OpMode", "TS1_RunCmd", "TS1_DrvOk",
             "TZ1_Fault", "TZ1_FaultCode", "TZ1_OpMode", "TZ1_PosRef",
             "TQ1_Total", "TQ1_TotalDay", "TQ1_TotalPrev", "TQ1_Pulses", "TQ1_Rolls", "TQ1_Cutoff", "TQ1_PulseQty", "TQ1_SimFlow"]
    before = rd(*names)
    T.samples.append(before)
    T.check("before: TS1 fault 5 with DrvOk healthy again, TZ1 fault 1 in Man, TQ1 totals and pulses above 0",
            before["TS1_Fault"] and before["TS1_FaultCode"] == 5 and before["TS1_DrvOk"] and before["TZ1_Fault"]
            and before["TZ1_FaultCode"] == 1 and before["TZ1_OpMode"] == 1 and before["TQ1_TotalDay"] > 0
            and before["TQ1_TotalPrev"] > 0 and before["TQ1_Pulses"] > 0, before)
    out = subprocess.run([PXE, "warmstart"], capture_output=True, text=True)
    T.check("Stop and warm start from the cockpit", out.returncode == 0, (out.stdout + out.stderr).strip().splitlines()[-1:])
    after = None
    for i in range(30):
        try:
            after = rd(*names)
            break
        except Exception:                            # noqa: BLE001
            time.sleep(2)
    time.sleep(1.0)
    if after is not None:
        after = rd(*names)                           # a second after the restart: nothing cleared itself
    T.samples.append(after)
    T.check("the program did restart (a plain test input is back at its initial value: TQ1_SimFlow 0)",
            after is not None and after["TQ1_SimFlow"] == 0, after)
    T.check("TS1: fault 5 still latched, OpSpd 33 and SpdMin 25 kept, Off, not running",
            after and after["TS1_Fault"] and after["TS1_FaultCode"] == 5 and abs(after["TS1_OpSpd"] - 33.0) < 1e-3
            and abs(after["TS1_SpdMin"] - 25.0) < 1e-3 and after["TS1_OpMode"] == 0 and not after["TS1_RunCmd"], after)
    T.check("TZ1: fault 1 still latched, Man kept, at FailPos 0",
            after and after["TZ1_Fault"] and after["TZ1_FaultCode"] == 1 and after["TZ1_OpMode"] == 1
            and abs(after["TZ1_PosRef"]) < 0.01, after)
    T.check("TQ1: Total, TotalDay, TotalPrev, Pulses, Rolls as before; Cutoff 0.7 and PulseQty 2 kept",
            after and all(abs(after[k] - before[k]) < 1e-3 for k in ("TQ1_Total", "TQ1_TotalDay", "TQ1_TotalPrev"))
            and after["TQ1_Pulses"] == before["TQ1_Pulses"] and after["TQ1_Rolls"] == before["TQ1_Rolls"]
            and abs(after["TQ1_Cutoff"] - 0.7) < 1e-6 and abs(after["TQ1_PulseQty"] - 2.0) < 1e-6, after)
    T.set(TS1_OpReset=True, TZ1_OpReset=True)
    time.sleep(0.5)
    v = rd("TS1_Fault", "TZ1_Fault", "TS1_RunCmd")
    T.samples.append(v)
    T.check("reset: both faults gone (DrvOk healthy, TZ1 at its fail position), TS1 does not start",
            not v["TS1_Fault"] and not v["TZ1_Fault"] and not v["TS1_RunCmd"], v)


def notnum(x):
    """NaN, +-infinity or beyond 1.1E12 (the guards' bound); REST gives a NaN as a float or as the text 'nan'"""
    if isinstance(x, str):
        try:
            x = float(x)
        except ValueError:
            return True
    return isinstance(x, float) and not (-1.1e12 < x < 1.1e12)


def warmstart(T):
    """Stop and warm start from Engineer's cockpit, then wait until the program answers again. The start must show on
    the controller: the plain test variable T_BIG (not retained, initial value 10.0; only the infinity hooks read it,
    and 1E38 x 11 is infinity as 1E38 x 10 is) is set to 11.0 before and must be back at 10.0 after. A start that did
    not happen (the cockpit's Stop did not take: seen once in 2.0.0's A4B and A4C, and in 1.x's A4D, where the
    controller time M.UPMS went on across the start) fails here, under its own name, and ends the test: the rows
    after it would read a program that never restarted. M.UPMS before and after is kept as the value. A drop of it proves a
    start (it is not retained and only counts up), but a missing drop does not prove a missing start: after a slow
    start the time before the next one can be shorter than the time after it. T_BIG proves a start either way"""
    wr(T_BIG=11.0)
    time.sleep(0.3)
    m0 = rd("T_BIG")
    out = subprocess.run([PXE, "warmstart"], capture_output=True, text=True)
    T.check("Stop and warm start from the cockpit", out.returncode == 0, (out.stdout + out.stderr).strip().splitlines()[-1:])
    m1 = None
    for _ in range(30):
        try:
            m1 = rd("T_BIG")
            break
        except Exception:                            # noqa: BLE001
            time.sleep(2)
    ok = m1 is not None and abs(m0["T_BIG"] - 11.0) < 1e-6 and abs(m1["T_BIG"] - 10.0) < 1e-6
    T.check("the program started again: the plain test variable T_BIG back at its initial 10.0 (set 11.0 before; "
            "T_BIG before and after, t before and after)",
            ok, (m0["T_BIG"], m1 and m1["T_BIG"], m0["t"], m1 and m1["t"]))
    if not ok:
        try:
            wr(T_BIG=10.0)
        except Exception:                            # noqa: BLE001
            pass
        raise RuntimeError("the warm start did not happen: T_BIG %s after it (11.0 before), M.UPMS %.1f s before, %s after"
                           % (m1 and m1["T_BIG"], m0["t"], m1 and m1["t"]))


def A4B(T):
    """LT01's Raw out of range (0 mA) or NaN already in the FIRST call after a warm start: Bad at once, P01 (interlocked
    on LT01 Bad) gets no run command in that call and counts no start"""
    import gen
    demo_start(T, 1.0)
    T.save("T_RAWBAD")
    T.watch(["P01_Running"], lambda s: s["P01_Running"], 30)
    for kind, what in ((1, "NaN"), (2, "0 mA")):
        T.set(T_RAWBAD=kind)
        T.watch(["LT01_Bad", "P01_Running"], lambda s: s["LT01_Bad"] and not s["P01_Running"], 10)
        n0 = rd("P01_Starts")["P01_Starts"]
        warmstart(T)
        time.sleep(5.0)
        v = rd("FC_%s_BAD" % gen.RAWHOOK, "FC_%s_OUT" % gen.FCMOTOR, "P01_Starts", "P01_Running", "LT01_Bad")
        T.samples.append(v)
        T.check("Raw %s from the start: LT01 Bad in the first call, P01 no run command in it" % what,
                v["FC_LT01_BAD"] and not v["FC_P01_OUT"], v)
        T.check("Raw %s: no start counted, P01 not running 5 s later" % what,
                v["P01_Starts"] == n0 and not v["P01_Running"] and v["LT01_Bad"], (n0, v["P01_Starts"], v["P01_Running"]))
    T.set(T_RAWBAD=0, LT01_OpReset=True)
    T.watch(["LT01_Bad"], lambda s: not s["LT01_Bad"], 10)


def A4R(T):
    """TA1 restarted into a sensor fault (hook T_RSEQ: from the first call after a warm start 10 calls of 0 mA, then
    12 mA = 50 %, FiltT 0), BadDly 0 and 0.5 s: the good call in which Bad goes, and no wrong reading shown. One reading
    30 % wrong (+ and -) in good call 1, 2 or 3, or all right. Expectation (results/2.1.0/A4R-expect.txt, committed
    before the run, from the rule of release.py): BadDly 0: the third good call in every case; BadDly 0.5 s in the 0.1 s
    task: the sixth; Pv never more than 1 % from 50 in a good call with Bad FALSE among the first 30. 2.0.0 let Bad go
    in the second good call with BadDly 0 and showed a wrong second reading there (80.0 / 20.0, restartwrong.py). The
    rows "no wrong reading shown" pass on the control build (this program with the LibAnalog of 2.0.0) too, except
    those of a wrong second reading with BadDly 0: they are GUARD rows and named so (results/2.1.0/control/)"""
    T.save("T_RSEQ", "T_RDLY", "TA1_BadDly", "TA1_FiltT", "TA1_Raw")
    for dly, want in ((0.0, 3), (0.5, 6)):
        for seq in (20, 1, 2, 3, 11, 12, 13):
            T.set(T_RDLY=dly, T_RSEQ=seq)
            warmstart(T)
            time.sleep(5.0)
            v = rd("RC_K", "RC_G", "RC_GOES", "RC_SHOWN", "TA1_Bad")
            T.samples.append(dict(v, BadDly=dly, T_RSEQ=seq))
            what = "all right" if seq == 20 else "%s30 %% in good call %d" % ("+" if seq < 10 else "-", seq % 10)
            T.check("BadDly %g, %s: Bad goes in good call %d (RC_GOES)" % (dly, what, want),
                    v["RC_GOES"] == want and v["RC_K"] >= 40, (v["RC_GOES"], v["RC_K"], v["RC_G"]))
            guard = "" if (dly == 0.0 and seq in (2, 12)) else "GUARD "   # passes on the control build (2.0.0) too
            T.check("%sBadDly %g, %s: no wrong reading shown, Pv within 1 %% of 50 while Bad is FALSE (RC_SHOWN)"
                    % (guard, dly, what),
                    v["RC_SHOWN"] <= 1.0, round(v["RC_SHOWN"], 3))
    T.set(T_RSEQ=0)


def A4C(T):
    """NaN, +infinity, -infinity and 3E38 in EVERY REAL parameter of every device, in turn. (1) MAIN's guard: written
    into MAIN's variable (hook T_NANSET, as a field bus or an OPC UA client could write it): it keeps its last good
    number in the same call. (2) The blocks alone: put into the pin in the call itself, after MAIN's guard, every
    call (hook T_PINSET): the block works on (its outputs numbers, ParLim TRUE: the replacement shows), MAIN's
    variable unchanged; ParLim clears when the pin is good again. (3) LIC01's Kp no number in every call over a warm
    start: the block runs on (Out a number, ParLim; that the copy zgKp is retained, A4D proves). A pin the block itself follows (OpPos / OpOut /
    OpSp / OpSpd) is only checked to be a number. The controller runs on, no page value becomes no number"""
    import gen
    cfg = gen.load()
    pars = gen.gpars(cfg)
    typ = {d["tag"]: d["type"] for d in cfg["devices"]}
    outs = {t: ["%s_%s" % (t, p[1]) for p in gen.pins(ty) if p[0] == "VAR_OUTPUT" and p[2] == "REAL"]
            for t, ty in typ.items()}
    kinds = ((1, "NaN"), (2, "+inf"), (3, "-inf"), (4, "3E38"))
    # (1) MAIN's guard
    bad, t0 = [], rd()["t"]
    for i, n in enumerate(pars, 1):
        for k, what in kinds:
            b = rd(n)[n]
            wr(T_NANK=k, T_NANSET=i)
            time.sleep(0.25)                         # two cycles: the pulse is taken and cleared
            x = rd(n, "T_NANSET")
            track = n.split("_", 1)[1] in ("OpPos", "OpOut", "OpSp", "OpSpd")
            if x["T_NANSET"] != 0 or notnum(x[n]) or (not track and abs(x[n] - b) > 1e-6 * max(1.0, abs(b))):
                bad.append([n, what, b, x[n]])
    T.check("MAIN's guard: %d parameters x 4 kinds, each kept its number" % len(pars), not bad, bad[:10])
    # (2) the blocks alone
    T.save("T_PINSET", "T_PINK")
    bad, shown, cleared = [], [], []
    for i, n in enumerate(pars, 1):
        tag = n.split("_", 1)[0]
        b = rd(n)[n]
        for k, what in kinds:
            wr(T_PINK=k, T_PINSET=i)
            time.sleep(0.3)                          # three calls with the pin no number
            x = rd(n, "%s_ParLim" % tag, *outs[tag])
            if any(notnum(x[o]) for o in outs[tag]) or notnum(x[n]):
                bad.append([n, what, {o: x[o] for o in outs[tag] if notnum(x[o])}])
            track = n.split("_", 1)[1] in ("OpPos", "OpOut", "OpSp", "OpSpd")
            if not track and abs(x[n] - b) > 1e-6 * max(1.0, abs(b)):
                bad.append([n, what, "MAIN's variable changed", b, x[n]])
            if not x["%s_ParLim" % tag]:
                shown.append([n, what])
        wr(T_PINSET=0)
        time.sleep(0.3)
        if rd("%s_ParLim" % tag)["%s_ParLim" % tag]:
            cleared.append(n)
    t1 = rd()["t"]
    T.check("the blocks alone: %d pins x 4 kinds, outputs and MAIN's variable numbers" % len(pars), not bad, bad[:10])
    T.check("the blocks alone: ParLim TRUE while the pin is no number", not shown, shown[:10])
    T.check("the blocks alone: ParLim FALSE again when the pin is good", not cleared, cleared[:10])
    T.check("the controller ran on (controller time advanced)", t1 - t0 > 0.25 * 4 * len(pars), round(t1 - t0, 1))
    T.check("then: page values that are no number", not page_notnum(), page_notnum()[:10])
    # (3) a pin no number over a warm start: the retained copy
    wr(T_PINK=1, T_PINSET=pars.index("LIC01_Kp") + 1)
    time.sleep(1.0)
    warmstart(T)
    time.sleep(3.0)
    v = rd("LIC01_Out", "LIC01_ParLim", "LIC01_Kp", "T_PINSET")
    T.samples.append(v)
    T.check("Kp pin no number in every call over a warm start (hook kept): LIC01 runs, Out a number, ParLim",
            v["T_PINSET"] == pars.index("LIC01_Kp") + 1 and not notnum(v["LIC01_Out"]) and v["LIC01_ParLim"], v)
    wr(T_PINSET=0)


def page_notnum():
    """the REAL page variables (not the test hooks, not the test devices' signal inputs) that are no number now"""
    import gen
    names = []
    for line in open(os.path.join(HERE, "src", "MAIN", "Variables.var")):
        s = line.split("(*")[0].strip()
        if ": REAL" in s and "{ EHMI }" in s:
            n = s.split(":")[0].strip()
            if not n.startswith("T_") and n not in gen.SIGS:
                names.append(n)
    out = []
    for i in range(0, len(names), 100):
        v = rd(*names[i:i + 100])
        out += [n for n in names[i:i + 100] if notnum(v[n])]
    return out


def A4N(T):
    """a NaN in the signal input of each test device (TA1 Raw, TP1 Pv in Auto, TQ1 Flow while counting, TS1 SpdFb while
    running at 50, TZ1 PosFb): TA1 Bad and its value held (50 %), TP1 forced (bad PV), TQ1 a bad flow (Status bit 1,
    adds nothing), TS1 fault 6 (a speed that cannot be measured is a deviation) and not at speed, also with SpdDevLim 0,
    TZ1 fault 2 (out of range), neither opened nor closed; no page value becomes no number"""
    import gen
    H = gen.hooked(gen.load())
    analog_clean(T, TA1_Raw=ma(50.0))
    pid_clean(T)
    vsd_clean(T)
    valvepos_clean(T)
    total_clean(T)
    T.save(*gen.SIGS)
    T.set(TP1_OpMode=2, TQ1_Flow=5.0, TZ1_PosFb=50.0)
    T.set(TS1_SpdDevLim=10.0, TS1_SpdDevTime=2.0, TS1_RampUp=50.0, TS1_SpdFb=50.0, TS1_OpSpd=50.0, TS1_OpMode=1)
    T.set(TS1_OpStart=True)
    T.set(TS1_RunFb=True)
    s = T.watch(SK, lambda s: s["TS1_SpdRef"] >= 49.99 and s["TS1_Running"], 3)
    time.sleep(1.0)
    v0 = rd("TS1_AtSpeed", "TS1_Fault", "TQ1_FlowAct")
    T.check("before: TS1 at speed 50, no fault; TQ1 counting 5", bool(s) and v0["TS1_AtSpeed"] and not v0["TS1_Fault"]
            and abs(v0["TQ1_FlowAct"] - 5.0) < 0.01, v0)
    for n in gen.SIGS:
        wr(T_NANK=1, T_NANSET=H.index(n) + 1)
        time.sleep(0.3)
    time.sleep(1.0)
    a = rd("TQ1_TotalDay")
    time.sleep(4.0)
    v = rd("TA1_Bad", "TP1_Forced", "TA1_Pv", "TP1_Out", "TQ1_Status", "TQ1_FlowAct", "TQ1_TotalDay", "TS1_Fault",
           "TS1_FaultCode", "TS1_AtSpeed", "TS1_RunCmd", "TZ1_Fault", "TZ1_FaultCode", "TZ1_Opened", "TZ1_Closed", "TZ1_Pos")
    T.samples += [v0, a, v]
    T.check("TA1 Bad, TP1 forced", v["TA1_Bad"] and v["TP1_Forced"], v)
    T.check("TQ1: a bad flow (Status bit 1), FlowAct 0, the total did not grow",
            bool(int(v["TQ1_Status"]) & 2) and v["TQ1_FlowAct"] == 0.0 and v["TQ1_TotalDay"] == a["TQ1_TotalDay"], v)
    T.check("TS1: fault 6, not at speed, run command off", v["TS1_Fault"] and v["TS1_FaultCode"] == 6
            and not v["TS1_AtSpeed"] and not v["TS1_RunCmd"], v)
    T.check("TZ1: fault 2, neither opened nor closed, Pos a number", v["TZ1_Fault"] and v["TZ1_FaultCode"] == 2
            and not v["TZ1_Opened"] and not v["TZ1_Closed"] and not notnum(v["TZ1_Pos"]), v)
    T.check("TA1: the value held while bad (50 %), a number", not notnum(v["TA1_Pv"]) and abs(v["TA1_Pv"] - 50.0) < 1.0, v["TA1_Pv"])
    p = page_notnum()
    T.check("page values that are no number", not p, p[:10])
    # TS1 again with SpdDevLim 0 (no deviation supervision): a speed feedback that is no number still faults (6)
    T.set(TS1_RunFb=False, TS1_SpdFb=0.0)
    vsd_clean(T)
    T.set(TS1_SpdDevLim=0.0, TS1_SpdDevTime=2.0, TS1_RampUp=50.0, TS1_SpdFb=50.0, TS1_OpSpd=50.0, TS1_OpMode=1)
    T.set(TS1_OpStart=True)
    T.set(TS1_RunFb=True)
    s = T.watch(SK, lambda s: s["TS1_SpdRef"] >= 49.99 and s["TS1_Running"], 3)
    wr(T_NANK=1, T_NANSET=H.index("TS1_SpdFb") + 1)
    time.sleep(4.0)
    w = rd("TS1_Fault", "TS1_FaultCode", "TS1_AtSpeed", "TS1_RunCmd")
    T.samples.append(w)
    T.check("TS1 with SpdDevLim 0: fault 6, run command off", bool(s) and w["TS1_Fault"] and w["TS1_FaultCode"] == 6
            and not w["TS1_RunCmd"], w)
    T.set(TS1_RunFb=False, TP1_OpMode=1)

ORDER = [M1, M2, M3, M4, M5, M6, M7, M8, M9, M10, M11, M12, M13, V1, V2, V3, V4, V5, V6, A1, A2, A3, A4, A5, A6,
         P1, P2, P3, P4, P5, P6, P7, P8, P9, P10, P11, PC, PT, SIM, TIM, STS,
         S1, S2, S3, S4, S5, S6, S7, Z1, Z2, Z3, Z4, Z5, Z6, Q1, Q2, Q3, Q4, Q5, Q6,
         D1, D2, D3, D4, D5, P02, RST, RST5, A4B, A4R, A4C, A4N]
STAGES = {"more": [M6, M7, M8, M9, M10, M11, V4, V5, A5, P5, P6, P7, P8],
          "later": [M2, M11, M12, M13, V2, V6, A5, A6, P9, P10, P11, PC, RST],     # changed or added in a later pass
          "stage1": [M1, M2, M3, M4, M5],                                       # the task's stages, section 5
          "stage2": [V1, V2, V3, A1, A2, A3, A4, P1, P2, P3, P4, PC, PT, SIM, TIM],
          "stage3": [D1, D2, D3, D4, P02],
          "stage5": [S1, S2, S3, S4, S5, S6, S7, Z1, Z2, Z3, Z4, Z5, Z6, Q1, Q2, Q3, Q4, Q5, Q6, D5]}
# RST5 (restarts the program) stays out of stage5: run it alone, `python3 tests.py RST5`
KEEP = ["RunHrs", "RunHrsSvc", "Starts", "StartsSvc"]


def keep(cmd):
    """the LibMotor counters around a download. The blocks keep their counters and latches in VAR RETAIN over a stop
    and warm start (test RST); this is the fallback for a download that starts retained data from its initial
    values: save them before, load them back after it through CntSet"""
    motors = [d["tag"] for d in json.load(open(os.path.join(HERE, "devices.json")))["devices"] if d["type"] == "LibMotor"]
    f = os.path.join(RES, "counters.json")
    if cmd == "save":
        data = {m: {k: v for k, v in rd(*["%s_%s" % (m, k) for k in KEEP]).items() if k != "t"} for m in motors}
        os.makedirs(RES, exist_ok=True)
        json.dump(data, open(f, "w"), indent=1)
        print("saved", f)
    else:
        data = json.load(open(f))
        for m, c in data.items():
            wr(**{"%s_SetHrs" % m: c["%s_RunHrs" % m], "%s_SetHrsSvc" % m: c["%s_RunHrsSvc" % m],
                  "%s_SetStarts" % m: c["%s_Starts" % m], "%s_SetStartSvc" % m: c["%s_StartsSvc" % m]})
            wr(**{"%s_CntSet" % m: True})
        print("restored", len(data), "motor(s)")


def main():
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    if args[0] == "keep":
        return keep(args[1])
    if args == ["all"]:
        tests = ORDER
    else:
        want = set()
        for a in args:
            want |= {t.__name__ for t in STAGES.get(a, [])} or {a}
        tests = [t for t in ORDER if t.__name__ in want]
    for fn in tests:
        T = Test(fn.__name__, fn.__doc__)
        try:
            fn(T)
            T.finish()
        except Exception as e:                       # noqa: BLE001
            T.finish("%s: %s" % (type(e).__name__, e))


if __name__ == "__main__":
    main()
