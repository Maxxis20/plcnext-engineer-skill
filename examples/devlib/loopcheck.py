#!/usr/bin/env python3
"""Offline check of the demo loop, NOT the controller: a Python port of LibPid (Auto, tracking, bumpless entry,
conditional integration), the plant model FB_TANK and a reduced P01 / XV01 / LT01 (filter, HH with delay and
hysteresis). Tells whether the brief's tuning (Kp 2, Ti 120 s) meets D1 (empty tank, plant run: level 50 +-2 %
within 15 min, never above 60 %) and how D2 runs (LIC01 Man 0 %: HH stops P01, back in Auto it restarts below 89 %).
The real proof is tests.py against the controller.

    python3 loopcheck.py"""
import math

TS = 0.1


class Pid:
    def __init__(s, kp=2.0, ti=120.0, sp=50.0, lo=0.0, hi=100.0):
        s.kp, s.ti, s.sp, s.lo, s.hi = kp, ti, sp, lo, hi
        s.i, s.out, s.was = 0.0, 0.0, False
        s.mode, s.opout = 2, 0.0

    def step(s, pv, trk, trkval=0.0):
        e = pv - s.sp                       # direct, span 100
        if trk:
            u, inpid = trkval, False
        elif s.mode == 1:
            u, inpid = s.opout, False
        else:
            inpid = True
            if not s.was:
                s.i = s.out - s.kp * e
            elif not ((s.out >= s.hi and e > 0) or (s.out <= s.lo and e < 0)):
                s.i += s.kp * TS / s.ti * e
            u = min(s.hi, max(s.lo, s.kp * e + s.i))
        s.was, s.out = inpid, u
        return u


def run(minutes, events=(), h0=0.0):
    pid = Pid()
    h, xv, fcv, pt, prun, cmd = h0, 0.0, 0.0, 0.0, False, False
    pvf = h0 / 2.0 * 100.0
    hh, thh = False, 0.0
    log = []
    ev = dict(events)
    for n in range(int(minutes * 60 / TS)):
        t = n * TS
        if round(t, 1) in ev:
            ev[round(t, 1)](pid)
        # LT01: 4..20 mA, filter 2 s, HH 90 % with 2 s delay, 1 % hysteresis
        pv_raw = h / 2.0 * 100.0
        pvf += (pv_raw - pvf) * (1.0 - math.exp(-TS / 2.0))   # as LibAnalog: exact first order
        if hh:
            hh = pvf >= 89.0
        elif pvf > 90.0:
            thh += TS
            hh = thh >= 2.0 - 1e-3
        else:
            thh = 0.0
        # P01 Auto: on while run and not HH; XV01 Auto open; LIC01 tracks 0 until XV01 open
        new = not hh
        if new != cmd:
            cmd, pt = new, 0.0
        pt += TS
        if pt >= 1.0:
            prun = cmd
        xv = min(100.0, xv + 100.0 / 8.0 * TS)
        opened = xv > 95.0
        out = pid.step(pvf, not opened)
        fcv += max(-1.0, min(1.0, out - fcv))      # 10 %/s
        qin = 4.0 if prun else 0.0
        qout = 8.0 * fcv / 100.0 * xv / 100.0 * math.sqrt(max(h, 0.0) / 2.0)
        h = min(2.0, max(0.0, h + (qin - qout) / 1000.0 / 0.5 * TS))
        log.append((t, pvf, out, prun, hh))
    return log


def d1():
    log = run(20)
    peak = max(x[1] for x in log)
    inside = None
    for t, pv, *_ in log:
        if abs(pv - 50.0) <= 2.0:
            if inside is None:
                inside = t
        else:
            inside = None
    ok = peak <= 60.0 and inside is not None and inside <= 900.0
    print("D1: peak %.1f %% (limit 60), inside 50 +-2 %% for good from %s s (limit 900): %s"
          % (peak, "%.0f" % inside if inside is not None else "never", "pass" if ok else "FAIL"))
    for t, pv, out, *_ in log[::1200]:
        print("   t %5.0f s  level %5.1f %%  LIC01 out %5.1f %%" % (t, pv, out))


def d2():
    def man0(p):
        p.mode, p.opout = 1, 0.0

    def auto(p):
        p.mode = 2
    log = run(25, events=[(900.0, man0), (1300.0, auto)], h0=1.0)
    stop = next((t for t, pv, out, run_, hh in log if t > 900 and hh), None)
    again = next((t for t, pv, out, run_, hh in log if stop and t > 1300 and run_ and not hh), None)
    lvl_again = next((pv for t, pv, out, run_, hh in log if again and t >= again), None)
    print("D2: HH (stops P01) at %s s, LIC01 Auto at 1300 s, P01 runs again at %s s, level then %.1f %% (below 89)"
          % (stop, again, lvl_again or float("nan")))


if __name__ == "__main__":
    d1()
    d2()
