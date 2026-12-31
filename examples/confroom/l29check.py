#!/usr/bin/env python3
"""One temperature sample far off but INSIDE the sensor range (0..50 degC), side by side with a plain PI.

The room block (src/FB_ROOM) on its plant model (src/FB_ROOM_SIM) in stsim, at the controller's own cycle (TS 0.1 s,
time lapse 1). Beside it a second copy of the same plant model driven by the plain law written here in Python: P + I
on the same KP / TI, the integral integrates unless the output is at the limit P pushes towards (conditional
integration), only the output limited, no tracking, no rate limit, no sequence. Both see the same sample: one call
+10 K and +3 K at low load (heating valve about 10 %) and at half load (about 50 %), one call -10 K in cooling (about
50 %). The cost is the heating (cooling) valve of the block below the plain PI's afterwards: the largest deficit and
the mean over 34 min, and the room temperature against the plain PI's. Also: the start after a restart (both from 0,
block with its rate limit) and after a mode change (occupied -> standby -> occupied: set value steps).

    python3 l29check.py            (about a minute per case)"""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "pumpstn", "offline"))
import stsim                                         # noqa: E402

TS = 0.1
KP, TI = 20.0, 300.0
fails = []


def check(label, ok, value):
    print("%-4s %s %s" % ("ok" if ok else "FAIL", label, value), flush=True)
    if not ok:
        fails.append(label)


def alone(*names):
    d = tempfile.mkdtemp(prefix="l29-")
    for n in names:
        shutil.copytree(os.path.join(HERE, "src", n), os.path.join(d, n))
    return d


SRC = alone("FB_ROOM", "FB_ROOM_SIM")


class Plain:
    def __init__(self, i0=0.0):
        self.i = i0

    def run(self, e):
        p = KP * e
        u = p + self.i
        if not ((u >= 100.0 and p > 0.0) or (u <= 0.0 and p < 0.0)):
            self.i += KP * e * TS / TI
        return min(100.0, max(0.0, p + self.i))


def sim(ot, gain, people):
    m = stsim.load(SRC, "FB_ROOM_SIM")
    m.set(T_SUP=18.0, P_DUCT=80.0, P_REF=80.0, OT=ot, AREA=24.0, Q_MAX=100.0, PEOPLE=people, GAIN_W=gain, TS=TS)
    return m


def room():
    r = stsim.load(SRC, "FB_ROOM")
    r.set(SCHED=True, KP=KP, TI=TI, VLV_RATE=2.0, T_CHW=15.0, DEW_MARGIN=2.0, T_BAD_D=5.0, PIR_HOLD=900.0,
          H_OCC=21.0, C_OCC=24.0, H_STBY=19.0, C_STBY=26.0, H_UNOCC=16.0, C_UNOCC=28.0, CO2_SP=800.0,
          CO2_LIM=1000.0, RH_LIM=70.0, Q_MAX=100.0, Q_OCC=40.0, Q_STBY=20.0, Q_UNOCC=0.0, TS=TS)
    return r


class Pair:
    """block + model, plain PI + model; the same disturbance on both"""
    def __init__(self, ot, gain, people, cool=False):
        self.mb, self.mp, self.r = sim(ot, gain, people), sim(ot, gain, people), room()
        self.pi, self.cool = Plain(), cool
        self.hv = self.cv = self.up = 0.0

    def step(self, dt=0.0, mode_ovr=0):
        mb, mp, r = self.mb, self.mp, self.r
        mb.set(HV=self.hv, CV=self.cv, VAV_SP=r.v("VAV_SP"))
        mb.run()
        r.set(RT=mb.v("RT") + dt, RH=mb.v("RH"), CO2=mb.v("CO2"), PIR=mb.v("PIR"), FLOW=mb.v("FLOW"),
              DAMPER=mb.v("DAMPER"), MODE_OVR=mode_ovr)
        r.run()
        self.hv, self.cv = r.v("HV"), r.v("CV")
        sp = r.v("SP_C") if self.cool else r.v("SP_H")
        mp.set(**({"HV": 0.0, "CV": self.up} if self.cool else {"HV": self.up, "CV": 0.0}), VAV_SP=r.v("VAV_SP"))
        mp.run()
        t = mp.v("RT") + dt
        self.up = self.pi.run((t - sp) if self.cool else (sp - t))

    def blk(self):
        return self.cv if self.cool else self.hv

    def settle(self, s):
        for _ in range(int(s / TS)):
            self.step()


def spike(label, ot, gain, people, dt, cool=False, want=(5.0, 15.0), hold=TS):
    p = Pair(ot, gain, people, cool)
    p.settle(7200.0)
    b0, u0 = p.blk(), p.up
    print("     %s: settled, block valve %.1f %%, plain PI %.1f %%, room %.2f / %.2f degC" % (
        label, b0, u0, p.mb.v("RT"), p.mp.v("RT")), flush=True)
    if not (want[0] <= u0 <= want[1]):
        check("%s: load as meant (%g..%g %%)" % (label, want[0], want[1]), False, round(u0, 1))
        return
    for _ in range(max(1, int(round(hold / TS)))):    # the wrong value: one call, or held (a bus value read
        p.step(dt)                                      # every 2 s holds a bad read for 2 s)
    worst = late = mean = tw = 0.0
    back = None
    n = int(34 * 60 / TS)
    for k in range(n):
        p.step()
        d = p.up - p.blk()
        worst = max(worst, d)
        if k * TS >= 60.0:
            late = max(late, d)
        if back is None and abs(d) <= 0.5 and k * TS >= 1.0:
            back = k * TS
        elif abs(d) > 0.5:
            back = None
        mean += d / n
        tw = max(tw, abs(p.mb.v("RT") - p.mp.v("RT")))
    rel = 100.0 * late / max(u0, 1.0)           # small load: against 1 %, the smallest load that counts
    what = "one call" if hold <= TS else "held %g s" % hold
    check("%s, %s %+g K: block below the plain PI at most %.2f %% points in the first 60 s (its rate limit "
          "2 %%/s), %.2f after 60 s (%.0f %% of its %.1f), within 0.5 again %s s after the value, mean over 34 min "
          "%.3f, rooms apart at most %.3f K" % (label, what, dt, worst, late, rel, u0,
                                                 "%.0f" % back if back is not None else "never", mean, tw),
          rel < 10.0, round(late, 3))


def start(label, ot, gain, people):
    """restart: both from 0 (the block's integral and valve 0, the plain PI's integral 0); then a mode change"""
    p = Pair(ot, gain, people)
    p.mb.set(RT=19.0)
    p.mp.set(RT=19.0)
    worst = 0.0
    tb = tp = None
    for k in range(int(1800 / TS)):
        p.step()
        worst = max(worst, p.up - p.blk())
        if tb is None and p.mb.v("RT") >= 20.9:
            tb = k * TS
        if tp is None and p.mp.v("RT") >= 20.9:
            tp = k * TS
    check("%s, restart (both from 0, room 19 degC, set value 21): block valve below the plain PI at most %.1f %% points "
          "(its rate limit 2 %%/s); room at 20.9 degC after %s s (block) / %s s (plain)" % (label, worst, tb, tp),
          tb is not None and tp is not None and tb <= tp + 120.0, (tb, tp))
    # mode change: forced standby for 20 min (set value 19), back to occupied (21)
    for k in range(int(1200 / TS)):
        p.step(mode_ovr=2)
    worst = 0.0
    tb = tp = None
    for k in range(int(1800 / TS)):
        p.step(mode_ovr=1)
        worst = max(worst, p.up - p.blk())
        if tb is None and p.mb.v("RT") >= 20.9:
            tb = k * TS
        if tp is None and p.mp.v("RT") >= 20.9:
            tp = k * TS
    check("%s, mode change standby -> occupied (19 -> 21 degC): block valve below the plain PI at most %.1f %% points; "
          "room at 20.9 degC after %s s (block) / %s s (plain)" % (label, worst, tb, tp),
          tb is not None and tp is not None and tb <= tp + 120.0, (tb, tp))


class One:
    """the block alone on its model, inputs settable per step"""
    def __init__(self, ot, gain, people):
        self.m, self.r = sim(ot, gain, people), room()
        self.hv = self.cv = 0.0
        self.t = 0.0
        self.both = 0.0                          # s with both valves open (must stay 0)

    def step(self, **kv):
        m, r = self.m, self.r
        m.set(HV=self.hv, CV=self.cv, VAV_SP=r.v("VAV_SP"))
        m.run()
        r.set(RT=m.v("RT"), RH=m.v("RH"), CO2=m.v("CO2"), PIR=m.v("PIR"), FLOW=m.v("FLOW"), DAMPER=m.v("DAMPER"),
              **kv)
        r.run()
        self.hv, self.cv = r.v("HV"), r.v("CV")
        if self.hv > 0.5 and self.cv > 0.5:
            self.both += TS
        self.t += TS

    def until(self, cond, smax, **kv):
        """steps until cond(); the time it took, or None"""
        t0 = self.t
        while self.t - t0 < smax:
            self.step(**kv)
            if cond():
                return round(self.t - t0, 1)
        return None


def wait_cases():
    """what the change-over wait must not break"""
    # heating -> cooling -> heating: a heat gain of 1500 W comes and goes (low load heating at 12 degC outdoor)
    o = One(12.0, 0.0, 2)
    o.until(lambda: False, 7200)
    hv0 = o.hv
    o.m.set(GAIN_W=1500.0)
    t_shut = o.until(lambda: o.hv <= 0.5, 3600)
    t_open = o.until(lambda: o.cv > 0.5, 3600)
    check("change-over heating -> cooling (heat gain 1500 W, heating %.1f %%): heating shut after %s s, cooling open "
          "%s s after that (wait %g s: no sooner, and not much later)" % (hv0, t_shut, t_open, 120.0),
          t_shut is not None and t_open is not None and 119.0 <= t_open <= 125.0, t_open)
    o.until(lambda: False, 1800)
    o.m.set(GAIN_W=0.0)
    t_shut = o.until(lambda: o.cv <= 0.5, 3600)
    t_open = o.until(lambda: o.hv > 0.5, 3600)
    check("change-over cooling -> heating (gain gone): cooling shut after %s s, heating open %s s after that"
          % (t_shut, t_open), t_shut is not None and t_open is not None and 119.0 <= t_open <= 125.0, t_open)
    check("never both valves open over both change-overs", o.both == 0.0, o.both)
    # sensor fault in cooling: safe positions at once, the wait does not hold them; after it each loop goes on
    o = One(30.0, 400.0, 6)
    o.until(lambda: False, 7200)
    cv0 = o.cv
    t = o.until(lambda: o.cv <= 0.0 and o.hv >= 29.9, 60, RT_BAD=True)
    check("sensor fault in cooling (cooling %.1f %%): cooling 0 and heating at its fault position 30 %% after %s s "
          "(debounce 5 s), the wait holds neither" % (cv0, t), t is not None and t <= 5.5, t)
    o.until(lambda: False, 60, RT_BAD=True)
    t_h = o.until(lambda: o.hv <= 0.5, 60, RT_BAD=False)
    t_c = o.until(lambda: o.cv > 0.5, 600)
    check("sensor good again (room warm): heating valve (open at 30 %%) back to its loop at once, shut after %s s; "
          "cooling open %s s after that (the wait)" % (t_h, t_c),
          t_h is not None and t_h <= 16.0 and t_c is not None and t_c <= 125.0, (t_h, t_c))
    # manual cooling 40 % in a room that is too cold (TIA's trap): when the hand goes, the cooling valve goes back to
    # its loop at once and shuts; heating opens after the wait
    o = One(5.0, 0.0, 2)
    o.until(lambda: False, 7200)
    hv0 = o.hv
    o.until(lambda: False, 600, CV_MAN_EN=True, CV_MAN=40.0)
    cvm, hvm = o.cv, o.hv
    t_c = o.until(lambda: o.cv <= 0.5, 120, CV_MAN_EN=False)
    t_h = o.until(lambda: o.hv > 0.5, 600)
    check("manual cooling 40 %% for 10 min in a cold room (heating %.1f %% before; under the hand cooling %.0f %%, "
          "heating %.1f %%): hand off, cooling shut after %s s (from 40 %% at 2 %%/s: 20 s), heating open %s s after "
          "that" % (hv0, cvm, hvm, t_c, t_h), t_c is not None and t_c <= 21.0 and t_h is not None and t_h <= 125.0,
          (t_c, t_h))
    # the same with the heating shut when the hand comes (room in the band, no load): the hand cools the room below
    # the heating set value, heating waits (the open cooling valve keeps it off); hand off: cooling back to its loop
    # and shut at once, NOT held open by a wait; heating after the wait
    o = One(15.0, 0.0, 2)
    o.until(lambda: False, 7200)
    hv0, rt0 = o.hv, o.m.v("RT")
    o.until(lambda: False, 900, CV_MAN_EN=True, CV_MAN=40.0)
    cvm, hvm, rtm = o.cv, o.hv, o.m.v("RT")
    t_c = o.until(lambda: o.cv <= 0.5, 120, CV_MAN_EN=False)
    t_h = o.until(lambda: o.hv > 0.5, 600)
    check("manual cooling 40 %% for 15 min, heating shut (%.1f %%, room %.2f degC): under the hand cooling %.0f %%, "
          "heating %.1f %%, room %.2f degC; hand off: cooling shut after %s s, heating open %s s after that (the wait)"
          % (hv0, rt0, cvm, hvm, rtm, t_c, t_h),
          cvm >= 39.9 and hvm <= 0.0 and t_c is not None and t_c <= 0.2 and t_h is not None and 119.0 <= t_h <= 125.0,
          (t_c, t_h))
    # manual heating: the hand opens the valve at once, the wait does not apply to a hand
    o = One(30.0, 400.0, 6)
    o.until(lambda: False, 7200)
    t = o.until(lambda: o.hv >= 49.9, 10, HV_MAN_EN=True, HV_MAN=50.0)
    check("manual heating 50 %% while cooling runs: heating at 50 %% after %s s (the hand, no wait), cooling shut "
          "(%.1f %%)" % (t, o.cv), t is not None and t <= 0.2 and o.cv <= 0.0, t)
    # restart: both valves shut, no wait
    o = One(0.0, 0.0, 2)
    t = o.until(lambda: o.hv > 0.5, 60)
    check("restart (cold room, both valves shut): heating opens after %s s, no wait" % t, t is not None and t <= 2.0, t)


def main():
    names = sys.argv[1:]
    loads = [("low load", 12.0, 0.0, 2, False, (5.0, 15.0)), ("small load", 14.6, 0.0, 2, False, (0.5, 3.0)),
             ("half load", 0.0, 0.0, 2, False, (35.0, 65.0)), ("cooling half load", 30.0, 400.0, 6, True, (35.0, 65.0))]
    for lab, ot, g, n, cool, want in loads:
        for dt in ((-10.0, -3.0) if cool else (10.0, 3.0)):
            for hold in (TS, 2.0, 5.0, 10.0):
                if not names or "S" in names:
                    spike(lab, ot, g, n, dt, cool, want, hold)
    if not names or "W" in names:
        wait_cases()
    if not names or "R" in names:
        start("half load", 0.0, 0.0, 2)
    print("%d failed" % len(fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
