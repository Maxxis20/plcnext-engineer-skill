#!/usr/bin/env python3
"""Read, write and wait on program variables over the controller's page REST interface (variables flagged { EHMI },
page server with "rest": true and login off). PXC_URL = https://<controller> (default https://192.168.1.10).
    px.py read M.PT01_Pv M.M_Base     px.py set M.N_DemFix=200 M.WARP=10    px.py wait M.M_Base 165 165 60"""
import json, os, ssl, sys, time, urllib.request, urllib.parse

URL = os.environ.get("PXC_URL", "https://192.168.1.10").rstrip("/") + "/_pxc_api/api/variables"
CTX = ssl.create_default_context(); CTX.check_hostname = False; CTX.verify_mode = ssl.CERT_NONE


def read(*names):
    out = {}
    for i in range(0, len(names), 40):
        q = URL + "?pathPrefix=Arp.Plc.Eclr/&paths=" + urllib.parse.quote(",".join(names[i:i + 40]))
        d = json.load(urllib.request.urlopen(q, timeout=8, context=CTX))
        for v in d["variables"]:
            if v.get("error"):
                raise KeyError("%s: %s" % (v["path"], v["error"].get("reason")))
            out[v["path"].split("/", 1)[1]] = v["value"]
    return out


def write(**kv):
    return put(kv)


def put(kv):
    def val(v):
        if isinstance(v, bool):
            return "true" if v else "false"
        return str(v)
    body = {"pathPrefix": "Arp.Plc.Eclr/", "variables": [{"path": k, "value": val(v), "valueType": "Constant"} for k, v in kv.items()]}
    r = urllib.request.Request(URL, data=json.dumps(body).encode(), method="PUT", headers={"Content-Type": "application/json"})
    d = json.load(urllib.request.urlopen(r, timeout=8, context=CTX))
    bad = [v for v in d.get("variables", []) if v.get("error")]
    if bad:
        raise KeyError(str(bad))


def num(v):
    return float(v) if not isinstance(v, bool) else float(v)


def wait(name, lo, hi, seconds=120, every=1.0):
    end = time.time() + seconds
    while True:
        v = num(read(name)[name])
        if lo <= v <= hi:
            return v
        if time.time() > end:
            raise TimeoutError("%s = %s, not inside %s..%s after %s s" % (name, v, lo, hi, seconds))
        time.sleep(every)


if __name__ == "__main__":
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "read":
        for k, v in read(*args).items():
            print(k, v)
    elif cmd == "set":
        put(dict(a.split("=", 1) for a in args)); print("ok")
    elif cmd == "wait":
        print(wait(args[0], float(args[1]), float(args[2]), float(args[3]) if len(args) > 3 else 120))
