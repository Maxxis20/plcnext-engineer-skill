(* LibTotal 1.0: totaliser of a flow. Per cycle Flow x TS / TimeBase is added while Run; nothing below Cutoff and
   nothing for a negative flow; while the input is bad nothing (BadMode 0) or SubstVal (BadMode 1) instead. Two
   totals: Total, the grand total, never reset (at RollOver whole units it starts again at 0 and Rolls counts it),
   and TotalDay, which a reset (OpReset, ResetIn edge) moves to TotalPrev and starts from 0. Done while TotalDay
   has reached Preset. Pulse gives one cycle TRUE per PulseQty units. In Sim SimFlow is counted and FlowBad is
   ignored. The totals are retained.

   Why a DINT and a REAL: a REAL has 24 bits (about 7 digits). At a total of 100000 its step is 0.0078, so the
   0.04 l of a 0.4 l/s flow per 100 ms cycle would be added with an error of 10 % and smaller amounts not at all.
   Each total is kept as whole units in a DINT (exact up to 2147483647) plus the remainder below one unit in a
   REAL (0 <= r < 1, step 6E-8 or finer): every addition goes into the remainder, the whole units are carried over
   into the DINT each cycle. The sum of the additions is then kept to about 1E-7 units per cycle at any size of
   the total. *)

(* ---- restart: the totals go on from where they were ---- *)
IF NOT zFirst THEN
    IF NOT zrInit THEN
        zrWhole := 0;
        zrFrac := 0.0;
        zrDWhole := 0;
        zrDFrac := 0.0;
        zrPrev := 0.0;
        zrRolls := 0;
        zrPul := 0.0;
        zrOwed := 0;
        zrPulses := 0;
        zrInit := TRUE;
    END_IF;
    zFirst := TRUE;
END_IF;

(* ---- pulses ---- *)
zRst := OpReset OR (ResetIn AND NOT zRstOld);
zRstOld := ResetIn;
OpReset := FALSE;
IF OpAck OR zRst THEN                (* a reset acknowledges too *)
    Unack := FALSE;
    OpAck := FALSE;
END_IF;

(* ---- parameters the block can work with: limited and shown (ParLim), never silently.
   TimeBase below 0.001 s (1 s); RollOver below 1 (1000000) or above 2000000000 (2000000000, room for the carry
   of one cycle in the DINT); Cutoff below 0 (0); BadMode not 0 or 1 (0: add nothing); PulseQty below 0 (0: no
   pulses); more than 50 pulses owed (PulseQty too small for the flow: the rest is dropped) ---- *)
ParLim := FALSE;
zTb := TimeBase;
IF zTb < 0.001 THEN
    zTb := 1.0;
    ParLim := TRUE;
END_IF;
zRoll := RollOver;
IF zRoll < 1 THEN
    zRoll := 1000000;
    ParLim := TRUE;
END_IF;
IF zRoll > 2000000000 THEN
    zRoll := 2000000000;
    ParLim := TRUE;
END_IF;
zCut := Cutoff;
IF zCut < 0.0 THEN
    zCut := 0.0;
    ParLim := TRUE;
END_IF;
zBm := BadMode;
IF (zBm < 0) OR (zBm > 1) THEN
    zBm := 0;
    ParLim := TRUE;
END_IF;
zPq := PulseQty;
IF zPq < 0.0 THEN
    zPq := 0.0;
    ParLim := TRUE;
END_IF;

(* ---- reset: the resettable total becomes the previous total; the grand total stays ---- *)
IF zRst THEN
    zrPrev := TO_REAL(zrDWhole) + zrDFrac;
    zrDWhole := 0;
    zrDFrac := 0.0;
END_IF;

(* ---- the flow that counts in this cycle ---- *)
zIn := Flow;
zBad := FALSE;
zSub := FALSE;
IF Sim THEN
    zIn := SimFlow;
ELSIF FlowBad THEN
    zBad := TRUE;
    IF zBm = 1 THEN
        zIn := SubstVal;
        zSub := TRUE;
    ELSE
        zIn := 0.0;
    END_IF;
END_IF;
zLow := (zIn <= 0.0) OR (zIn < zCut);    (* below the cut-off, or backwards: not counted *)
IF zLow OR NOT Run THEN
    zIn := 0.0;
END_IF;
FlowAct := zIn;
zAdd := zIn * TS / zTb;

(* ---- the sums: the addition goes into the remainders, whole units are carried into the DINTs ---- *)
zrFrac := zrFrac + zAdd;
IF zrFrac >= 1.0 THEN
    zK := TO_DINT(zrFrac);           (* rounds or truncates, whichever this tool does: made the floor below *)
    IF TO_REAL(zK) > zrFrac THEN
        zK := zK - 1;
    END_IF;
    zrWhole := zrWhole + zK;
    zrFrac := zrFrac - TO_REAL(zK);
END_IF;
IF zrWhole >= zRoll THEN             (* also right when RollOver was set below the total: every whole turn counts *)
    zK := zrWhole / zRoll;
    zrRolls := zrRolls + zK;
    zrWhole := zrWhole - zK * zRoll;
END_IF;
zrDFrac := zrDFrac + zAdd;
IF zrDFrac >= 1.0 THEN
    zK := TO_DINT(zrDFrac);
    IF TO_REAL(zK) > zrDFrac THEN
        zK := zK - 1;
    END_IF;
    zrDWhole := zrDWhole + zK;
    zrDFrac := zrDFrac - TO_REAL(zK);
END_IF;
IF zrDWhole >= 2000000000 THEN       (* the resettable total has no roll-over count: it starts again *)
    zrDWhole := zrDWhole - 2000000000;
END_IF;

(* ---- pulse output: one cycle TRUE, one FALSE, per PulseQty units ---- *)
IF zPq > 0.0 THEN
    zrPul := zrPul + zAdd;
    IF zrPul >= zPq THEN
        zK := TO_DINT(zrPul / zPq);
        IF TO_REAL(zK) * zPq > zrPul THEN
            zK := zK - 1;
        END_IF;
        zrPul := zrPul - TO_REAL(zK) * zPq;
        IF zK > 50 THEN
            zK := 50;
            ParLim := TRUE;
        END_IF;
        zrOwed := zrOwed + TO_INT(zK);
    END_IF;
ELSE
    zrPul := 0.0;
    zrOwed := 0;
END_IF;
IF zrOwed > 50 THEN
    zrOwed := 50;
    ParLim := TRUE;
END_IF;
IF Pulse THEN
    Pulse := FALSE;
ELSIF zrOwed > 0 THEN
    Pulse := TRUE;
    zrOwed := zrOwed - 1;
    zrPulses := zrPulses + 1;
END_IF;

(* ---- outputs ---- *)
Total := TO_REAL(zrWhole) + zrFrac;
TotalUnits := zrWhole;
TotalDay := TO_REAL(zrDWhole) + zrDFrac;
TotalPrev := zrPrev;
Rolls := zrRolls;
Pulses := zrPulses;
Adding := zAdd > 0.0;
Subst := zSub;
IF Preset > 0.0 THEN
    Done := TotalDay >= Preset;
ELSE
    Done := FALSE;
END_IF;
(* unacknowledged: a new bad input (the total is uncertain from here on) *)
IF zBad AND NOT zBadOld THEN
    Unack := TRUE;
END_IF;
zBadOld := zBad;

Status := 0;
IF Adding THEN Status := Status + 1; END_IF;
IF zBad THEN Status := Status + 2; END_IF;
IF zBad AND NOT zSub THEN Status := Status + 4; END_IF;
IF Sim THEN Status := Status + 32; END_IF;
IF Unack THEN Status := Status + 64; END_IF;
IF (NOT Run OR zLow) AND NOT (zBad AND NOT zSub) THEN Status := Status + 256; END_IF;
IF ParLim THEN Status := Status + 1024; END_IF;
