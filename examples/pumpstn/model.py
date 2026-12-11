#!/usr/bin/env python3
"""Plant model of one wastewater pumping station: Python mirror of src/FB_WELL/Code.st.

The class Well mirrors the ST block line by line (same names without the z prefix where it helps, same order of
the steps), so a test can run the model offline and compare with the controller. Plain Python 3, no packages.

    python3 model.py                   self-check: duty points of the three stations, n_min, rest pressure
    python3 model.py --write-nominal   writes q_nom / i_nom of every station into stations.json (only those keys)
"""
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
STATIONS = os.path.join(HERE, "stations.json")

FAC = [0.60, 0.45, 0.35, 0.30, 0.30, 0.40, 0.80, 1.40, 1.80, 1.60, 1.40, 1.30,
       1.25, 1.20, 1.10, 1.05, 1.05, 1.15, 1.40, 1.50, 1.30, 1.10, 0.90, 0.75]

# constants of the well (Variables.var, c...)
C_INTAKE = 0.20
C_SNORE = 0.35
C_LOFL = 0.30
C_HIFL = 2.30
C_CREST = 2.70
C_WEIRB = 1.0
C_GAUGE = 3.5
C_ETA = 0.62
C_STQ = 45.0
C_STUP = 1200.0
C_STHOLD = 3600.0
C_STDN = 3600.0
C_GENDLY = 60.0
C_GAPT = 2.0
SQ3 = 1.7320508


class Well:
    """FB_WELL. Inputs and outputs are attributes with the ST pin names; per-pump pins as lists [p1, p2, p3]."""

    def __init__(self, area=7.5, qbase=10.0, zout=14.0, kmain=0.008, h0=30.0, apc=0.006, lvl_init=0.8):
        # inputs
        self.Area, self.QBase, self.ZOut, self.Kmain, self.H0, self.Apc = area, qbase, zout, kmain, h0, apc
        self.Cmd = [False] * 3
        self.Spd = [0.0] * 3
        self.Rev = [False] * 3
        self.QUp = 0.0
        self.Clk = 0.0
        self.InflowFix = -1.0
        self.Storm = False
        self.Rag = [0.0] * 3
        self.RagSticky = [False] * 3
        self.LtFreeze = False
        self.LtLow = False
        self.Trip = [False] * 3
        self.Seal = [False] * 3
        self.MainsFail = False
        self.LvlForce = -1.0
        self.LvlInit = lvl_init
        self.VReset = False
        # outputs
        self.Lvl = 0.0
        self.LtMa = 0.0
        self.HiFloat = self.LoFloat = self.OvfSens = False
        self.Flow = self.Press = 0.0
        self.Mains = self.GenReady = self.Supply = False
        self.RunFb = [False] * 3
        self.OvlOk = [True] * 3
        self.DrvOk = [True] * 3
        self.SealLeak = [False] * 3
        self.SpdFb = [0.0] * 3
        self.Cur = [0.0] * 3
        self.Pwr = [0.0] * 3
        self.Qp = [0.0] * 3
        self.RagAct = [0.0] * 3
        self.QOut = self.QIn = self.QOvf = self.Head = 0.0
        self.VIn = self.VPump = self.VOvf = 0.0
        self.QOwn = self.QSt = self.Fac = self.StormT = self.PwrTot = 0.0
        # locals
        self.init = False
        self.seed = 0
        self.st_old = self.st_on = False
        self.st_t = 0.0
        self.mf_old = False
        self.gen_t = 0.0
        self.gap = 0.0
        self.run = [False] * 3
        self.n = [0.0] * 3
        self.fwd = [False] * 3
        self.hs = [0.0] * 3
        self.rag_old = [0.0] * 3
        self.rag_clr = [0.0] * 3
        self.rev_t = [0.0] * 3
        self.ma_frz = 0.0
        self.frz_old = False
        self.v_in = 0.0      # Python floats are doubles: no whole / remainder split needed
        self.v_pu = 0.0
        self.v_ov = 0.0

    def step(self, ts):
        # ---- first call ----
        if not self.init:
            self.seed = 12345
            self.Lvl = self.LvlInit
            self.st_old = False
            self.mf_old = self.MainsFail
            self.init = True

        a_ = max(self.Area, 0.1)
        k = max(self.Kmain, 0.000001)
        ap = max(self.Apc, 0.000001)

        # ---- own inflow: hourly factor, linear between the full hours ----
        hr = max(self.Clk / 3600.0, 0.0)
        h = math.floor(hr)
        fr = hr - h
        if h > 23:
            h, fr = 23, 1.0
        h2 = h + 1 if h < 23 else 0
        self.Fac = FAC[h] + (FAC[h2] - FAC[h]) * fr
        self.QOwn = self.InflowFix if self.InflowFix >= 0.0 else self.QBase * self.Fac

        # ---- storm profile ----
        if self.Storm and not self.st_old and not self.st_on:
            self.st_on = True
            self.st_t = 0.0
        elif self.st_on:
            self.st_t += ts
        self.st_old = self.Storm
        self.QSt = 0.0
        if self.st_on:
            t = self.st_t
            if t < C_STUP:
                self.QSt = C_STQ * t / C_STUP
            elif t < C_STUP + C_STHOLD:
                self.QSt = C_STQ
            elif t < C_STUP + C_STHOLD + C_STDN:
                self.QSt = C_STQ * (C_STUP + C_STHOLD + C_STDN - t) / C_STDN
            else:
                self.st_on = False
                self.st_t = 0.0
        self.StormT = self.st_t
        self.QIn = max(self.QOwn + self.QSt + self.QUp, 0.0)

        # ---- supply ----
        if self.MainsFail:
            if not self.mf_old:
                self.gen_t = 0.0
            else:
                self.gen_t += ts
            self.GenReady = self.gen_t >= C_GENDLY
            self.gap = 0.0
        else:
            if self.mf_old and self.GenReady:
                self.gap = C_GAPT
            elif self.gap > 0.0:
                self.gap -= ts
            self.GenReady = False
            self.gen_t = 0.0
        self.mf_old = self.MainsFail
        self.Mains = not self.MainsFail
        self.Supply = (self.Mains and self.gap <= 0.0) or self.GenReady

        # ---- pumps: motor, speed lag, rag ----
        lag = 1.0 - math.exp(-ts / 1.0)
        hst = self.ZOut - self.Lvl
        hmax = hst
        for p in range(3):
            self.run[p] = self.Cmd[p] and self.Supply and not self.Trip[p]
            tgt = min(max(self.Spd[p], 0.0), 100.0) if self.run[p] else 0.0
            self.n[p] += (tgt - self.n[p]) * lag
            if self.n[p] < 0.01:
                self.n[p] = 0.0
            if self.Rag[p] != self.rag_old[p]:
                self.rag_clr[p] = 0.0
                self.rag_old[p] = self.Rag[p]
            if self.run[p] and self.Rev[p]:
                self.rev_t[p] += ts
            else:
                if self.rev_t[p] >= 8.0 and not self.RagSticky[p]:
                    self.rag_clr[p] += 0.25
                self.rev_t[p] = 0.0
            self.RagAct[p] = min(max(self.Rag[p] - self.rag_clr[p], 0.0), 1.0)
            self.fwd[p] = self.run[p] and not self.Rev[p]
            nr = self.n[p] / 100.0
            self.hs[p] = self.H0 * nr * nr * (1.0 - 0.5 * self.RagAct[p]) if self.fwd[p] else 0.0
            hmax = max(hmax, self.hs[p])

        # ---- common head by bisection (24 fixed steps) ----
        if hmax > hst:
            lo, hi = hst, hmax
            for _ in range(24):
                mid = 0.5 * (lo + hi)
                f = 0.0
                for p in range(3):
                    if self.hs[p] > mid:
                        f += math.sqrt((self.hs[p] - mid) / ap)
                if mid > hst:
                    f -= math.sqrt((mid - hst) / k)
                if f > 0.0:
                    lo = mid
                else:
                    hi = mid
            self.Head = 0.5 * (lo + hi)
        else:
            self.Head = hst
        self.Head = max(self.Head, 0.0)

        # ---- snore ----
        sn = min(max((self.Lvl - C_INTAKE) / (C_SNORE - C_INTAKE), 0.0), 1.0)

        # ---- flow, power, current ----
        qt = 0.0
        self.PwrTot = 0.0
        for p in range(3):
            q = 0.0
            if self.fwd[p] and self.hs[p] > self.Head:
                q = math.sqrt((self.hs[p] - self.Head) / ap) * sn
            self.Qp[p] = q
            qt += q
            nr = self.n[p] / 100.0
            pw = 0.0
            if self.run[p]:
                if self.Rev[p]:
                    pw = 1.0 * nr * nr * nr
                else:
                    pw = (9.81 * q * self.Head / 1000.0 / C_ETA + 1.0 * nr * nr * nr
                          + 10.0 * self.RagAct[p] * nr * nr)
            self.Pwr[p] = pw
            self.Cur[p] = pw * 1000.0 / (SQ3 * 400.0 * 0.85)
            self.PwrTot += pw
        self.QOut = qt

        # ---- overflow weir, limited ----
        self.QOvf = 0.0
        if self.Lvl > C_CREST:
            ex = self.Lvl - C_CREST
            self.QOvf = 1.84 * C_WEIRB * ex * math.sqrt(ex) * 1000.0
            qmax = ex * a_ * 1000.0 / ts + (self.QIn - self.QOut)
            self.QOvf = max(min(self.QOvf, qmax), 0.0)

        # ---- volume balance ----
        lv = self.Lvl + (self.QIn - self.QOut - self.QOvf) / 1000.0 / a_ * ts
        lv = max(lv, 0.0)
        if self.LvlForce >= 0.0:
            lv = self.LvlForce
        self.Lvl = lv

        # ---- truth totals ----
        if self.VReset:
            self.v_in = self.v_pu = self.v_ov = 0.0
        else:
            self.v_in += self.QIn * ts / 1000.0
            self.v_pu += self.QOut * ts / 1000.0
            self.v_ov += self.QOvf * ts / 1000.0
        self.VIn, self.VPump, self.VOvf = self.v_in, self.v_pu, self.v_ov

        # ---- meter noise: Park-Miller by Schrage (DINT-safe) ----
        hi_ = self.seed // 127773
        lo_ = self.seed - hi_ * 127773
        self.seed = 16807 * lo_ - 2836 * hi_
        if self.seed <= 0:
            self.seed += 2147483647
        u = self.seed / 2147483647.0
        self.Flow = self.QOut * (1.0 + 0.01 * (2.0 * u - 1.0))

        # ---- pressure ----
        self.Press = 9.81 * (self.ZOut - C_GAUGE + k * self.QOut * self.QOut)

        # ---- transmitter ----
        if self.LtFreeze:
            if not self.frz_old:
                self.ma_frz = self.LtMa
            self.LtMa = self.ma_frz
        else:
            self.LtMa = min(4.0 + 4.0 * self.Lvl, 20.5)
        self.frz_old = self.LtFreeze
        if self.LtLow:
            self.LtMa = 3.0

        # ---- switches and field signals ----
        self.HiFloat = self.Lvl >= C_HIFL
        self.LoFloat = self.Lvl >= C_LOFL
        self.OvfSens = self.Lvl >= C_CREST
        for p in range(3):
            self.RunFb[p] = self.run[p]
            self.OvlOk[p] = not self.Trip[p]
            self.DrvOk[p] = True
            self.SealLeak[p] = self.Seal[p]
            self.SpdFb[p] = self.n[p]


# ---------------------------------------------------------------------------------------------------------------
def load():
    with open(STATIONS) as f:
        return json.load(f)


def well_of(st):
    return Well(area=st["area"], qbase=st["base"], zout=st["z_out"], kmain=st["k"], h0=st["h0"], apc=st["a"])


def duty_point(st, npumps, level, speed=100.0, secs=20.0, ts=0.1):
    """Steady state with npumps running at speed, level held."""
    w = well_of(st)
    w.LvlForce = level
    w.LvlInit = level
    for p in range(npumps):
        w.Cmd[p] = True
        w.Spd[p] = speed
    for _ in range(int(secs / ts)):
        w.step(ts)
    return w


def nmin(st, lv):
    """Q_min = VelMin x pi x D^2 / 4; n = sqrt(((ZOut - LStop) + (Kmain + Apc) x Q_min^2) / H0) x 100 + 2."""
    qmin = lv["vel_min"] * math.pi * st["main_d"] ** 2 / 4.0 * 1000.0
    n_raw = math.sqrt(((st["z_out"] - lv["stop"]) + (st["k"] + st["a"]) * qmin * qmin) / st["h0"]) * 100.0
    return qmin, n_raw, n_raw + lv["n_min_margin"]


def selfcheck():
    data = load()
    lv = data["levels"]
    for st in data["stations"]:
        print("%s (A %.1f m2, z_out %.1f m, k %.4f, H0 %.0f m, a %.4f)" % (
            st["name"], st["area"], st["z_out"], st["k"], st["h0"], st["a"]))
        for n in (1, 2, 3):
            w = duty_point(st, n, lv["vsd_set"])
            print("  %d pump%s 100 %% at %.2f m: Q %5.1f l/s (each %4.1f)  H %5.2f m  P %5.2f kW  I %5.1f A (each)"
                  % (n, " " if n == 1 else "s", lv["vsd_set"], w.QOut, w.Qp[0], w.Head, w.Pwr[0], w.Cur[0]))
        w = duty_point(st, 0, lv["vsd_set"], secs=1.0)
        print("  rest pressure %.1f kPa" % w.Press)
        qmin, n_raw, n_min = nmin(st, lv)
        w = duty_point(st, 1, lv["stop"], speed=n_min)
        print("  Q_min %.1f l/s, n for Q_min at stop level %.1f %%, n_min (+%.0f) %.1f %%: one pump at n_min at "
              "%.2f m: %.1f l/s, %.1f m, %.1f kW, %.1f A" % (qmin, n_raw, lv["n_min_margin"], n_min, lv["stop"],
                                                            w.QOut, w.Head, w.Pwr[0], w.Cur[0]))
        sp = w.PwrTot / (w.QOut * 3.6) if w.QOut > 0 else 0.0
        w1 = duty_point(st, 1, lv["vsd_set"])
        print("  specific energy: one pump 100 %% at %.2f m %.3f kWh/m3, at n_min %.3f kWh/m3"
              % (lv["vsd_set"], w1.PwrTot / (w1.QOut * 3.6), sp))
    # numerical check: level at the weir with TS 1.0 s and a big inflow, no oscillation, no drop below the crest
    st = data["stations"][0]
    for ts in (0.1, 1.0):
        w = well_of(st)
        w.LvlInit = 2.69
        w.InflowFix = 120.0
        lvls = []
        for _ in range(int(1800 / ts)):
            w.step(ts)
            lvls.append(w.Lvl)
        tail = lvls[-int(60 / ts):]
        bal = w.VIn - w.VPump - w.VOvf - (w.Lvl - 2.69) * st["area"]
        print("weir check TS %.1f: inflow 120 l/s, level %.4f m (last 60 s %.4f..%.4f), Q_ovf %.1f l/s, "
              "balance error %.2e m3" % (ts, w.Lvl, min(tail), max(tail), w.QOvf, bal))


def write_nominal():
    data = load()
    lv = data["levels"]
    with open(STATIONS) as f:
        text = f.read()
    vals = []
    for st in data["stations"]:
        w = duty_point(st, 1, lv["vsd_set"])
        vals.append((round(w.QOut, 1), round(w.Cur[0], 1)))
    # replace the n-th "q_nom" / "i_nom" value in file order: nothing else in the file changes
    it_q = iter(vals)
    text = re.sub(r'("q_nom":\s*)[-0-9.eE+]+', lambda m: m.group(1) + repr(next(it_q)[0]), text)
    it_i = iter(vals)
    text = re.sub(r'("i_nom":\s*)[-0-9.eE+]+', lambda m: m.group(1) + repr(next(it_i)[1]), text)
    with open(STATIONS, "w") as f:
        f.write(text)
    json.loads(text)
    for st, (q, i) in zip(data["stations"], vals):
        print("%s: q_nom %.1f l/s, i_nom %.1f A" % (st["name"], q, i))


if __name__ == "__main__":
    if "--write-nominal" in sys.argv[1:]:
        write_nominal()
    else:
        selfcheck()
