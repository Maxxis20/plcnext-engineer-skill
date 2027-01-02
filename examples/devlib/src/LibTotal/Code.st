(* LibTotal 2.1.0 (common form of 2026-12-31; TS 0 = the true time, see steps.py): totaliser of a flow. Per cycle Flow x TS / TimeBase is added while Run; nothing below Cutoff and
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

(* ---- number guards: written by guards.py, do not edit by hand ---- *)
(* parameters: a pin that is not a number gets its last good number back and sets ParLim (A4c) *)
zGd := FALSE;
IF (SimFlow > -1.1E12) AND (SimFlow < 1.1E12) THEN
    zgSimFlow := SimFlow;
ELSE
    zGd := TRUE;
    IF NOT ((zgSimFlow > -1.1E12) AND (zgSimFlow < 1.1E12)) THEN
        zgSimFlow := 0.0;
    END_IF;
END_IF;
IF (TimeBase > -1.1E12) AND (TimeBase < 1.1E12) THEN
    zgTimeBase := TimeBase;
ELSE
    zGd := TRUE;
    IF NOT ((zgTimeBase > -1.1E12) AND (zgTimeBase < 1.1E12)) THEN
        zgTimeBase := 1.0;
    END_IF;
END_IF;
IF (Cutoff > -1.1E12) AND (Cutoff < 1.1E12) THEN
    zgCutoff := Cutoff;
ELSE
    zGd := TRUE;
    IF NOT ((zgCutoff > -1.1E12) AND (zgCutoff < 1.1E12)) THEN
        zgCutoff := 0.0;
    END_IF;
END_IF;
IF (SubstVal > -1.1E12) AND (SubstVal < 1.1E12) THEN
    zgSubstVal := SubstVal;
ELSE
    zGd := TRUE;
    IF NOT ((zgSubstVal > -1.1E12) AND (zgSubstVal < 1.1E12)) THEN
        zgSubstVal := 0.0;
    END_IF;
END_IF;
IF (Preset > -1.1E12) AND (Preset < 1.1E12) THEN
    zgPreset := Preset;
ELSE
    zGd := TRUE;
    IF NOT ((zgPreset > -1.1E12) AND (zgPreset < 1.1E12)) THEN
        zgPreset := 0.0;
    END_IF;
END_IF;
IF (PulseQty > -1.1E12) AND (PulseQty < 1.1E12) THEN
    zgPulseQty := PulseQty;
ELSE
    zGd := TRUE;
    IF NOT ((zgPulseQty > -1.1E12) AND (zgPulseQty < 1.1E12)) THEN
        zgPulseQty := 10.0;
    END_IF;
END_IF;
IF (TS > -0.000001) AND (TS < 1.1E12) THEN
    zgTS := TS;
ELSE
    zGd := TRUE;
    IF NOT ((zgTS > -0.000001) AND (zgTS < 1.1E12)) THEN
        zgTS := 0.0;
    END_IF;
END_IF;
(* buttons and the mode (in-outs): read ONCE; the block works on zg<pin>, and a button is cleared at the end only if it was seen: a press written inside the call stays for the next one *)
zgOpReset := OpReset;
ziOpReset := zgOpReset;
zgOpAck := OpAck;
ziOpAck := zgOpAck;
(* memory that is not a number (written from outside, or an overflow): thrown away (A4d); a delay sum below 0 too: it would hold its alarm or trip back for years (guardcheck G23) *)
IF NOT ((Total > -1.1E12) AND (Total < 1.1E12)) THEN
    Total := 0.0;
END_IF;
IF NOT ((TotalDay > -1.1E12) AND (TotalDay < 1.1E12)) THEN
    TotalDay := 0.0;
END_IF;
IF NOT ((TotalPrev > -1.1E12) AND (TotalPrev < 1.1E12)) THEN
    TotalPrev := 0.0;
END_IF;
IF NOT ((FlowAct > -1.1E12) AND (FlowAct < 1.1E12)) THEN
    FlowAct := 0.0;
END_IF;
IF NOT ((zTb > -1.1E12) AND (zTb < 1.1E12)) THEN
    zTb := 0.0;
END_IF;
IF NOT ((zCut > -1.1E12) AND (zCut < 1.1E12)) THEN
    zCut := 0.0;
END_IF;
IF NOT ((zPq > -1.1E12) AND (zPq < 1.1E12)) THEN
    zPq := 0.0;
END_IF;
IF NOT ((zIn > -1.1E12) AND (zIn < 1.1E12)) THEN
    zIn := 0.0;
END_IF;
IF NOT ((zAdd > -1.1E12) AND (zAdd < 1.1E12)) THEN
    zAdd := 0.0;
END_IF;
IF NOT ((zCDt > -1.1E12) AND (zCDt < 1.1E12)) THEN
    zCDt := 0.0;
END_IF;
IF NOT ((zCIv1 > -1.1E12) AND (zCIv1 < 1.1E12)) THEN
    zCIv1 := 0.0;
END_IF;
IF NOT ((zCIv2 > -1.1E12) AND (zCIv2 < 1.1E12)) THEN
    zCIv2 := 0.0;
END_IF;
IF NOT ((zCIv3 > -1.1E12) AND (zCIv3 < 1.1E12)) THEN
    zCIv3 := 0.0;
END_IF;
IF NOT ((zCUsu > -1.1E12) AND (zCUsu < 1.1E12)) THEN
    zCUsu := 0.0;
END_IF;
IF NOT ((zCPin > -1.1E12) AND (zCPin < 1.1E12)) THEN
    zCPin := 0.0;
END_IF;
IF NOT ((zCyc > -1.1E12) AND (zCyc < 1.1E12)) THEN
    zCyc := 0.0;
END_IF;
IF NOT ((zCycOld > -1.1E12) AND (zCycOld < 1.1E12)) THEN
    zCycOld := 0.0;
END_IF;
IF NOT ((zCLeast > -1.1E12) AND (zCLeast < 1.1E12)) THEN
    zCLeast := 0.0;
END_IF;
IF NOT ((zrFrac > -0.000001) AND (zrFrac < 1.0E8)) THEN
    zrFrac := 0.0;
END_IF;
IF NOT ((zrDFrac > -0.000001) AND (zrDFrac < 1.0E8)) THEN
    zrDFrac := 0.0;
END_IF;
IF NOT ((zrPrev > -1.1E12) AND (zrPrev < 1.1E12)) THEN
    zrPrev := 0.0;
END_IF;
IF NOT ((zrPul > -0.000001) AND (zrPul < 1.1E12)) THEN
    zrPul := 0.0;
END_IF;
(* ---- end of the number guards ---- *)
(* ---- the step of this call: written by steps.py, do not edit by hand ---- *)
(* TS 0: the true time since the last call, from the block's own timer; after a pause (more than three and a half usual
   steps, the longest of the last three, in whole ms; never at 50 ms or less; never before a step is measured) the
   usual step, at least 1 s, never more than the true time; 0 in the first call; at most 1 s in the second (no step
   measured yet); never negative; at most 30 s.
   TS given: the pin, at most 30 s *)
zCTon(IN := TRUE, PT := T#20D);
zCEt := zCTon.ET;
zCDtMs := MAX(MIN(TO_DINT(MAX(zCEt - zCEtOld, zCEt - zCEtOl2)), 100000000), 0);   (* the longer of the two copies, whole ms; both written ahead: 0 *)
zCDt := TO_REAL(zCDtMs) * 0.001;
zCGiven := zgTS > 0.0005;
zCTsLim := (zgTS > 30.0) OR ((zgTS > 0.0) AND NOT zCGiven);
zCPin := MIN(zgTS, 30.0);
zCUsu := MAX(zCIv1, MAX(zCIv2, zCIv3));
zCUsMs := MIN(MAX(zCMs1, MAX(zCMs2, zCMs3)), 100000000);   (* 27 h at most: GAP_D x it stays a DINT *)
IF zCGiven AND NOT ((zCIv1 > 0.0) AND (zCIv2 > 0.0) AND (zCIv3 > 0.0)) THEN
    zCUsu := zCPin;                  (* three steps not measured yet (after a start): a given TS stands in *)
    zCUsMs := TO_DINT(zCPin * 1000.0);
END_IF;
(* the pause test in whole ms (in REAL 3000 * 0.001 = 3.0000002): more than 7/2 usual steps, never at 50 ms or less,
   never while no step is measured (no usual step to compare with) *)
zCGap := zCRan AND (zCUsMs > 0) AND (zCDtMs > 50) AND (2 * zCDtMs > 7 * zCUsMs);
IF zCRan THEN
    zCIv3 := zCIv2;                  (* every step goes in, a pause too: a task that really got slower is no pause for good *)
    zCIv2 := zCIv1;
    zCIv1 := zCDt;
    zCMs3 := zCMs2;
    zCMs2 := zCMs1;
    zCMs1 := zCDtMs;
END_IF;
IF zCEt > T#10D THEN                 (* the timer starts again long before its end *)
    zCTon(IN := FALSE, PT := T#20D);
    zCTon(IN := TRUE, PT := T#20D);
    zCEt := zCTon.ET;
END_IF;
zCEtOld := zCEt;
zCEtOl2 := zCEt;
IF zCGiven THEN
    zCyc := zCPin;
ELSIF NOT zCRan THEN
    zCyc := 0.0;
ELSIF zCGap THEN
    zCyc := MIN(MIN(MAX(zCUsu, 1.0), zCDt), 30.0);   (* never more than the true time: a delay is never early *)
ELSIF zCUsMs <= 0 THEN
    zCyc := MIN(zCDt, 1.0);          (* no step measured yet (the second call after a start): 1 s at most *)
ELSE
    zCyc := MIN(zCDt, 30.0);
END_IF;
zCLeast := zCyc;
IF NOT zCGiven THEN
    IF zCycOld > 0.0 THEN
        zCLeast := MIN(zCyc, zCycOld);
    END_IF;
    zCLeast := zCLeast * 0.95;
END_IF;
zCycOld := zCyc;
zCRan := TRUE;
(* ---- end of the step of this call ---- *)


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
zRst := zgOpReset OR (ResetIn AND NOT zRstOld);
zRstOld := ResetIn;
zgOpReset := FALSE;
IF zgOpAck OR zRst THEN                (* a reset acknowledges too *)
    Unack := FALSE;
    zgOpAck := FALSE;
END_IF;

(* ---- parameters the block can work with: limited and shown (ParLim), never silently.
   TimeBase below 0.001 s (1 s); RollOver below 1 (1000000) or above 2000000000 (2000000000, room for the carry
   of one cycle in the DINT); Cutoff below 0 (0); BadMode not 0 or 1 (0: add nothing); PulseQty below 0 (0: no
   pulses); more than 50 pulses owed (PulseQty too small for the flow: the rest is dropped) ---- *)
ParLim := FALSE;
IF zGd THEN ParLim := TRUE; END_IF;   (* guards.py: a parameter that was no number shows *)
IF zCTsLim THEN ParLim := TRUE; END_IF;   (* steps.py: TS above 30 s, or between 0 and 0.0005 s *)
zTb := zgTimeBase;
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
zCut := zgCutoff;
IF zCut < 0.0 THEN
    zCut := 0.0;
    ParLim := TRUE;
END_IF;
zBm := BadMode;
IF (zBm < 0) OR (zBm > 1) THEN
    zBm := 0;
    ParLim := TRUE;
END_IF;
zPq := zgPulseQty;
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
zNum := (Flow > -1.1E12) AND (Flow < 1.1E12);     (* a flow that is no number is a bad flow *)
IF Sim THEN
    zIn := zgSimFlow;
ELSIF FlowBad OR NOT zNum THEN
    zBad := TRUE;
    IF zBm = 1 THEN
        zIn := zgSubstVal;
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
zAdd := zIn * zCyc / zTb;
IF zAdd > 1.0E8 THEN                 (* more in one cycle than the DINTs can carry: limited and shown *)
    zAdd := 1.0E8;
    ParLim := TRUE;
END_IF;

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
        IF zrPul >= zPq * 1000.0 THEN    (* far more than 50 pulses: no DINT conversion that could overflow *)
            zK := 1000;
            zrPul := 0.0;
        ELSE
            zK := TO_DINT(zrPul / zPq);
            IF TO_REAL(zK) * zPq > zrPul THEN
                zK := zK - 1;
            END_IF;
            zrPul := zrPul - TO_REAL(zK) * zPq;
        END_IF;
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
IF zgPreset > 0.0 THEN
    Done := TotalDay >= zgPreset;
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

(* ---- in-out pins back: written by guards.py ---- *)
IF (zgOpReset <> ziOpReset) AND (OpReset = ziOpReset) THEN
    OpReset := zgOpReset;
END_IF;
IF (zgOpAck <> ziOpAck) AND (OpAck = ziOpAck) THEN
    OpAck := zgOpAck;
END_IF;
(* ---- end of the in-out pins ---- *)
