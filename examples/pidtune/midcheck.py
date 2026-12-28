#!/usr/bin/env python3
"""Mid-call writes, by reading: a value a client may write is read ONCE per call and the rest of the call works on
the copy; a client's write that lands in the middle of a cycle waits for the next call.

    python3 midcheck.py [src folder]      (default: src)

M1  LibTune, TuneBindPb: the in-out pins (the PID's tuning, Cmd, Rule) appear only in the copy at the start and in
    the write-back at the end (written back only when the block changed them and no client wrote meanwhile)
M2  MAIN: every page value of the pop-ups (Q<loop>_KP100, _TI1, _TD1, _RULEW, _CMD) is read once into zW; the
    command is cleared only when it still holds the value read
M3  MAIN: WARP is read once into zWarp (NSUB, the loop's bound, from the copy)"""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "src")
fails = []


def check(name, ok, got=""):
    print("%s %s %s" % ("ok  " if ok else "FAIL", name, got))
    if not ok:
        fails.append(name)


def body(path):
    return re.sub(r"\(\*.*?\*\)", "", open(path).read(), flags=re.S).split("\n")


for b, pins in (("LibTune", ("Kp", "Ti", "Td", "Cmd", "Rule")), ("TuneBindPb", ("Pband", "Ti", "Cmd", "Rule"))):
    lines = body(os.path.join(SRC, b, "Code.st"))
    left = {}
    for i, l in enumerate(lines):
        for p in pins:
            for m in re.finditer(r"(?<![\w.])%s\b" % p, l):
                if re.match(r"\s*:=", l[m.end():]) and l[:m.start()].rstrip().endswith(("(", ",")):
                    continue                                  # the inner block's pin name in a call
                if re.match(r"^\s*io%s := %s;$|^IF \(io%s <> in%s\) AND \(%s = in%s\) THEN$|^\s*%s := io%s;$"
                            % ((p,) * 8), l):
                    continue
                left.setdefault(p, []).append(i + 1)
    check("M1 %s: the in-out pins are read once, at the start" % b, not left, left if left else "")

lines = body(os.path.join(SRC, "MAIN", "Code.st"))
left = {}
for i, l in enumerate(lines):
    for m in re.finditer(r"\b(Q[A-Z]_(?:KP100|TI1|TD1|RULEW|CMD))\b", l):
        n = m.group(1)
        if re.match(r"^zW := %s;$|^IF %s = zW THEN$|^\s*%s := 0;$|^%s := z%s;$" % ((n,) * 5), l.strip()):
            continue
        left.setdefault(n, []).append(i + 1)
check("M2 MAIN: the pop-up page values are read once into zW", not left, sorted(left.items())[:4] if left else "")
reads = [i + 1 for i, l in enumerate(lines) if re.search(r"(?<![\w.])WARP\b(?!\s*:=)", l)]
check("M3 MAIN: WARP read once (lines %s)" % reads, len(reads) == 1)
print("%d failed" % len(fails))
sys.exit(1 if fails else 0)
