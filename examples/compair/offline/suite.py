#!/usr/bin/env python3
"""tests.py offline: the same test code against the program on the ST runner (../pumpstn/offline/stsim.py) instead
of the controller. A model clock stands in for the wall clock: time.sleep(x) and every page read or write (READ_WALL
s, the time a REST request takes) run the program for that time in calls of 0.1 s, as the controller's task does.
Nothing of tests.py is changed; px.read / px.put and time.time / time.sleep are replaced under it.

    python3 offline/suite.py [--src DIR] [--log FILE] [--set NAME=value] T15 T16      records into $COMPAIR_RES (default results/offline)

--log writes one line per call: model time, PT01_Pv, SUM_Q, M_Comb, M_Base, M_PidOut, FT01_Pv, WARP (the row state
and the master's output, for a comparison call for call). The program starts fresh (as after a download), so a test
begins where the ones before it in the same command left the plant, as in a suite run on the controller."""
import os
import sys
import time as _time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "pumpstn", "offline"))
import stsim  # noqa: E402

args = sys.argv[1:]
SRC, LOG, SETS = os.path.join(HERE, "src"), None, {}
while args and args[0].startswith("--"):
    if args[0] == "--src":
        SRC = os.path.abspath(args[1])
    elif args[0] == "--log":
        LOG = args[1]
    elif args[0] == "--set":                          # NAME=value written once before the first test (a row
        k, v = args[1].split("=", 1)                  # that must fail: a setting the tests do not restore)
        SETS[k] = float(v)
    args = args[2:]
READ_WALL = 0.05
TASK = 0.1

P = stsim.load(SRC, "MAIN")
LOGF = open(LOG, "w") if LOG else None
LOGN = ["MT", "CLK", "PT01_Pv", "SUM_Q", "M_Comb", "M_Base", "M_PidOut", "FT01_Pv", "WARP"]
if LOGF:
    LOGF.write("call " + " ".join(LOGN) + "\n")
clock = {"wall": 1.0e6, "due": 0.0, "calls": 0}


def advance(sec):
    clock["wall"] += sec
    clock["due"] += sec
    while clock["due"] >= TASK - 1e-9:
        clock["due"] -= TASK
        P.run()
        clock["calls"] += 1
        if LOGF:
            LOGF.write("%d %s\n" % (clock["calls"], " ".join(fmt(P.v(n)) for n in LOGN)))


def fmt(v):
    if isinstance(v, bool):
        return "1" if v else "0"
    if isinstance(v, float):
        return "%.4f" % v
    return str(v)


class FakeTime:
    def __getattr__(self, n):
        return getattr(_time, n)

    def time(self):
        return clock["wall"]

    def sleep(self, s):
        advance(max(0.0, s))


class FakePx:
    @staticmethod
    def read(*names):
        advance(READ_WALL)
        out = {}
        for n in names:
            k = n.split(".", 1)[1]
            try:
                out[n] = P.v(k)
            except Exception as e:                    # noqa: BLE001
                raise KeyError("%s: %s" % (n, e))
        return out

    @staticmethod
    def put(kv):
        advance(READ_WALL)
        P.set(**{k.split(".", 1)[1]: v for k, v in kv.items()})

    @staticmethod
    def write(**kv):
        FakePx.put(kv)

    num = staticmethod(lambda v: float(v))


os.environ.setdefault("COMPAIR_RES", os.path.join(HERE, "results", "offline"))
os.environ.setdefault("COMPAIR_BUILD", "offline")
os.environ.setdefault("COMPAIR_CONTROLLER", "offline (ST runner, offline/suite.py)")
sys.modules["px"] = FakePx
import tests  # noqa: E402

tests.time = FakeTime()
_sp = __import__("importlib.util").util.spec_from_file_location("devlib_tests", os.path.join(HERE, "..", "devlib",
                                                                                              "tests.py"))
_dt = __import__("importlib.util").util.module_from_spec(_sp)
_sp.loader.exec_module(_dt)
tests.built = lambda: {"sources": _dt.srcid(SRC), "library": "blocks %s" % _dt.srcid(SRC, "Lib")}
if SETS:
    P.set(**SETS)
ok = True
for name in args:
    ok = tests.run_test(name) and ok
if LOGF:
    LOGF.close()
sys.exit(0 if ok else 1)
