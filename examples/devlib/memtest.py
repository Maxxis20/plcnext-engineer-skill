#!/usr/bin/env python3
"""Test A4D: NaN, +infinity, -infinity and 3E38 written from OUTSIDE into the MEMORY of every library block (its REAL outputs,
internal and retained variables, a motor's start ages), as an OPC UA client can when the controller publishes block
internals (OPC UA visibility "All", program.json "opcua": {"visibility": "all"}, and a user who may write).
Past every input guard. With the plant running, a test drive running at 80 %, a fail-open test valve at 60 % and a
test motor stopped in Auto, a test measurement at 75 % with a slow filter (60 s). Expected: the controller runs on, every spoiled variable is a number again a moment later
(thrown away by the block, guards.py), no page value is no number, the drive and the valve keep their references
(a thrown-away reference starts again from the feedback, not from 0), the measurements keep their values (a
thrown-away output and filter start again from the measurement, not from 0), the stopped motor does not start. Then a
parameter that is no number in every call over a warm start: the block goes on with its retained last good number.

Needs: pip install asyncua; the controller's OPC UA server switched on and reachable; a user that may write:
    UA_URL=opc.tcp://<controller>:4840 UA_USER=<user> UA_PASSWORD=<password> PXC_URL=https://<controller> \\
    DEVLIB_BUILD=<build> python3 memtest.py
(UA_PASSWORD through your secret manager's runner, as for the other scripts.) The client makes its own certificate
in the system's temp folder; the server must accept it (an empty trust store accepts any).
"""
import asyncio
import os
import sys
import tempfile
import time
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gen                                          # noqa: E402
import guards                                       # noqa: E402
import tests                                        # noqa: E402

NS = "http://phoenixcontact.com/OpcUA/PLCnext/GlobalDataSpace/"
KINDS = (("NaN", float("nan")), ("+inf", float("inf")), ("-inf", float("-inf")), ("3E38", 3.0e38))


def memory(typ):
    """the REAL and LREAL memory of a block type, as guards.py guards it; and the name of its start-age array, if any"""
    ds = guards.decls(typ)
    out = [d[1] for d in ds if d[2] in ("REAL", "LREAL") and d[0] not in ("VAR_INPUT", "VAR_IN_OUT")
           and not d[1].startswith(("zg", "zi"))]
    return out, guards.SPEC.get(typ, {}).get("ages")


def lreal(typ):
    """the LREAL memory of a block type (slow memories, f32check.py)"""
    return {d[1] for d in guards.decls(typ) if d[2] == "LREAL"}


def need_ua():
    """stop before any connection when the OPC UA login is incomplete: a secret runner started without the secret's
    folder gives no error and no variable, and the server answers an empty password only with BadIdentityTokenInvalid"""
    miss = [n for n in ("UA_URL", "UA_USER", "UA_PASSWORD") if not os.environ.get(n)]
    if miss:
        raise SystemExit("OPC UA: %s empty or not set; nothing was connected (is the secret runner given the "
                         "secret's folder?)" % ", ".join(miss))


async def client():
    need_ua()
    from asyncua import Client, ua
    import logging
    # its check of our self-made certificate logs the name of the machine the test runs on: nothing a record needs
    logging.getLogger("asyncua.crypto.uacrypto").setLevel(logging.ERROR)
    from asyncua.crypto.cert_gen import setup_self_signed_certificate
    from asyncua.crypto.security_policies import SecurityPolicyBasic256Sha256
    from cryptography.x509.oid import ExtendedKeyUsageOID
    d = Path(tempfile.gettempdir())
    key, cert = d / "devlib-memtest-key.pem", d / "devlib-memtest-cert.der"
    await setup_self_signed_certificate(key, cert, "urn:devlib:memtest", "memtest", [ExtendedKeyUsageOID.CLIENT_AUTH], {})
    c = Client(os.environ["UA_URL"], timeout=10)
    c.application_uri = "urn:devlib:memtest"
    c.set_user(os.environ["UA_USER"])
    c.set_password(os.environ["UA_PASSWORD"])
    await c.set_security(SecurityPolicyBasic256Sha256, str(cert), str(key), mode=ua.MessageSecurityMode.SignAndEncrypt)
    return c


def setup(T):
    """the plant running; TM1 stopped in Auto (AutoCmd off): it must not start; TS1 running in Auto at 80 %
    (no deviation supervision, the feedback written by the test); TZ1, fail open, in Auto at 60 %: their references
    must not move"""
    T.save(*tests.MOTOR_FREE, *tests.VSD_FREE, *tests.VALVEPOS_FREE, *tests.ANALOG_FREE)
    T.set(RUN=True)
    T.set(**tests.MOTOR_FREE)
    T.set(**tests.VSD_FREE)
    T.set(**tests.VALVEPOS_FREE)
    T.set(**tests.ANALOG_FREE)
    T.set(TA1_Raw=16.0, TA1_FiltT=0.0)            # 75 %, settled at once; then a slow filter: an output or filter
    time.sleep(0.5)                               # memory thrown away to 0 would climb back from 0 slowly (60 s)
    T.set(TA1_FiltT=60.0)
    time.sleep(0.3)
    T.set(TM1_OpReset=True, TS1_OpReset=True, TZ1_OpReset=True)
    T.set(TM1_OpMode=2, TM1_AutoCmd=False)
    T.set(TS1_SpdDevLim=0.0, TS1_RampUp=50.0, TS1_AutoSpd=80.0, TS1_SpdFb=80.0, TS1_RunFb=True, TS1_OpMode=2,
          TS1_AutoCmd=True)
    # TZ1 to 60 % at once (a slow reference against a feedback already at 60 % is a position deviation, fault 1),
    # the fault of the way there reset, then the slow rate: a reference thrown away to 0 would show as a slow move
    # (a fault 1 resets only at the fail position: the feedback is there first)
    T.set(TZ1_FailPos=100.0, TZ1_PosRate=1000.0, TZ1_PosFb=100.0, TZ1_OpMode=2)
    time.sleep(0.3)
    T.set(TZ1_OpReset=True)
    time.sleep(0.3)
    T.set(TZ1_AutoPos=60.0, TZ1_PosFb=60.0)
    T.watch(["TZ1_PosRef"], lambda s: abs(s["TZ1_PosRef"] - 60.0) < 0.01, 20)
    T.set(TZ1_PosRate=2.0)
    names = ["TS1_SpdRef", "TS1_Fault", "TZ1_PosRef", "TZ1_Out", "TZ1_Fault", "TM1_RunCmd", "TA1_Pv", "TA1_LL",
             "LT01_Pv", "LT01_PvMeas"]
    s = T.watch(names, lambda s: s["TS1_SpdRef"] > 79.99 and not s["TS1_Fault"] and abs(s["TZ1_PosRef"] - 60.0) < 0.01
                and abs(s["TZ1_Out"] - 60.0) < 0.01 and not s["TZ1_Fault"] and not s["TM1_RunCmd"]
                and abs(s["TA1_Pv"] - 75.0) < 0.1 and not s["TA1_LL"] and abs(s["LT01_Pv"] - s["LT01_PvMeas"]) < 2.0, 60)
    T.check("before: TS1 running at 80 %, TZ1 at 60 %, both without fault, TM1 stopped in Auto, TA1 at 75 % "
            "(filter 60 s), LT01 at its measurement", bool(s), s or tests.rd(*names))


REFS = ["TS1_SpdRef", "TZ1_PosRef", "TZ1_Out", "TM1_RunCmd", "TA1_Pv", "TA1_LL", "LT01_Pv", "LT01_PvMeas"]


def off(x, want, tol=1.0):
    """x no number (REST gives a NaN as text) or more than tol away from want"""
    return tests.notnum(x) or abs(float(x) - want) > tol


async def run(T):
    from asyncua import ua
    c = await client()
    devs = gen.load()["devices"]
    nvar = sum(len(memory(x["type"])[0]) for x in devs)
    narr = sum(1 for x in devs if memory(x["type"])[1])
    async with c:
        ns = await c.get_namespace_index(NS)

        def node(path):
            return c.get_node(ua.NodeId("Arp.Plc.Eclr/M." + path, ns))
        setup(T)
        written, kept, refused, moved = 0, [], [], []
        t0 = tests.rd()["t"]
        saved = {}                                   # the start ages, written back at the end: a spoiled age counts
        for x in devs:                               # as a start just now, and the guard is right to; but the motors
            ages = memory(x["type"])[1]              # (P01 of the demo plant) would then be held off for StartWin,
            if ages:                                 # and the tests after this one would fail on that (P1, 2026-12-26)
                saved[x["tag"]] = await node("fb%s.%s" % (x["tag"], ages)).read_value()
        for what, val in KINDS:
            for x in devs:
                mem, ages = memory(x["type"])
                for m in mem:
                    n = node("fb%s.%s" % (x["tag"], m))
                    vt = ua.VariantType.Double if m in lreal(x["type"]) else ua.VariantType.Float   # an LREAL takes a Double only
                    try:
                        await n.write_attribute(ua.AttributeIds.Value, ua.DataValue(ua.Variant(val, vt)))
                        written += 1
                    except Exception as e:           # noqa: BLE001
                        refused.append(["fb%s.%s" % (x["tag"], m), what, type(e).__name__])
                if ages:
                    n = node("fb%s.%s" % (x["tag"], ages))
                    a = [val] * len(await n.read_value())          # all 32 start ages
                    await n.write_attribute(ua.AttributeIds.Value, ua.DataValue(ua.Variant(a, ua.VariantType.Double)))   # LREAL ages
                    written += 1
            time.sleep(0.5)                          # a few cycles
            v = tests.rd(*REFS)
            T.samples.append([what, v])
            if (off(v["TS1_SpdRef"], 80.0) or off(v["TZ1_PosRef"], 60.0) or off(v["TZ1_Out"], 60.0)
                    or v["TM1_RunCmd"] or off(v["TA1_Pv"], 75.0) or v["TA1_LL"]
                    or tests.notnum(v["LT01_PvMeas"]) or off(v["LT01_Pv"], float(v["LT01_PvMeas"]), 2.0)):
                moved.append([what, v])
            for x in devs:
                mem, ages = memory(x["type"])
                for m in mem:
                    v = await node("fb%s.%s" % (x["tag"], m)).read_value()
                    if tests.notnum(v):
                        kept.append(["fb%s.%s" % (x["tag"], m), what, v])
                if ages:
                    a = await node("fb%s.%s" % (x["tag"], ages)).read_value()
                    if any(tests.notnum(v) or v < 0 for v in a):
                        kept.append(["fb%s.%s" % (x["tag"], ages), what, [v for v in a if tests.notnum(v)][:2]])
        t1 = tests.rd()["t"]
        T.check("%d REAL variables and %d start-age arrays x %d kinds: %d writes, none refused by the server"
                % (nvar, narr, len(KINDS), written), not refused, refused[:10])
        T.check("half a second later: memory variables still no number (none expected)", not kept, kept[:10])
        T.check("the controller ran on", t1 - t0 > 1.0, round(t1 - t0, 1))
        for tag, a in saved.items():
            await node("fb%s.%s" % (tag, guards.SPEC[next(x["type"] for x in devs if x["tag"] == tag)]["ages"])).write_attribute(
                ua.AttributeIds.Value, ua.DataValue(ua.Variant([min(v + t1 - t0, 1000000.0) for v in a], ua.VariantType.Double)))
        back = {tag: await node("fb%s.%s" % (tag, guards.SPEC[next(x["type"] for x in devs if x["tag"] == tag)]["ages"])).read_value()
                for tag in saved}
        T.check("start ages written back (%d motors)" % len(saved),
                all(abs(b[i] - min(saved[t][i] + t1 - t0, 1000000.0)) < 30.0 for t, b in back.items() for i in range(len(b))),
                {t: b[:3] for t, b in back.items()})
        p = tests.page_notnum()
        T.check("page values that are no number", not p, p[:10])
        T.check("TS1 SpdRef stays at 80 %, TZ1 PosRef and Out at 60 % (within 1 %), TM1 does not start; TA1 Pv at "
                "75 % (within 1 %, filter 60 s: Pv and filter spoiled together), no LL; LT01 Pv at its measurement "
                "(within 2 %)", not moved, moved[:4])
    await retained(T)


async def retained(T):
    """a parameter that is no number over a warm start: the block goes on with its RETAINED last good number. LIC01
    Kp 2.7, then no number in every call (hook T_PINSET, kept over the warm start), warm start: fbLIC01.zgKp 2.7"""
    from asyncua import ua
    T.save("LIC01_Kp", "T_PINSET", "T_PINK")
    T.set(LIC01_Kp=2.7)
    time.sleep(0.5)
    tests.wr(T_PINK=1, T_PINSET=gen.gpars(gen.load()).index("LIC01_Kp") + 1)
    time.sleep(1.0)
    tests.warmstart(T)
    time.sleep(3.0)
    c = await client()
    async with c:
        ns = await c.get_namespace_index(NS)
        try:
            z = await c.get_node(ua.NodeId("Arp.Plc.Eclr/M.fbLIC01.zgKp", ns)).read_value()
        except Exception as e:                       # blocks without the guard have no copy
            z = "no zgKp: %s" % type(e).__name__
    v = tests.rd("LIC01_Out", "LIC01_ParLim", "T_PINSET")
    T.samples.append([z, v])
    T.check("Kp no number over a warm start: the block's retained copy zgKp 2.7, Out a number, ParLim",
            not off(z, 2.7, 1e-5) and not tests.notnum(v["LIC01_Out"]) and v["LIC01_ParLim"] and v["T_PINSET"] > 0, [z, v])
    tests.wr(T_PINSET=0)


def main():
    need_ua()
    T = tests.Test("A4D", " ".join(__doc__.split("Past every")[0].split()))
    T.save("RUN")
    err = None
    try:
        asyncio.run(run(T))
    except Exception as e:                           # noqa: BLE001
        err = "%s: %s" % (type(e).__name__, e)
    return T.finish(err)


if __name__ == "__main__":
    sys.exit(0 if main() == "pass" else 1)
