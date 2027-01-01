"""Known fault: transmitter code 2 ("frozen") when a flow meter stuck at 0 comes back while the level stands still.
F16 as the suite drives it (a meter stuck at 0 with a good status, inflow 30 l/s, then the meter back), offline, on
the sources in ../src, with the station's transmitter code, the meter's trust, the level reading and the true level
of the well logged. python3 offline/frozenmeter.py  ->  results/frozenmeter.txt"""
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.argv = [sys.argv[0], "--offline"]
sys.path.insert(0, HERE)
os.chdir(HERE)
import faults  # noqa: E402
import tempfile  # noqa: E402
faults.RES = tempfile.mkdtemp()                # the tests' own records stay as they are

_sp = importlib.util.spec_from_file_location("devlib_tests", os.path.join(HERE, "..", "devlib", "tests.py"))
_dt = importlib.util.module_from_spec(_sp)
_sp.loader.exec_module(_dt)

one = faults.Offline()
faults.Sim = lambda: one
st = {"top": 0.0, "bk": None, "back": None, "lt": None, "lo": None, "hi": None, "off": 0.0, "bad": 0, "calls": 0}
prev = {"ok": True}


def watch(s):
    ok = bool(s.v("S1_FlowOk"))
    code = int(s.v("S1_LtCode"))
    lvl, true = float(s.v("S1_Lvl")), float(s.v("S1W_Lvl"))
    st["calls"] += 1
    st["off"] = max(st["off"], abs(lvl - true))
    st["bad"] += 1 if s.v("S1_LvlBad") else 0
    if ok and not prev["ok"] and st["back"] is None:
        st["back"] = s.t
        st["lo"] = st["hi"] = lvl
    if st["back"] is not None and st["lt"] is None:
        st["lo"], st["hi"] = min(st["lo"], lvl), max(st["hi"], lvl)
        if code != 0:
            st["lt"], st["code"] = s.t, code
    if st["lt"] is not None:
        st["top"] = max(st["top"], true)
        if s.v("S1B_Act") and st["bk"] is None:
            st["bk"] = s.t
    prev["ok"] = ok


one.watch.append(watch)
faults.F16()
out = ["made from: sources %s, blocks %s (offline, one call = 1 s)" % (_dt.srcid(faults.SRC),
                                                                       _dt.srcid(faults.SRC, "Lib")),
       "F16 as the suite drives it: meter stuck at 0 (good status) with inflow 30 l/s, then the meter back",
       "meter trusted again (S1_FlowOk TRUE) at t %s s" % st["back"]]
if st["lt"] is None:
    out.append("no transmitter code after the meter came back")
else:
    out.append("transmitter code %d at t %d s, %d s later; the level reading from the meter's return to then: "
               "%.4f .. %.4f m (%.1f mm)" % (st["code"], st["lt"], st["lt"] - st["back"], st["lo"], st["hi"],
                                          (st["hi"] - st["lo"]) * 1000))
    out.append("then: the level control wants no pump (LtFault); the well rises to %.2f m, the float backup "
               "engaged at t %s s" % (st["top"], st["bk"]))
out.append("code at the end of F16: %d (latched until an operator reset)" %
           int(one.v("S1_LtCode")))
out.append("the level transmitter over the whole run (%d calls): reading against the true level of the well at most "
           "%.4f m off, signal bad in %d calls" % (st["calls"], st["off"], st["bad"]))
text = "\n".join(out) + "\n"
open(os.path.join(HERE, "results", "frozenmeter.txt"), "w").write(text)
print(text)
