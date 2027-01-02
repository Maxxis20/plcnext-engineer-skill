#!/usr/bin/env python3
"""Tests G1..G17: faults found in other builds of such a tuner, one test each, on loop A
(B and R stay as they are). A passing test = the fault is not there.

    python3 tests_g.py G1 G2 ...   |   python3 tests_g.py all
    PIDTUNE_BENCH=sim (default, offline) | rest (the controller, PXC_URL, PIDTUNE_WARP=10)
    PIDTUNE_ASIS=1                  write into results/<bench>/asis/ (a run on the blocks as they were)

G12 and G17 write values that are no number (NaN, infinity, 3E38): the REST interface refuses them (TypeMismatch),
so they run offline only. G15, G16: see their texts."""
import math, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tests                                       # noqa: E402
from tests import Test, rd, g, wr, prep, run_tune, until_step   # noqa: E402

NAN, INF = float("nan"), float("inf")


def bad(x):
    return isinstance(x, float) and not (-1.1e12 < x < 1.1e12)


def B():
    return tests.B


def fresh():
    """a new program instance offline (a value that is no number may have spoiled the plant model for good)"""
    if offline():
        from bench import bench
        tests.B = bench()


def offline():
    return type(B()).__name__ == "Sim"


def to_relay(T="A", cyc=1):
    wr(T, CMD=1)
    if not until_step(T, (3,), 400, cyc=cyc):
        raise RuntimeError("%s did not reach the relay: step %s" % (T, g(T, "STEP")))


def high_half(T="A", max_s=120):
    """wait until the relay is in its high half (output above Out0 + Dz / 2)"""
    ok, v = B().until(lambda v: v["%s_OUT" % T] > v["%s_OUT0" % T] + v["%s_DZ" % T] / 2.0 and v["%s_STEP" % T] == 3,
                      ["%s_OUT" % T, "%s_OUT0" % T, "%s_DZ" % T, "%s_STEP" % T], max_s)
    return ok


def watch(T, names, seconds, every=0.1):
    """samples of names every `every` model seconds"""
    out = []
    for _ in range(int(round(seconds / every))):
        B().run(every)
        out.append(rd(*names))
    return out


def G1():
    t = Test("G1", "output limit OutHi narrowed during the relay to Out0 + Dz / 2: the test ends (no result), the "
                   "output never above the new limit")
    prep("A")
    to_relay("A", cyc=2)
    v0 = rd("A_OUT0", "A_DZ", "A_KU", "A_VALID")
    lim = v0["A_OUT0"] + v0["A_DZ"] / 2.0
    wr("A", OHI=lim)
    xs = watch("A", ["A_OUT", "A_STEP", "A_REASON"], 600, every=0.5)
    steps = [x["A_STEP"] for x in xs]
    end = next((x for x in xs if x["A_STEP"] in (4, 9)), xs[-1])
    t.data = {"before": v0, "limit": lim, "end": end, "out_max": max(x["A_OUT"] for x in xs)}
    t.check("no result (step 4 never reached)", 4 in steps, eq=False)
    t.check("the test ended (Aborted)", end["A_STEP"], eq=9)
    t.check("highest output after the narrowing - the new limit, %", max(x["A_OUT"] for x in xs[1:]) - lim, None, 0.001)
    wr("A", OHI=100.0)
    return t


def G2():
    t = Test("G2", "PV bad in the high half of the relay, the PID set to hold on a bad PV (BadAct 0): it holds the "
                   "output from before the test (Out0), not the relay's level")
    prep("A")
    to_relay("A", cyc=1)
    high_half("A")
    v0 = rd("A_OUT", "A_OUT0", "A_DZ")
    wr("A", PVBAD=True)
    until_step("A", (9,), 30)
    B().run(20)
    v = rd("A_OUT", "A_STEP", "A_REASON", "A_TRK")
    t.data = {"before": v0, "after_20s": v}
    t.check("Aborted, reason 2 PV bad", v["A_REASON"], eq=2)
    t.check("output held 20 s later - Out0, %", abs(v["A_OUT"] - v0["A_OUT0"]), None, 1.0)
    wr("A", PVBAD=False)
    return t


def G3():
    t = Test("G3", "Start pressed while a result waits for Apply, refused (loop in Man): the result stays and can "
                   "still be applied")
    prep("A")
    r = run_tune("A")
    wr("A", MODE=1)
    B().run(1)
    wr("A", CMD=1)
    B().run(1)
    v = rd("A_STEP", "A_REFUSED", "A_VALID", "A_PKP")
    wr("A", MODE=2)
    B().run(2)
    wr("A", CMD=3)
    B().run(1)
    a = rd("A_KP", "A_STEP")
    t.data = {"result": r, "after_refused_start": v, "after_apply": a}
    t.check("the start is refused (11 not Auto)", v["A_REFUSED"], eq=11)
    t.check("the result still waits (step 4)", v["A_STEP"], eq=4)
    t.check("Apply afterwards writes the proposal: Kp - PKp", abs(a["A_KP"] - r["PKP"]), None, 0.001)
    return t


def G4():
    t = Test("G4", "a second Start while a test runs: refused 17 'already runs', and that message goes at the end of "
                   "the test")
    prep("A")
    wr("A", CMD=1)
    B().run(5)
    wr("A", CMD=1)
    B().run(1)
    v = rd("A_STEP", "A_REFUSED")
    until_step("A", (4, 9), 1200)
    e = rd("A_STEP", "A_REFUSED")
    t.data = {"second_start": v, "end": e}
    t.check("second start refused 17", v["A_REFUSED"], eq=17)
    t.check("the test went on", v["A_STEP"], lo=1, hi=3)
    t.check("at the end (Result or Aborted) no refusal shown", e["A_REFUSED"], eq=0)
    return t


def G5():
    t = Test("G5", "Abort, Man and a manual output of 40 % written in the same cycle during the relay: the manual "
                   "output stands")
    prep("A")
    to_relay("A", cyc=1)
    wr("A", CMD=2, MODE=1, OPOUT=40.0)
    B().run(30)
    v = rd("A_OUT", "A_MODE", "A_STEP", "A_REASON", "A_OPOUT")
    t.data = v
    t.check("the test ended", v["A_STEP"], eq=9)
    t.check("in Man", v["A_MODE"], eq=1)
    t.check("the output 30 s later, %", round(v["A_OUT"], 3), 39.99, 40.01)
    wr("A", MODE=2)
    return t


def G6():
    t = Test("G6", "Abort just after a refused start (loop in Man): the next test does not end at once")
    prep("A")
    wr("A", MODE=1)
    B().run(1)
    wr("A", CMD=1)
    B().run(0.2)
    r1 = rd("A_REFUSED", "A_STEP")
    wr("A", CMD=2)
    B().run(1)
    wr("A", MODE=2)
    B().run(60)
    wr("A", CMD=1)
    ok = until_step("A", (3,), 400, cyc=2)
    v = rd("A_STEP", "A_SEQ", "A_REASON")
    t.data = {"refused": r1, "next": v}
    t.check("the start was refused 11", r1["A_REFUSED"], eq=11)
    t.check("the next test runs on into its second relay cycle", ok, eq=True)
    t.check("steps 1 -> 2 -> 3, no abort", v["A_SEQ"], eq=123)
    wr("A", CMD=2)
    B().run(1)
    return t


def G7():
    t = Test("G7", "the loop's interlock (enable off) in the high half of the relay: the tuner lets go in the same "
                   "cycle, test ended (6)")
    prep("A")
    to_relay("A", cyc=1)
    high_half("A")
    wr("A", ILK=True)
    B().run(0.1)
    v = rd("A_TRK", "A_STEP", "A_REASON")
    t.data = v
    t.check("the tuner no longer drives after one cycle", v["A_TRK"], eq=False)
    t.check("Aborted, reason 6", v["A_REASON"], eq=6)
    wr("A", ILK=False)
    return t


def G8():
    t = Test("G8", "tuning written past the pop-up after an Apply (Kp 3.33, Ti 80 s), then a warm start: the last "
                   "written values come back")
    prep("A")
    run_tune("A")
    wr("A", CMD=3)
    B().run(1)
    wr("A", KP=3.33, TI=80.0)
    B().run(2)
    B().restart()
    B().run(2)
    v = rd("A_KP", "A_TI")
    t.data = dict(v, proof=B().proof)
    t.check("the restart happened: WARP (plain VAR, initial 1) at the time-warp before, 1 after",
            int(float(B().proof["WARP after"])), eq=1)
    t.check("Kp after the restart", round(v["A_KP"], 4), eq=3.33)
    t.check("Ti after the restart, s", round(v["A_TI"], 3), eq=80.0)
    return t


def G9():
    t = Test("G9", "PV noise so high that 2 h reaches the PV guard: refused before the valve moves")
    prep("A")
    wr("A", NOISEA=1.9)
    B().run(20)
    wr("A", SEQ=0)
    wr("A", CMD=1)
    # SEQ != 0: the start was taken (on the controller the first read can come before the command lands, and
    # step 0 was then read as the end)
    ok, v = B().until(lambda v: (v["A_STEP"] in (0, 4, 9) and v["A_SEQ"] != 0) or v["A_STEP"] == 3,
                      ["A_STEP", "A_SEQ"], 1900)
    v = rd("A_STEP", "A_SEQ", "A_REASON", "A_REFUSED", "A_HZ", "A_NOISE", "A_J0")
    t.data = v
    t.note("noise measured %.2f %%, h %.2f %%, guard 10 %%" % (v["A_NOISE"], v["A_HZ"]))
    t.check("2 h at least the guard (the stimulus works), %", 2.0 * v["A_HZ"], 10.0, None)
    t.check("the relay never started (no step 3)", "3" in str(v["A_SEQ"]), eq=False)
    t.check("ended with reason 19 (too noisy for the guard)", v["A_REASON"], eq=19)
    wr("A", NOISEA=0.0, CMD=2)
    B().run(1)
    return t


def G10():
    t = Test("G10", "relay cycles that do not agree (plant gain toggled 1 / 1.6 every cycle): the display counts only "
                    "cycles that agree")
    prep("A")
    to_relay("A", cyc=1)
    gmax, cyc, gain, n = 0, g("A", "CYC"), 1.0, 0
    while n < 9000:
        B().run(0.5)
        n += 1
        v = rd("A_CYC", "A_GOOD", "A_STEP")
        if v["A_STEP"] != 3:
            break
        if v["A_CYC"] != cyc:
            cyc = v["A_CYC"]
            gain = 1.6 if gain == 1.0 else 1.0
            wr("A", GAINF=gain)
        if v["A_CYC"] >= 4:
            gmax = max(gmax, v["A_GOOD"])
    e = rd("A_STEP", "A_REASON", "A_CYC")
    t.data = {"good_max": gmax, "end": e}
    t.check("no result", e["A_STEP"], eq=9)
    t.check("most cycles shown as alike from cycle 4 on", gmax, None, 1)
    wr("A", GAINF=1.0)
    return t


def G11():
    t = Test("G11", "Ti negative or 0: typed on the page it is limited to TiMin; written straight to the controller "
                    "the PID runs P only (LibPid: Ti <= 0 = no integral) and stays a number; the PID rule's proposal "
                    "has Td > 0")
    prep("A")
    wr("A", RULE=3)
    r = run_tune("A")
    B().run(1)
    B().write(QA_TI1=-10)
    B().run(0.2)
    v = rd("A_TI")
    B().write(QA_TI1=0)
    B().run(0.2)
    v0 = rd("A_TI")
    wr("A", TI=-10.0, CMD=2)
    B().run(60)
    w = rd("A_OUT", "A_TI")
    t.data = {"rule3": r, "typed_-10": v, "typed_0": v0, "written_-10": w}
    t.check("PID rule: proposal Td, s", r["PTD"], 0.001, None)
    t.check("typed Ti -10 -> TiMin 5 s", v["A_TI"], eq=5.0)
    t.check("typed Ti 0 -> TiMin 5 s", v0["A_TI"], eq=5.0)
    t.check("Ti -10 written straight: the output 60 s later is a number", bad(w["A_OUT"]), eq=False)
    wr("A", RULE=1)
    return t


def G12():
    t = Test("G12", "NaN or infinity in the PV, in a typed relay amplitude, or written straight to Kp, Ti or an "
                    "output limit, during a test: the output never becomes no number, the test ends or goes on "
                    "with good values; afterwards a test still gives a result (offline: REST refuses NaN)")
    if not offline():
        t.note("not run on this bench: REST refuses NaN (TypeMismatch)")
        return t
    cases = [("PV (model noise NaN)", dict(NOISEA=NAN), dict(NOISEA=0.0)),
             ("relay amplitude D0", dict(D0=NAN), dict(D0=10.0)),
             ("Kp", dict(KP=NAN), dict(KP=2.0)),
             ("Ti", dict(TI=INF), dict(TI=120.0)),
             ("OutHi", dict(OHI=NAN), dict(OHI=100.0)),
             ("OutLo", dict(OLO=-INF), dict(OLO=0.0)),
             ("D0 before the start", dict(D0=3e38), dict(D0=10.0))]
    out = {}
    for phase in ("relay", "idle"):
        for name, bad_kv, good_kv in cases:
            if phase == "idle" and "before" in name:
                continue
            fresh()
            prep("A")
            if "before" in name:
                wr("A", **bad_kv)
                wr("A", CMD=1)
            elif phase == "relay":
                to_relay("A", cyc=1)
                wr("A", **bad_kv)
            else:
                wr("A", **bad_kv)
            xs, n = [], 0
            while n < 1200:                          # until the test is over (at most 600 s), then 60 s more
                xs += watch("A", ["A_OUT", "A_STEP", "A_TRK"], 0.5, every=0.5)
                n += 1
                if xs[-1]["A_STEP"] not in (1, 2, 3):
                    break
            ended = xs[-1]["A_STEP"] not in (1, 2, 3)
            xs += watch("A", ["A_OUT", "A_STEP", "A_TRK"], 60, every=0.5)
            nn = sum(1 for x in xs if bad(x["A_OUT"]))
            wr("A", **good_kv)
            B().run(30)
            after = rd("A_OUT", "A_STEP")
            key = "%s, %s" % (phase, name)
            out[key] = {"outputs_no_number": nn, "ended_within_600s": ended, "end": xs[-1], "after_restore": after}
            t.check("%s: outputs that are no number (the test, then 60 s)" % key, nn, eq=0)
            if phase == "relay":
                t.check("%s: the test is over within 600 s" % key, ended, eq=True)
            t.check("%s: 30 s after the good value is back, the output is a number" % key, bad(after["A_OUT"]), eq=False)
    fresh()
    prep("A")
    r = run_tune("A")
    t.check("afterwards: a test gives a result", r["STEP"], eq=4)
    t.data = out
    return t


def G13():
    t = Test("G13", "span (PvHi 100 -> 150) or direction changed while a result waits: Apply refused (21), the "
                    "controller's Kp unchanged")
    prep("A")
    out = {}
    for name, ch, back in (("span", dict(PVHI=150.0), dict(PVHI=100.0)), ("direction", dict(DIR=True), dict(DIR=False))):
        if g("A", "STEP") != 4:
            prep("A")
            run_tune("A")
        kp0 = g("A", "KP")
        wr("A", **ch)
        B().run(0.5)
        wr("A", CMD=3)
        B().run(0.5)
        v = rd("A_KP", "A_STEP", "A_REFUSED", "A_PKP")
        wr("A", **back)
        B().run(0.5)
        out[name] = {"kp_before": kp0, "after_apply": v}
        t.check("%s changed: Kp unchanged by Apply" % name, round(v["A_KP"] - kp0, 6), eq=0.0)
        t.check("%s changed: refused 21" % name, v["A_REFUSED"], eq=21)
        wr("A", CMD=2)
        B().run(0.5)
    t.data = out
    return t


def G14():
    t = Test("G14", "NaN or 1E-30 in the kept old tuning (memory, as a client could write it), then Undo: refused, "
                    "the controller keeps its values (offline: memory writes)")
    if not offline():
        t.note("not run on this bench: memory writes need OPC UA")
        return t
    out = {}
    for name, attr, val in (("old Kp NaN", "roldkp", NAN), ("old Ti 1E-30", "roldti", 1e-30), ("old Td inf", "roldtd", INF)):
        fresh()
        prep("A")
        run_tune("A")
        wr("A", CMD=3)
        B().run(1)
        k = rd("A_KP", "A_TI", "A_TD")
        setattr(B().p.a_t, attr, val)
        wr("A", CMD=4)
        B().run(1)
        v = rd("A_KP", "A_TI", "A_TD", "A_OUT")
        out[name] = {"before": k, "after_undo": v}
        t.check("%s: Kp, Ti, Td unchanged by Undo" % name,
                all(not bad(v[n]) and abs(v[n] - k[n]) < 1e-9 for n in ("A_KP", "A_TI", "A_TD")), eq=True)
    t.data = out
    return t


def G15():
    t = Test("G15", "a group lock left over while no test runs (a client sets the other tuner's Running): starts are "
                    "not refused for ever. Here: the group lock is not stored, it is the OR of the other tuners' "
                    "Running in every call; loops A, B, R are in groups of their own")
    if not offline():
        t.note("offline only (memory write)")
        return t
    prep("A")
    B().p.b_t.running = True
    B().p.b_t.zcore.running = True
    B().run(0.5)
    wr("A", CMD=1)
    B().run(2)
    v = rd("A_STEP", "A_REFUSED")
    t.data = v
    t.check("the start is taken", v["A_STEP"], lo=1, hi=3)
    wr("A", CMD=2)
    B().run(1)
    return t


def G16():
    t = Test("G16", "two browsers open the pop-ups of two loops: each sees its own loop. Each loop has a pop-up page "
                    "of its own (TunerA, TunerB, ...: which page a browser shows is the browser's own) with its own "
                    "copy QA_*, QB_*; no shared selection variable. Here: both copies at once show their loop, a "
                    "change on B's page reaches B only, and no page binds another loop's copy or a selection")
    import re
    import hmi
    B().run(1)
    v = rd("QA_PV", "A_PV", "QB_PV", "B_PV", "QA_KP", "A_KP", "QB_KP", "B_KP")
    t.data = {"values": v}
    t.check("page A shows loop A, page B loop B, at the same time",
            abs(v["QA_PV"] - v["A_PV"]) < 1e-6 and abs(v["QB_PV"] - v["B_PV"]) < 1e-6
            and abs(v["QA_KP"] - v["A_KP"]) < 1e-6 and abs(v["QB_KP"] - v["B_KP"]) < 1e-6, eq=True)
    ka = rd("A_KP")["A_KP"]
    B().write(QB_KP100=int(round(v["B_KP"] * 100)) + 10)
    B().run(1)
    w = rd("A_KP", "B_KP", "QA_KP", "QB_KP")
    t.data["after_b"] = w
    t.check("Kp + 0.1 on B's page: B takes it, A keeps its own",
            abs(w["B_KP"] - (v["B_KP"] + 0.1)) < 0.006 and w["A_KP"] == ka and w["QB_KP"] == w["B_KP"], eq=True)
    B().write(QB_KP100=int(round(v["B_KP"] * 100)))
    B().run(1)
    pages = hmi.pages()
    binds = {p.name: sorted(set(re.findall(r"\bM\.(Q[A-Z0-9]*_|PSEL)", p.xml("x")))) for p in pages}
    t.data["page_binds"] = binds
    t.check("each pop-up page binds its own copy only, no page a selection variable",
            all(binds[hmi.popup_name(lp)] == ["Q%s_" % lp["tag"]] for lp in hmi.LOOPS)
            and not any("PSEL" in b for b in binds.values()), eq=True)
    return t


def G17():
    t = Test("G17", "NaN, infinity or 3E38 written into the MEMORY of the tuner and of the loop (step chain, timers, "
                    "peaks, kept result, integral, filter) in Idle, Relay and Result: the output never becomes no "
                    "number, a running test ends with its own abort code (20) and hands the loop back, memory is "
                    "thrown away (offline: memory writes)")
    if not offline():
        t.note("not run on this bench: memory writes need OPC UA")
        return t
    import tests as _t
    core = ["zemax", "zemin", "zp1", "zp2", "zp3", "za1", "za2", "za3", "zsumu", "znu", "zef", "zn", "znhi",
            "znlo", "ztup", "ztsw", "runt", "sett", "out0", "dz", "hz", "ku", "tu", "amp", "rku", "rtu", "ramp",
            "rh", "rd", "rout0", "halfmin", "stept", "zrunt", "zstept"]
    pid = ["zi", "out", "zx", "zxold", "sp", "zsimx"]
    out = {}
    for phase in ("idle", "relay", "result"):
        for val in (NAN, INF, 3e38):
            for i, (blk, names) in enumerate((("zcore", core), ("pid", pid))):
                fresh()
                prep("A", settle=60)
                if phase == "relay":
                    to_relay("A", cyc=1)
                elif phase == "result":
                    run_tune("A")
                for n in names:
                    o = B().p.a_t.zcore if blk == "zcore" else B().p.a_c
                    if hasattr(o, n):
                        setattr(o, n, val)
                xs = watch("A", ["A_OUT", "A_STEP", "A_TRK", "A_REASON"], 20, every=0.5)
                nn = sum(1 for x in xs if bad(x["A_OUT"]))
                key = "%s %s %s" % (phase, blk, val)
                out[key] = {"outputs_no_number": nn, "end": xs[-1]}
                ok = nn == 0
                if phase == "relay" and blk == "zcore":
                    ok = ok and xs[-1]["A_STEP"] == 9 and xs[-1]["A_REASON"] == 20 and not xs[-1]["A_TRK"]
                t.check("%s: %s" % (key, "no output that is no number" + (", aborted 20, let go"
                        if phase == "relay" and blk == "zcore" else "")), ok, eq=True)
                if phase == "result" and blk == "zcore":
                    kp0 = g("A", "KP")
                    wr("A", CMD=3)
                    B().run(1)
                    k = rd("A_KP", "A_TI", "A_TD", "A_OUT")
                    out[key]["after_apply"] = k
                    t.check("%s: Apply writes no value that is no number (or is refused)" % key,
                            not any(bad(k[n]) for n in k) and (k["A_KP"] == kp0 or k["A_KP"] > 0.0), eq=True)
    fresh()
    prep("A")
    r = run_tune("A")
    t.check("afterwards: a test gives a result", r["STEP"], eq=4)
    t.data = out
    return t


ALL = [G1, G2, G3, G4, G5, G6, G7, G8, G9, G10, G11, G12, G13, G14, G15, G16, G17]


def main(args):
    from bench import bench
    tests.B = bench()
    if os.environ.get("PIDTUNE_ASIS"):
        tests.RES = os.path.join(tests.RES, "asis")
    want = ALL if args == ["all"] else [f for f in ALL if f.__name__ in args]
    res = {}
    for f in want:
        print("==", f.__name__)
        fresh()
        try:
            t = f()
            res[f.__name__] = t.save()
        except Exception as e:                       # noqa: BLE001
            print("  ERROR %s: %s" % (type(e).__name__, e))
            res[f.__name__] = "ERROR"
    print(" ".join("%s %s" % kv for kv in res.items()))


if __name__ == "__main__":
    main(sys.argv[1:])
