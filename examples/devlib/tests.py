#!/usr/bin/env python3
"""Scripted tests of the device library over the controller's page REST interface (px.py, variables flagged
{ EHMI }, login off). Each test writes results/<test>.json: stimulus, samples (controller time M.UPMS in ms plus the
values), checks, verdict. Times the test shortens are restored afterwards.

    PXC_URL=https://<controller> python3 tests.py M1 M2 ...     one or more tests
    python3 tests.py all                                         every test in the order of the table
    python3 tests.py stage1 | stage2 | stage3                    the tests of one stage of the brief
    python3 tests.py keep save | keep restore                    motor counters around a download

STATUS: 46 tests run and passed in one run on the virtual controller 2026-12-10 (results/run-all-3.log), the 47th
(STS) was added after and passed alone; the
history of failures and changed checks is in the README.
Single-device tests use the free test instances TM1 / TV1 / TA1 / TP1; P1 and D1..D4 use the demo plant."""
import json, os, subprocess, sys, time

os.environ.setdefault("PXC_URL", "https://192.168.1.10")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import px                                            # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")
CYCLE = 0.1                                          # s, the task; tolerances are as the brief states plus one cycle
I = "M."


def rd(*names):
    """one sample: controller time in s and the values"""
    v = px.read(I + "UPMS", *[I + n for n in names])
    out = {n: v[I + n] for n in names}
    out["t"] = float(v[I + "UPMS"]) / 1000.0
    return out


def wr(**kv):
    px.put({I + k: v for k, v in kv.items()})


class Test:
    def __init__(self, name, what):
        self.name, self.what = name, what
        self.stim, self.samples, self.checks, self.saved = [], [], [], {}

    def save(self, *names):
        """remember values to restore at the end (shortened times, modes, test inputs)"""
        self.saved.update({n: v for n, v in rd(*names).items() if n != "t"})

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
                           "when": time.strftime("%Y-%m-%d %H:%M:%S"), "build": os.environ.get("DEVLIB_BUILD", "")}),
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
    T.set(TM1_Sim=True, TM1_OpMode=1, TM1_StartWin=120.0, TM1_MaxStarts=6)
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
    T.set(TM1_LocStart=False, TM1_StartWin=120.0, TM1_MaxStarts=2)     # two starts were made above
    time.sleep(0.5)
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
    T.set(TM1_Sim=True, TM1_OpMode=1, TM1_StartWin=120.0, TM1_MaxStarts=20)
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
    T.check("open, no fault", rd("TV1_Opened", "TV1_Fault") == rd("TV1_Opened", "TV1_Fault") and rd("TV1_Opened")["TV1_Opened"] and not rd("TV1_Fault")["TV1_Fault"])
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
    T.set(TM1_Sim=True, TM1_OpMode=1, TM1_FbTime=7.0, TM1_StartWin=900.0, TM1_MaxStarts=1)
    T.set(TM1_OpStart=True)
    T.watch(["TM1_Running"], lambda s: s["TM1_Running"], 4)
    T.set(TM1_SafIlk1=False)
    T.watch(["TM1_Tripped"], lambda s: s["TM1_Tripped"], 2)
    T.set(TM1_SafIlk1=True)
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
             "TP1_OpMode", "TP1_OpSp", "TP1_Kp", "TP1_DevLim"]
    before = rd(*names)
    T.samples.append(before)
    T.check("before: tripped, first-out 1, start inhibited, Man, FbTime 7",
            before["TM1_Tripped"] and before["TM1_FirstOut"] == 1 and before["TM1_StartInh"] and before["TM1_OpMode"] == 1 and before["TM1_FbTime"] == 7.0, before)
    out = subprocess.run([os.path.join(HERE, "../../scripts/pxe.sh"), "warmstart"], capture_output=True, text=True)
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


ORDER = [M1, M2, M3, M4, M5, M6, M7, M8, M9, M10, M11, M12, M13, V1, V2, V3, V4, V5, V6, A1, A2, A3, A4, A5, A6,
         P1, P2, P3, P4, P5, P6, P7, P8, P9, P10, P11, PC, PT, SIM, TIM, STS, D1, D2, D3, D4, P02, RST]
STAGES = {"more": [M6, M7, M8, M9, M10, M11, V4, V5, A5, P5, P6, P7, P8],
          "later": [M2, M11, M12, M13, V2, V6, A5, A6, P9, P10, P11, PC, RST],     # changed or added in a later pass
          "stage1": [M1, M2, M3, M4, M5],                                       # the brief's stages, section 5
          "stage2": [V1, V2, V3, A1, A2, A3, A4, P1, P2, P3, P4, PC, PT, SIM, TIM],
          "stage3": [D1, D2, D3, D4, P02]}
KEEP = ["RunHrs", "RunHrsSvc", "Starts", "StartsSvc"]


def keep(cmd):
    """the motor counters around a download: save them before, load them back after it through CntSet (what a
    download does to retained values was not tried)"""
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
