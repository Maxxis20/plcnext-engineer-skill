"""F16 then F17 on ONE program, as the controller suite runs them (offline every test gets a fresh program, so the
suite offline does not see what one test leaves to the next). F16 ends with transmitter code 2 (the meter comes back
while the level is held still); F17 must begin with a reset. Two rows: F17 as it is (with its reset), and F17 with
its reset taken away (it must fail: the station is then on its float backup and the meter is never judged).
python3 offline/f16f17chain.py  ->  results/f16f17chain.txt"""
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.argv = [sys.argv[0], "--offline"]
sys.path.insert(0, HERE)
os.chdir(HERE)
import faults  # noqa: E402
import tempfile  # noqa: E402
faults.RES = tempfile.mkdtemp()                # the tests' own records stay as they are

out = []


def row(reset):
    one = faults.Offline()
    if not reset:                                   # the reset taken away: F17's own OpReset does not reach the program
        put = one.set
        one.set = lambda **kv: put(**{k: x for k, x in kv.items() if k != "S1_OpReset"})
    faults.Sim = lambda: one
    faults.F16()
    code = int(one.v("S1_LtCode"))
    ok = faults.F17()
    return code, bool(ok)


for reset, want in ((True, True), (False, False)):
    code, ok = row(reset)
    good = ok == want
    out.append("%s  F17 %s: transmitter code after F16 %d, F17 %s (expected %s)" % (
        "ok " if good else "BAD", "with its reset" if reset else "with its reset taken away", code,
        "PASS" if ok else "FAIL", "PASS" if want else "FAIL"))
import importlib.util  # noqa: E402
_sp = importlib.util.spec_from_file_location("devlib_tests", os.path.join(HERE, "..", "devlib", "tests.py"))
_dt = importlib.util.module_from_spec(_sp)
_sp.loader.exec_module(_dt)
srcid = _dt.srcid
head = "made from: sources %s, blocks %s" % (srcid(faults.SRC), srcid(faults.SRC, "Lib"))
text = "\n".join([head, "F16 then F17 on one program (offline/f16f17chain.py)"] + out +
                 ["%d failed" % sum(1 for x in out if x.startswith("BAD"))]) + "\n"
open(os.path.join(HERE, "results", "f16f17chain.txt"), "w").write(text)
print(text)
