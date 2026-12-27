#!/usr/bin/env python3
"""Unused library pins in the PLC: the inputs of the library blocks that the station does not use, written by a client.

Needs a build of the same sources with OPC UA visibility "all" (OPCUA_VISIBILITY=all python3 gen.py; the example
itself sets none, so as delivered no client reaches these pins). For Station 1: the drive of a RUNNING pump and of
a RESTING pump (LocRem, LocStart, LocStop, SafIlk1..4, Perm4, Sim, and DrvReady on a VSD pump), both counters of
each of those pumps (FlowBad, Sim) and the station's three counters (FlowBad, Sim, Run). Each pin is written once
over OPC UA with the opposite value; the write is proven by reading it back at once (written again until the read
shows it: the next call puts the pin back, 100 ms later); 0.5 s later (five calls) it must be back at the call's
value. Afterwards the running pump still runs, the resting one still rests, neither has a fault. Meanwhile the level
is held at 1.3 m (the model's LvlForce): the duty pump runs and the other two rest throughout.

    PXC_URL=https://<controller> UA_URL=opc.tcp://<controller>:4840 UA_USER=... UA_PASSWORD=... \\
    PUMPSTN_BUILD=<build> python3 pintest.py"""
import asyncio
import json
import os
import sys
import tempfile
import time
from pathlib import Path

import px

HERE = os.path.dirname(os.path.abspath(__file__))
NS = "http://phoenixcontact.com/OpcUA/PLCnext/GlobalDataSpace/"
DRIVE = ["LocRem", "LocStart", "LocStop", "SafIlk1", "SafIlk2", "SafIlk3", "SafIlk4", "Perm4", "Sim"]
TOTAL = ["FlowBad", "Sim"]
STATION = ["FlowBad", "Sim", "Run"]


async def client():
    from asyncua import Client, ua
    import logging
    # its check of our self-made certificate logs the name of the machine the test runs on: nothing a record needs
    logging.getLogger("asyncua.crypto.uacrypto").setLevel(logging.ERROR)
    from asyncua.crypto.cert_gen import setup_self_signed_certificate
    from asyncua.crypto.security_policies import SecurityPolicyBasic256Sha256
    from cryptography.x509.oid import ExtendedKeyUsageOID
    d = Path(tempfile.gettempdir())
    key, cert = d / "pumpstn-pintest-key.pem", d / "pumpstn-pintest-cert.der"
    await setup_self_signed_certificate(key, cert, "urn:pumpstn:pintest", "pintest", [ExtendedKeyUsageOID.CLIENT_AUTH], {})
    c = Client(os.environ["UA_URL"], timeout=10)
    c.application_uri = "urn:pumpstn:pintest"
    c.set_user(os.environ["UA_USER"])
    c.set_password(os.environ["UA_PASSWORD"])
    await c.set_security(SecurityPolicyBasic256Sha256, str(cert), str(key), mode=ua.MessageSecurityMode.SignAndEncrypt)
    return c


def state():
    names = ["S1P%d_%s" % (p, k) for p in (1, 2, 3) for k in ("Running", "Fault")]
    return px.read(*["M." + n for n in names])


async def main():
    from asyncua import ua
    # Station 1's level held at 1.3 m (between the duty start 1.2 and the assist start 1.5): the duty pump runs, the
    # other two rest, and nothing changes that on its own during the test
    import tests
    tests.restore((1,))                              # as every test: defaults, modes Auto, faults reset (a fresh
    px.put({"M.S1W_LvlForce": 1.3})                  # download leaves the pumps not available)
    try:
        return await pins(ua)
    finally:
        px.put({"M.S1W_LvlForce": -1.0})


async def pins(ua):
    for _ in range(120):
        st = state()
        run = [p for p in (1, 2, 3) if st["M.S1P%d_Running" % p]]
        if len(run) == 1:
            break
        time.sleep(1.0)
    rest = [p for p in (1, 2, 3) if not st["M.S1P%d_Running" % p]]
    if len(run) != 1:
        sys.exit("pintest: needs one running and two resting pumps in Station 1, got running %s" % run)
    import tests
    checks, out = [], {"test": "L30", "build": os.environ.get("PUMPSTN_BUILD", "unknown"),
                       "start": time.strftime("%Y-%m-%dT%H:%M:%S"), **tests.built()}
    c = await client()
    async with c:
        ns = await c.get_namespace_index(NS)

        def node(path):
            return c.get_node(ua.NodeId("Arp.Plc.Eclr/M." + path, ns))

        async def vsd(p):
            try:
                return bool(await node("fbS1P%d.Vsd" % p).read_value())
            except Exception:
                return False

        pins = []
        for p, kind in ((run[0], "running"), (rest[0], "resting")):
            v = await vsd(p)
            drv = "fbS1P%d.%s" % (p, "zVsd" if v else "zMot")
            pins += [(kind, drv + "." + n) for n in DRIVE + (["DrvReady"] if v else [])]
            pins += [(kind, "fbS1P%d.%s.%s" % (p, t, n)) for t in ("zTotM3", "zTotKwh") for n in TOTAL]
        pins += [("station", "fbS1S.%s.%s" % (t, n)) for t in ("fbM3", "fbKwh", "fbIn") for n in STATION]
        for kind, path in pins:
            n = node(path)
            v = bool(await n.read_value())
            landed = False
            for _ in range(20):
                await n.write_attribute(ua.AttributeIds.Value, ua.DataValue(ua.Variant(not v, ua.VariantType.Boolean)))
                if bool(await n.read_value()) == (not v):
                    landed = True
                    break
            await asyncio.sleep(0.5)
            after = bool(await n.read_value())
            ok = landed and after == v
            checks.append({"name": "%s pump / %s: written %s, read back at once %s, 0.5 s later" % (kind, path, not v,
                           landed), "expected": v, "got": after, "ok": ok})
            print("   %s  %-40s written %-5s landed %-5s after 0.5 s %s" % ("ok" if ok else "FAIL", path, not v, landed,
                                                                         after), flush=True)
    time.sleep(2)
    st2 = state()
    same = all(st2["M.S1P%d_Running" % p] == st["M.S1P%d_Running" % p] and not st2["M.S1P%d_Fault" % p] for p in (1, 2, 3))
    checks.append({"name": "afterwards: the running pump runs, the resting rests, no fault", "expected": st,
                   "got": st2, "ok": same})
    print("   %s  pumps afterwards as before, no fault: %s" % ("ok" if same else "FAIL", st2))
    out.update({"end": time.strftime("%Y-%m-%dT%H:%M:%S"), "running": run[0], "resting": rest[0], "checks": checks,
                "pass": all(x["ok"] for x in checks)})
    res = os.environ.get("PUMPSTN_RES") or os.path.join(HERE, "results")
    json.dump(out, open(os.path.join(res, "L30.json"), "w"), indent=1, default=str)
    n = sum(1 for x in checks[:-1] if x["ok"])
    print("L30 %s: %d of %d pins written over OPC UA came back within 0.5 s" % ("PASS" if out["pass"] else "FAIL", n,
                                                                              len(checks) - 1))
    return 0 if out["pass"] else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
