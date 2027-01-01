#!/usr/bin/env python3
"""Test A6M: can a client's write land INSIDE a cycle, between a check and the next read of the same value? And if
it does, does a NaN written that way reach a block? On the controller, over OPC UA (as memtest.py) and REST.
(1) The probe: MAIN reads MC_X at the start and at the end of every call and counts the calls in which it changed
(MC_HIT); MC_BUSY adds loop rounds to make the call long. MC_X is written thousands of times at each length.
(2) The F22 way: with the call made long, NaN and the valid value written by turns, thousands of times, into the
in-out set values a block checks in place (TP1 OpSp in Auto, TS1 OpSpd and TZ1 OpPos in Man): the references must
never be no number and must stay where they were. (3) NaN written thousands of times into OUTPUT pins a block
reads back later in the call (TP1 Out and Sp, TA1 Pv): a number again a moment later, nowhere else a NaN. (4) Buttons:
start and stop pressed by turns over OPC UA into TM1 (MIDTEST_NB presses, default 300): none lost. Needs what memtest.py needs (UA_URL, UA_USER, UA_PASSWORD,
PXC_URL); N writes per step: MIDTEST_N (default 3000)."""
import asyncio
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import memtest                                      # noqa: E402
import tests                                        # noqa: E402

N = int(os.environ.get("MIDTEST_N", "3000"))
BUSY = (0, 100000, 400000)
NAN = float("nan")


async def run(T):
    from asyncua import ua
    c = await memtest.client()
    async with c:
        ns = await c.get_namespace_index(memtest.NS)

        def node(path):
            return c.get_node(ua.NodeId("Arp.Plc.Eclr/M." + path, ns))
        T.save("MC_BUSY")
        mcx = node("MC_X")
        for busy in BUSY:
            tests.wr(MC_BUSY=busy)
            time.sleep(1.0)
            v0 = tests.rd("MC_HIT", "MC_CALLS", "UPMS")
            t0 = time.time()
            for k in range(N):
                await mcx.write_attribute(ua.AttributeIds.Value, ua.DataValue(ua.Variant(k + 1, ua.VariantType.Int32)))
            dt = time.time() - t0
            v1 = tests.rd("MC_HIT", "MC_CALLS", "UPMS")
            calls = v1["MC_CALLS"] - v0["MC_CALLS"]
            T.samples.append(["probe", busy, N, round(dt, 2), calls, v1["MC_HIT"] - v0["MC_HIT"]])
            T.check("MC_BUSY %d: %d OPC UA writes of MC_X in %.1f s over %d calls (%.1f calls/s): calls hit inside"
                    % (busy, N, dt, calls, calls / dt), True, v1["MC_HIT"] - v0["MC_HIT"])
            v0 = tests.rd("MC_HIT", "MC_CALLS")
            t0 = time.time()
            for k in range(N // 10):
                tests.wr(MC_X=-(k + 1))
            dt = time.time() - t0
            v1 = tests.rd("MC_HIT", "MC_CALLS")
            T.check("MC_BUSY %d: %d REST writes of MC_X in %.1f s over %d calls: calls hit inside"
                    % (busy, N // 10, dt, v1["MC_CALLS"] - v0["MC_CALLS"]), True, v1["MC_HIT"] - v0["MC_HIT"])

        # (2) NaN by turns into the in-outs a block checks in place, the call made long
        memtest.setup(T)
        T.save(*tests.PID_FREE)
        T.set(**tests.PID_FREE)
        T.set(TP1_OpReset=True)
        T.set(TP1_OpMode=2, TP1_OpSp=50.0)
        T.set(TS1_OpMode=1, TZ1_OpMode=1)
        time.sleep(1.0)
        want = tests.rd("TP1_Sp", "TS1_SpdRef", "TZ1_PosRef", "TS1_OpSpd", "TZ1_OpPos")
        T.samples.append(["before", want])
        tests.wr(MC_BUSY=BUSY[-1])
        time.sleep(0.5)
        for pin, val in (("TP1_OpSp", 50.0), ("TS1_OpSpd", float(want["TS1_OpSpd"])),
                         ("TZ1_OpPos", float(want["TZ1_OpPos"]))):
            n = node(pin)
            bad = []
            t0 = time.time()
            for k in range(N):
                await n.write_attribute(ua.AttributeIds.Value, ua.DataValue(ua.Variant(NAN if k % 2 == 0 else val,
                                                                                       ua.VariantType.Float)))
                if k % 200 == 199:
                    v = tests.rd("TP1_Sp", "TP1_Out", "TS1_SpdRef", "TZ1_PosRef", "TZ1_Out")
                    if (any(tests.notnum(x) for x in v.values()) or memtest.off(v["TP1_Sp"], 50.0, 0.01)
                            or memtest.off(v["TS1_SpdRef"], float(want["TS1_SpdRef"]), 0.01)
                            or memtest.off(v["TZ1_PosRef"], float(want["TZ1_PosRef"]), 0.01)):
                        bad.append([k, v])
            await n.write_attribute(ua.AttributeIds.Value, ua.DataValue(ua.Variant(val, ua.VariantType.Float)))
            T.check("%s: %d writes, NaN and %.1f by turns, MC_BUSY %d (%.1f s): the references never no number and "
                    "where they were" % (pin, N, val, BUSY[-1], time.time() - t0), not bad, bad[:4])
        # (3) the same into OUTPUT pins the blocks read back later in the call: visible with OPC UA
        # visibility "all", like every block variable
        for pin, ref in (("fbTP1.Out", "TP1_Out"), ("fbTP1.Sp", "TP1_Sp"), ("fbTA1.Pv", "TA1_Pv")):
            n = node(pin)
            bad = []
            t0 = time.time()
            for k in range(N):
                await n.write_attribute(ua.AttributeIds.Value, ua.DataValue(ua.Variant(NAN, ua.VariantType.Float)))
                if k % 200 == 199:
                    time.sleep(0.3)                  # a few calls: the block must have thrown the NaN away
                    v = tests.rd("TP1_Sp", "TP1_Out", "TA1_Pv", "TS1_SpdRef", "TZ1_PosRef")
                    if any(tests.notnum(x) for x in v.values()):
                        bad.append([k, v])
            T.check("%s: %d NaN writes, MAIN's copy %s and the other references a number again within 0.3 s "
                    "(%.1f s)" % (pin, N, ref, time.time() - t0), not bad, bad[:4])
        # (4) buttons: presses written over OPC UA while the calls are long, start and stop by turns into
        # the motor's in-out pins (TM1, Man, Sim): every press is taken. The blocks before cleared a button
        # unconditionally a few statements after reading it: a press landing in between was lost
        tests.motor_clean(T)
        T.save("TM1_Sim", "TM1_OpMode", "TM1_MaxStarts")
        T.set(TM1_Sim=True, TM1_OpMode=1, TM1_MaxStarts=0)
        time.sleep(0.5)
        nb = int(os.environ.get("MIDTEST_NB", "300"))
        lost, t0 = [], time.time()
        nodes = {True: node("TM1_OpStart"), False: node("TM1_OpStop")}
        for k in range(nb):
            want = k % 2 == 0                        # start, then stop
            await nodes[want].write_attribute(ua.AttributeIds.Value, ua.DataValue(ua.Variant(True, ua.VariantType.Boolean)))
            t1, ok = time.time(), False
            while time.time() - t1 < 1.5:
                if bool(tests.rd("TM1_RunCmd")["TM1_RunCmd"]) == want:
                    ok = True
                    break
            if not ok:
                lost.append(k)
        T.check("TM1 buttons: %d presses over OPC UA, start and stop by turns, MC_BUSY %d (%.0f s): none lost"
                % (nb, BUSY[-1], time.time() - t0), not lost, lost[:10])
        T.set(TM1_OpStop=True)
        tests.wr(MC_BUSY=0)
        p = tests.page_notnum()
        T.check("page values that are no number", not p, p[:10])


def main():
    memtest.need_ua()
    T = tests.Test("A6M", " ".join(__doc__.split("Needs")[0].split()))
    T.save("RUN")
    err = None
    try:
        asyncio.run(run(T))
    except Exception as e:                           # noqa: BLE001
        err = "%s: %s" % (type(e).__name__, e)
    return T.finish(err)


if __name__ == "__main__":
    sys.exit(0 if main() == "pass" else 1)
