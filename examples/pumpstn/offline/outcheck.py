#!/usr/bin/env python3
"""Page values the program sets: one wrong write must not stay. A value set only when a step starts
(supply ok, on generator, flushing) or a sum kept from call to call is memory: written once from the page, it would
stay wrong until the next step change. Every page variable MAIN assigns (not a set value, not a field signal) is
written once with a wrong value in a copy of the running program; after 200 calls it must equal the twin that was
not written. Three states: normal, mains failed (on the generator), a flush running.

    python3 offline/outcheck.py [src folder]      (default: ../src)

By design kept as written (listed, not failed): the operator's own values (MaxStarts, OpMode: an invalid mode is
Off), the faceplate's copies QP_* (rewritten while the faceplate shows a pump), BLINK, FSEL, the model clock (CLKS,
MT, DAYNO). FB memory itself is not on the page: the project sets no OPC UA visibility (program.json)."""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, ".."))
import stsim, gen

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "src")
DESIGN = re.compile(r"^(QP_\w+|BLINK|FSEL|CLKS|MT|DAYNO|S\dP\d_(MaxStarts|OpMode))$")
N = 200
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


def runs(p, k):
    for _ in range(k):
        p.run()
    return p


var = open(os.path.join(SRC, "MAIN", "Variables.var")).read()
code = re.sub(r"\(\*.*?\*\)", "", open(os.path.join(SRC, "MAIN", "Code.st")).read(), flags=re.S)
ehmi = re.findall(r"^\s*(\w+)\s*:\s*(\w+)[^;{]*\{\s*EHMI", var, re.M)
lhs = set(re.findall(r"^\s*(\w+)\s*:=", code, re.M))
sv = {n for s in (1, 2, 3) for n in gen.SETV(s)}
sg = {x[0] for s in (1, 2, 3) for x in gen.SIGV(s)}
cand = [(n, t) for n, t in ehmi if n in lhs and n not in sv and n not in sg and n != "WARP"]
mine = [(n, t) for n, t in cand if not DESIGN.match(n)]

p = stsim.load(SRC, "MAIN")
p.set(WARP=10)
runs(p, 400)
states = [("normal", clone(p))]
q = clone(p)
q.set(S1W_MainsFail=True)
runs(q, 300)
states.append(("mains failed, S1 step %d" % q.v("S1_PwrStep"), q))
q = clone(p)
q.set(S1_FlushHrs=0.01, S2_FlushHrs=0.01, S3_FlushHrs=0.01)
for _ in range(3000):
    q.run()
    if q.v("S1_Flush"):
        break
states.append(("flush %s" % ("running" if q.v("S1_Flush") else "NOT reached"), q))

fails = []
for label, s in states:
    ref = runs(clone(s), N)
    bad = []
    for n, t in mine:
        v = s.v(n)
        for b in ([not v] if t == "BOOL" else [v + 3] if t in ("INT", "DINT") else ["x"] if t.startswith("STRING") else [v + 12.5, -1.0]):
            x = clone(s)
            x.set(**{n: b})
            runs(x, N)
            if x.v(n) != ref.v(n):
                bad.append((n, b, ref.v(n), x.v(n)))
                break
    ok = not bad and "NOT" not in label
    print("%s O1 %s: %d page values the program sets, one wrong write each: right again within %d calls%s"
          % ("ok  " if ok else "FAIL", label, len(mine), N, "" if ok else ": %s" % bad[:6]))
    if not ok:
        fails.append(label)
print("by design kept as written (%d): %s" % (len(cand) - len(mine), sorted({DESIGN.match(n).group(0).split("_")[0]
                                                                          for n, _ in cand if DESIGN.match(n)})))
print("%d failed" % len(fails))
sys.exit(1 if fails else 0)
