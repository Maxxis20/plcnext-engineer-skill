#!/usr/bin/env python3
"""The pins of a library block instance that the station does not use. A pin a call leaves unassigned
keeps whatever a client wrote into it, for good (TwinCAT: LocRem FALSE on a running pump = local, it ignores the low
float and the interlocks; Sim TRUE or Perm4 FALSE: the pump never runs and stays duty pump without an alarm).

Every BOOL input of every library instance that runs (pumps' LibMotor or LibMotorVsd and their two LibTotal, the
station's three LibTotal, MAIN's LibAnalog and LibPid; three stations) is written ONCE with the opposite value in a
copy of the running program, as an OPC UA client could with visibility "all" (the project itself sets none). After
one call the pin must be back where the call puts it (the twin that was not written), and after 200 calls every
pump's run command and fault must equal the twin's.

    python3 offline/pincheck.py [src folder]      (default: ../src)"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stsim                                       # noqa: E402

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "src")
decl = {}
for _n in os.listdir(SRC):
    _f = os.path.join(SRC, _n, "Variables.var")
    if os.path.exists(_f):
        decl[_n.upper()] = stsim.parse_vars(open(_f).read())


def clone(p):
    """a second program in the same state (as outcheck.py)"""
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


def runs(p, k):
    for _ in range(k):
        p.run()
    return p

LIB = ("LIBMOTOR", "LIBMOTORVSD", "LIBTOTAL", "LIBANALOG", "LIBPID")


def bool_inputs(typ):
    t = re.sub(r"\(\*.*?\*\)", " ", open(os.path.join(SRC, [d for d in os.listdir(SRC) if d.upper() == typ][0],
                                                       "Variables.var")).read(), flags=re.S)
    body = re.search(r"VAR_INPUT\b(.*?)END_VAR", t, re.S).group(1)
    return re.findall(r"^\s*(\w+)\s*:\s*BOOL\b", body, re.M)


def instances(p):
    """(path, type) of every library instance that is called: a pump's drive by its Vsd flag"""
    out = []
    for d in decl["MAIN"]:
        if d.typ in ("LIBANALOG", "LIBPID"):
            out.append(([d.name], d.typ))
        elif d.typ == "FB_PUMP":
            vsd = getattr(p, d.name.lower()).vsd
            out.append(([d.name, "zVsd" if vsd else "zMot"], "LIBMOTORVSD" if vsd else "LIBMOTOR"))
            out += [([d.name, "zTotM3"], "LIBTOTAL"), ([d.name, "zTotKwh"], "LIBTOTAL")]
        elif d.typ == "FB_STATION":
            out += [([d.name, n], "LIBTOTAL") for n in ("fbM3", "fbKwh", "fbIn")]
    return out


def obj(p, path):
    for a in path:
        p = getattr(p, a.lower())
    return p


def main():
    p = stsim.load(SRC, "MAIN")
    p.set(WARP=10)
    runs(p, 400)
    ref1, ref = runs(clone(p), 1), runs(clone(p), 200)
    pumps = [d.name for d in decl["MAIN"] if d.typ == "FB_PUMP"]
    seen = {}
    bad = []
    n = 0
    for path, typ in instances(p):
        for pin in bool_inputs(typ):
            v = getattr(obj(p, path), pin.lower())
            x = clone(p)
            setattr(obj(x, path), pin.lower(), not v)
            runs(x, 1)
            n += 1
            back = getattr(obj(x, path), pin.lower()) == getattr(obj(ref1, path), pin.lower())
            runs(x, 199)
            same = all(getattr(obj(x, [q]), "running") == getattr(obj(ref, [q]), "running")
                       and getattr(obj(x, [q]), "fault") == getattr(obj(ref, [q]), "fault") for q in pumps)
            seen.setdefault(typ, set()).add(pin)
            if not (back and same):
                bad.append(("%s.%s" % (".".join(path), pin), not v, "pin stays" if not back else "pumps differ"))
    ok = not bad
    print("%s P30 %d BOOL pins of library instances written once with the opposite value: back after one call, the "
          "pumps' running and fault as the twin's after 200 calls%s" % ("ok  " if ok else "FAIL", n,
                                                                            "" if ok else ": %d stay, e.g. %s"
                                                                            % (len(bad), bad[:8])))
    print("pins per type: %s" % {k: sorted(v) for k, v in seen.items()})
    print("%d failed" % (0 if ok else 1))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
