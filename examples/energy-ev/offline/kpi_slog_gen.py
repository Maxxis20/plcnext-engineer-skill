"""Writes src/FB_SLOG (Variables.var, Code.st): the ten page lines are repeated code. Run: python3 offline/kpi_slog_gen.py"""
import os
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "FB_SLOG")
F = [("No", "DINT", "session number (1 = the first ever), 0 empty", "zNo"),
     ("Ch", "INT", "charger", "rCh[zI]"),
     ("StartS", "DINT", "plug-in, model s", "rSt[zI]"),
     ("EndS", "DINT", "unplug, model s", "rEn[zI]"),
     ("KWh", "REAL", "kWh", "rKWh[zI]"),
     ("SpotC", "REAL", "spot cost, c", "rSp[zI]"),
     ("CostC", "REAL", "total cost, c", "rCo[zI]"),
     ("Pauses", "INT", "pauses", "rPa[zI]"),
     ("Dep", "INT", "departure: 1 met, 0 missed, -1 none given", "rDe[zI]"),
     ("Risk", "BOOL", "the session was called at risk", "rRi[zI]")]
EMPTY = {"DINT": "0", "INT": "0", "REAL": "0.0", "BOOL": "FALSE"}
v = []
w = v.append
w("VAR_INPUT")
w("    Ev : BOOL;                      (* one call: a session ended, store the line below *)")
w("    Ch : INT;                       (* charger *)")
w("    StartS : DINT;                  (* plug-in, model s *)")
w("    EndS : DINT;                    (* unplug, model s *)")
w("    KWh : REAL;                     (* session energy, kWh *)")
w("    SpotC : REAL;                   (* session spot cost, c *)")
w("    CostC : REAL;                   (* session total cost, c *)")
w("    Pauses : INT;                   (* pauses in the session *)")
w("    DepMet : INT;                   (* 1 departure met, 0 missed, -1 no departure given *)")
w("    RiskFlag : BOOL;                (* the session was called at risk *)")
w("    Page : INT;                     (* 0..19: which ten lines to show, newest first (0 = the newest ten) *)")
w("END_VAR")
w("")
w("VAR_OUTPUT")
w("    Count : DINT;                   (* sessions ever logged *)")
w("    NewestIdx : INT;                (* ring slot of the newest line, 1..200 (0 none) *)")
w("    Stored : INT;                   (* lines in the ring, 0..200 *)")
w("    PageAct : INT;                  (* the page shown (Page limited to 0..19) *)")
w("    (* the page: ten lines of scalars, L1 the newest of the page; LnNo 0 = empty line (fields 0) *)")
for n in range(1, 11):
    for f, t, c, _ in F:
        w("    L%d%s : %s;%s(* %s *)" % (n, f, t, " " * max(1, 28 - len("    L%d%s : %s;" % (n, f, t)) + 4), c))
w("END_VAR")
w("")
w("VAR")
w("    i : INT;")
w("    zI : INT;                       (* ring slot of the line being shown *)")
w("    zO : INT;                       (* offset from the newest, 0..199 *)")
w("    zNo : DINT;                     (* session number of the line being shown *)")
w("    zOk : BOOL;")
w("    rCh : ARRAY[1..200] OF INT;")
w("    rSt : ARRAY[1..200] OF DINT;")
w("    rEn : ARRAY[1..200] OF DINT;")
w("    rKWh : ARRAY[1..200] OF REAL;")
w("    rSp : ARRAY[1..200] OF REAL;")
w("    rCo : ARRAY[1..200] OF REAL;")
w("    rPa : ARRAY[1..200] OF INT;")
w("    rDe : ARRAY[1..200] OF INT;")
w("    rRi : ARRAY[1..200] OF BOOL;")
w("END_VAR")
open(os.path.join(D, "Variables.var"), "w").write("\n".join(v) + "\n")

c = []
w = c.append
w("""(* FB_SLOG: the session log, a ring of 200 lines (charger, start, end, kWh, spot cost, total cost, pauses, departure
   met / missed / none, at risk). Ev stores one line in the slot after the newest; the 201st line overwrites the
   oldest. Page 0..19 shows ten lines newest first as scalar outputs L1.. to L10.. (an operator page cannot index, and
   scalars avoid binding to an array element of a block's output). A line beyond what is stored shows No 0 and
   zeros. Session number of a line = Count - offset from the newest; the ring slot = NewestIdx - offset, wrapped.
   Generated with the ten line blocks by offline/kpi_slog_gen.py: change it there. Not retained: a Write and Start empties it. *)

IF Ev THEN
    zI := NewestIdx + 1;
    IF (zI < 1) OR (zI > 200) THEN
        zI := 1;
    END_IF;
    rCh[zI] := Ch;
    rSt[zI] := StartS;
    rEn[zI] := EndS;
    rKWh[zI] := KWh;
    rSp[zI] := SpotC;
    rCo[zI] := CostC;
    rPa[zI] := Pauses;
    rDe[zI] := DepMet;
    rRi[zI] := RiskFlag;
    NewestIdx := zI;
    Count := Count + 1;
    IF Stored < 200 THEN
        Stored := Stored + 1;
    END_IF;
END_IF;

PageAct := Page;
IF PageAct < 0 THEN
    PageAct := 0;
END_IF;
IF PageAct > 19 THEN
    PageAct := 19;
END_IF;
zO := PageAct * 10;
zNo := Count;
FOR i := 1 TO PageAct DO
    zNo := zNo - 10;
END_FOR;
""")
for n in range(1, 11):
    w("(* line %d *)" % n)
    w("zOk := zO < Stored;")
    w("zI := NewestIdx - zO;")
    w("IF zI < 1 THEN")
    w("    zI := zI + 200;")
    w("END_IF;")
    w("IF zOk THEN")
    for f, t, cm, src in F:
        w("    L%d%s := %s;" % (n, f, src))
    w("ELSE")
    for f, t, cm, src in F:
        w("    L%d%s := %s;" % (n, f, EMPTY[t]))
    w("END_IF;")
    if n < 10:
        w("zO := zO + 1;")
        w("zNo := zNo - 1;")
    w("")
open(os.path.join(D, "Code.st"), "w").write("\n".join(c).rstrip() + "\n")
