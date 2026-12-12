"""FB_METER offline: a reference model written from the rules (not from the ST), run side by side with the block's
own ST (meter_stexec.py translates src/FB_METER) on the cases of the task. Every call compares DeltaWh, Alm, Flag,
Last and the totals of the two; the cases also assert the expected numbers. Run: python3 offline/meter_ref.py
"""
import meter_stexec as st

REGMAX = 99999999


class MeterRef:
    """The rules: once per second step = reg - last; 0 <= step <= (1.2 x s since last booked (<= gap) + 2) x kW / 3.6
    booked; negative with last > 90 % of max: step + max + 1 if it fits; else refused (flag, alarm, last kept).
    Grace: readings become the base. A 0 base that never booked is replaced by a reading that does not fit."""

    def __init__(self, max_kw, grace=60.0, gap=900, regmax=REGMAX):
        self.kw, self.grace, self.gap, self.rmax = max_kw, grace, gap, regmax
        self.last = None
        self.up = 0
        self.since = 0
        self.booked_any = False
        self.total = 0
        self.hour = self.prev_hour = 0
        self.flag = self.prev_flag = self.alm = False
        self.rolls = self.rejects = 0

    def call(self, reg, tick, hourp=False, repl=None):
        if self.last is None:
            self.last = reg
        book = 0
        if repl is not None:
            old, new = repl
            book += max(0, old - self.last)
            if reg >= new:
                book += reg - new
                self.last = reg
            else:
                self.last = new
            self.since = 0
            self.alm = False
            self.booked_any = True
            self.up = self.grace + 1
        if tick:
            if self.up <= self.grace:
                self.up += 1
            if self.up <= self.grace:
                self.last, self.since = reg, 0
            else:
                self.since += 1
                lim = (1.2 * min(self.since, self.gap) + 2.0) * self.kw / 3.6
                d = reg - self.last
                ok = roll = False
                if d < 0 and self.last > 0.9 * self.rmax:
                    d += self.rmax + 1
                    ok = roll = 0 <= d <= lim
                elif 0 <= d <= lim:
                    ok = True
                if ok:
                    self.rolls += roll
                    book += d
                    self.last = reg
                    self.alm = False
                    if d > 0:
                        self.since, self.booked_any = 0, True
                elif self.last == 0 and not self.booked_any:
                    self.last, self.since = reg, 0
                else:
                    self.flag = self.alm = True
                    self.rejects += 1
        assert book >= 0
        self.total += book
        self.hour += book
        if hourp:
            self.prev_hour, self.hour = self.hour, 0
            self.prev_flag, self.flag = self.flag, self.alm
        return book


class Pair:
    """The ST block and the reference, driven with the same inputs: 2 calls of 0.5 s per model second."""

    def __init__(self, max_kw, now=0):
        self.st = st.Block("FB_METER")
        self.ref = MeterRef(max_kw)
        self.kw = max_kw
        self.now = now
        self.calls = 0

    def second(self, reg, repl=None):
        """One model second: a call without Tick (carries a replacement if any), then the Tick call."""
        for sub in (0, 1):
            tick = sub == 1
            if tick:
                self.now += 1
            hourp = tick and self.now % 3600 == 0
            r = repl if sub == 0 else None
            kw = dict(Reg=reg, MaxKW=self.kw, Tick=tick, NowS=self.now, HourP=hourp, DayP=False, MonthP=False)
            if r is not None:
                kw.update(ReplOld=r[0], ReplNew=r[1], ReplApply=True)
            self.st(**kw)
            b = self.ref.call(reg, tick, hourp, r)
            s = self.st
            tot = int(s.zrKWh) * 1000 + int(s.zrWh)
            assert s.DeltaWh == b, (self.now, s.DeltaWh, b)
            assert tot == self.ref.total, (self.now, tot, self.ref.total)
            assert s.Alm == self.ref.alm and s.Flag == self.ref.flag and s.Last == self.ref.last, self.now
            assert s.HourWh == self.ref.hour and s.PrevHourWh == self.ref.prev_hour, self.now
            assert int(s.zrRolls) == self.ref.rolls and s.Rejects == self.ref.rejects, self.now
            assert 0 <= s.TotWh <= 999
            if r is not None:
                assert s.ReplApply is False, "the block clears ReplApply"
            self.calls += 1

    def total(self):
        return self.ref.total


def run(name, fn):
    fn()
    print("PASS", name)


def case_wrap():
    """Register 99 998 000, link stale for 60 s, then 500: one step over the wrap."""
    p = Pair(200.0)
    reg = 99990000
    for _ in range(70):                      # grace 60 s, then 10 s booked at 20 Wh/s
        reg += 20
        p.second(reg)
    t0 = p.total()
    assert t0 == 200, t0                     # 10 s x 20 Wh after the grace (the grace books nothing)
    reg = 99998000
    p.second(reg)                            # a step of 99998000 - 99991400 = 6600 Wh: too large in 1 s
    assert p.st.Alm and p.total() == t0
    # (a register near its maximum as the base, like T16; restart a clean one for the exact numbers)
    p = Pair(200.0)
    for _ in range(61):
        p.second(99998000)                   # grace base 99 998 000, then a standing register (step 0)
    for _ in range(59):
        p.second(99998000)                   # stale link: 60 s since the last booked reading
    p.second(500)
    assert p.st.DeltaWh == 2500, p.st.DeltaWh   # 99 999 999 - 99 998 000 + 1 + 500
    assert p.st.Rolls == 1 and not p.st.Alm and p.st.TRollS == p.now
    # a continuous wrap, 20 Wh/s
    p = Pair(200.0)
    reg = 99999000
    for _ in range(61):
        p.second(reg)
    for _ in range(100):
        reg = (reg + 20) % (REGMAX + 1)
        p.second(reg)
    assert p.total() == 2000 and p.st.Rolls == 1 and not p.st.Alm


def case_swap():
    """Old meter 5 000 000 at 20 Wh/s, swapped for a new one starting at 500: nothing booked, alarm; then the
    replacement (old final, new start) books exactly the energy that passed."""
    p = Pair(200.0)
    reg = 5000000
    for _ in range(61):
        p.second(reg)
    true = 0
    for _ in range(100):
        reg += 20
        true += 20
        p.second(reg)
    old_final = reg + 60                     # the old meter ran 3 s more before it was taken out
    true += 60
    booked = p.total()
    assert booked == 2000
    new = 500
    for _ in range(300):                     # the new meter runs; no replacement entered
        new += 20
        true += 20
        p.second(new)
        assert p.st.DeltaWh == 0 and p.st.Alm and p.st.Flag
    assert p.total() == booked and p.st.Rejects == 300
    new += 20
    true += 20
    p.second(new, repl=(old_final, 500))     # apply
    assert not p.st.Alm
    assert p.total() == true, (p.total(), true)
    for _ in range(10):
        new += 20
        true += 20
        p.second(new)
    assert p.total() == true and not p.st.Alm


def case_swap_apply_first():
    """The replacement entered before the new meter reads (register still below the new start): the new start is
    the base, the old meter's rest is booked, the new meter's first reading then books normally."""
    p = Pair(200.0)
    for _ in range(61):
        p.second(1000)
    p.second(1040)
    p.second(1060, repl=(1100, 99997000))   # old final 1100, new start 99 997 000 (a wrap test's preset)
    assert p.st.Last == 99997000 and p.total() == 60 + 40
    p.second(99997020)
    assert p.st.DeltaWh == 20 and not p.st.Alm


def case_too_large():
    """A glitch of +1 000 000 Wh for one second: refused (flag, alarm); the next reading fits and books the two
    seconds. A jump that stays: refused for good (GapMax caps the growing limit), until a replacement."""
    p = Pair(200.0)
    reg = 3000000
    for _ in range(61):
        p.second(reg)
    reg += 20
    p.second(reg)
    p.second(reg + 1000000)
    assert p.st.Alm and p.st.Flag and p.st.DeltaWh == 0 and p.st.TRejS == p.now
    reg += 40
    p.second(reg)
    assert not p.st.Alm and p.st.DeltaWh == 40 and p.st.Flag     # the hour stays flagged
    jump = reg + 1000000
    for _ in range(2000):
        jump += 20
        p.second(jump)
    assert p.st.Alm and p.st.Rejects == 2001                     # 1 + 2000
    # the limit grows to (1.2 x 900 + 2) x 200 / 3.6 = 60 111 Wh at most: a smaller jump is taken in the end
    lim = (1.2 * 900 + 2.0) * 200.0 / 3.6
    assert abs(p.st.zLim - lim) < 1e-6


def case_zero_base():
    """The link brings its value only after the grace: the 0 base is replaced, not booked, no alarm."""
    p = Pair(200.0)
    for _ in range(80):
        p.second(0)
    p.second(5000000)
    assert p.st.DeltaWh == 0 and not p.st.Alm and p.st.Last == 5000000 and p.total() == 0
    p.second(5000020)
    assert p.st.DeltaWh == 20
    # but a 0 base that has booked is a reading: a jump from it is refused
    p = Pair(200.0)
    for _ in range(61):
        p.second(0)
    p.second(10)
    p.second(5000000)
    assert p.st.Alm and p.total() == 10


def case_hour():
    """The reading of the call that begins an hour belongs to the hour it closes."""
    p = Pair(200.0, now=3600 - 100)
    reg = 777
    for _ in range(61):
        p.second(reg)
    for _ in range(39):                       # up to NowS = 3600 (the HourP call)
        reg += 10
        p.second(reg)
    assert p.now == 3600 and p.st.PrevHourWh == 390 and p.st.HourWh == 0
    reg += 10
    p.second(reg)
    assert p.st.HourWh == 10


def case_alarm_over_hour():
    """A swap refused across an hour: the old hour PrevFlag, the new one flagged from its start."""
    p = Pair(200.0, now=3600 - 200)
    for _ in range(61):
        p.second(5000000)
    for _ in range(100):
        p.second(500)
    assert p.now == 3561 and p.st.Alm
    for _ in range(39):                       # up to the HourP call at 3600, the Tick call refuses again
        p.second(500)
    assert p.st.PrevFlag and p.st.Flag and p.st.Alm


def case_repl_old_below_last():
    """A wrong old final reading below the base books nothing for the old meter, never a negative amount."""
    p = Pair(200.0)
    for _ in range(61):
        p.second(5000000)
    p.second(700, repl=(4000000, 500))
    assert p.total() == 200 and p.st.Last == 700


def case_carry():
    """The total's kWh carry over many seconds: DINT kWh + Wh 0..999 equal the sum booked."""
    p = Pair(500.0)
    reg = 0
    for _ in range(61):
        p.second(reg)
    for k in range(5000):
        reg += 37 + (k % 7) * 11
        p.second(reg)
    assert int(p.st.TotKWh) * 1000 + int(p.st.TotWh) == p.total()


if __name__ == "__main__":
    for n, f in sorted(globals().items()):
        if n.startswith("case_"):
            run(n, f)
