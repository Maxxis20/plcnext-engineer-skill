#!/usr/bin/env python3
"""Read, write and wait on program variables over the controller's page REST interface (variables flagged { EHMI },
page server with "rest": true and login off). PXC_URL = https://<controller> (default https://192.168.1.10).
    px.py read F.T_AVG F.N_OCC        px.py set F.OT=5 F.CR103_PPL=4        px.py wait F.CR103_MODE 1 1 60"""
import json, os, ssl, sys, time, urllib.error, urllib.request, urllib.parse

URL = os.environ.get("PXC_URL", "https://192.168.1.10").rstrip("/") + "/_pxc_api/api/variables"
CTX = ssl.create_default_context(); CTX.check_hostname = False; CTX.verify_mode = ssl.CERT_NONE


def _open(r):
    """urlopen; a lost route (EHOSTUNREACH, seen for a second now and then from a client on the office network,
    the controller and its page server running on) is tried again, 5 times 1 s apart; any other error at once"""
    for k in range(6):
        try:
            return json.load(urllib.request.urlopen(r, timeout=8, context=CTX))
        except urllib.error.URLError as ex:
            if k == 5 or getattr(ex.reason, "errno", None) not in (65, 113):
                raise
            time.sleep(1.0)


def read(*names):
    out = {}
    for i in range(0, len(names), 40):
        q = URL + "?pathPrefix=Arp.Plc.Eclr/&paths=" + urllib.parse.quote(",".join(names[i:i + 40]))
        d = _open(q)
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
    d = _open(r)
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
