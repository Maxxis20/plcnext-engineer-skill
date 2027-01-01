#!/usr/bin/env python3
"""The capacity baseline of a pump: one write into its retained memory must not make the
capacity warning dead. Offline, FB_PUMP alone: 10 measurements of 50 l/s make the baseline, then one write (or a
count written during the learning), then the pump wears: 10 measurements of 40 l/s (80 %) must raise CapWarn,
and 10 of 30 l/s (60 %) CapAlm; before the wear, 10 healthy measurements (50 l/s) must leave both off (a warning
that stands is as wrong as a dead one). A written ring value: 5 worn measurements (30 l/s) must warn. Every case must FAIL on the block published before (5a46fc4: git REV or a folder BEFORE).

    python3 capcheck.py [src folder]      record: results/capcheck.txt (by hand: > results/capcheck.txt)"""
import os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "offline"))
import stsim

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "src")
NAN, INF = float("nan"), float("inf")


def meas(p, val, n):
    for _ in range(n):
        p.set(CapStb=True, CapVal=val, Cur=20.0)
        p.run()
        p.set(CapStb=False)
        p.run()


def case(src, when, mem, val):
    p = stsim.load(src, "FB_PUMP")
    p.set(TS=0.1)
    p.run()
    if when == "learning":
        meas(p, 50.0, 5)
        setattr(p, mem.lower(), val)
        meas(p, 50.0, 10)                              # the learning goes on (or starts again)
    else:
        meas(p, 50.0, 10)
        if mem.startswith("zrCR"):
            p.zrcr[int(mem[5:-1])] = val
        else:
            setattr(p, mem.lower(), val)
    for _ in range(5):                                # some calls with the written value
        p.run()
    if mem.startswith("zrCR"):                        # the ring with the written value in it: 5 worn measurements
        meas(p, 30.0, 5)
        return p.v("CapWarn"), True, True, p.v("CapBase"), p.v("CapN")
    calm = True
    if not (when == "learned" and mem == "zrCapN"):   # a count written low: the wear comes at once (it would be
        meas(p, 50.0, 10)                             # learned as the new baseline); else first still healthy:
        calm = not p.v("CapWarn") and not p.v("CapAlm")   # no warning may stand
    meas(p, 40.0, 10)
    warn = p.v("CapWarn")
    meas(p, 30.0, 10)
    return warn, p.v("CapAlm"), calm, p.v("CapBase"), p.v("CapN")


# zrIBase (the current baseline: dry-run and ragging thresholds) is kept three times the same way; no case here
# (untested). A baseline written during the learning is made again at the 10th measurement, before as now: no case
CASES = [("learned", "zrCapBase", v) for v in (0.0, -1.0, NAN, INF, 1e30, 25.0, 100.0)] + \
        [("learned", "zrCapN", v) for v in (0, 5, -1, -32768)] + \
        [("learned", "zrCR[3]", v) for v in (NAN, INF)] + \
        [("learning", "zrCapN", v) for v in (11, 10000, -32768)]


def published(ex, names=None):
    """the src folder of the example `ex` as PUBLISHED before this version: BEFORE=<an examples folder of that version>
    (e.g. unpacked from the public repository), else git REV (default 5a46fc4, the public commit before this version)
    in the repository this file is in, the path taken relative to its top (works in the public repository)"""
    b = os.environ.get("BEFORE")
    if b:
        return os.path.join(b, ex, "src"), os.environ.get("BEFORE_NAME", "the version before")
    rev = os.environ.get("REV")
    if not rev:                                     # the public commit id, else the tag pub-<id> (the same tree)
        rev = "5a46fc4"
        if subprocess.run(["git", "cat-file", "-e", rev + "^{commit}"], cwd=HERE, capture_output=True).returncode:
            rev = "pub-5a46fc4"
    top = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=HERE, text=True).strip()
    rel = os.path.relpath(os.path.join(HERE, "..", ex, "src"), top)
    d = tempfile.mkdtemp(prefix="before-")
    tar = subprocess.run(["git", "archive", rev, rel], cwd=top, capture_output=True)
    if tar.returncode:
        raise SystemExit("the version before (%s:%s) is not in this repository: set REV=<commit> or BEFORE=<folder>"
                         % (rev, rel))
    subprocess.run(["tar", "-x", "-C", d], input=tar.stdout, check=True)
    return os.path.join(d, rel), rev


def main():
    oldsrc, REVN = published("pumpstn")
    old = tempfile.mkdtemp(prefix="capold_")
    for blk in os.listdir(SRC):
        if not os.path.isdir(os.path.join(SRC, blk)):
            continue
        if os.path.isdir(os.path.join(oldsrc, blk)):
            shutil.copytree(os.path.join(oldsrc, blk), os.path.join(old, blk))
        else:
            shutil.copytree(os.path.join(SRC, blk), os.path.join(old, blk))    # a block the version before had not
    bad = 0
    for when, mem, val in CASES:
        w, a, c, base, n = case(SRC, when, mem, val)
        wo, ao, co, baseo, no = case(old, when, mem, val)
        mem_ok = w and a and c
        before_fails = not (wo and ao and co)
        ok = mem_ok and before_fails
        bad += not ok
        print("%s %-8s %-10s := %-8s  now: healthy quiet %d, worn warn %d alarm %d, base %.1f n %d | %s: %d %d %d base %s n %d%s"
              % ("ok  " if ok else "FAIL", when, mem, val, c, w, a, base, n, REVN, co, wo, ao, baseo, no,
                 "" if before_fails else "  (passes before: not a test of the repair)"))
    print("capcheck: %d of %d" % (len(CASES) - bad, len(CASES)))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
