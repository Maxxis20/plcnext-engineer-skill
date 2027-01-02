#!/usr/bin/env python3
"""Test SBS (the correction of the range rules): the PID block side by side with the plain law on the controller.

Needs the test build `DEVLIB_REF=1 python3 gen.py`: the LibPid of gen.REF_COMMIT (no integral limit) as LibPidRef,
instance fbTPR, fed with TP1's inputs in the same call; its output is on the page as TPR_Out. For each case: Man 40 %
to Auto with an error of +45 or -45 %, then ONE sample of the measurement 60 % off (made in the test build for
exactly one call: SBS_BAD, SBS_N, counted in SBS_SEEN; two REST writes landed between calls and proved nothing), Td 0 and Td 5 s. The outputs must agree before the sample and from 1 s after it (the D
filter time is Td / 10). An integral limit worked out from P or P + D of one call fails here: libcheck.py M13 shows
both earlier forms failing offline by 45 and 96 points.

Tests JMP and WRI (OPC UA) below use TP1's twin fbTPN of the same build.

    PXC_URL=https://<controller> DEVLIB_BUILD=<build> [UA_URL= UA_USER= UA_PASSWORD=] python3 sidebyside.py [SBS JMP WRI WRN WR2 WR2C WRT WRTC WRL]"""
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


def apart(T, n0, out="TP1_Out", twin="TPN_Out"):
    """the largest difference of TP1's output from its twin's since sample n0; an output that is no number counts 999"""
    d = [abs(float(x[out]) - float(x[twin])) for x in T.samples[n0:] if twin in x and out in x]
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


async def ua_ahead(fb, days=10.0, outs=()):
    """both copies of the time of the last call (zCEtOld, zCEtOl2) of M.<fb> set `days` ahead of its timer (zCEt) in
    ONE OPC UA write request. The unit of TIME on the server is measured first (zCEt over 1 s of wall time). Proof
    both landed before a call undid them: one read of both shows both ahead (written again until it does, at most 20
    times). Returns (landed, unit in ms, the values read back, the type)"""
    from asyncua import ua
    import memtest
    c = await memtest.client()
    async with c:
        ns = await c.get_namespace_index(memtest.NS)
        node = lambda v: c.get_node(ua.NodeId("Arp.Plc.Eclr/M.%s.%s" % (fb, v), ns))   # noqa: E731
        et, old, ol2 = node("zCEt"), node("zCEtOld"), node("zCEtOl2")
        vt = await old.read_data_type_as_variant_type()
        a = await et.read_value()
        t0 = time.time()
        await asyncio.sleep(1.0)
        b = await et.read_value()
        per_ms = (b - a) / ((time.time() - t0) * 1000.0)            # TIME units per ms of wall time
        unit = 1.0 if 0.5 < per_ms < 2.0 else (1e6 if 5e5 < per_ms < 2e6 else per_ms)
        add = int(days * 86400000 * unit)
        landed, back = False, []
        for _ in range(20):
            now = await et.read_value()
            v = ua.DataValue(ua.Variant(now + add, vt))
            sc = await c.uaclient.write_attributes([old.nodeid, ol2.nodeid], [v, v], ua.AttributeIds.Value)
            for x_ in sc:
                x_.check()
            back = await c.read_values([et, old, ol2])
            if back[1] - back[0] > add / 2 and back[2] - back[0] > add / 2:
                landed = True
                break
            await asyncio.sleep(0.03)
        # what the next calls made of it: the step in whole ms of the last three calls (zCMs1..3), in s (zCIv1..3),
        # the step counted (zCyc) and the outputs `outs`, read for about 0.6 s right after the write
        seen = []
        probe = [node(v) for v in ("zCMs1", "zCMs2", "zCMs3", "zCIv1", "zCIv2", "zCIv3", "zCyc")]
        probe += [c.get_node(ua.NodeId("Arp.Plc.Eclr/M.%s" % o, ns)) for o in outs]   # outputs, a twin's too
        for _ in range(20):
            seen.append([round(float(x), 4) for x in await c.read_values(probe)])
            await asyncio.sleep(0.03)
        ua_ahead.seen = seen
        return landed, unit, [str(x) for x in back], str(vt)


def wrt(control=False):
    """Test WRT (a step that would be negative): both copies of the time of the last call (zCEtOld, zCEtOl2) written
    10 days ahead of the block's timer in ONE OPC UA request, so that the true time since the last call comes out
    about -10 days. On the TS 0 instances of the test build (every plant instance gets TS, the task, and never uses
    the measured step): (a) fbTW0 (LibPid, TP1's inputs) in Auto with an error (Kp 2, Ti 60, PV 48, set value 50):
    its output as its twin's (fbTWN, TS 0, same inputs, not written) in every sample after, within 0.5 points; (b)
    fbTQ0 (LibTotal, TQ1's inputs) at a steady flow of 10 per s: Total and TotalDay never go down and gain no more
    than the flow over the time watched plus 30 s (the longest step a call may count). Right after each write the
    step of the next calls is read (zCMs1..3, zCIv1..3, zCyc): what the controller makes of the negative time
    difference, measured. WRTC: the same test on the control build (the blocks before the lower bound of the step),
    its own record. A first version watched TP1 and TQ1, which have TS 0.1: it tested nothing (records in the lab)."""
    import asyncio
    T = tests.Test("WRTC" if control else "WRT", " ".join(wrt.__doc__.split()))
    err = None
    try:
        setup(T, TP1_Td=0.0, TP1_Dir=False, SBS_TW=0.0, SBS_JUMP=0.0, SBS_ONE=False, TP1_Pv=48.0, TP1_OpOut=50.0)
        time.sleep(1.0)
        T.set(TP1_OpMode=2)
        time.sleep(3.0)
        n0 = len(T.samples)
        landed, unit, back, vt = asyncio.run(ua_ahead("fbTW0", outs=("fbTW0.Out", "fbTWN.Out")))
        probe = ua_ahead.seen
        T.stim.append({"t": tests.rd()["t"], "set": {"fbTW0.zCEtOld, fbTW0.zCEtOl2": "10 days ahead, one request"}})
        T.stim.append({"note": "TW0 right after the write: zCMs1..3 (ms), zCIv1..3 (s), zCyc (s), Out, twin's Out; "
                               "TIME over OPC UA: type %s, %g units per ms" % (vt, unit), "seen": probe})
        T.check("TW0: both copies 10 days ahead landed in one call (read back zCEt, zCEtOld, zCEtOl2: %s)" % back,
                landed, back)
        T.watch(["TW0_Out", "TWN_Out"], None, 5.0, every=0.05)
        w = max([apart(T, n0, "TW0_Out", "TWN_Out")] + [abs(r[7] - r[8]) if r[7] == r[7] else 999.0 for r in probe])
        T.check("TW0: the output as the twin's in every sample after, right after the write too (worst %.3f)" % w,
                w < 0.5, round(w, 3))
        T.set(TP1_OpMode=1)
        T.set(TQ1_Flow=10.0)
        time.sleep(2.0)
        a = tests.rd("TQ0_Total", "TQ0_TotalDay")
        landed, unit, back, vt = asyncio.run(ua_ahead("fbTQ0", outs=("fbTQ0.Total", "fbTQ0.TotalDay")))
        probe = ua_ahead.seen
        T.stim.append({"t": tests.rd()["t"], "set": {"fbTQ0.zCEtOld, fbTQ0.zCEtOl2": "10 days ahead, one request"}})
        T.stim.append({"note": "TQ0 right after the write: zCMs1..3 (ms), zCIv1..3 (s), zCyc (s), Total, TotalDay; "
                               "TIME over OPC UA: type %s, %g units per ms" % (vt, unit), "seen": probe})
        T.check("TQ0: both copies 10 days ahead landed in one call (read back %s)" % back, landed, back)
        seen = [a]
        end = time.time() + 3.0
        while time.time() < end:
            seen.append(tests.rd("TQ0_Total", "TQ0_TotalDay"))
            time.sleep(0.05)
        T.samples += seen
        span = (seen[-1]["t"] - a["t"])
        for k, n in ((7, "TQ0_Total"), (8, "TQ0_TotalDay")):   # in time order: before, right after (probe), REST
            vals = [float(seen[0][n])] + [r[k] for r in probe] + [float(x[n]) for x in seen[1:]]
            down = min(y - x for x, y in zip(vals, vals[1:]))
            gain = vals[-1] - vals[0]
            T.check("%s never goes down, right after the write too (largest fall %.3f) and gains at most 10 x "
                    "(%.1f s + 30 s) (gain %.1f)" % (n, -min(down, 0.0), span, gain),
                    down >= -1e-3 and gain <= 10.0 * (span + 30.0) + 1e-3, [round(down, 3), round(gain, 3), round(span, 2)])
        T.set(TQ1_Flow=0.0)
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


async def ua_put(path, value, kind):
    """one write of fbTP1.<path> over OPC UA: value as kind "bool" or "real"; read back at once (written again until
    the read shows it, at most 10 times: the vote undoes it next call); returns (before, back, 0.5 s later)"""
    from asyncua import ua
    import memtest
    vt = ua.VariantType.Boolean if kind == "bool" else ua.VariantType.Float
    c = await memtest.client()
    async with c:
        ns = await c.get_namespace_index(memtest.NS)
        n = c.get_node(ua.NodeId("Arp.Plc.Eclr/M.fbTP1." + path, ns))
        v = await n.read_value()
        back = v
        for _ in range(10):
            await n.write_attribute(ua.AttributeIds.Value, ua.DataValue(ua.Variant(value, vt)))
            back = await n.read_value()
            if (back == value) if kind == "bool" else abs(back - value) < 0.01:
                break
            await asyncio.sleep(0.03)
        await asyncio.sleep(0.5)
        later = await n.read_value()
        return v, back, later


def wrl():
    """Test WRL (2.1.0, L5): one copy of each new memory of LibPid's release behind a fault written over OPC UA:
    zEf / zEf3 (the error when the fault came, +20) and zCan / zCan3 (the right to the missed part, FALSE) during the
    fault, zMiss / zMiss3 (the part still to come, +20) 1 s into the fade. TP1 in Auto, Kp 2, Ti 60 s (tau 6 s), set
    value 50, PV 50, then PvBad TRUE (BadAct 0, output held) and the PV 40 during a fault of 3 s, then good: the
    missed P part (Kp x 10 = 20 points) fades in. Against the twin fbTPN (the same PvBad, no write): the outputs agree
    in every sample after the write (limit 0.5 points). Each memory is kept three times, two that agree win, so one
    written copy must change nothing. The memories are new in 2.1.0: there is no build before with them (no GUARD)."""
    import asyncio
    T = tests.Test("WRL", " ".join(wrl.__doc__.split()))
    err = None
    try:
        for copy, val, kind, when in (("zEf", 20.0, "real", "fault"), ("zEf3", 20.0, "real", "fault"),
                                      ("zCan", False, "bool", "fault"), ("zCan3", False, "bool", "fault"),
                                      ("zMiss", 20.0, "real", "fade"), ("zMiss3", 20.0, "real", "fade")):
            setup(T, TP1_Td=0.0, TP1_Dir=False, SBS_TW=0.0, SBS_JUMP=0.0, SBS_ONE=False, TP1_Pv=50.0,
                  TP1_OpOut=40.0)
            T.save("TP1_PvBad", "TP1_BadAct")
            T.set(TP1_BadAct=0, TP1_PvBad=False)
            time.sleep(0.5)
            T.set(TP1_OpMode=2)
            time.sleep(3.0)
            n0 = len(T.samples)
            T.set(TP1_PvBad=True)
            time.sleep(0.5)
            T.set(TP1_Pv=40.0)
            time.sleep(1.0)
            if when == "fault":
                v, back, later = asyncio.run(ua_put(copy, val, kind))
                T.stim.append({"t": tests.rd()["t"], "set": {"fbTP1." + copy: "%s over OPC UA" % val}})
                time.sleep(1.0)
                T.set(TP1_PvBad=False)
            else:
                time.sleep(1.5)
                T.set(TP1_PvBad=False)
                time.sleep(1.0)
                v, back, later = asyncio.run(ua_put(copy, val, kind))
                T.stim.append({"t": tests.rd()["t"], "set": {"fbTP1." + copy: "%s over OPC UA" % val}})
            landed = (back == val) if kind == "bool" else abs(back - val) < 0.01
            T.check("%s (%s): the write landed (read back at once %s, was %s; 0.5 s later %s)"
                    % (copy, when, back, v, later), landed, [v, back, later])
            T.watch(["TP1_Out", "TPN_Out", "TP1_PvBad"], None, 15.0, every=0.05)
            w = apart(T, n0)
            last = T.samples[-1]
            T.check("%s written in the %s: the output as the twin's in every sample (worst %.3f; at the end %.2f / "
                    "%.2f)" % (copy, when, w, float(last["TP1_Out"]), float(last["TPN_Out"])), w < 0.5, round(w, 3))
            T.set(TP1_OpMode=1, TP1_PvBad=False)
            time.sleep(0.3)
    except Exception as ex:                          # noqa: BLE001
        err = "%s: %s" % (type(ex).__name__, ex)
    return T.finish(err)


if __name__ == "__main__":
    which = sys.argv[1:] or ["SBS", "JMP", "WRI", "WRN", "WR2"]
    if set(which) & {"WRI", "WRN", "WR2", "WR2C", "WRT", "WRTC", "WRL"}:
        import memtest
        memtest.need_ua()                        # before any test: an empty password must not run half the list
    v = [{"SBS": main, "JMP": jmp, "WRI": wri, "WRN": wrn, "WR2": wr2, "WR2C": lambda: wr2(True), "WRT": wrt, "WRTC": lambda: wrt(True), "WRL": wrl}[w]() for w in which]
    sys.exit(0 if all(x == "pass" for x in v) else 1)
