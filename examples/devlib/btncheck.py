"""Buttons and modes read once, cleared only when seen; used by devlib/midcheck.py and
pumpstn/offline/midcheck.py.

btn_faults(code, pins) -> {pin: [why, ...]} for the in-outs `pins` (BOOL / INT) of one block's Code.st:
- exactly one read: a copy `<x> := <pin>;`; besides it only the compare-and-set test `(<pin> = <x>)`
- every write to the pin stands in an IF (it clears what was seen, or writes back what still holds the value read)"""
import re


def strip(code):
    return re.sub(r"\(\*.*?\*\)", "", code, flags=re.S).split("\n")


def btn_faults(code, pins):
    lines = strip(code)
    out = {}
    for p in pins:
        reads, bad = [], []
        for i, l in enumerate(lines):
            if not re.search(r"(?<![\w.])%s\b" % p, l):
                continue
            s = l.strip()
            if re.match(r"^\w+ := %s;$" % p, s):
                reads.append(i + 1)
            elif re.match(r"^%s := [\w.]+,|.*,\s*%s := [\w.]+[,)]" % (p, p), s) or re.match(r"^%s := [\w.]+\);$" % p, s):
                pass                                    # the formal parameter of an inner call (its own pin)
            elif re.match(r"^%s := [^;]+;$" % p, s):
                prev = next((lines[k].strip() for k in range(i - 1, -1, -1) if lines[k].strip()), "")
                if not prev.startswith(("IF ", "ELSIF ")):
                    bad.append("line %d: written without a condition: %s" % (i + 1, s))
            elif re.search(r"(?<![\w.])%s = z\w+\b" % p, s) and not re.search(
                    r"(?<![\w.])%s\b" % p, re.sub(r"(?<![\w.])%s = z\w+\b" % p, "", s)):
                pass                                    # the compare-and-set test against the copy
            else:
                bad.append("line %d: read again: %s" % (i + 1, s[:70]))
        if len(reads) != 1:
            bad.append("read %d times as a copy (lines %s)" % (len(reads), reads))
        if bad:
            out[p] = bad
    return out
