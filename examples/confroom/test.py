#!/usr/bin/env python3
"""Tests of the conference room floor on the controller, over the page's REST interface (px.py).
    PXC_URL=https://<controller> python3 test.py room [names...]     one room (default CR103), every room test
    PXC_URL=...                  python3 test.py floor [names...]    the whole floor
    python3 test.py list
Every test sets its own stage, restores what it changed and reads the restore back. A line "PASS" / "FAIL" per
check, the output of each test in results/<test>.txt, exit code 1 when a check failed. Times: FF is the time
lapse of the rooms (control and model alike); a test says which factor it uses. "A2", "requirement 2.5" and the
like in a test's first line are the items of the README's table "Requirements, item by item"."""
import json, os, sys, time
import px

HERE = os.path.dirname(os.path.abspath(__file__))
ROOM = os.environ.get("ROOM", "CR103")
CFG = json.load(open(os.path.join(HERE, "rooms.json")))
ROOMS = [r["name"] for r in CFG["rooms"]]


class Fail(Exception):
    pass


class T:
    """one test: output lines, checks, changed values and their restore"""
    def __init__(self, name):
        self.name, self.lines, self.ok, self.orig = name, [], True, {}

    def say(self, s):
        s = "%s  %s" % (time.strftime("%H:%M:%S"), s)
        print(s, flush=True)
        self.lines.append(s)

    def set(self, **kv):
        kv = {(k if "." in k else "F." + k): v for k, v in kv.items()}
        new = [k for k in kv if k not in self.orig]
        if new:
            self.orig.update(px.read(*new))
        px.put(kv)

    def get(self, *names):
        d = px.read(*[(n if "." in n else "F." + n) for n in names])
        return [d[(n if "." in n else "F." + n)] for n in names]

    def one(self, name):
        return self.get(name)[0]

    def check(self, what, cond, detail=""):
        self.say("%s  %s%s" % ("PASS" if cond else "FAIL", what, ("  [" + str(detail) + "]") if detail != "" else ""))
        if not cond:
            self.ok = False
        return cond

    def wait(self, name, lo, hi, seconds, what=None):
        """until the value is inside lo..hi; a check"""
        t0 = time.time()
        try:
            v = px.wait(name if "." in name else "F." + name, lo, hi, seconds, every=0.5)
            self.check(what or "%s inside %g..%g" % (name, lo, hi), True, "%.2f after %.0f s" % (v, time.time() - t0))
            return v
        except TimeoutError as e:
            self.check(what or "%s inside %g..%g" % (name, lo, hi), False, e)
            return None

    def hold(self, name, lo, hi, seconds, what=None, every=1.0):
        """the value stays inside lo..hi for the whole time; a check"""
        end, vals = time.time() + seconds, []
        while time.time() < end:
            vals.append(float(self.one(name)))
            time.sleep(every)
        self.check(what or "%s stays inside %g..%g for %g s" % (name, lo, hi, seconds),
                   all(lo <= v <= hi for v in vals), "min %.2f max %.2f, %d samples" % (min(vals), max(vals), len(vals)))
        return vals

    def restore(self):
        if not self.orig:
            return
        px.put(self.orig)
        time.sleep(1.0)
        back = px.read(*self.orig)
        bad = {k: (self.orig[k], back[k]) for k in self.orig
               if not k.endswith(("_HVM", "_CVM")) and (      # in automatic these two follow their valves
               abs(float(back[k]) - float(self.orig[k])) > 1e-3 if not isinstance(back[k], bool) else back[k] != self.orig[k])}
        self.check("restored and read back: %s" % ", ".join(k[2:] for k in self.orig), not bad, bad or "")


def r(s, room=None):
    return "%s_%s" % (room or ROOM, s)


def stage(t, people=0, ot=0.0, ff=10.0, sched=1, room=None, settle=True):
    """a known starting state for one room: building in use (or closed), AHU01 up, room in automatic"""
    room = room or ROOM
    t.set(TCLK=False, SCH_OVR=sched, FF=ff, OT=ot, HOLDOFF=15.0, RST_EN=False, HB_HOLD=False, SW_SEL=0,
          **{r("PPL", room): people, r("OVR", room): 0, r("OFS10", room): 0, r("HVM_EN", room): False,
             r("CVM_EN", room): False, r("TBRK", room): False, r("VFAIL", room): False, r("CO2STK", room): False, r("TSB", room): False, r("CSB", room): False, r("FSB", room): False, r("DSB", room): False, r("HSB", room): False,
             r("GAIN", room): 0.0, r("RHADD", room): 0.0})
    if sched == 1 and settle:
        st = int(px.read("M.UNIT_ST")["M.UNIT_ST"])
        if st in (4, 5):                             # say so at once instead of timing out on the step chain
            raise Fail("AHU01 is stopped by a fault (M.UNIT_ST = %d): find the cause, then M.RESET_CMD" % st)
        px.wait("F.FSQ", 3, 3, 240, every=1.0)


def empty(t, room=None):
    """nobody in the room and the PIR hold over (the hold is shortened for a moment, then put back)"""
    room = room or ROOM
    hold = t.one("PIR_HOLD")
    t.orig.setdefault("F.PIR_HOLD", hold)            # a time-out below must not leave the hold at 0.5 s
    px.put({"F." + r("PPL", room): 0, "F.PIR_HOLD": 0.5})
    try:
        px.wait("F." + r("OCC", room), 0, 0, 30)
    finally:
        px.put({"F.PIR_HOLD": hold})


# ------------------------------------------------------------------------------------------------ one room
def t_cycle(t):
    """the task runs every 100 ms, as every timer of the program assumes (TS = 0.1)"""
    u0, w0 = float(t.one("UPTIME")), time.time()
    time.sleep(30)
    u1, w1 = float(t.one("UPTIME")), time.time()
    ratio = (u1 - u0) / (w1 - w0)
    t.check("program seconds / real seconds inside 0.97..1.03", 0.97 <= ratio <= 1.03, "%.4f" % ratio)


def t_unocc(t):
    """1: outside the schedule an empty room settles on its unoccupied set values (FF 10)"""
    stage(t, sched=2, settle=False)
    empty(t)
    t.wait(r("MODE"), 3, 3, 10, "mode unoccupied")
    sph, spc, vsp = t.get(r("SPH"), r("SPC"), r("VSP"))
    t.check("set values 16 / 28, airflow set value 0", abs(sph - 16) < 0.01 and abs(spc - 28) < 0.01 and vsp < 0.01, (sph, spc, vsp))
    t.wait(r("RT"), 15.6, 16.6, 240, "room temperature reaches 15.6..16.6")
    time.sleep(90)                                   # 15 min for the loop to settle from whatever it came from
    t.hold(r("RT"), 15.7, 16.3, 30, "settled: 15.7..16.3 for 5 min (30 s at FF 10)")
    t.check("cooling valve shut", t.one(r("CV")) <= 0.5)


def t_occ(t):
    """2: people in the room: occupied, set values switch, airflow to the occupied minimum (FF 10)"""
    stage(t)
    empty(t)
    t.wait(r("MODE"), 2, 2, 10, "empty in the schedule: standby")
    t.set(**{r("PPL"): 4})
    t.wait(r("MODE"), 1, 1, 5, "4 people: mode occupied")
    sph, spc, qocc = t.get(r("SPH"), r("SPC"), r("QOCC"))
    t.check("set values 21 / 24", abs(sph - 21) < 0.01 and abs(spc - 24) < 0.01, (sph, spc))
    t.wait(r("VSP"), qocc - 0.1, qocc + 0.1, 20, "airflow set value = occupied minimum %g l/s" % qocc)
    t.wait(r("FLOW"), qocc - 2, qocc + 2, 60, "measured airflow follows")
    t.wait(r("RT"), 20.6, 21.6, 240, "room temperature reaches the heating set value (20.6..21.6)")


def t_co2(t):
    """3: more people: CO2 rises, the airflow rises, CO2 is held between set value and limit (FF 10)"""
    stage(t)
    t.set(**{r("PPL"): 8})
    qocc, sp, lim = t.get(r("QOCC"), r("CO2_SP"), r("CO2_LIM"))
    t.wait(r("CO2"), sp + 20, 5000, 240, "CO2 above its set value %g" % sp)
    t.wait(r("VSP"), qocc + 5, 1000, 120, "airflow set value above the occupied minimum")
    time.sleep(45)
    t.hold(r("CO2"), sp, lim, 30, "CO2 stays between set value and limit for 5 min (30 s at FF 10)")
    t.say("airflow set value %.1f l/s, CO2 %.0f ppm" % tuple(t.get(r("VSP"), r("CO2"))))


def t_seq(t):
    """4 / B1: heating -> dead band -> cooling -> dead band -> heating, both valves above 20 % in turn; the
    controller's own latch BOTH (heating > 1 % and cooling > 1 % in one cycle) must stay false (FF 10)"""
    stage(t)
    t.set(**{r("PPL"): 2}, COND_D=60.0)
    t.set(MON_RST=True)
    time.sleep(1)
    t.check("latch BOTH reset at the start", t.one(r("BOTH")) is False)
    seen = []

    def phase(name, var, other, seconds):
        v = t.wait(r(var), 20, 100, seconds, "%s: %s valve above 20 %%" % (name, var))
        o = t.one(r(other))
        t.check("%s: the other valve shut" % name, o <= 0.5, o)
        seen.append((name, v))

    def band(name, seconds):
        end = time.time() + seconds
        while time.time() < end:
            hv, cv, rt = t.get(r("HV"), r("CV"), r("RT"))
            if hv <= 0.5 and cv <= 0.5:
                t.check("%s: dead band, both valves shut" % name, True, "at %.2f degC" % rt)
                return
            time.sleep(0.3)
        t.check("%s: dead band, both valves shut" % name, False)

    phase("cold outdoor (0 degC)", "HV", "CV", 300)
    t.set(OT=35.0, **{r("GAIN"): 800.0, r("PPL"): 8})
    band("warming up", 400)
    phase("hot outdoor (35 degC, 800 W)", "CV", "HV", 600)
    t.set(OT=-10.0, **{r("GAIN"): 0.0, r("PPL"): 2})
    band("cooling down", 400)
    phase("cold again", "HV", "CV", 600)
    t.check("latch BOTH still false at the end", t.one(r("BOTH")) is False)


def t_standby(t):
    """5: the last person leaves: occupied for the off-delay, then standby (off-delay 30 s for the test, FF 1)"""
    stage(t, people=2, ff=1.0)
    t.set(PIR_HOLD=30.0)
    t.wait(r("MODE"), 1, 1, 5, "occupied")
    t.set(**{r("PPL"): 0})
    t0 = time.time()
    time.sleep(20)
    t.check("still occupied 20 s after the last person left", t.one(r("MODE")) == 1, "%.0f s" % (time.time() - t0))
    px.wait("F." + r("MODE"), 2, 2, 20)
    dt = time.time() - t0
    t.check("standby after the 30 s off-delay (28..36 s)", 28 <= dt <= 36, "%.1f s" % dt)
    sph, spc, vsp, qs = t.get(r("SPH"), r("SPC"), r("VSP"), r("QSTBY"))
    t.check("set values 19 / 26", abs(sph - 19) < 0.01 and abs(spc - 26) < 0.01, (sph, spc))
    t.check("airflow set value = the room's standby airflow (%.1f l/s)" % qs, abs(vsp - qs) < 0.05, (vsp, qs))
    # the model's box follows with a 20 s lag: from the occupied airflow it is inside 5 % after about 80 s
    t.wait(r("FLOW"), qs * 0.95, qs * 1.05, 120, "measured airflow within 5 %% of the standby airflow (%.1f l/s)" % qs)


def t_alarms(t):
    """6 / B2: CO2-high alarm not before its delay and there after it; temperature sensor fault: debounce, safe
    valve positions, alarm not before its delay and there after it"""
    stage(t)
    d = float(t.one("CO2_ALM_D"))
    t.check("CO2 alarm delay is not zero", d >= 60, d)
    t.set(**{r("PPL"): 26, r("QMAX"): 60.0})         # a crowd and a small VAV box: CO2 goes above 1200 ppm
    px.wait("F." + r("CO2"), 1201, 20000, 300, every=0.3)
    t0 = time.time()
    real = d / 10.0
    time.sleep(real - 12)
    t.check("no CO2-high alarm %.0f s (of %.0f s at FF 10) after CO2 passed 1200 ppm" % (time.time() - t0, real), t.one(r("A_CO2")) is False)
    time.sleep(16)
    t.check("CO2-high alarm %.0f s after" % (time.time() - t0), t.one(r("A_CO2")) is True)
    t.check("the CO2 value is not called faulted", t.one(r("CBAD")) is False)
    t.set(**{r("PPL"): 2})
    px.put({"F." + r("QMAX"): t.orig["F." + r("QMAX")]})
    t.wait(r("A_CO2"), 0, 0, 240, "alarm gone when CO2 is back below 1150 ppm")
    # sensor fault, in real time
    t.set(FF=1.0)
    t.set(**{r("OFS10"): 30})                        # set values +3 K: the heating loop has demand through the fault (A9)
    t.wait(r("HV"), 5, 100, 120, "stage: heating demand, the heating valve is open")
    last, t0 = float(t.one(r("HV"))), time.time()
    while time.time() - t0 < 180:                    # let the valve come to rest, so a move during the debounce is the fault's
        time.sleep(3)
        hv = float(t.one(r("HV")))
        if abs(hv - last) < 0.3:
            break
        last = hv
    hv0, cv0 = t.get(r("HV"), r("CV"))
    t.say("      heating valve at rest at %.1f %% before the fault" % hv0)
    sd, dbn = t.get("SEN_ALM_D", "T_BAD_D")
    t.set(**{r("TBRK"): True})
    t0 = time.time()
    time.sleep(1.5)
    tb, tf, hv, cv = t.get(r("TBAD"), r("TFLT"), r("HV"), r("CV"))
    t.check("-40 degC: value marked bad at once, no safe positions yet (debounce %g s)" % dbn, tb is True and tf is False, (tb, tf))
    t.check("valves have not moved by more than 2 %% during the debounce", abs(hv - hv0) <= 2 and abs(cv - cv0) <= 2, (hv0, hv, cv0, cv))
    time.sleep(dbn + 1.5)
    tf, hv, cv, ilk = t.get(r("TFLT"), r("HV"), r("CV"), r("ILK"))
    t.check("after the debounce: heating valve 30 %, cooling valve 0, interlock 2 shown", tf is True and abs(hv - 30) < 0.1 and cv == 0 and ilk == 2, (tf, hv, cv, ilk))
    time.sleep(max(0, sd - 10 - (time.time() - t0)))
    t.check("no sensor alarm %.0f s after the fault (delay %g s)" % (time.time() - t0, sd), t.one(r("A_SEN")) is False)
    time.sleep(max(0, sd + 4 - (time.time() - t0)))
    t.check("sensor alarm %.0f s after" % (time.time() - t0), t.one(r("A_SEN")) is True)
    t.set(**{r("TBRK"): False})
    time.sleep(0.6)
    hv1, rt, sph = t.get(r("HV"), r("RT"), r("SPH"))
    # release rule of requirement 2.2: never a step OPEN. Both branches, one after the other.
    t.check("stage: demand (room %.1f below its heating set value %.1f)" % (rt, sph), rt < sph)
    t.check("sensor back WITH demand (valve was at %.1f %% before the fault): the heating valve goes on from 30 %% without a jump (within 4 %% after 0.6 s)" % hv0, abs(hv1 - 30) <= 4, hv1)
    prev, worst, t1 = hv1, 0.0, time.time()
    while time.time() - t1 < 6:
        ta = time.time()
        hv = float(t.one(r("HV")))
        worst = max(worst, abs(hv - prev) / max(0.25, time.time() - ta + 0.25))
        prev = hv
        time.sleep(0.25)
    t.check("and moves on at the loop's pace (<= 2 %%/s, 2.5 allowed for the sampling; seen %.1f %%/s, now %.1f %%)" % (worst, prev), worst <= 2.5)
    t.wait(r("A_SEN"), 0, 0, 10, "sensor alarm gone")
    t.set(**{r("OFS10"): -30})                       # set values -3 K: no heating demand
    time.sleep(3)
    t.set(**{r("TBRK"): True})
    time.sleep(dbn + 2.0)
    tf, hv = t.get(r("TFLT"), r("HV"))
    t.check("second fault, no demand staged: safe position 30 % again", tf is True and abs(hv - 30) < 0.1, (tf, hv))
    t.set(**{r("TBRK"): False})
    time.sleep(0.6)
    hv1, rt, sph = t.get(r("HV"), r("RT"), r("SPH"))
    t.check("stage: no demand (room %.1f above its heating set value %.1f)" % (rt, sph), rt > sph)
    t.check("sensor back WITHOUT demand: the heating valve shuts at once, no step open", hv1 <= 0.5, hv1)


def t_spike(t):
    """A9 / requirement 2.2: a 3 s spike of -40 degC moves no valve by more than 2 % (FF 1)"""
    stage(t, people=4, ff=10.0)
    end, calm = time.time() + 300, 0                 # the loops at rest first: whatever the test before left behind
    last = t.get(r("HV"), r("CV"))
    while calm < 4 and time.time() < end:
        time.sleep(1.0)
        now = t.get(r("HV"), r("CV"))
        calm = calm + 1 if max(abs(a - b) for a, b in zip(now, last)) < 1.0 else 0
        last = now
    t.set(FF=1.0)
    time.sleep(3)
    hv0, cv0 = t.get(r("HV"), r("CV"))
    t.say("      at rest: heating valve %.1f %%, cooling valve %.1f %%" % (hv0, cv0))
    t.set(**{r("TBRK"): True})
    worst = 0.0
    t0 = time.time()
    while time.time() - t0 < 3.0:
        hv, cv = t.get(r("HV"), r("CV"))
        worst = max(worst, abs(hv - hv0), abs(cv - cv0))
    px.put({"F." + r("TBRK"): False})
    for _ in range(10):
        hv, cv = t.get(r("HV"), r("CV"))
        worst = max(worst, abs(hv - hv0), abs(cv - cv0))
        time.sleep(0.3)
    t.check("largest valve movement during and after the spike <= 2 %", worst <= 2.0, "%.2f %%" % worst)
    t.check("no safe positions were taken", t.one(r("TFLT")) is False)


def t_interlock(t):
    """A2: an operator's forced valve cannot open both valves; hand -> automatic without a step (FF 1)"""
    stage(t, people=4, ff=1.0)
    t.set(MON_RST=True)
    # the guard holds COND_D (60 s) after a sensor fault is over (the test before this one ends with one): with
    # the guard on the page shows interlock 3, not 1, for the same shut cooling valve
    t.wait(r("GRD"), 0, 0, 120, "stage: the condensation guard is not on")
    t.set(**{r("HVM_EN"): True, r("HVM"): 40.0, r("CVM_EN"): False})
    time.sleep(2)
    t.check("heating valve by hand at 40 %", abs(t.one(r("HV")) - 40) < 0.1)
    t.set(**{r("CVM_EN"): True, r("CVM"): 50.0})
    time.sleep(2)
    hv, cv, ilk = t.get(r("HV"), r("CV"), r("ILK"))
    t.check("cooling valve forced to 50 % as well: it stays shut, heating stays, interlock 1 shown", abs(hv - 40) < 0.1 and cv == 0 and ilk == 1, (hv, cv, ilk))
    t.set(**{r("HVM_EN"): False, r("CVM_EN"): False})
    time.sleep(0.5)
    t.set(**{r("CVM_EN"): True, r("CVM"): 50.0, r("HVM_EN"): True, r("HVM"): 0.0})
    time.sleep(2)
    hv, cv, ilk = t.get(r("HV"), r("CV"), r("ILK"))
    t.check("heating by hand at 0 %, cooling by hand at 50 %: cooling opens alone", hv == 0 and abs(cv - 50) < 0.1, (hv, cv, ilk))
    t.set(**{r("HVM"): 30.0})
    time.sleep(2)
    hv, cv, ilk = t.get(r("HV"), r("CV"), r("ILK"))
    t.check("then heating by hand to 30 %: cooling is shut by the interlock", abs(hv - 30) < 0.1 and cv == 0 and ilk == 1, (hv, cv, ilk))
    # hand -> automatic (requirement 2.2, release rule): with demand no step; without demand the valve shuts at once
    t.set(**{r("CVM_EN"): False, r("HVM"): 60.0, r("OFS10"): 30})          # set values +3 K: the room is below 24
    time.sleep(3)
    t.check("stage: the heating loop has demand (room %.1f below its set value %.1f)" % tuple(t.get(r("RT"), r("SPH"))), t.one(r("RT")) < t.one(r("SPH")))
    t.set(**{r("HVM_EN"): False})
    prev, worst = 60.0, 0.0
    t0 = time.time()
    while time.time() - t0 < 8:
        ta = time.time()
        hv = float(t.one(r("HV")))
        worst = max(worst, abs(hv - prev) / max(0.25, time.time() - ta + 0.25))
        prev = hv
        time.sleep(0.25)
    t.check("hand (60 %%) -> automatic with demand: no step, the valve moves at the loop's pace (<= 2 %%/s, 2.5 allowed for the sampling; seen %.1f %%/s)" % worst, worst <= 2.5)
    t.set(**{r("HVM_EN"): True, r("HVM"): 60.0, r("OFS10"): -30})         # set values -3 K: the room is above 18
    time.sleep(3)
    t.check("stage: no demand (room %.1f above its heating set value %.1f)" % tuple(t.get(r("RT"), r("SPH"))), t.one(r("RT")) > t.one(r("SPH")))
    t.set(**{r("HVM_EN"): False})
    time.sleep(0.6)
    t.check("hand (60 %) -> automatic without demand: the heating valve shuts at once", t.one(r("HV")) <= 0.5, t.one(r("HV")))
    t.check("latch BOTH false", t.one(r("BOTH")) is False)


def t_ilkmark(t):
    """the interlock mark stays as long as the blocked loop wants: heating forced, room hot, cooling held shut 3 min"""
    stage(t, people=1, ot=35.0)
    t.set(**{r("GAIN"): 2500.0}, T_CHW=30.0)         # a hot room; the condensation guard kept out of it
    t.wait(r("CV"), 50, 100, 600, "stage: hot room, the cooling valve is above 50 %")
    t.set(FF=1.0)
    t.set(**{r("HVM_EN"): True, r("HVM"): 30.0})
    time.sleep(3)
    hv, cv, ilk, rt, spc = t.get(r("HV"), r("CV"), r("ILK"), r("RT"), r("SPC"))
    t.check("heating by hand at 30 %, room above its cooling set value: cooling shut, interlock 1 shown",
            abs(hv - 30) < 0.1 and cv == 0 and ilk == 1 and rt > spc, (hv, cv, ilk, rt, spc))
    t.hold(r("ILK"), 1, 1, 180, "interlock 1 still shown through 3 min of the same situation (real time)")
    cv, rt, spc = t.get(r("CV"), r("RT"), r("SPC"))
    t.check("after the 3 min: cooling still shut, the room still above its cooling set value", cv == 0 and rt > spc, (cv, rt, spc))


def _sw(t, sel, what, delay, stimulus, timeout):
    """cycles from a condition's own edge to its delayed effect, counted by the stopwatch in FLOOR"""
    t.set(SW_SEL=sel, SW_DONE=False)
    time.sleep(0.3)
    t.set(SW_ARM=True)
    stimulus()
    t0, n = time.time(), None
    while time.time() - t0 < timeout:
        d = px.read("F.SW_DONE", "F.SW_N")
        if d["F.SW_DONE"]:
            n = int(d["F.SW_N"])
            break
        time.sleep(0.2)
    lo = int(round(delay / 0.1))
    t.check("%s: %g s = %d samples from the condition's own edge, counted in the controller: never early, at most 2 late (seen %s)"
            % (what, delay, lo, n), n is not None and lo <= n <= lo + 2, n)


def t_delays(t):
    """requirement 4.4: every delay from its condition's own edge to a sample: sensor fault debounce, sensor alarm,
    airflow alarm, rogue zone, temperature alarm (FF 1; a delay of zero fails each of them)"""
    stage(t, people=4, ff=1.0)
    t.set(SEN_ALM_D=8.0, VAV_ALM_D=6.0, TEMP_ALM_D=7.0, ROGUE_D=9.0, TEMP_HOLD=0.0)
    time.sleep(5)
    dbn = float(t.one("T_BAD_D"))
    _sw(t, 1, "sensor fault debounce", dbn, lambda: t.set(**{r("TSB"): True}), dbn + 5)
    t.set(**{r("TSB"): False})
    t.wait(r("A_SEN"), 0, 0, 20, "stage: sensor good again, no sensor alarm")
    time.sleep(2)
    _sw(t, 2, "sensor alarm", 8.0, lambda: t.set(**{r("TSB"): True}), 15)
    t.set(**{r("TSB"): False})
    t.wait(r("A_SEN"), 0, 0, 20, "stage: sensor good again, no sensor alarm")
    px.wait("F.VAV_INH", 0, 0, 120, every=0.5)
    t.wait(r("A_VAV"), 0, 0, 60, "stage: airflow alarm not on, the alarm released (step 3)")
    _sw(t, 3, "airflow alarm", 6.0, lambda: t.set(**{r("VFAIL"): True}), 90)
    t.set(**{r("VFAIL"): False})
    t.wait(r("A_VAV"), 0, 0, 120, "stage: the box works again, no airflow alarm")
    time.sleep(2)
    _sw(t, 4, "rogue zone (from: damper above 95 % with the airflow alarm on)", 9.0, lambda: t.set(**{r("VFAIL"): True}), 120)
    t.set(**{r("VFAIL"): False})
    t.wait(r("A_VAV"), 0, 0, 120, "stage: the box works again")
    rt, sph, spc = t.get(r("RT"), r("SPH"), r("SPC"))
    t.check("stage: room inside its set values +-2 K (%.1f in %.1f..%.1f)" % (rt, sph - 2, spc + 2), sph - 2 <= rt <= spc + 2)
    _sw(t, 5, "temperature alarm (room more than 2 K above its cooling set value)", 7.0,
        lambda: t.set(**{r("C_OCC"): rt - 3.0, r("H_OCC"): rt - 6.0}), 20)


def t_links(t):
    """requirement 4.1: a value that comes over a link is never a plausible number when the link is dead: the beat
    from AHU01, the measured airflow's and the damper feedback's status (FF 1)"""
    stage(t, people=4, ff=1.0)
    t.set(RST_EN=True, VAV_ALM_D=5.0, SEN_ALM_D=6.0)
    px.wait("F.VAV_INH", 0, 0, 120, every=0.5)
    time.sleep(3)
    a = t.get("AHU_BAD", "VAV_INH", "AHU_RUN", "RST_ACT", "TSUP_BAD", "P_BAD")
    t.check("link alive: not bad, alarms released, fan seen running, reset active", list(a) == [False, False, True, True, False, False], a)
    link = float(t.one("LINK_D"))
    t0 = time.time()
    t.set(HB_HOLD=True)                              # the floor sees no beat any more
    px.wait("F.AHU_BAD", 1, 1, 10, every=0.05)
    dt = time.time() - t0
    t.check("no beat: link bad after %.1f s (not before %g s, at most 0.6 s later)" % (dt, link), link - 0.05 <= dt <= link + 0.6, dt)
    time.sleep(0.3)
    a = t.get("VAV_INH", "AHU_RUN", "RST_ACT", "TSUP_BAD", "P_BAD")
    t.check("dead link: airflow alarms inhibited, fan not taken as running, reset frozen, supply air and duct pressure marked bad",
            list(a) == [True, False, False, True, True], a)
    t.set(**{r("VFAIL"): True})                      # the box really fails meanwhile
    time.sleep(12)
    t.check("no airflow alarm in 12 s (delay 5 s) while the duct pressure is unknown", t.one(r("A_VAV")) is False)
    t.set(**{r("VFAIL"): False})
    t.set(HB_HOLD=False)
    px.wait("F.AHU_BAD", 0, 0, 5, every=0.1)
    px.wait("F.FSQ", 3, 3, 240, every=1.0)
    px.wait("F.VAV_INH", 0, 0, 120, every=0.5)
    t.check("beat back: link good, floor in operation again", t.one("AHU_BAD") is False)
    t.wait(r("A_VAV"), 0, 0, 120, "stage: no airflow alarm")
    time.sleep(3)
    # damper feedback with a bad status: out of the reset at once, whatever number it shows
    n0 = int(t.one("N_ROGUE"))
    t.set(**{r("DSB"): True})
    time.sleep(0.5)
    rog, n1 = t.get(r("ROG"), "N_ROGUE")
    t.check("damper feedback bad: the room is left out of the reset at once (rogue count %d -> %d)" % (n0, n1), rog is True and int(n1) == n0 + 1, (rog, n1))
    t.set(**{r("DSB"): False})
    t.wait(r("A_SEN"), 0, 0, 20, "stage: no sensor alarm")
    time.sleep(1)
    # measured airflow with a bad status: left out of the floor's total, no airflow alarm, the sensor alarm after its delay
    q0, f = t.get("Q_TOT", r("FLOW"))
    t0 = time.time()
    t.set(**{r("FSB"): True})
    time.sleep(1.0)
    q1 = float(t.one("Q_TOT"))
    t.check("measured airflow bad: left out of the floor's total (%.0f -> %.0f l/s, the room's %.0f)" % (q0, q1, f), abs((q0 - q1) - f) < 4.0, (q0, q1, f))
    t.check("no sensor alarm yet (delay 6 s)", t.one(r("A_SEN")) is False)
    px.wait("F." + r("A_SEN"), 1, 1, 15, every=0.1)
    dt = time.time() - t0
    t.check("sensor alarm %.1f s after (6.0 .. 6.6)" % dt, 5.95 <= dt <= 6.6, dt)
    t.check("and no airflow alarm from the unknown airflow", t.one(r("A_VAV")) is False)
    t.set(**{r("FSB"): False})


def t_override(t):
    """A7 and the mode override: an enumeration, shown as forced, ending by itself; the offset (FF 1)"""
    stage(t, people=0, ff=1.0)
    empty(t)
    t.set(**{r("OVR"): 7})
    time.sleep(1.5)
    ovr, mode, frc = t.get(r("OVR"), r("MODE"), r("FRC"))
    t.check("override 7 is not accepted: back to 0, mode automatic (standby), not shown as forced", ovr == 0 and mode == 2 and frc == 0, (ovr, mode, frc))
    t.set(**{r("OVR"): -1})
    time.sleep(1.5)
    t.check("override -1 is not accepted", t.one(r("OVR")) == 0)
    for m, (h, c) in ((1, (21, 24)), (3, (16, 28)), (2, (19, 26))):
        t.set(**{r("OVR"): m})
        time.sleep(1.5)
        mode, frc, sph, spc = t.get(r("MODE"), r("FRC"), r("SPH"), r("SPC"))
        t.check("override %d: mode %d, shown as forced, set values %d / %d" % (m, m, h, c), mode == m and frc == m and abs(sph - h) < 0.01 and abs(spc - c) < 0.01, (mode, frc, sph, spc))
    t.set(OVR_TIME=12.0, **{r("OVR"): 1})
    time.sleep(7)
    t.check("override with a 12 s limit: still on after 7 s", t.one(r("OVR")) == 1)
    time.sleep(8)
    ovr, mode = t.get(r("OVR"), r("MODE"))
    t.check("and ended by itself after 15 s: override 0, mode standby", ovr == 0 and mode == 2, (ovr, mode))
    px.put({"F.OVR_TIME": t.orig["F.OVR_TIME"]})
    t.set(**{r("OFS10"): 20})
    time.sleep(1.5)
    sph, spc = t.get(r("SPH"), r("SPC"))
    t.check("offset +2.0 K in standby: 21 / 28", abs(sph - 21) < 0.01 and abs(spc - 28) < 0.01, (sph, spc))
    t.set(**{r("OFS10"): 50})
    time.sleep(1.5)
    sph, spc = t.get(r("SPH"), r("SPC"))
    t.check("offset +5.0 K is limited to +3: 22 / 29", abs(sph - 22) < 0.01 and abs(spc - 29) < 0.01, (sph, spc))
    t.set(**{r("OFS10"): -10, r("OVR"): 3})
    time.sleep(1.5)
    sph, spc = t.get(r("SPH"), r("SPC"))
    t.check("no offset in unoccupied: 16 / 28", abs(sph - 16) < 0.01 and abs(spc - 28) < 0.01, (sph, spc))
    t.set(**{r("CO2_SP"): 900.0, r("CO2_LIM"): 900.0})
    time.sleep(1.5)
    t.check("CO2 limit set equal to the set value is pushed 50 ppm above it", abs(t.one(r("CO2_LIM")) - 950) < 0.01, t.one(r("CO2_LIM")))


def t_assist(t):
    """cooling assist and RH demand: each raises the airflow to the room's maximum (FF 10)"""
    stage(t, people=1, ot=35.0)
    t.set(**{r("GAIN"): 2500.0}, COND_D=60.0)
    qmax, qocc = t.get(r("QMAX"), r("QOCC"))
    t.wait(r("CV"), 99, 100, 600, "hot room (35 degC outdoor, 2.5 kW): cooling valve at 100 %")
    t.wait(r("VSP"), qmax - 0.5, qmax + 0.5, 60, "cooling assist: airflow set value at the maximum %g l/s" % qmax)
    t.check("CO2 is below its set value (the demand is not from CO2)", t.one(r("CO2")) < t.one(r("CO2_SP")), t.one(r("CO2")))
    t.set(OT=0.0, **{r("GAIN"): 0.0})
    t.wait(r("CV"), 0, 0.5, 600, "load gone: cooling valve shut")
    t.wait(r("VSP"), qocc - 0.5, qocc + 0.5, 60, "airflow back at the occupied minimum")
    t.set(T_CHW=30.0)                                # keep the condensation guard out of this part
    t.set(**{r("RHADD"): 55.0})                      # moisture as %RH at 21 degC: 76 %RH in a room at 24 degC
    t.wait(r("RH"), 70.5, 100, 400, "humid room: RH above the limit + 10 %RH")
    t.wait(r("VSP"), qmax - 0.5, qmax + 0.5, 30, "RH demand: airflow set value at the maximum")
    t.set(**{r("RHADD"): 0.0})
    t.wait(r("VSP"), qocc - 0.5, qocc + 0.5, 600, "dry again: airflow back at the occupied minimum")


def t_cond(t):
    """A8 / requirement 2.5: condensation guard: cooling valve shut with its alarm, released without a step"""
    stage(t, people=6, ot=30.0)
    t.set(**{r("GAIN"): 600.0}, COND_D=60.0)
    t.wait(r("CV"), 30, 100, 600, "room above its cooling set value, cooling valve above 30 %")
    time.sleep(1.5)
    t.check("dry room (dew point %.1f degC, chilled water %.1f degC): guard off" % tuple(t.get(r("TDEW"), "T_CHW")), t.one(r("GRD")) is False)
    t.set(**{r("RHADD"): 40.0})
    px.wait("F." + r("TDEW"), 13.01, 99, 300, every=0.2)
    t0 = time.time()
    time.sleep(3.5)
    t.check("dew point within 2 K of the chilled water: guard not yet on after 35 s of 60 s (FF 10)", t.one(r("GRD")) is False, "%.1f s" % (time.time() - t0))
    time.sleep(4.5)
    cnd, alm, cv, ilk = t.get(r("GRD"), r("A_CND"), r("CV"), r("ILK"))
    t.check("guard on after its 60 s: alarm (cooling is wanted), cooling valve shut, interlock 3 shown", cnd is True and alm is True and cv == 0 and ilk == 3, (cnd, alm, cv, ilk))
    t.hold(r("CV"), 0, 0, 60, "cooling valve stays shut for 10 min (60 s at FF 10) with the room warm")
    rt, spc = t.get(r("RT"), r("SPC"))
    t.check("the room is above its cooling set value meanwhile", rt > spc, (rt, spc))
    t.set(**{r("RHADD"): 0.0, r("RH_LIM"): 100.0})
    td = px.wait("F." + r("TDEW"), -50, 12.4, 400, every=0.3)       # the humid air is gone; the room is still warm
    t.set(FF=1.0, COND_D=5.0)                        # release in real time, to see the valve's pace
    t.say("      dry again: RH %.1f %%, dew point %.1f degC, room %.1f degC" % (t.one(r("RH")), td, t.one(r("RT"))))
    px.wait("F." + r("GRD"), 0, 0, 30, every=0.2)
    prev, worst, t0 = 0.0, 0.0, time.time()
    while time.time() - t0 < 12:
        cv = float(t.one(r("CV")))
        worst = max(worst, cv - prev)
        prev = cv
        time.sleep(0.3)
    t.check("guard off: the cooling valve opens from 0 at the loop's pace, no step above 10 %% (largest %.1f %%, now %.1f %%)" % (worst, prev), worst <= 10 and prev > 5)
    # fail-safe: no RH -> guard on, after the fault's own debounce and without the guard's 60 s on top
    t.set(FF=1.0, COND_D=60.0)
    time.sleep(1)
    t.check("stage: guard off, cooling valve open", t.one(r("GRD")) is False and t.one(r("CV")) > 0, t.get(r("GRD"), r("CV")))
    dbn = float(t.one("T_BAD_D"))
    t.set(**{r("HSB"): True})                        # the humidity sensor reports bad status
    t0 = time.time()
    time.sleep(max(0.5, dbn - 2.5))
    t.check("RH faulted for %.1f s (debounce %g s): guard not on yet" % (time.time() - t0, dbn), t.one(r("GRD")) is False)
    px.wait("F." + r("GRD"), 1, 1, 30, every=0.2)
    dt = time.time() - t0
    t.check("guard on %.1f s after the RH fault (debounce %g s + 2, not the guard's 60 s)" % (dt, dbn), dt <= dbn + 2.0)
    time.sleep(1)
    t.check("cooling valve shut", t.one(r("CV")) == 0)
    t.check("guard on because the humidity is bad: no condensation alarm on top (the sensor alarm is the one)", t.one(r("A_CND")) is False)
    t.set(**{r("HSB"): False})


def t_crowd(t):
    """requirement 2.1: three times the seats for two hours: maximum airflow throughout, CO2-high alarm, no sensor
    fault, the room stays in the aggregates (FF 20: two hours = 6 min)"""
    seats = next(x["people"] for x in CFG["rooms"] if x["name"] == ROOM)
    stage(t, people=3 * seats, ff=20.0)
    qmax, qocc = t.get(r("QMAX"), r("QOCC"))
    t.wait(r("VSP"), qmax - 0.5, qmax + 0.5, 120, "%d people: airflow set value at the maximum" % (3 * seats))
    t.wait(r("A_CO2"), 1, 1, 120, "CO2-high alarm")
    end, bad, low, n = time.time() + 360, 0, qmax, 0
    while time.time() < end:
        vsp, cb, sen, cn = t.get(r("VSP"), r("CBAD"), r("A_SEN"), "CO2_N")
        low = min(low, vsp)
        bad += (cb or sen or cn < 1)
        n += 1
        time.sleep(2)
    t.check("two hours: airflow set value never below the maximum", low >= qmax - 0.5, "lowest %.1f of %g" % (low, qmax))
    t.check("two hours: never a sensor fault, the room always in the CO2 aggregate (%d samples)" % n, bad == 0, bad)
    t.check("CO2-high alarm still on", t.one(r("A_CO2")) is True)
    t.say("CO2 at the end %.0f ppm" % t.one(r("CO2")))


def t_flat(t):
    """requirement 3: a sensor is faulted by its status or its range, never by a flat value. A frozen CO2 value in
    standby: nothing. Frozen through 8 h of occupied time (120 s here, FF 10): the warning only, airflow and
    aggregates unchanged. Status bad for 10 s (CO2, RH, temperature in turn): the fault and its safe reaction"""
    stage(t, people=0, ff=10.0)
    empty(t)                                         # the hold of the test before is over: really standby
    t.check("stage: standby", t.one(r("MODE")) == 2, t.one(r("MODE")))
    t.set(FLAT_D=120.0, SEN_ALM_D=5.0, COND_D=5.0)
    n0 = int(t.one("CO2_N"))
    t.set(**{r("CO2STK"): True})
    end, bad = time.time() + 30, 0
    while time.time() < end:
        flw, cb, sen = t.get(r("FLW"), r("CBAD"), r("A_SEN"))
        bad += (flw or cb or sen)
        time.sleep(1)
    t.check("standby, value frozen for 2.5 times the warning time: no fault, no warning", bad == 0, bad)
    t.set(**{r("PPL"): 4})
    t.wait(r("MODE"), 1, 1, 10, "people in: occupied")
    t0 = time.time()
    time.sleep(8)
    t.check("occupied, frozen for 80 s of 120 s: no warning yet", t.one(r("FLW")) is False)
    vsp0 = float(t.one(r("VSP")))
    t.wait(r("FLW"), 1, 1, 12, "frozen for the warning time of occupied time: warning")
    t.say("      %.1f s after the room became occupied" % (time.time() - t0))
    time.sleep(3)
    cb, sen, rog, cn, vsp = t.get(r("CBAD"), r("A_SEN"), r("ROG"), "CO2_N", r("VSP"))
    t.check("a warning only: no sensor fault, no alarm, not a rogue zone, still in the CO2 aggregate (%d rooms)" % n0,
            cb is False and sen is False and rog is False and cn == n0, (cb, sen, rog, cn))
    t.check("airflow set value unchanged (%.1f l/s)" % vsp0, abs(vsp - vsp0) < 0.5, vsp)
    t.set(**{r("CO2STK"): False})
    t.wait(r("FLW"), 0, 0, 20, "value moves again: the warning goes by itself")
    # status
    t.set(FF=1.0)
    qmax, qocc = t.get(r("QMAX"), r("QOCC"))
    fb = qocc + 0.5 * (qmax - qocc)
    t.set(**{r("CSB"): True})
    t.wait(r("CBAD"), 1, 1, 2, "CO2 status bad: value faulted at once")
    t.wait(r("VSP"), fb - 0.5, fb + 0.5, 5, "airflow falls back to minimum + half the span = %.1f l/s" % fb)
    t.check("the room is left out of the CO2 aggregate", t.one("CO2_N") == n0 - 1, t.one("CO2_N"))
    time.sleep(3)
    t.check("no sensor alarm 3 s after (delay 5 s)", t.one(r("A_SEN")) is False)
    t.wait(r("A_SEN"), 1, 1, 6, "sensor alarm after its delay")
    t.set(**{r("CSB"): False})
    t.wait(r("CBAD"), 0, 0, 2, "status good: fault gone")
    t.check("back in the aggregate", t.one("CO2_N") == n0, t.one("CO2_N"))
    t.set(**{r("HSB"): True})
    t.wait(r("HBAD"), 1, 1, 2, "RH status bad: value faulted at once")
    t.wait(r("GRD"), 1, 1, 10, "condensation guard on (the dew point cannot be known)")
    t.set(**{r("HSB"): False})
    t.wait(r("GRD"), 0, 0, 15, "status good: guard off after its time")
    hv0 = float(t.one(r("HV")))
    t.set(**{r("TSB"): True})
    t.wait(r("TBAD"), 1, 1, 2, "temperature status bad: value marked at once")
    time.sleep(2.5)
    t.check("no safe positions 3 s after (debounce 5 s), heating valve where it was (%.1f %%)" % hv0,
            t.one(r("TFLT")) is False and abs(t.one(r("HV")) - hv0) <= 2.0, t.one(r("HV")))
    t.wait(r("TFLT"), 1, 1, 5, "temperature fault after the debounce")
    hv, cv = t.get(r("HV"), r("CV"))
    t.check("safe positions: heating valve 30 %, cooling valve shut", abs(hv - 30.0) < 0.1 and cv == 0, (hv, cv))
    t.set(**{r("TSB"): False})
    t.wait(r("TFLT"), 0, 0, 3, "status good: fault gone")


def t_talarm(t):
    """A4: temperature alarm: held off after a mode change, then after its delay, not before; a new mode change
    holds it off again (hold-off 300 s and delay 100 s for the test, FF 10: 30 s and 10 s)"""
    stage(t, people=0, ot=30.0)
    empty(t)                                         # really standby, so that the people coming in ARE a mode change
    t.check("stage: standby", t.one(r("MODE")) == 2, t.one(r("MODE")))
    t.set(TEMP_HOLD=300.0, TEMP_ALM_D=100.0, **{r("CVM_EN"): True, r("CVM"): 0.0, r("GAIN"): 1000.0})   # 3 kW took the room past 50 degC: out of range, a sensor fault, no temperature alarm
    time.sleep(1)
    t.set(**{r("PPL"): 4})
    px.wait("F." + r("MODE"), 1, 1, 10, every=0.2)
    tm = time.time()
    spc = float(t.one(r("SPC")))
    t.wait(r("RT"), spc + 2.3, 60, 22, "cooling valve held shut, 1 kW, 30 degC outdoor: room more than 2 K above its cooling set value (%.1f)" % spc)
    td = time.time()
    time.sleep(max(0.0, tm + 26 - time.time()))
    t.check("deviation for %.0f s (delay 10 s), %.0f s after the mode change (hold-off 30 s): no alarm"
            % (time.time() - td, time.time() - tm), t.one(r("A_T")) is False and time.time() - td > 11)
    time.sleep(max(0.0, tm + 36 - time.time()))
    t.check("%.0f s after the mode change: hold-off over, delay not: no alarm yet" % (time.time() - tm), t.one(r("A_T")) is False)
    t.wait(r("A_T"), 1, 1, 12, "temperature alarm after hold-off + delay")
    t.check("the temperature is a good value meanwhile (%.1f degC)" % t.one(r("RT")), t.one(r("TBAD")) is False)
    t.say("      %.1f s after the mode change" % (time.time() - tm))
    t.set(**{r("OVR"): 2})
    t.wait(r("A_T"), 0, 0, 3, "mode forced to standby (new set values): the alarm is held off again")


def t_clock(t):
    """requirement 2.6: weekday, date and summer time from a test clock (UTC in, local out); holidays"""
    t.set(TCLK=True, TZ_H=2, DST_EU=True, SCH_OVR=0)
    cases = [  # UTC y, mo, d, h, mi -> local d, mo, h, weekday (0 = Sunday), summer time, holiday, schedule
        ((2026, 3, 29, 0, 30), (29, 3, 2, 0, False, False, False), "last Sunday of March, before the change"),
        ((2026, 3, 29, 1, 30), (29, 3, 4, 0, True, False, False), "last Sunday of March, after it (01:30 UTC = 04:30)"),
        ((2026, 10, 25, 0, 30), (25, 10, 3, 0, True, False, False), "last Sunday of October, before"),
        ((2026, 10, 25, 1, 30), (25, 10, 3, 0, False, False, False), "last Sunday of October, after (03:30 a second time)"),
        ((2026, 5, 31, 21, 30), (1, 6, 0, 1, True, False, False), "Sunday 31 May 21:30 UTC = Monday the 1st, 00:30"),
        ((2026, 6, 1, 5, 0), (1, 6, 8, 1, True, False, True), "Monday 1 June 08:00: in use"),
        ((2026, 6, 1, 15, 30), (1, 6, 18, 1, True, False, False), "Monday 18:30: closed"),
        ((2026, 6, 6, 9, 0), (6, 6, 12, 6, True, False, False), "Saturday noon: closed"),
        ((2026, 12, 31, 22, 30), (1, 1, 0, 5, False, True, False), "31 December 22:30 UTC = 1 January 00:30, Friday, holiday"),
        ((2027, 1, 1, 10, 0), (1, 1, 12, 5, False, True, False), "New Year, a Friday at noon: holiday, closed"),
        ((2026, 12, 24, 10, 0), (24, 12, 12, 4, False, True, False), "24 December, a Thursday at noon: holiday, closed"),
        ((2026, 12, 23, 10, 0), (23, 12, 12, 3, False, False, True), "23 December, Wednesday noon: in use"),
        ((2028, 2, 29, 10, 0), (29, 2, 12, 2, False, False, True), "29 February 2028, a Tuesday"),
    ]
    for (y, mo, d, h, mi), want, what in cases:
        px.put({"F.TC_Y": y, "F.TC_MO": mo, "F.TC_D": d, "F.TC_H": h, "F.TC_MI": mi})
        time.sleep(0.8)
        got = tuple(t.get("CAL_D", "CAL_MO", "CLK_H", "DOW", "DST", "HOLIDAY", "SCHED_AUTO"))
        t.check(what, got == want, "got %s" % (got,) if got != want else "")
    px.put({"F.TC_Y": 2026, "F.TC_MO": 6, "F.TC_D": 1, "F.TC_H": 5, "F.TC_MI": 0})
    time.sleep(0.8)
    t.check("schedule in automatic follows the calendar: building in use", t.one("SCHED") is True)
    px.put({"F.TC_D": 6})
    time.sleep(0.8)
    t.check("and closed on the Saturday", t.one("SCHED") is False)
    for k in ("TC_Y", "TC_MO", "TC_D", "TC_H", "TC_MI"):
        t.orig.setdefault("F." + k, {"TC_Y": 2026, "TC_MO": 12, "TC_D": 9, "TC_H": 12, "TC_MI": 0}[k])


def t_night(t):
    """A3 / requirement 2.4: outside the schedule a room in the occupied mode (forced, or by its PIR) starts AHU01;
    the floor's step chain runs 0 -> 1 -> 2 -> 3, and 4 (run-on) -> 0 when the room is left"""
    stage(t, sched=2, ff=1.0, settle=False)
    t.set(HOLDOFF=15.0, RUNON=20.0)
    empty(t)
    t.wait("FSQ", 0, 0, 30, "building closed, room empty: step 0")
    t.wait("AHU_RUN", 0, 0, 240, "AHU01's supply fan has stopped")
    t.set(**{r("OVR"): 1})
    t.wait("FSQ", 1, 1, 5, "room forced to occupied: step 1, AHU01 requested")
    t.wait("AFTER_H", 1, 1, 2, "'after hours' shown (within 2 s of step 1)")
    t.wait("M.BLDG_SCHED", 1, 1, 2, "AHU01 has the request (the other program, one port later; within 2 s)")
    t.check("airflow alarm held off, pressure reset frozen", t.one("VAV_INH") is True and t.one("RST_ACT") is False)
    t.wait("FSQ", 2, 2, 240, "supply fan proven: step 2, hold-off")
    t.wait("FSQ", 3, 3, 30, "hold-off over: step 3, in operation")
    t.wait(r("FLOW"), 5, 1000, 60, "the room gets air")
    t.set(**{r("OVR"): 0})
    t.wait("FSQ", 4, 4, 5, "override released, room empty: step 4, run-on")
    t.check("AHU01 keeps its request during the run-on", t.one("M.BLDG_SCHED") is True)
    t0 = time.time()
    px.wait("F.FSQ", 0, 0, 60, every=0.3)
    dt = time.time() - t0
    t.check("step 0 after the 20 s run-on (18..24 s)", 18 <= dt <= 24, "%.1f s" % dt)
    t.wait("M.BLDG_SCHED", 0, 0, 5, "request to AHU01 gone")
    t.set(**{r("PPL"): 1})
    t.wait("FSQ", 1, 1, 5, "a person at night (PIR): AHU01 requested again")
    t.set(**{r("PPL"): 0})
    empty(t)
    t.wait("FSQ", 0, 0, 5, "left before the fan ran: back to step 0")


def t_reset(t):
    """A5: duct pressure reset: steps of at most 4 Pa, down on an empty floor, up with full rooms, frozen while
    AHU01 is stopped and during the hold-off (one step every 6 s for the test instead of 120 s)"""
    for n in ROOMS_ON:
        stage(t, room=n, ff=10.0, settle=False)
    stage(t)
    for n in ROOMS_ON:
        empty(t, n)
    t.set(RST_T=6.0, RST_EN=True, MON_RST=True)
    time.sleep(1)
    px.put({"F.P_RST": 80.0})
    t.wait("DMP_REQ", 0, 69.9, 60, "empty floor: most open damper below 70 %")
    seen = []
    t0 = time.time()
    while time.time() - t0 < 40:
        seen.append(float(t.one("P_RST")))
        time.sleep(0.5)
    steps = sorted({round(a - b, 2) for a, b in zip(seen, seen[1:]) if abs(a - b) > 0.01})
    t.check("pressure set value trims down in steps of 2 Pa", steps == [2.0], "steps seen %s, %.0f -> %.0f Pa" % (steps, seen[0], seen[-1]))
    t.wait("P_RST", 50, 50, 120, "down to the lower limit 50 Pa and no further")
    t.wait("M.SP_PE1_ACT", 49.9, 50.1, 5, "AHU01 uses it as its duct pressure set value")
    t.wait("P_DUCT", 45, 55, 120, "and the duct pressure follows")
    for n in ROOMS_ON:                               # every room full: the boxes ask for their maximum
        seats = next(x["people"] for x in CFG["rooms"] if x["name"] == n)
        px.put({"F." + r("PPL", n): 3 * seats})
    t.wait("DMP_REQ", 90.1, 100, 300, "full rooms at 50 Pa: most open damper above 90 %")
    p0 = float(t.one("P_RST"))
    t.wait("P_RST", p0 + 3.9, 150, 30, "the set value steps up")
    t.wait("DMP_REQ", 70, 90, 400, "until the most open damper is back inside 70..90 %")
    p1 = float(t.one("P_RST"))
    t.hold("P_RST", p1 - 0.01, p1 + 4.01, 20, "and holds there (%.0f Pa)" % p1)
    t.check("largest step the controller saw: not above 4 Pa", 0 < t.one("RST_MAXSTEP") <= 4.0, t.one("RST_MAXSTEP"))
    # freeze
    p1 = float(t.one("P_RST"))
    for n in ROOMS_ON:                               # empty first: a room in use past closing time starts the run-on
        empty(t, n)
    t.wait("N_REQ", 0, 0, 30, "rooms empty: no room asks for air")
    t.set(SCH_OVR=2)
    t.wait("AHU_RUN", 0, 0, 300, "building closed: AHU01 stopped")
    t.hold("P_RST", p1 - 0.01, p1 + 0.01, 25, "stopped: the set value is frozen at %.0f Pa (4 step times)" % p1)
    t.check("reset shown as not active", t.one("RST_ACT") is False)
    t.set(SCH_OVR=1, HOLDOFF=40.0)
    t.wait("FSQ", 2, 2, 240, "started again: hold-off")
    t.hold("P_RST", p1 - 0.01, p1 + 0.01, 25, "hold-off: still frozen")
    t.wait("FSQ", 3, 3, 60, "in operation")
    t.wait("P_RST", 0, p1 - 1.9, 30, "released: it steps again")


def t_rogue(t):
    """A5: a rogue zone (damper fully open with an airflow alarm for a long time) does not drive the reset; a
    room in sensor fault neither; with no room left the reset holds (delays 30 s instead of 5 and 30 min, FF 1)"""
    for n in ROOMS_ON:
        stage(t, room=n, ff=1.0, settle=False)
    stage(t, people=2, ff=1.0)
    t.set(RST_T=6.0, RST_EN=True, VAV_ALM_D=30.0, ROGUE_D=30.0)
    px.put({"F.P_RST": 80.0})
    rog0 = int(t.one("N_ROGUE"))                     # a room on an external value without a feed is one already
    t.set(**{r("VFAIL"): True})
    t0 = time.time()
    t.wait(r("DMP"), 99, 100, 10, "blocked branch: the damper drives fully open")
    time.sleep(22)
    t.check("no airflow alarm %.0f s after (delay 30 s)" % (time.time() - t0), t.one(r("A_VAV")) is False)
    t.wait(r("A_VAV"), 1, 1, 25, "airflow alarm after its delay (it starts when the airflow has fallen 20 % below its set value)")
    ta = time.time()
    time.sleep(22)
    t.check("not yet a rogue zone %.0f s after the alarm (30 s)" % (time.time() - ta), t.one(r("ROG")) is False)
    t.check("meanwhile it drives the reset: most open damper 100 %", t.one("DMP_REQ") >= 99)
    t.wait(r("ROG"), 1, 1, 14, "rogue zone after its time")
    others = [n for n in ROOMS_ON if n != ROOM and not t.one(r("ROG", n))]
    want = max([float(t.one(r("DMP", n))) for n in others] or [0.0])
    time.sleep(1)
    t.check("left out: the reset now looks at the other rooms' most open damper (%.0f %%)" % want, abs(t.one("DMP_REQ") - want) < 3, t.one("DMP_REQ"))
    t.check("the floor counts it: rogue zones %d" % (rog0 + 1), t.one("N_ROGUE") == rog0 + 1, t.one("N_ROGUE"))
    if not others:
        p = float(t.one("P_RST"))
        t.hold("P_RST", p - 0.01, p + 0.01, 20, "no room left that counts: the set value holds (does not trim down)")
    t.set(**{r("VFAIL"): False})
    t.wait(r("ROG"), 0, 0, 60, "branch free again: alarm and rogue mark go")
    t.set(SEN_ALM_D=5.0, **{r("TBRK"): True})
    t.wait(r("ROG"), 1, 1, 15, "a room in sensor fault is left out as well")
    t.set(**{r("TBRK"): False})
    t.wait(r("ROG"), 0, 0, 15, "and counts again when the sensor is back")


# ------------------------------------------------------------------------------------------------ the floor
def good(vals, flags):
    return [v for v, b in zip(vals, flags) if not b]


def agg_check(t, what):
    """the floor's average, lowest and highest against the rooms' own values, read in one request"""
    names = []
    for n in ROOMS_ON:
        names += [r(s, n) for s in ("RT", "CO2", "RH", "TBAD", "CBAD", "HBAD")]
    names += ["%s_%s" % (q, s) for q in ("T", "CO2", "RH") for s in ("AVG", "MIN", "MAX", "N")]
    d = dict(zip(names, t.get(*names)))
    for q, v, b, tol in (("T", "RT", "TBAD", 0.1), ("CO2", "CO2", "CBAD", 6.0), ("RH", "RH", "HBAD", 0.6)):
        vals = good([d[r(v, n)] for n in ROOMS_ON], [d[r(b, n)] for n in ROOMS_ON])
        if not vals:
            t.check("%s: %s: no good room, count 0" % (what, q), d[q + "_N"] == 0)
            continue
        want = (sum(vals) / len(vals), min(vals), max(vals), len(vals))
        got = (d[q + "_AVG"], d[q + "_MIN"], d[q + "_MAX"], d[q + "_N"])
        t.check("%s: %s avg / low / high / rooms = %.2f / %.2f / %.2f / %d" % ((what, q) + want),
                all(abs(a - b) <= tol for a, b in zip(want[:3], got[:3])) and got[3] == want[3], "floor: %.2f / %.2f / %.2f / %d" % got)
    return d


def t_floor(t):
    """floor: two rooms occupied -> only they respond, the aggregates follow; B3: aggregates asserted, with all
    rooms good and with one faulted (left out, count one lower)"""
    for n in ROOMS_ON:
        stage(t, room=n, settle=False)
    stage(t)
    for n in ROOMS_ON:
        empty(t, n)
    a, b = ROOMS_ON[0], ROOMS_ON[-3]
    t.wait("N_OCC", 0, 0, 20, "all rooms empty: occupied rooms 0")
    stby = sum(float(v) for v in t.get(*[r("QSTBY", n) for n in ROOMS_ON]))
    t.wait("QSP_TOT", stby - 1, stby + 1, 400, "every room at its standby airflow (what the test before left in the air is gone): %.0f l/s" % stby)
    q0 = float(t.one("QSP_TOT"))
    t.set(**{r("PPL", a): 12, r("PPL", b): 3})
    t.wait("N_OCC", 2, 2, 10, "%s 12 people, %s 3: occupied rooms 2" % (a, b))
    modes = dict(zip(ROOMS_ON, t.get(*[r("MODE", n) for n in ROOMS_ON])))
    t.check("only those two are in the occupied mode, the others in standby", all((m == 1) == (n in (a, b)) for n, m in modes.items()), modes)
    want = q0 + sum(float(t.one(r("QOCC", n))) - float(t.one(r("QSTBY", n))) for n in (a, b))
    t.wait("QSP_TOT", want - 1, want + 200, 20, "total airflow set value rises by the two rooms' share (%.0f -> at least %.0f l/s)" % (q0, want))
    time.sleep(30)
    tot = sum(float(v) for v in t.get(*[r("FLOW", n) for n in ROOMS_ON]))
    t.check("floor's measured airflow = sum of the rooms (%.1f l/s)" % tot, abs(t.one("Q_TOT") - tot) < 3, t.one("Q_TOT"))
    t.check("AHU01's model gets that airflow", abs(t.one("M.Q_FLOOR") - t.one("Q_TOT")) < 3, t.one("M.Q_FLOOR"))
    agg_check(t, "all rooms good")
    c = ROOMS_ON[1]
    n0 = int(t.one("T_N"))                           # a room on an external value without a feed is already out
    t.set(**{r("TBRK", c): True})
    time.sleep(1.5)
    d = agg_check(t, "%s reads -40 degC" % c)
    t.check("temperature counts %d of %d rooms (one fewer than before), lowest is not -40" % (n0 - 1, len(ROOMS_ON)), d["T_N"] == n0 - 1 and d["T_MIN"] > 0, (d["T_N"], d["T_MIN"]))
    t.set(**{r("TBRK", c): False})
    time.sleep(1.5)
    t.check("back in the aggregate", t.one("T_N") == n0, t.one("T_N"))
    ext = [x["name"] for x in CFG["rooms"] if "ext:" in str(x.get("bindings", {}).get("T", "")) and x["name"] in ROOMS_ON]
    for n in ext:
        feed = next(x for x in CFG["rooms"] if x["name"] == n)["bindings"]["T"][4:]
        beat = int(t.one(feed + "_N"))
        px.put({"F." + feed: 22.3, "F." + feed + "_N": (beat + 1) % 30000})
        time.sleep(1)
        t.check("%s: its temperature is the external value %s (22.3 written)" % (n, feed), abs(t.one(r("RT", n)) - 22.3) < 0.01 and t.one(r("TBAD", n)) is False, t.one(r("RT", n)))


def t_schedule(t):
    """floor: schedule closed -> every room unoccupied and AHU01 stops; open again -> standby and it runs"""
    for n in ROOMS_ON:
        stage(t, room=n, ff=1.0, settle=False)
    stage(t, ff=1.0)
    for n in ROOMS_ON:
        empty(t, n)
    t.set(SCH_OVR=2)
    time.sleep(2)
    modes = t.get(*[r("MODE", n) for n in ROOMS_ON])
    t.check("schedule closed: all %d rooms unoccupied" % len(ROOMS_ON), all(m == 3 for m in modes), modes)
    t.wait("M.BLDG_SCHED", 0, 0, 5, "AHU01 loses its request")
    t.wait("AHU_RUN", 0, 0, 300, "and its supply fan stops")
    t.wait("M.UNIT_ST", 0, 0, 120, "AHU01 stopped")
    t.set(SCH_OVR=1)
    time.sleep(2)
    modes = t.get(*[r("MODE", n) for n in ROOMS_ON])
    t.check("in use again: all rooms standby", all(m == 2 for m in modes), modes)
    t.wait("AHU_RUN", 1, 1, 300, "AHU01 runs again")
    t.wait("FSQ", 3, 3, 60, "floor in operation")


def t_supply(t):
    """floor: a lower supply air temperature from AHU01 is seen by the rooms: three rooms' heating valves answer"""
    three = ROOMS_ON[:3]
    for n in ROOMS_ON:
        stage(t, room=n, settle=False)
    stage(t)
    for n in three:
        t.set(**{r("PPL", n): 4})
    time.sleep(90)
    t.set(FF=5.0)
    time.sleep(40)
    ts0 = float(t.one("T_SUP"))
    hv0 = [float(v) for v in t.get(*[r("HV", n) for n in three])]
    t.say("supply air %.1f degC, heating valves %s" % (ts0, ", ".join("%.1f" % v for v in hv0)))
    t.set(**{"M.SP_Y1": float(t.one("M.SP_Y1")) - 4.0, "M.SP_Y2": float(t.one("M.SP_Y2")) - 4.0})
    t.wait("T_SUP", 0, ts0 - 2.5, 600, "AHU01's supply set value curve 4 K lower: the rooms' supply air falls by more than 2.5 K")
    time.sleep(120)
    hv1 = [float(v) for v in t.get(*[r("HV", n) for n in three])]
    for n, a, b in zip(three, hv0, hv1):
        t.check("%s: heating valve opens further (%.1f -> %.1f %%)" % (n, a, b), b > a + 2)
    rts = [float(v) for v in t.get(*[r("RT", n) for n in three])]
    t.check("the three rooms hold their set value (20.5..21.6)", all(20.5 <= v <= 21.6 for v in rts), rts)


def t_keep(t):
    """requirement 2.9: sets.py saves the operators' set values and puts them back (as around a deploy)"""
    import subprocess
    a, b = ROOMS_ON[0], ROOMS_ON[-1]
    t.set(**{r("CO2_SP", a): 750.0, r("H_OCC", b): 22.0}, T_CHW=14.0, SEN_ALM_D=90.0)
    f = os.path.join(HERE, "results", "sets-test.json")
    subprocess.check_call([sys.executable, os.path.join(HERE, "sets.py"), "save", f])
    px.put({"F." + r("CO2_SP", a): 800.0, "F." + r("H_OCC", b): 21.0, "F.T_CHW": 15.0, "F.SEN_ALM_D": 60.0})
    subprocess.check_call([sys.executable, os.path.join(HERE, "sets.py"), "restore", f])
    time.sleep(1)
    t.check("two changed set values come back from the saved file", abs(t.one(r("CO2_SP", a)) - 750) < 0.01 and abs(t.one(r("H_OCC", b)) - 22) < 0.01)
    t.check("two floor values (chilled water temperature, sensor alarm delay) come back too", abs(t.one("T_CHW") - 14) < 0.01 and abs(t.one("SEN_ALM_D") - 90) < 0.01, t.get("T_CHW", "SEN_ALM_D"))


ROOM_TESTS = [("cycle", t_cycle), ("1-unocc", t_unocc), ("2-occ", t_occ), ("3-co2", t_co2), ("4-seq", t_seq),
              ("5-standby", t_standby), ("6-alarms", t_alarms), ("spike", t_spike), ("interlock", t_interlock), ("ilkmark", t_ilkmark),
              ("override", t_override), ("assist", t_assist), ("cond", t_cond), ("crowd", t_crowd), ("flat", t_flat), ("talarm", t_talarm), ("clock", t_clock),
              ("night", t_night), ("reset", t_reset), ("rogue", t_rogue), ("delays", t_delays), ("links", t_links)]
FLOOR_TESTS = [("floor", t_floor), ("schedule", t_schedule), ("supply", t_supply), ("keep", t_keep),
               ("floor-reset", t_reset), ("floor-rogue", t_rogue), ("floor-night", t_night)]
ROOMS_ON = []


def main():
    global ROOMS_ON
    if len(sys.argv) < 2 or sys.argv[1] == "list":
        print("room:", " ".join(n for n, _ in ROOM_TESTS), "\nfloor:", " ".join(n for n, _ in FLOOR_TESTS))
        return
    tests = ROOM_TESTS if sys.argv[1] == "room" else FLOOR_TESTS
    pick = sys.argv[2:]
    n_rooms = int(px.read("F.N_ROOMS")["F.N_ROOMS"])
    ROOMS_ON = ROOMS if n_rooms == len(ROOMS) else [ROOM]
    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    failed = []
    for name, fn in tests:
        if pick and name not in pick:
            continue
        t = T(name)
        t.say("=== %s (%s, %d room(s) on the controller): %s" % (name, ROOM, n_rooms, " ".join(fn.__doc__.split())))
        try:
            fn(t)
        except Exception as e:
            t.check("test ran to its end", False, "%s: %s" % (type(e).__name__, e))
        finally:
            try:
                t.restore()
            except Exception as e:
                t.check("restore", False, e)
        t.say("=== %s: %s" % (name, "PASSED" if t.ok else "FAILED"))
        open(os.path.join(HERE, "results", "%s%s.txt" % (name, "" if sys.argv[1] == "room" or name.startswith("floor") else "")), "w").write("\n".join(t.lines) + "\n")
        if not t.ok:
            failed.append(name)
    print("failed: %s" % ", ".join(failed) if failed else "all passed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
