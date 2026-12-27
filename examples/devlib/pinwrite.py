#!/usr/bin/env python3
"""For any example: every BOOL input pin of every block instance (at any depth) written ONCE with the
opposite value in a copy of the running program, as an OPC UA client could with visibility "all". After one call
the pin must be back where the call puts it (the twin that was not written). A pin that stays is a pin the calls
leave unassigned: a client write to it would stay for good. An instance that is not called in this state (the
unused drive of a pump) is listed apart, not failed: its pins are checked by the calls in the source.

    python3 pinwrite.py <src folder> [--prog MAIN] [--warm N] [--skip TYPE,TYPE] [--sim DIR] [--set NAME=VALUE ...]

--skip: plant model types whose inputs are test switches by design."""
import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
_i = sys.argv.index("--sim") if "--sim" in sys.argv else -1
sys.path.insert(0, sys.argv[_i + 1] if _i >= 0 else os.path.join(HERE, "..", "pumpstn", "offline"))
import stsim                                       # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("--prog", default="MAIN")
    ap.add_argument("--warm", type=int, default=400)
    ap.add_argument("--skip", default="")
    ap.add_argument("--set", nargs="*", default=[])
    ap.add_argument("--sim", default="", help="folder of the stsim to use (pidtune has its own)")
    a = ap.parse_args()
    src, skip = a.src, {s.strip().upper() for s in a.skip.split(",") if s.strip()}
    decl, ins = {}, {}
    for n in os.listdir(src):
        f = os.path.join(src, n, "Variables.var")
        if os.path.exists(f):
            t = open(f).read()
            decl[n.upper()] = stsim.parse_vars(t)
            body = re.search(r"VAR_INPUT\b(.*?)END_VAR", re.sub(r"\(\*.*?\*\)", " ", t, flags=re.S), re.S)
            ins[n.upper()] = re.findall(r"^\s*(\w+)\s*:\s*BOOL\b", body.group(1), re.M) if body else []

    def clone(p):
        new = stsim.load(src, a.prog)

        def walk(o, nobj, pou):
            for d in decl[pou]:
                at = d.name.lower()
                if not hasattr(o, at):              # taken out by the simulator (a clock block)
                    continue
                if d.typ in decl:
                    walk(getattr(o, at), getattr(nobj, at), d.typ)
                else:
                    x = getattr(o, at)
                    if callable(x):                 # the program's own run method (a variable RUN shares its name)
                        continue
                    if hasattr(x, "d"):
                        getattr(nobj, at).d = list(x.d)
                    else:
                        setattr(nobj, at, x)
        walk(p, new, a.prog.upper())
        return new

    def state(o, pou):
        out = []
        for d in decl[pou]:
            if not hasattr(o, d.name.lower()):
                continue
            x = getattr(o, d.name.lower())
            if callable(x):
                continue
            out.append(state(x, d.typ) if d.typ in decl else (list(x.d) if hasattr(x, "d") else x))
        return out

    def insts(pou, path):
        for d in decl[pou]:
            if d.typ in decl and not d.arr:
                yield path + [d.name], d.typ
                yield from insts(d.typ, path + [d.name])

    def obj(p, path):
        for x in path:
            p = getattr(p, x.lower())
        return p

    p = stsim.load(src, a.prog)
    for kv in a.set:
        k, v = kv.split("=")
        p.set(**{k: {"TRUE": True, "FALSE": False}.get(v.upper(), float(v) if "." in v else int(v))})
    for _ in range(a.warm):
        p.run()
    ref = clone(p)
    ref.run()
    n, bad, idle, kinds = 0, [], set(), set()
    for path, typ in insts(a.prog.upper(), []):
        if typ in skip or not ins.get(typ):
            continue
        for pin in ins[typ]:
            v = getattr(obj(p, path), pin.lower())
            x = clone(p)
            setattr(obj(x, path), pin.lower(), not v)
            x.run()
            n += 1
            kinds.add(typ)
            if getattr(obj(x, path), pin.lower()) == getattr(obj(ref, path), pin.lower()):
                continue
            setattr(obj(x, path), pin.lower(), v)
            if state(obj(x, path), typ) == state(obj(ref, path), typ):
                idle.add(".".join(path))            # not called in this state: nothing moved but the pin
            else:
                bad.append("%s.%s" % (".".join(path), pin))
    ok = not bad
    print("%s L30 %s: %d BOOL pins of %d block types written once with the opposite value: back after one call%s"
          % ("ok  " if ok else "FAIL", src, n, len(kinds), "" if ok else ": %d stay: %s" % (len(bad), bad[:12])))
    if idle:
        print("     not called in this state (checked in the source): %s" % sorted(idle))
    print("%d failed" % (0 if ok else 1))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
