#!/usr/bin/env python3
"""Writes the number guards of the library blocks into src/Lib*/Code.st and Variables.var (between markers; run
again after a pin is added or removed: the rest of the files is left as it is).

What a guard does, every call, at the top of the block:
- a REAL parameter pin (input or in-out) that is not a number (NaN, +-infinity, beyond +-1.1E12) is replaced by its
  last good number, kept in a retained copy zg<pin> (after a start: the number it had before the stop). A spoiled
  copy falls back to the pin's declared default. An input cannot be written inside the block on PLCnext ("Assignments
  to read-only variables"): the block's code works with zg<pin> (this script writes that into Code.st); an in-out
  pin gets the number back itself. The caller's variable is the caller's: gen.py guards MAIN's. Tests A4c.
- the block's REAL and LREAL memory (outputs it reads back, internal and retained variables, the start ages of a motor) that
  is not a number is thrown away: back to 0 or to the start of its function (a filter starts again from the
  measurement, the PID integral bumplessly from the output). A client can write that memory where the controller
  publishes block internals (OPC UA visibility "All"). Test A4d.
- the process signals Raw (LibAnalog), Pv (LibPid), Flow (LibTotal), SpdFb (LibMotorVsd) and PosFb (LibValvePos)
  are not guarded here: a value that is no number is a bad signal there (written by hand in Code.st), never silently
  replaced by an old one.
- TS, the cycle time, must also be above 0 and below 60 s (a zero or negative TS stops every timer or runs a ramp
  backwards); outside, its last good number.
Only strict comparisons: on PLCnext a NaN makes >= and <= TRUE (reference/findings.md).
"""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
LIM = "1.1E12"
BEGIN, END = "(* ---- number guards: written by guards.py, do not edit by hand ---- *)", "(* ---- end of the number guards ---- *)"
VBEGIN, VEND = "(* number guards: written by guards.py *)", "(* end of the number guards *)"

# pins with a range of their own (strict bounds), in every block
RANGE = {"TS": ("-0.000001", "1.1E12")}      # 0: the true time; given: steps.py takes it up to 30 s (ParLim above)
# alarm limits a user may park far away to switch an alarm off (1E30): every finite number is a right value there;
# only NaN, +-infinity and the last 10 % below the REAL maximum are not (MAIN's guard in gen.py uses the same)
WIDE = {"LibAnalog": {"LimHH", "LimH", "LimL", "LimLL"}, "LibPid": {"DevLim"}}
WIDE_RANGE = ("-3.0E38", "3.0E38")


def pin_range(block, pin):
    """the strict (low, high) a parameter pin must lie within, None for +-1.1E12"""
    return RANGE.get(pin) or (WIDE_RANGE if pin in WIDE.get(block, ()) else None)

# per block: signals (not guarded here), extra statements when a memory variable is thrown away, own limits
# extra: what a thrown-away variable starts again from (after it was set to 0), never 0 where 0 would move a
# device: a reference from the feedback, a held value from the last output.
# limit: (low, high) of a variable whose legal range is not +-1.1E12, strict; checked against its largest
# legitimate value (a remainder below 1 before the carry, the pulse remainder up to PulseQty).
# a count-up delay sum (x := x + zgTS): 0 at the least; a large one only means "elapsed", and its reset clears it
TIMER = ("-0.000001", "1.1E12")
# the run-hour remainder of a motor: below 1 s before its carry; 1E11 would add a second of run time every call
FRAC = ("-0.000001", "2.0")

SPEC = {
    "LibAnalog": {"signals": {"Raw"},
                  "extra": {"Pv": "IF (zF > -1.1E12) AND (zF < 1.1E12) THEN\n        Pv := TO_REAL(zF);\n    ELSE\n"
                                  "        zInit := FALSE;    (* both spoiled: the filter starts again from the measurement *)\n"
                                  "    END_IF;",
                            "zF": "IF (Pv > -1.1E12) AND (Pv < 1.1E12) THEN\n        zF := TO_LREAL(Pv);    "
                                  "(* the filter and a held value go on from the last output *)\n    ELSE\n"
                                  "        zInit := FALSE;\n    END_IF;",
                            # the filter values kept for a held value: one that is no number empties the row
                            "zF1": "zFN := 0;", "zF2": "zFN := 0;", "zR1": "zRN := 0;", "zR2": "zRN := 0;"}},
    "LibPid": {"signals": {"Pv"},
               # the integral's three copies: a copy that is no number takes a copy
               # that is a number, so the vote at the head of the PID part still finds the two good ones; only when
               # none is left does the integral start again bumplessly from the output. The guards run in the order
               # zI3, zI2, zI: when all three are spoiled the first sets zPidOld FALSE before the others take its 0.0
               # (three zeros must not win the vote)
               "extra": {"zI3": "IF %s THEN\n        zI3 := zI;\n    ELSIF %s THEN\n        zI3 := zI2;\n    ELSE\n"
                                "        zPidOld := FALSE;\n    END_IF;" % ("(zI > -1.1E12) AND (zI < 1.1E12)", "(zI2 > -1.1E12) AND (zI2 < 1.1E12)"),
                         "zI2": "IF %s THEN\n        zI2 := zI;\n    ELSIF %s THEN\n        zI2 := zI3;\n    ELSE\n"
                                "        zPidOld := FALSE;\n    END_IF;" % ("(zI > -1.1E12) AND (zI < 1.1E12)", "(zI3 > -1.1E12) AND (zI3 < 1.1E12)"),
                         "zI": "IF %s THEN\n        zI := zI2;\n    ELSIF %s THEN\n        zI := zI3;\n    ELSE\n"
                               "        zPidOld := FALSE;\n    END_IF;" % ("(zI2 > -1.1E12) AND (zI2 < 1.1E12)", "(zI3 > -1.1E12) AND (zI3 < 1.1E12)"),
                         # the set value never jumps: a ramp goes on from the measurement, else the target; the
                         # integral starts again bumplessly, so the output does not move either
                         "Sp": "IF (zgSpRate > 0.0) AND (PvUsed > -1.1E12) AND (PvUsed < 1.1E12) THEN\n"
                               "        Sp := PvUsed;                (* a ramp goes on from the measurement *)\n"
                               "    ELSIF (zTgt > -1.1E12) AND (zTgt < 1.1E12) THEN\n"
                               "        Sp := zTgt;\n    ELSE\n        zInit := FALSE;\n    END_IF;\n"
                               "    zPidOld := FALSE;",
                         # the derivative's last PV: the last one used (a spoiled zXOld must not touch Sp)
                         "zXOld": "IF (PvUsed > -1.1E12) AND (PvUsed < 1.1E12) THEN\n        zXOld := PvUsed;\n"
                                  "    ELSIF (zX > -1.1E12) AND (zX < 1.1E12) THEN\n        zXOld := zX;\n    ELSE\n"
                                  "        zInit := FALSE;\n    END_IF;",
                         # the output: the last good one; the integral stays (the vote decides it), not worked back
                         # from the output (that was 10 points off for 70 s at a limit)
                         "Out": "Out := OpOut;                (* the last output (OpOut follows it outside Man) *)",
                         # the values kept for a start from three good PVs and for a held output: one that
                         # is no number empties the row, the block waits for three new ones
                         "zP1": "zPN := 0;", "zP2": "zPN := 0;", "zO1": "zON := 0;", "zO2": "zON := 0;", "zN1": "zNw := 0;", "zN2": "zNw := 0;"}},
    "LibMotor": {"ages": "zA", "limit": {"zFrac": FRAC}},
    "LibMotorVsd": {"ages": "zA", "signals": {"SpdFb"},
                    # running: from the speed, never raised (not up to SpdMin: a ramp stop or a soft start below it
                    # goes on from where it is)
                    "extra": {"SpdRef": "IF zCmd AND (Spd > -1.1E12) AND (Spd < 1.1E12) THEN\n"
                                        "        SpdRef := LIMIT(0.0, Spd, LIMIT(0.0, zgSpdMax, 100.0));   (* running: from the speed *)\n"
                                        "    ELSIF zCmd AND NOT Sim AND (SpdFb > -1.1E12) AND (SpdFb < 1.1E12) THEN\n"
                                        "        SpdRef := LIMIT(0.0, SpdFb, LIMIT(0.0, zgSpdMax, 100.0));   (* Spd spoiled too: from the feedback *)\n"
                                        "    END_IF;"},
                    # a reference has the range of its function: a huge number would freeze a ramp stop
                    "limit": {"SpdRef": ("-1.0", "101.0"), "zFrac": FRAC}},
    "LibTotal": {"signals": {"Flow"},
                 "limit": {"zrFrac": ("-0.000001", "1.0E8"), "zrDFrac": ("-0.000001", "1.0E8"),
                           "zrPul": ("-0.000001", "1.1E12")}},
    "LibValve": {},
    "LibValvePos": {"signals": {"PosFb"},
                    "extra": {"PosRef": "IF (Pos > -5.0) AND (Pos < 105.0) THEN\n        PosRef := Pos;"
                                        "               (* from where the valve is *)\n"
                                        "    ELSIF NOT Sim AND (PosFb > -5.0) AND (PosFb < 105.0) THEN\n"
                                        "        PosRef := PosFb;             (* Pos spoiled too: from the feedback *)\n    ELSE\n"
                                        "        PosRef := LIMIT(0.0, zgFailPos, 100.0);\n    END_IF;",
                              "zSimPos": "IF (Pos > -1.1E12) AND (Pos < 1.1E12) THEN\n        zSimPos := Pos;\n    END_IF;"},
                    # the simulated position works towards PosRef: the range of a position too
                    "limit": {"PosRef": ("-5.0", "105.0"), "zSimPos": ("-5.0", "105.0")}},
}


def decls(block):
    """[(section, name, type, default)] in file order; refuses what it cannot guard right"""
    out, sec, ours = [], None, False
    path = os.path.join(HERE, "src", block, "Variables.var")
    for line in open(path):
        if VBEGIN in line or VEND in line:
            ours = VBEGIN in line
            continue
        s = line.split("(*")[0].strip()
        if s.startswith("VAR"):
            sec = s
            continue
        if s.startswith("END_VAR"):
            sec = None
            continue
        m = re.match(r"(\w+)\s*:\s*([\w\[\]\.]+(?:\s+OF\s+\w+)?)\s*(?::=\s*([^;{]+?))?\s*(?:\{[^}]*\})?\s*;", s)
        if sec and re.match(r"\w+\s*,", s):
            raise SystemExit("%s: %r declares several names in one line: one per line, please" % (path, s))
        if m and sec:
            if m.group(1).startswith("zg") and not ours:
                raise SystemExit("%s: %s: the prefix zg is this script's (copies of pins)" % (path, m.group(1)))
            out.append((sec, m.group(1), m.group(2), (m.group(3) or "").strip()))
    return out


def num(x, lim=LIM, rng=None):
    lo, hi = rng or ("-" + lim, lim)
    return "(%s > %s) AND (%s < %s)" % (x, lo, x, hi)


def lit(d):
    if not d:
        return "0.0"
    if not re.fullmatch(r"[-+]?\d+(\.\d*)?([eE][-+]?\d+)?", d):
        raise SystemExit("default %r: a guard falls back to a literal number only" % d)
    return d if ("." in d or "E" in d.upper()) else d + ".0"


def build(block):
    sp = SPEC[block]
    ds = [d for d in decls(block) if not d[1].startswith(("zg", "zi"))]   # zi<pin>: set from zg<pin> every call
    pins = [d for d in ds if d[0] in ("VAR_INPUT", "VAR_IN_OUT") and d[2] == "REAL" and d[1] not in sp.get("signals", ())]
    outs = [d for d in ds if d[0] == "VAR_OUTPUT" and d[2] == "REAL"]
    mem = [d for d in ds if d[0].startswith("VAR") and d[0] not in ("VAR_INPUT", "VAR_IN_OUT", "VAR_OUTPUT")
           and "CONSTANT" not in d[0] and d[2] in ("REAL", "LREAL")]   # LREAL: a slow memory (f32check.py)
    code = [BEGIN,
            "(* parameters: a pin that is not a number gets its last good number back and sets ParLim (A4c) *)",
            "zGd := FALSE;"]
    for sec, n, _, dflt in pins:
        rg = pin_range(block, n)
        code.append("IF %s THEN\n    zg%s := %s;\nELSE\n    zGd := TRUE;\n    IF NOT (%s) THEN\n        zg%s := %s;\n    END_IF;%s\nEND_IF;"
                    % (num(n, rng=rg), n, n, num("zg" + n, rng=rg), n, lit(dflt),
                       "\n    %s := zg%s;" % (n, n) if sec == "VAR_IN_OUT" else ""))
        if sec == "VAR_IN_OUT":
            code.append("zi%s := zg%s;                (* the checked value: the block works on zg%s from here on *)" % (n, n, n))
    btn = [d for d in ds if d[0] == "VAR_IN_OUT" and d[2] in ("BOOL", "INT")]
    if btn:
        code.append("(* buttons and the mode (in-outs): read ONCE; the block works on zg<pin>, and a button is cleared at the "
                    "end only if it was seen: a press written inside the call stays for the next one *)")
    for _, n, t, _ in btn:
        code.append("zg%s := %s;\nzi%s := zg%s;" % (n, n, n, n))
    code.append("(* memory that is not a number (written from outside, or an overflow): thrown away (A4d); a delay sum "
                "below 0 too: it would hold its alarm or trip back for years (guardcheck G23) *)")
    body = open(os.path.join(HERE, "src", block, "Code.st")).read()
    timers = set(re.findall(r"^\s*(\w+) := \1 \+ (?:zgTS|zCyc);", body, re.M))
    for _, n, _, _ in outs + mem:
        lim = sp.get("limit", {}).get(n) or (TIMER if n in timers else None)
        extra = sp.get("extra", {}).get(n, "")
        code.append("IF NOT (%s) THEN\n    %s := 0.0;%s\nEND_IF;" % (num(n, rng=lim), n, ("\n    " + extra) if extra else ""))
    if sp.get("ages"):
        a = sp["ages"]
        if not {"iA", a} <= {d[1] for d in ds}:
            raise SystemExit("%s: the start-age guard needs iA : INT and %s : ARRAY[1..32] OF LREAL" % (block, a))
        code.append("FOR iA := 1 TO 32 DO          (* a start age that is no number or below 0 counts as a start just now:\n"
                    "                                rather too few starts than too many *)\n"
                    "    IF NOT ((%s[iA] > -0.001) AND (%s[iA] < %s)) THEN\n        %s[iA] := 0.0;\n    END_IF;\nEND_FOR;"
                    % (a, a, LIM, a))
    code.append(END)
    var = ["VAR RETAIN", "    " + VBEGIN, "    zGd : BOOL;                     (* a parameter pin was no number in this call: ParLim *)"]
    for _, n, _, dflt in pins:
        var.append("    zg%s : REAL := %s;" % (n, lit(dflt)))
    for sec, n, _, dflt in pins:
        if sec == "VAR_IN_OUT":
            var.append("    zi%s : REAL;" % n)
    for _, n, t, _ in btn:
        var.append("    zg%s : %s;\n    zi%s : %s;" % (n, t, n, t))
    var += ["    " + VEND, "END_VAR"]
    return "\n".join(code), "\n".join(var), len(pins), len(outs + mem)


PLMARK = "IF zGd THEN ParLim := TRUE; END_IF;   (* guards.py: a parameter that was no number shows *)"


def parlim(path):
    """after the block's first assignment of ParLim, OR in zGd (idempotent)"""
    s = open(path).read()
    if PLMARK in s:
        return
    k = s.index(END)
    m = re.compile(r"^ParLim := [^;]*;[^\n]*\n", re.M).search(s, k)
    if not m:
        raise SystemExit("%s: no line 'ParLim := ...' after the guards" % path)
    open(path, "w").write(s[:m.end()] + PLMARK + "\n" + s[m.end():])


WBEGIN, WEND = "(* ---- in-out pins back: written by guards.py ---- *)", "(* ---- end of the in-out pins ---- *)"


def write_back(path, names):
    """at the end of the block: an in-out pin the block changed gets the new value, unless a client wrote the pin
    during the call (it no longer holds the checked value): that write stays for the next call. Idempotent."""
    s = open(path).read()
    if WBEGIN in s:
        s = s[:s.index(WBEGIN)].rstrip("\n") + "\n"
    if names:
        s += "\n" + WBEGIN + "\n" + "".join("IF (zg%s <> zi%s) AND (%s = zi%s) THEN\n    %s := zg%s;\nEND_IF;\n" % (n, n, n, n, n, n) for n in names) + WEND + "\n"
    open(path, "w").write(s)


def body_uses(path, names, inouts=()):
    """after the guard section, the code reads zg<pin> instead of each input pin (outside comments; idempotent)"""
    s = open(path).read()
    k = s.index(END) + len(END)
    head, body = s[:k], s[k:]
    tail = ""
    if WBEGIN in body:
        body, tail = body[:body.index(WBEGIN)], body[body.index(WBEGIN):]
    names = list(names) + list(inouts)
    canon = {n.lower(): n for n in names}                         # ST names are not case sensitive
    # an input pin followed by := is the formal parameter of an inner call (an input is never assigned): kept
    pat = re.compile(r"(?<![\w.])(%s)\b(?!\s*:=)" % "|".join(sorted(names, key=len, reverse=True)), re.I)
    io = {n.lower() for n in inouts}
    pat_io = re.compile(r"(?<![\w.])(%s)\b" % "|".join(sorted(inouts, key=len, reverse=True)), re.I) if inouts else None
    sub = lambda x: "zg" + canon[x.group(1).lower()]                 # noqa: E731
    out, i = [], 0
    for m in re.finditer(r"\(\*.*?\*\)|'[^']*'", body, re.S):   # comments and strings stay as they are
        out.append(pat.sub(sub, body[i:m.start()]))
        out.append(m.group(0))
        i = m.end()
    out.append(pat.sub(sub, body[i:]))
    new = "".join(out)                                            # a pin of an inner block (x.Name) keeps its name
    if pat_io:                                                    # an in-out is also written: zg<pin> everywhere
        out, i = [], 0
        for m in re.finditer(r"\(\*.*?\*\)|'[^']*'", new, re.S):
            out.append(pat_io.sub(sub, new[i:m.start()]))
            out.append(m.group(0))
            i = m.end()
        out.append(pat_io.sub(sub, new[i:]))
        new = "".join(out)
    open(path, "w").write(head + new + tail)


def put(path, text, begin, end, where):
    s = open(path).read()
    if begin in s:
        i, j = s.index(begin), s.index(end) + len(end)
        if where == "var":                      # the whole VAR RETAIN section around the markers
            i = s.rindex("VAR RETAIN", 0, i)
            j = s.index("END_VAR", j) + len("END_VAR")
        s = s[:i] + text + s[j:]
    elif where == "var":
        s = s.rstrip("\n") + "\n\n" + text + "\n"
    else:                                       # after the header comment of the block
        k = s.index("*)") + 2
        s = s[:k] + "\n\n" + text + "\n" + s[k:]
    open(path, "w").write(s)


if __name__ == "__main__":
    for b in SPEC:
        code, var, np, nm = build(b)
        put(os.path.join(HERE, "src", b, "Code.st"), code, BEGIN, END, "code")
        put(os.path.join(HERE, "src", b, "Variables.var"), var, VBEGIN, VEND, "var")
        ins = [d[1] for d in decls(b) if d[0] == "VAR_INPUT" and d[2] == "REAL" and d[1] not in SPEC[b].get("signals", ())]
        ios = [d[1] for d in decls(b) if d[0] == "VAR_IN_OUT" and d[2] in ("REAL", "BOOL", "INT")
               and d[1] not in SPEC[b].get("signals", ())]
        if ins or ios:
            body_uses(os.path.join(HERE, "src", b, "Code.st"), ins, ios)
        write_back(os.path.join(HERE, "src", b, "Code.st"), ios)
        parlim(os.path.join(HERE, "src", b, "Code.st"))
        print("%-12s %2d parameters, %2d memory variables guarded" % (b, np, nm))
