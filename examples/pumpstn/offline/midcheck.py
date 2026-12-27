#!/usr/bin/env python3
"""Mid-call writes, by reading MAIN: a value a client may write (every guarded set value, every field signal,
WARP) is read ONCE per call, at its check, and the rest of the call works on the checked copy. A client's write that
lands in the middle of a cycle then waits for the next call; it can never reach the control unchecked.

    python3 offline/midcheck.py [src folder]      (default: ../src)

M1  every guarded set value (gen.SETV) appears only in its guard, its test write, its page copy and the write-back
M2  every field signal (gen.SIGV) appears only where the plant writes it, in its copy and in its guard
M3  WARP is read once into zWarp; NSUB and DTS (the loop's bound and step) are not on the page
M4  ACK_ALL and ACK_ROW are read once (an acknowledge written inside the call is not half applied, nor cleared)
M6  every button, mode and the hand speed (FB_PUMP, FB_STATION in-outs; MAIN's FCMD and FSEL): read once, cleared or written back only when seen
    (OPC UA writes land inside a call)
M5  no page copy of a block's output (X := fbY.Z) is read before its copy in the call: such a read is last call's
    value, which the page may have changed (a pump's Out reached the model's contactor and the start gate)"""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import gen

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "src")
code = re.sub(r"\(\*.*?\*\)", "", open(os.path.join(SRC, "MAIN", "Code.st")).read(), flags=re.S).split("\n")
var = open(os.path.join(SRC, "MAIN", "Variables.var")).read()
fails = []


def check(name, ok, got=""):
    print("%s %s %s" % ("ok  " if ok else "FAIL", name, got))
    if not ok:
        fails.append(name)


sv = [n for s in (1, 2, 3) for n in gen.SETV(s)]
bad = {}
for i, l in enumerate(code):
    for n in re.findall(r"\bS\d\w+\b", l):
        if n in sv and not re.search(r"IF \(%s > -1\.1E12\)|%s_ok := %s;|^\s*%s := %s_ok;|^\s*\d+:\s+%s := S\d_TNanV;"
                                     r"|^\s*QP_\w+ := %s;$|^\s*%s := QP_\w+;$|\(%s = %s_in\)"
                                     % ((n,) * 10), l):
            bad.setdefault(n, []).append(i + 1)
check("M1 %d set values: read only at their check (the rest of the call uses <name>_ok)" % len(sv), not bad,
      "%d read elsewhere, e.g. %s" % (len(bad), sorted(bad.items())[:3]) if bad else "")

sg = [x[0] for s in (1, 2, 3) for x in gen.SIGV(s)]
bad = {}
for i, l in enumerate(code):
    for n in re.findall(r"\bS\d\w+\b", l):
        if n in sg and not re.search(r"^\s*%s := fbS\dW\.\w+;|^\s*%s_c := %s;|^\s*%s := %s_c;|^\s*S\dflow := %s;"
                                     % ((n,) * 6), l):
            bad.setdefault(n, []).append(i + 1)
check("M2 %d field signals: read once into <name>_c, the copy checked and used" % len(sg), not bad,
      "%d read elsewhere, e.g. %s" % (len(bad), sorted(bad.items())[:3]) if bad else "")

reads = [i + 1 for i, l in enumerate(code) if re.search(r"(?<![\w.])WARP\b(?!\s*:=)", l)]
page = [n for n in ("NSUB", "DTS") if re.search(r"^\s*%s\s*:[^;]*\{\s*EHMI" % n, var, re.M)]
check("M3 WARP read once (lines %s), NSUB and DTS not on the page" % reads, len(reads) == 1 and not page,
      "on the page: %s" % page if page else "")
for n, z in (("ACK_ALL", "zAckAll"), ("ACK_ROW", "zAckRow")):
    reads = [i + 1 for i, l in enumerate(code) if re.search(r"(?<![\w.])%s\b(?!\s*:=)" % n, l)
             and not re.match(r"^IF %s = %s THEN$" % (n, z), l.strip())]
    check("M4 %s read once (lines %s); cleared only when it still holds the value read" % (n, reads), len(reads) == 1)
first = {}
for i, l in enumerate(code):
    m = re.match(r"^\s*(\w+) := fb\w+\.\w+;\s*$", l)
    if m and m.group(1) not in first:
        first[m.group(1)] = i
early = {}
for i, l in enumerate(code):
    rhs = l.split(":=", 1)[1] if re.match(r"^\s*[\w.\[\]]+\s*:=", l) else l
    for n in set(re.findall(r"\b(S\d\w*)\b", rhs)):
        if n in first and i < first[n]:
            early.setdefault(n, []).append(i + 1)
check("M5 %d page copies of block outputs: none read before its copy in the call" % len(first), not early,
      "%d read early, e.g. %s" % (len(early), sorted(early.items())[:3]) if early else "")
sys.path.insert(0, os.path.join(HERE, "..", "..", "devlib"))
import btncheck                                      # noqa: E402
for b, pins in (("FB_PUMP", ("OpMode", "OpStart", "OpStop", "OpReset", "OpAck", "OpCapRst", "OpSpd")),
                ("FB_STATION", ("OpReset", "OpAck", "OpPdNow")), ("MAIN", ("FCMD", "FSEL"))):
    bad = btncheck.btn_faults(open(os.path.join(SRC, b, "Code.st")).read(), pins)
    check("M6 %s %s: read once, cleared only when seen" % (b, "/".join(pins)), not bad, str(bad)[:300] if bad else "")
print("%d failed" % len(fails))
sys.exit(1 if fails else 0)
