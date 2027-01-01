#!/usr/bin/env python3
"""The alarm list's row numbers SL1N..SL8N are page variables and index the alarm arrays. An OPC UA
client's write can land inside a call (../devlib/midtest.py); one that lands between the list and the row's read could hold any
number, and an index outside the array stops the task on PLCnext. Offline, the landing is made by a line put in
front of the read (SL<r>N := 200, 32767, 127): MAIN must go on. On MAIN published before (5a46fc4: git REV or a folder BEFORE)
the runner stops with an index error: the test fails there, as it must.    python3 idxcheck.py"""
import os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "offline"))
import stsim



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


def tree(before):
    d = tempfile.mkdtemp(prefix="idx_")
    shutil.copytree(os.path.join(HERE, "src"), os.path.join(d, "src"))
    if before:
        for f in ("Code.st", "Variables.var"):
            shutil.copy(os.path.join(before, "MAIN", f), os.path.join(d, "src", "MAIN", f))
    return os.path.join(d, "src")


def landed(src, row, val):
    p = os.path.join(src, "MAIN", "Code.st")
    s = open(p).read()
    k = s.index("iA := SL%dN;\nIF " % row)
    open(p, "w").write(s[:k] + "SL%dN := %d;   (* idxcheck: a write that lands here *)\n" % (row, val) + s[k:])
    try:
        m = stsim.load(src, "MAIN")
        for _ in range(3):
            m.run()
        return "goes on"
    except IndexError as ex:
        return "STOPS: %s" % ex
    finally:
        open(p, "w").write(s)


def main():
    global OLD, OLDN
    OLD, OLDN = published("pumpstn")
    bad = 0
    for row, val in ((1, 200), (8, 32767), (4, 127)):   # below 1 was caught before too: no case
        now = landed(tree(None), row, val)
        before = landed(tree(OLD), row, val)
        ok = now == "goes on" and before != "goes on"
        bad += not ok
        print("%s SL%dN := %d inside the call: now %s | %s: %s" % ("ok  " if ok else "FAIL", row, val, now, OLDN, before))
    print("idxcheck: %d failed" % bad)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
