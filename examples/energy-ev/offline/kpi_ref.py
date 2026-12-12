"""FB_KPI and FB_SLOG offline: reference models written from the rules, run against the blocks' own ST
(meter_stexec.py translates src/FB_KPI and src/FB_SLOG). Run: python3 offline/kpi_ref.py
"""
import meter_stexec as st

N16 = 16


def arrs():
    return {k: [0.0] * (N16 + 1) for k in ("EvHourKWh", "EvDayKWh", "EvMonthKWh", "SessKWh", "SessSpotC", "SessCostC")}


def top3_ref(hours):
    """hours: [(Wh, start s)] closed in order. The three highest per-day maxima, ties: the earlier stays."""
    best = {}
    for w, s in hours:
        d = s // 86400
        if d not in best or w > best[d][0]:
            best[d] = (w, s)
    order = sorted(best.values(), key=lambda x: (-x[0], x[1]))
    return order[:3]


class Kpi:
    def __init__(self):
        self.b = st.Block("FB_KPI")
        self.ev = [0.0] * (N16 + 1)
        self.plug = [False] * (N16 + 1)
        self.a = arrs()
        self.now = 0

    def call(self, **kw):
        base = dict(Tick=False, NowS=self.now, HourP=False, DayP=False, MonthP=False, dImpWh=0, dExpWh=0, dPvWh=0,
                    CostNow=0.0, ExpNow=0.0, SpotNow=0.0, N=2, TS=0.5, EvKW=self.ev, Plug=self.plug)
        base.update(self.a)
        base.update(kw)
        return self.b(**base)


def case_top3():
    """Top three on different days, peak with its time; a higher hour replaces its day's entry; month reset."""
    k = Kpi()
    hours_kwh = {0: [10, 50, 30, 55], 1: [40, 12], 2: [45, 60], 3: [20, 58], 4: [5]}
    closed = []
    for day, lst in hours_kwh.items():
        for h, kwh in enumerate(lst):
            start = day * 86400 + (h + 8) * 3600
            k.now = start + 3600
            k.call(dImpWh=kwh * 1000, HourP=True)      # the whole hour's import booked in its closing call
            closed.append((kwh * 1000, start))
            ref = top3_ref(closed)
            got = [(k.b.Top1KWh, k.b.Top1S), (k.b.Top2KWh, k.b.Top2S), (k.b.Top3KWh, k.b.Top3S)]
            for i, (w, s) in enumerate(ref):
                assert abs(got[i][0] - w / 1000.0) < 1e-9 and got[i][1] == s, (closed, ref, got)
            pk = max(closed, key=lambda x: x[0])
            assert abs(k.b.PeakKWh - pk[0] / 1000.0) < 1e-9 and k.b.PeakAtS == pk[1]
    assert [round(k.b.Top1KWh), round(k.b.Top2KWh), round(k.b.Top3KWh)] == [60, 58, 55]
    assert k.b.Top1S == 2 * 86400 + 9 * 3600
    k.now += 3600
    k.call(MonthP=True)
    assert k.b.Top1S == -1 and k.b.Top1KWh == 0.0 and k.b.PeakAtS == -1 and abs(k.b.PrevPeakKWh - 60) < 1e-9


def case_cost_ratios():
    """Cost per hour with export credited; the hour pulse closes after booking; self-consumption, -sufficiency, CO2."""
    k = Kpi()
    k.now = 3600 - 10
    for i in range(10):                      # 10 calls: import 100 Wh at 20.5 c, export 50 Wh at 9.7 c, PV 120 Wh
        k.now += 1
        k.call(dImpWh=100, dExpWh=50, dPvWh=120, CostNow=20.5, ExpNow=9.7, HourP=(k.now % 3600 == 0))
    cost = 10 * (100 * 20.5 - 50 * 9.7) / 1000.0  # c
    assert abs(k.b.CostPrevHourC - cost) < 1e-3 and k.b.CostHourC == 0.0, (k.b.CostPrevHourC, cost)
    assert abs(k.b.CostDayC - cost) < 1e-3
    assert abs(k.b.ImpPrevHourKWh - 1.0) < 1e-9 and k.b.ImpHourKWh == 0.0
    # day: imp 1000, exp 500, pv 1200: self-cons (1200-500)/1200, consumption 1700, self-suff 700/1700
    assert abs(k.b.SelfConsDay - 100 * 700 / 1200) < 1e-6 and abs(k.b.SelfSuffDay - 100 * 700 / 1700) < 1e-6
    assert abs(k.b.Co2DayKg - 1000 * 80 / 1e6) < 1e-9
    # a negative price: cost goes down, the carry handles negative remainders
    k.call(dImpWh=333, CostNow=-1.2)
    assert abs(k.b.CostHourC - (-333 * 1.2 / 1000.0)) < 1e-3, k.b.CostHourC
    k.call(DayP=True)
    assert k.b.CostDayC == 0.0 and abs(k.b.CostPrevDayC - (cost - 0.3996)) < 2e-3


def case_ev():
    """11 kW for an hour at TS 0.5 s: 11 kWh; the session priced per Wh at the moment; a new plug resets the
    session, the hour pulse resets the hour."""
    k = Kpi()
    k.ev[1] = 11.0
    k.plug[1] = True
    spot_ref = 0.0
    wh_prev = 0
    for c in range(7200):                    # 3600 s at 0.5 s per call
        spot = 10.0 if c < 3600 else -2.0
        k.call(SpotNow=spot, CostNow=spot + 6.5)
        wh = round(k.b.zEvS[1])
        spot_ref += (wh - wh_prev) * spot / 1000.0
        wh_prev = wh
    assert abs(k.a["SessKWh"][1] - 11.0) < 0.0015, k.a["SessKWh"][1]
    assert abs(k.a["EvHourKWh"][1] - 11.0) < 0.0015
    assert abs(k.a["SessSpotC"][1] - spot_ref) < 1e-6, (k.a["SessSpotC"][1], spot_ref)
    assert abs(k.a["SessSpotC"][1] - (5.5 * 10 - 5.5 * 2)) < 0.02
    assert abs(k.a["SessCostC"][1] - (5.5 * 16.5 + 5.5 * 4.5)) < 0.03
    k.plug[1] = False
    for c in range(100):                     # power after the end (a late reading) is not the session's
        k.call(SpotNow=10.0)
    k.ev[1] = 0.0
    k.call()
    assert abs(k.a["SessKWh"][1] - 11.0) < 0.0015          # kept after the end for the log
    assert abs(k.a["EvHourKWh"][1] - 11.0 - 100 * 11.0 * 0.5 / 3600) < 0.0015
    k.plug[1] = True
    k.call()
    assert k.a["SessKWh"][1] == 0.0 and k.a["SessSpotC"][1] == 0.0
    k.call(HourP=True)
    assert k.a["EvHourKWh"][1] == 0.0 and abs(k.a["EvDayKWh"][1] - 11.0 - 100 * 11.0 * 0.5 / 3600) < 0.0015
    assert k.a["EvHourKWh"][2] == 0.0


def case_slog():
    """250 sessions into the ring of 200; pages newest first; empty lines beyond what is stored."""
    b = st.Block("FB_SLOG")
    b(Page=0)
    assert b.L1No == 0 and b.Stored == 0
    for n in range(1, 6):
        b(Ev=True, Ch=n % 16 + 1, StartS=n * 100, EndS=n * 100 + 50, KWh=n * 1.5, SpotC=n * 2.0, CostC=n * 3.0,
          Pauses=n % 3, DepMet=(n % 3) - 1, RiskFlag=n % 2 == 0, Page=0)
        b(Ev=False)
    assert (b.L1No, b.L1StartS, b.L5No, b.L6No) == (5, 500, 1, 0) and b.L1Risk is False and b.L2Risk is True
    for n in range(6, 251):
        b(Ev=True, Ch=n % 16 + 1, StartS=n * 100, EndS=n * 100 + 50, KWh=n * 1.5, SpotC=n * 2.0, CostC=n * 3.0,
          Pauses=n % 3, DepMet=(n % 3) - 1, RiskFlag=n % 2 == 0, Page=0)
    b(Ev=False, Page=0)
    assert b.Count == 250 and b.Stored == 200 and b.NewestIdx == 50
    for page in range(0, 20):
        b(Ev=False, Page=page)
        for line in range(1, 11):
            want = 250 - (page * 10 + line - 1)
            assert getattr(b, "L%dNo" % line) == want
            assert getattr(b, "L%dStartS" % line) == want * 100
            assert getattr(b, "L%dCh" % line) == want % 16 + 1
            assert abs(getattr(b, "L%dCostC" % line) - want * 3.0) < 1e-9
            assert getattr(b, "L%dDep" % line) == (want % 3) - 1
    b(Ev=False, Page=25)
    assert b.PageAct == 19 and b.L10No == 51


if __name__ == "__main__":
    for n, f in sorted(globals().items()):
        if n.startswith("case_"):
            f()
            print("PASS", n)
