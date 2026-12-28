#!/usr/bin/env python3
"""Fixed configuration values on the page: one client write must reach no call. Each value gen.py sets from
stations.json in every call (`FIXED`: the level controller's Dir, Sim, BadAct, the transmitter's Sim, Supp,
SubstMode, each pump's Vsd, the station's DsValid) is written once with a wrong value, between two calls, while its
station is in its control phase (a VSD pump running under the level controller). Then the program and an undisturbed
twin run 400 calls side by side, and every page variable must be equal in EVERY call, not only at the end: a value
set again only after a call that reads it reaches that call (on the sources before: a pump's Vsd FALSE ended the
control phase for one call, and the start phase ran again).

    python3 offline/fixcheck.py [src folder]      (default: ../src)"""
import json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import stsim, gen

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "src")
N = 400
decl = {}
for n in os.listdir(SRC):
    f = os.path.join(SRC, n, "Variables.var")
    if os.path.exists(f):
        decl[n.upper()] = stsim.parse_vars(open(f).read())


def clone(p):
    """a second program in the same state (copy.deepcopy keeps the code bound to the first one)"""
    new = stsim.load(SRC, "MAIN")

    def walk(o, nobj, pou):
        for d in decl[pou]:
            a = d.name.lower()
            if d.typ in decl:
                walk(getattr(o, a), getattr(nobj, a), d.typ)
            else:
                x = getattr(o, a)
                if hasattr(x, "d"):
                    getattr(nobj, a).d = list(x.d)
                else:
                    setattr(nobj, a, x)
    walk(p, new, "MAIN")
    return new


var = open(os.path.join(SRC, "MAIN", "Variables.var")).read()
ehmi = [n for n, _ in re.findall(r"^\s*(\w+)\s*:\s*(\w+)[^;{]*\{\s*EHMI", var, re.M)]
pre = {k: x for k, _, x in gen.INST}
stations = json.load(open(os.path.join(HERE, "..", "stations.json")))["stations"]
fixed = []                                            # (station, variable, wrong value)
for st in stations:
    for key, _, _ in gen.INST:
        for name, e in gen.FIXED(st, key).items():
            wrong = {"TRUE": False, "FALSE": True}.get(e, 1 if e == "0" else 0)
            fixed.append((st["id"], "S%d%s_%s" % (st["id"], pre[key], name), wrong))

p = stsim.load(SRC, "MAIN")
p.set(WARP=10)
base, k = {}, 0
while len(base) < len(stations) and k < 3000:     # each station's first call in its control phase, plus 20 calls
    p.run()
    k += 1
    for st in stations:
        s = st["id"]
        if s not in base and p.v("S%d_Phase" % s) == 2 and p.v("S%d_PhaseTime" % s) >= 2.0:
            base[s] = clone(p)
fails, worst = [], {}
for s, v, wrong in fixed:
    if s not in base:
        fails.append("S%d never reached its control phase" % s)
        continue
    a, b = clone(base[s]), clone(base[s])
    b.set(**{v: wrong})
    first = None
    for i in range(N):
        a.run()
        b.run()
        d = [n for n in ehmi if a.v(n) != b.v(n)]
        if d and first is None:
            first = (i + 1, d)
    if first:
        fails.append(v)
        print("FAIL %-16s written %s once: page variables apart from call %d on: %s" % (
            v, wrong, first[0], ", ".join(first[1][:8])), flush=True)
    else:
        print("ok   %-16s written %s once: every page variable equal to the twin in all %d calls" % (v, wrong, N),
              flush=True)
print("%d of %d fixed values passed" % (len(fixed) - len(fails), len(fixed)))
sys.exit(1 if fails else 0)
