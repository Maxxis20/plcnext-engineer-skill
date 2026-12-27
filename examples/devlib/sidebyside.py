#!/usr/bin/env python3
"""Test SBS (the correction of the range rules): the PID block side by side with the plain law on the controller.

Needs the test build `DEVLIB_REF=1 python3 gen.py`: the LibPid of gen.REF_COMMIT (no integral limit) as LibPidRef,
instance fbTPR, fed with TP1's inputs in the same call; its output is on the page as TPR_Out. For each case: Man 40 %
to Auto with an error of +45 or -45 %, then ONE sample of the measurement 60 % off (made in the test build for
exactly one call: SBS_BAD, SBS_N, counted in SBS_SEEN; two REST writes landed between calls and proved nothing), Td 0 and Td 5 s. The outputs must agree before the sample and from 1 s after it (the D
filter time is Td / 10). An integral limit worked out from P or P + D of one call fails here: libcheck.py M13 shows
both earlier forms failing offline by 45 and 96 points.

Tests JMP and WRI (OPC UA) below use TP1's twin fbTPN of the same build.

    PXC_URL=https://<controller> DEVLIB_BUILD=<build> [UA_URL= UA_USER= UA_PASSWORD=] python3 sidebyside.py [SBS JMP WRI WRN WR2 WR2C]"""
import sys
import time

import tests


def main():
    T = tests.Test("SBS", " ".join(__doc__.split("Needs")[0].split()))
    err = None
    try:
        tests.rd("TPR_Out")
    except Exception as e:                           # noqa: BLE001
        print("SBS   error not the test build (DEVLIB_REF=1): %s" % e)
        return "error"
    try:
        for e in (45.0, -45.0):
            for td in (0.0, 5.0):
                pv = 50.0 - e                        # Dir FALSE: e = Sp - Pv
                tests.pid_clean(T, TP1_Kp=2.0, TP1_Ti=60.0, TP1_SpRate=0.0, TP1_OpSp=50.0, TP1_Pv=pv, TP1_OpOut=40.0)
                T.save("TP1_Td", "TP1_Dir", "TP1_OutLo", "TP1_OutHi", "TP1_SpLo", "TP1_SpHi", "TP1_PvLo", "TP1_PvHi")
                T.set(TP1_Td=td, TP1_Dir=False, TP1_OutLo=0.0, TP1_OutHi=100.0, TP1_SpLo=0.0, TP1_SpHi=100.0,
                      TP1_PvLo=0.0, TP1_PvHi=100.0)
                time.sleep(1.0)
                T.set(TP1_OpMode=2)
                n0 = len(T.samples)
                T.watch(["TP1_Out", "TPR_Out", "TP1_Pv"], None, 9.0, every=0.05)
                before = [abs(float(s["TP1_Out"]) - float(s["TPR_Out"])) for s in T.samples[n0:]]
                t_bad = tests.rd()["t"]
                seen0 = int(tests.rd("SBS_SEEN")["SBS_SEEN"])
                T.set(SBS_BAD=60.0 if pv < 50.0 else -60.0, SBS_N=1)       # one call, made by the test build
                n1 = len(T.samples)
                T.watch(["TP1_Out", "TPR_Out", "SBS_SEEN"], lambda s: int(s["SBS_SEEN"]) > seen0, 2.0, every=0.02)
                seen = int(tests.rd("SBS_SEEN")["SBS_SEEN"]) - seen0
                T.check("error %+g %%, Td %g: the bad sample reached exactly one call" % (e, td), seen == 1, seen)
                T.watch(["TP1_Out", "TPR_Out", "TP1_Pv"], None, 20.0, every=0.05)
                after = [abs(float(s["TP1_Out"]) - float(s["TPR_Out"])) for s in T.samples[n1:] if s["t"] >= t_bad + 1.0]
                last = T.samples[-1]
                T.check("error %+g %%, Td %g: outputs agree before the sample (max %.3f) and from 1 s after it (max %.3f; "
                        "20 s after: %.2f / %.2f)" % (e, td, max(before), max(after), float(last["TP1_Out"]),
                                                       float(last["TPR_Out"])),
                        max(before) < 0.01 and max(after) < 0.5, [max(before), max(after)])
                T.set(TP1_OpMode=1)
                time.sleep(0.3)
    except Exception as ex:                          # noqa: BLE001
        err = "%s: %s" % (type(ex).__name__, ex)
    return T.finish(err)


def setup(T, **kv):
    st = dict(TP1_Kp=2.0, TP1_Ti=60.0, TP1_SpRate=0.0, TP1_OpSp=50.0, TP1_Pv=40.0, TP1_OpOut=40.0)
    st.update({k: v for k, v in kv.items() if k in ("TP1_Pv", "TP1_OpOut")})
    tests.pid_clean(T, **st)
    T.save("TP1_Td", "TP1_Dir", "TP1_OutLo", "TP1_OutHi", "TP1_SpLo", "TP1_SpHi", "TP1_PvLo", "TP1_PvHi", "SBS_TW",
           "SBS_JUMP", "SBS_ONE")
    T.set(TP1_OutLo=0.0, TP1_OutHi=100.0, TP1_SpLo=0.0, TP1_SpHi=100.0, TP1_PvLo=0.0, TP1_PvHi=100.0,
          **{k: v for k, v in kv.items() if k not in ("TP1_Pv", "TP1_OpOut")})


def apart(T, n0, out="TP1_Out"):
    """the largest difference of TP1's output from its twin's since sample n0; an output that is no number counts 999"""
    d = [abs(float(x[out]) - float(x["TPN_Out"])) for x in T.samples[n0:] if "TPN_Out" in x and out in x]
    return max([y if y == y else 999.0 for y in d] or [999.0])


def jmp():
    """Test JMP: a jump of the measurement 0.3 s before Auto, made in the PLC (SBS_GO: TP1 sees SBS_JUMP,
    for one call if SBS_ONE, and goes to Auto 3 calls later, both counted), against TP1's twin fbTPN (this LibPid)
    that had the new measurement all along (a step) or never saw it (one sample): the outputs agree from Auto on.
    An integral set from Out - P - D kept the kick: up to 100 % off (libcheck M14 offline)."""
    T = tests.Test("JMP", " ".join(jmp.__doc__.split()))
    err = None
    try:
        cases = [(10.0, d, j, one) for d in (False, True) for j, one in ((20.0, False), (-20.0, False), (60.0, True),
                                                                         (-60.0, True))]
        cases += [(0.0, False, j, one) for j, one in ((20.0, False), (-20.0, False), (60.0, True), (-60.0, True))]
        for td, d, j, one in cases:
            setup(T, TP1_Td=td, TP1_Dir=d, SBS_TW=0.0 if one else j, SBS_JUMP=j, SBS_ONE=one)
            time.sleep(2.0)                          # D settles in Man
            c0 = tests.rd("SBS_SEEN", "SBS_AUTO")
            T.set(SBS_GO=True)
            n0 = len(T.samples)
            T.watch(["SBS_AUTO"], lambda x: int(x["SBS_AUTO"]) > int(c0["SBS_AUTO"]), 2.0, every=0.02)
            T.watch(["TP1_Out", "TPN_Out", "TP1_Mode"], None, 10.0, every=0.05)
            c1 = tests.rd("SBS_SEEN", "SBS_AUTO")
            w = apart(T, n0)
            last = T.samples[-1]
            T.check("Td %g, Dir %s, %s %+g 0.3 s before Auto: jump and Auto made once each in the PLC (%d, %d), the "
                    "output as the twin's from Auto on (worst %.3f; 10 s after: %.2f / %.2f)"
                    % (td, d, "one sample" if one else "step", j, int(c1["SBS_SEEN"]) - int(c0["SBS_SEEN"]),
                       int(c1["SBS_AUTO"]) - int(c0["SBS_AUTO"]), w, float(last["TP1_Out"]), float(last["TPN_Out"])),
                    int(c1["SBS_SEEN"]) - int(c0["SBS_SEEN"]) == 1 and int(c1["SBS_AUTO"]) - int(c0["SBS_AUTO"]) == 1
                    and w < 0.5, round(w, 3))
            T.set(SBS_GO=False, TP1_OpMode=1)
            time.sleep(0.3)
    except Exception as ex:                          # noqa: BLE001
        err = "%s: %s" % (type(ex).__name__, ex)
    return T.finish(err)


import asyncio                                       # noqa: E402


async def ua_write(path, add):
    """one write of fbTP1.<path> over OPC UA (needs the build with OPCUA_VISIBILITY=all): its value + add"""
    from asyncua import ua
    import memtest
    c = await memtest.client()
    async with c:
        ns = await c.get_namespace_index(memtest.NS)
        n = c.get_node(ua.NodeId("Arp.Plc.Eclr/M.fbTP1." + path, ns))
        for _ in range(10):                          # the proof the write landed: read back at once (the vote
            v = await n.read_value()                 # undoes it next call, so a read after the next call misses it:
            await n.write_attribute(ua.AttributeIds.Value,   # write again then, each write is one more for the vote)
                                    ua.DataValue(ua.Variant(v + add, ua.VariantType.Double)))
            back = await n.read_value()
            if abs(back - v - add) < 0.01:
                break
            await asyncio.sleep(0.03)
        await asyncio.sleep(0.5)
        later = await n.read_value()
        return v, back, later


async def ua_bad(path, x):
    """one value that is no number (NaN, +infinity, 2E12) into fbTP1.<path> over OPC UA: LREAL for the integral's
    copies, REAL for Out. Proof it landed: read back at once shows it (the guard repairs it in the next call: written
    again until a read shows it, at most 20 times)"""
    from asyncua import ua
    import memtest
    c = await memtest.client()
    async with c:
        ns = await c.get_namespace_index(memtest.NS)
        n = c.get_node(ua.NodeId("Arp.Plc.Eclr/M.fbTP1." + path, ns))
        vt = ua.VariantType.Float if path == "Out" else ua.VariantType.Double
        v = await n.read_value()
        back = v
        for _ in range(20):
            await n.write_attribute(ua.AttributeIds.Value, ua.DataValue(ua.Variant(x, vt)))
            back = await n.read_value()
            if back != back or abs(back) > 1.1e12:
                break
            await asyncio.sleep(0.03)
        await asyncio.sleep(0.5)
        later = await n.read_value()
        return v, back, later


async def ua_bad2(paths, x, fb="fbTP1"):
    """the same value that is no number into two copies of TP1's integral in ONE OPC UA write request; the proof
    both landed in the same call: one read of both shows both (written again until it does, at most 20 times)"""
    from asyncua import ua
    import memtest
    c = await memtest.client()
    async with c:
        ns = await c.get_namespace_index(memtest.NS)
        nodes = [c.get_node(ua.NodeId("Arp.Plc.Eclr/M.%s.%s" % (fb, p), ns)) for p in paths]
        both = False
        for _ in range(20):
            # one Write request with both, value only (the server refuses timestamps)
            sc = await c.uaclient.write_attributes([n.nodeid for n in nodes],
                                              [ua.DataValue(ua.Variant(x, ua.VariantType.Double)) for _ in nodes],
                                              ua.AttributeIds.Value)
            for x_ in sc:
                x_.check()                           # a refused write raises
            back = await c.read_values(nodes)
            if all(b != b or abs(b) > 1.1e12 for b in back):
                both = True
                break
            await asyncio.sleep(0.03)
        await asyncio.sleep(0.5)
        later = await c.read_values(nodes)
        return both, [str(b) for b in back], later


def wr2(control=False):
    """Test WR2 (two copies at once): two copies of TP1's integral written in one OPC UA request with the
    same value that is no number (NaN, +infinity, 2E12 beyond the band): 3 pairs x 3 values x (at the limit, Td 0;
    free, 0.3 s after a jump whose right output is 10 %, Td 10; at the limit with a jump 0.3 s before, Td 10), in
    Auto, against the twin fbTPN. A copy that is no number has no vote: two equal infinities must not win, two NaN
    must not drop the good third (another make of controller: 54 to 100 % off).
    WR2C, the control: the same test on a control build whose LibPid is the block before this guard (its copies
    checked one by one, not given a copy that is a number): TP1's output against the twin must come apart."""
    import asyncio
    fb, out = "fbTP1", "TP1_Out"
    T = tests.Test("WR2C" if control else "WR2", " ".join(wr2.__doc__.split()))
    err = None
    try:
        for case in ("at the limit", "free", "at the limit with a jump"):
            for pr in (("zI", "zI2"), ("zI", "zI3"), ("zI2", "zI3")):
                for name, x in (("NaN", float("nan")), ("+infinity", float("inf")), ("2E12", 2e12)):
                    lim = case != "free"
                    setup(T, TP1_Td=0.0 if case == "at the limit" else 10.0, TP1_Dir=False, SBS_TW=0.0,
                          SBS_JUMP=0.0, SBS_ONE=False, TP1_Pv=5.0 if lim else 50.0, TP1_OpOut=95.0 if lim else 40.0)
                    time.sleep(1.0)
                    T.set(TP1_OpMode=2)
                    time.sleep(5.0)
                    T.set(TP1_Pv=-5.0 if lim else 65.0)
                    time.sleep(2.0 if lim else 0.3)
                    if case == "at the limit with a jump":
                        T.set(TP1_Pv=-25.0)
                        time.sleep(0.3)
                    n0 = len(T.samples)
                    both, back, later = asyncio.run(ua_bad2(pr, x, fb))
                    T.stim.append({"t": tests.rd()["t"], "set": {"%s.%s, %s.%s" % (fb, pr[0], fb, pr[1]): "%s, one request" % name}})
                    T.check("%s, %s and %s: both %s landed in one call (read back %s; 0.5 s later %s)"
                            % (case, pr[0], pr[1], name, back, later), both, [back, later])
                    T.watch([out, "TPN_Out"], None, 3.0, every=0.05)
                    if lim:
                        T.set(TP1_Pv=50.0)
                    T.watch([out, "TPN_Out"], None, 8.0, every=0.05)
                    w = apart(T, n0, out)
                    T.check("%s, %s and %s both %s: the output as the twin's in every sample after (worst %.3f)"
                            % (case, pr[0], pr[1], name, w), w < 0.5, round(w, 3))
                    T.set(TP1_OpMode=1)
                    time.sleep(0.3)
    except Exception as ex:                          # noqa: BLE001
        err = "%s: %s" % (type(ex).__name__, ex)
    return T.finish(err)


def wrn():
    """Test WRN: a value that is no number (NaN, +infinity, 2E12 beyond the guard band)
    written over OPC UA into each copy of TP1's integral (zI, zI2, zI3) and into its output Out, IN Auto: the output
    at its limit (Man 95 to Auto at error +45 %, then 55 %; the error gone 3 s after the write) and 0.3 s after a
    jump whose right output is 10 % (Td 10). Against the twin fbTPN without the write: the outputs agree in every
    sample after it. Before the repair the guard threw the vote away: 10 points off at the limit, 7.9 after the jump
    (libcheck M15 offline)."""
    import asyncio
    T = tests.Test("WRN", " ".join(wrn.__doc__.split()))
    err = None
    try:
        for case in ("at the limit", "jump to 10 %"):
            for path in ("zI", "zI2", "zI3", "Out"):
                for name, x in (("NaN", float("nan")), ("+infinity", float("inf")), ("2E12", 2e12)):
                    lim = case == "at the limit"
                    setup(T, TP1_Td=0.0 if lim else 10.0, TP1_Dir=False, SBS_TW=0.0, SBS_JUMP=0.0, SBS_ONE=False,
                          TP1_Pv=5.0 if lim else 50.0, TP1_OpOut=95.0 if lim else 40.0)
                    time.sleep(1.0)
                    T.set(TP1_OpMode=2)
                    time.sleep(5.0)
                    T.set(TP1_Pv=-5.0 if lim else 65.0)
                    time.sleep(2.0 if lim else 0.3)
                    n0 = len(T.samples)
                    v, back, later = asyncio.run(ua_bad(path, x))
                    T.stim.append({"t": tests.rd()["t"], "set": {"fbTP1." + path: "%s over OPC UA" % name}})
                    T.check("%s, %s: the %s landed (read back at once %s, was %.3f; 0.5 s later %.3f)"
                            % (case, path, name, back, v, later), back != back or abs(back) > 1.1e12, [v, str(back), later])
                    T.watch(["TP1_Out", "TPN_Out"], None, 3.0, every=0.05)
                    if lim:
                        T.set(TP1_Pv=50.0)
                    T.watch(["TP1_Out", "TPN_Out"], None, 8.0, every=0.05)
                    w = apart(T, n0)
                    last = T.samples[-1]
                    T.check("%s, %s written %s in Auto: the output as the twin's in every sample after (worst %.3f; "
                            "at the end %.2f / %.2f)" % (case, path, name, w, float(last["TP1_Out"]),
                                                         float(last["TPN_Out"])), w < 0.5, round(w, 3))
                    T.set(TP1_OpMode=1)
                    time.sleep(0.3)
    except Exception as ex:                          # noqa: BLE001
        err = "%s: %s" % (type(ex).__name__, ex)
    return T.finish(err)


def wri():
    """Test WRI: one copy of TP1's integral written over OPC UA IN Auto, where working it back from the
    output fails: the output at its limit (Man 95 to Auto at error +45 %, then 55 %; the error gone 3 s after the
    write) and 0.3 s after a jump whose right output is 10 % (Td 10). Against the twin fbTPN without the write: the
    outputs agree in every sample after it. The single-copy restart was 10 and 100 % off (libcheck M15 offline)."""
    import asyncio
    T = tests.Test("WRI", " ".join(wri.__doc__.split()))
    err = None
    try:
        for case in ("at the limit", "jump to 10 %"):
            for copy in ("zI", "zI3"):
                lim = case == "at the limit"
                setup(T, TP1_Td=0.0 if lim else 10.0, TP1_Dir=False, SBS_TW=0.0, SBS_JUMP=0.0, SBS_ONE=False,
                      TP1_Pv=5.0 if lim else 50.0, TP1_OpOut=95.0 if lim else 40.0)
                time.sleep(1.0)
                T.set(TP1_OpMode=2)
                time.sleep(5.0)
                T.set(TP1_Pv=-5.0 if lim else 65.0)
                time.sleep(2.0 if lim else 0.3)
                n0 = len(T.samples)
                v, back, later = asyncio.run(ua_write(copy, 5.0))
                T.stim.append({"t": tests.rd()["t"], "set": {"fbTP1." + copy: "%.3f + 5 over OPC UA" % v}})
                T.check("%s, %s: the write landed (read back at once %.3f, was %.3f; 0.5 s later %.3f)"
                        % (case, copy, back, v, later), abs(back - v - 5.0) < 0.01, [v, back, later])
                T.watch(["TP1_Out", "TPN_Out"], None, 3.0, every=0.05)
                if lim:
                    T.set(TP1_Pv=50.0)
                T.watch(["TP1_Out", "TPN_Out"], None, 8.0, every=0.05)
                w = apart(T, n0)
                last = T.samples[-1]
                T.check("%s, %s written +5 in Auto: the output as the twin's in every sample after (worst %.3f; at the "
                        "end %.2f / %.2f)" % (case, copy, w, float(last["TP1_Out"]), float(last["TPN_Out"])),
                        w < 0.5, round(w, 3))
                T.set(TP1_OpMode=1)
                time.sleep(0.3)
    except Exception as ex:                          # noqa: BLE001
        err = "%s: %s" % (type(ex).__name__, ex)
    return T.finish(err)


if __name__ == "__main__":
    which = sys.argv[1:] or ["SBS", "JMP", "WRI", "WRN", "WR2"]
    v = [{"SBS": main, "JMP": jmp, "WRI": wri, "WRN": wrn, "WR2": wr2, "WR2C": lambda: wr2(True)}[w]() for w in which]
    sys.exit(0 if all(x == "pass" for x in v) else 1)
