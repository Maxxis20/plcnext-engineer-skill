#!/usr/bin/env python3
"""Mid-call writes, by reading MAIN: the page values MAIN checks or acts on (FCMD, FSEL, ACK_ALL) are read ONCE per
call; a command is cleared only when it still holds the value read (a new one written meanwhile stays for the next
call). The blocks: guardcheck.py M2 (every REAL parameter pin read once, at its check); M5 every button and the
mode (BOOL / INT in-outs) read once, cleared only when seen (btncheck.py).

    python3 midcheck.py [src folder]      (default: src)"""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "src")
code = re.sub(r"\(\*.*?\*\)", "", open(os.path.join(SRC, "MAIN", "Code.st")).read(), flags=re.S).split("\n")
fails = []
ok_lines = {"FCMD": r"^zFcmd := FCMD;$|^IF FCMD = zFcmd THEN$|^FCMD := 0;$",
            "FSEL": r"^zFsel := FSEL;$|^FSEL := 0;$",
            "ACK_ALL": r"^xAckAll := ACK_ALL;$|^IF ACK_ALL = xAckAll THEN$|^ACK_ALL := FALSE;$"}
for n, ok in ok_lines.items():
    left = [i + 1 for i, l in enumerate(code) if re.search(r"(?<![\w.])%s\b" % n, l) and not re.match(ok, l.strip())]
    good = not left
    print("%s M %s read once per call %s" % ("ok  " if good else "FAIL", n, left[:8] if left else ""))
    if not good:
        fails.append(n)
import btncheck                                      # noqa: E402
import guards                                        # noqa: E402
for b in guards.SPEC:
    pins = [d[1] for d in guards.decls(b) if d[0] == "VAR_IN_OUT" and d[2] in ("BOOL", "INT")]
    if pins:
        bad = btncheck.btn_faults(open(os.path.join(SRC, b, "Code.st")).read(), pins)
        print("%s M5 %s buttons and mode %s: read once, cleared only when seen %s"
              % ("ok  " if not bad else "FAIL", b, "/".join(pins), str(bad)[:300] if bad else ""))
        if bad:
            fails.append(b)
print("%d failed" % len(fails))
sys.exit(1 if fails else 0)
