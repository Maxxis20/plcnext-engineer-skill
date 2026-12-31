#!/usr/bin/env python3
"""The unit's own PI block (src/FB_PI, the same in ../ahu01) at the release from tracking: one wrong
measured value in the last tracking call must not stay in the integral. Offline, FB_PI on a first-order plant
(gain 0.1 K/%, 60 s, TS 0.1 s), beside a twin that sees no wrong value; tracking at 40 %, released after 300 s.
Pass: the output more than 1 % away from the twin's for at most 0.1 s (one call).

Cases: +10 K / -10 K wrong in the last call before the release (must FAIL on the block before: its integral was set
from that one value); the same in the release call itself (control: one call of P part, both blocks); NaN, 1E30 and
-1 written into the new memories (rP1, rP2, iCnt) in the last tracking call (the guard; no case can fail before:
the memories are new; without the guard rP1 NaN fails, 600 s; rP2 1E30 and iCnt -1 pass without it: the middle one
and the count heal them).

    python3 pistart.py [src folder]          python3 pistart.py old    (the published block before: REV=<commit> or BEFORE=<examples folder>)"""
import os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "pumpstn", "offline"))
import stsim


def published(ex, names=None):
    """the src folder of the example `ex` as PUBLISHED before this version: BEFORE=<an examples folder of that version>
    (e.g. unpacked from the public repository), else git REV (default 5a46fc4, the public commit before this version)
    in the repository this file is in, the path taken relative to its top (works in the public repository)"""
    b = os.environ.get("BEFORE")
    if b:
        return os.path.join(b, ex, "src"), os.environ.get("BEFORE_NAME", "the version before")
    rev = os.environ.get("REV", "5a46fc4")
    top = subprocess.check_output(["git", "rev-parse", "--show-toplevel"], cwd=HERE, text=True).strip()
    rel = os.path.relpath(os.path.join(HERE, "..", ex, "src"), top)
    d = tempfile.mkdtemp(prefix="before-")
    tar = subprocess.run(["git", "archive", rev, rel], cwd=top, capture_output=True)
    if tar.returncode:
        raise SystemExit("the version before (%s:%s) is not in this repository: set REV=<commit> or BEFORE=<folder>"
                         % (rev, rel))
    subprocess.run(["tar", "-x", "-C", d], input=tar.stdout, check=True)
    return os.path.join(d, rel), rev


def source():
    if len(sys.argv) > 1 and sys.argv[1] == "old":
        src, name = published("confroom")
        return src, "FB_PI at %s" % name
    src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "src")
    return src, src


def only_pi(src):
    import shutil
    d = tempfile.mkdtemp(prefix="pistart-src-")
    shutil.copytree(os.path.join(src, "FB_PI"), os.path.join(d, "FB_PI"))
    return d


SRC, LABEL = source()
SRC = only_pi(SRC)
TS, SP = 0.1, 21.0


def run(wrong, when, mem=None):
    """wrong: K added to the measured value in one call; when: 'last' (last tracking call) or 'release'"""
    out = []
    for twin in (False, True):
        pi = stsim.load(SRC, "FB_PI")
        pi.set(SP=SP, KP=5.0, TI=120.0, DZ=0.0, REV=False, TRK=40.0, LO=0.0, HI=100.0, TS=TS)
        x = 17.0
        ys = []
        n_rel = 3000
        for k in range(n_rel + 6000):
            en = k >= n_rel
            pv = x
            if not twin and ((when == "last" and k == n_rel - 1) or (when == "release" and k == n_rel)):
                pv = x + wrong
            if not twin and mem and k == n_rel - 1:
                pi.set(**{mem[0]: mem[1]})
            pi.set(PV=pv, EN=en)
            pi.run()
            y = pi.v("Y")
            x += (21.0 - 4.0 + 0.1 * y - x) * TS / 60.0
            if en:
                ys.append(y)
        out.append(ys)
    d = [abs(a - b) if (a == a and b == b) else 1e9 for a, b in zip(*out)]
    return sum(1 for v in d if v > 1.0) * TS, max(d)


RES = []
print("sources:", LABEL)
for when in ("last", "release"):
    for w in (10.0, -10.0):
        secs, mx = run(w, when)
        ok = secs <= 0.1 + 1e-9
        RES.append(ok)
        print("%s %+.0f K wrong in the %s call: more than 1 %% off the twin for %.1f s, at most %.1f %%"
              % ("ok  " if ok else "FAIL", w, "last tracking" if when == "last" else "release", secs, mx), flush=True)
for mem in (("rP1", float("nan")), ("rP2", 1e30), ("iCnt", -1)):
    try:
        secs, mx = run(0.0, "last", mem)
        ok = secs <= 0.1 + 1e-9
        got = "more than 1 %% off the twin for %.1f s" % secs
    except Exception as e:                            # the block before has no such memory
        ok, got = False, "not run: %s" % e
    RES.append(ok)
    print("%s %s := %r in the last tracking call: %s" % ("ok  " if ok else "FAIL", mem[0], mem[1], got), flush=True)
print("pistart: %d of %d passed" % (sum(RES), len(RES)))
sys.exit(0 if all(RES) else 1)
