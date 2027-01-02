(* LibAnalog 2.1.0 (common form of 2026-12-31; TS 0 = the true time, see steps.py): one measurement. Value source in priority Sim > bad (hold or substitute) > measured. Limits with
   on-delay and hysteresis (no off-delay); while bad the limits hold and their delays stop.
   A held value (SubstMode 0) is the middle one of the filter values of the last three good calls,
   taken in the first call out of the band; after a pause in the calls (steps.py: zCGap) the kept ones are
   forgotten. In front of the filter: the middle one of three RAW values, kept over a pause and over a fault; Bad
   clears when BadDly is over and three good readings have come since the last bad one; behind a fault the filter
   is not fed until Bad goes and is set then to the middle of the last three good readings (F2, 2.1.0). FiltT is 60 s at most (above: 60 s and ParLim). *)

(* ---- number guards: written by guards.py, do not edit by hand ---- *)
(* parameters: a pin that is not a number gets its last good number back and sets ParLim (A4c) *)
zGd := FALSE;
IF (SimVal > -1.1E12) AND (SimVal < 1.1E12) THEN
    zgSimVal := SimVal;
ELSE
    zGd := TRUE;
    IF NOT ((zgSimVal > -1.1E12) AND (zgSimVal < 1.1E12)) THEN
        zgSimVal := 0.0;
    END_IF;
END_IF;
IF (RawLo > -1.1E12) AND (RawLo < 1.1E12) THEN
    zgRawLo := RawLo;
ELSE
    zGd := TRUE;
    IF NOT ((zgRawLo > -1.1E12) AND (zgRawLo < 1.1E12)) THEN
        zgRawLo := 4.0;
    END_IF;
END_IF;
IF (RawHi > -1.1E12) AND (RawHi < 1.1E12) THEN
    zgRawHi := RawHi;
ELSE
    zGd := TRUE;
    IF NOT ((zgRawHi > -1.1E12) AND (zgRawHi < 1.1E12)) THEN
        zgRawHi := 20.0;
    END_IF;
END_IF;
IF (EuLo > -1.1E12) AND (EuLo < 1.1E12) THEN
    zgEuLo := EuLo;
ELSE
    zGd := TRUE;
    IF NOT ((zgEuLo > -1.1E12) AND (zgEuLo < 1.1E12)) THEN
        zgEuLo := 0.0;
    END_IF;
END_IF;
IF (EuHi > -1.1E12) AND (EuHi < 1.1E12) THEN
    zgEuHi := EuHi;
ELSE
    zGd := TRUE;
    IF NOT ((zgEuHi > -1.1E12) AND (zgEuHi < 1.1E12)) THEN
        zgEuHi := 100.0;
    END_IF;
END_IF;
IF (BadLo > -1.1E12) AND (BadLo < 1.1E12) THEN
    zgBadLo := BadLo;
ELSE
    zGd := TRUE;
    IF NOT ((zgBadLo > -1.1E12) AND (zgBadLo < 1.1E12)) THEN
        zgBadLo := 3.6;
    END_IF;
END_IF;
IF (BadHi > -1.1E12) AND (BadHi < 1.1E12) THEN
    zgBadHi := BadHi;
ELSE
    zGd := TRUE;
    IF NOT ((zgBadHi > -1.1E12) AND (zgBadHi < 1.1E12)) THEN
        zgBadHi := 21.0;
    END_IF;
END_IF;
IF (BadDly > -1.1E12) AND (BadDly < 1.1E12) THEN
    zgBadDly := BadDly;
ELSE
    zGd := TRUE;
    IF NOT ((zgBadDly > -1.1E12) AND (zgBadDly < 1.1E12)) THEN
        zgBadDly := 0.5;
    END_IF;
END_IF;
IF (FiltT > -1.1E12) AND (FiltT < 1.1E12) THEN
    zgFiltT := FiltT;
ELSE
    zGd := TRUE;
    IF NOT ((zgFiltT > -1.1E12) AND (zgFiltT < 1.1E12)) THEN
        zgFiltT := 2.0;
    END_IF;
END_IF;
IF (LimHH > -3.0E38) AND (LimHH < 3.0E38) THEN
    zgLimHH := LimHH;
ELSE
    zGd := TRUE;
    IF NOT ((zgLimHH > -3.0E38) AND (zgLimHH < 3.0E38)) THEN
        zgLimHH := 90.0;
    END_IF;
END_IF;
IF (LimH > -3.0E38) AND (LimH < 3.0E38) THEN
    zgLimH := LimH;
ELSE
    zGd := TRUE;
    IF NOT ((zgLimH > -3.0E38) AND (zgLimH < 3.0E38)) THEN
        zgLimH := 80.0;
    END_IF;
END_IF;
IF (LimL > -3.0E38) AND (LimL < 3.0E38) THEN
    zgLimL := LimL;
ELSE
    zGd := TRUE;
    IF NOT ((zgLimL > -3.0E38) AND (zgLimL < 3.0E38)) THEN
        zgLimL := 20.0;
    END_IF;
END_IF;
IF (LimLL > -3.0E38) AND (LimLL < 3.0E38) THEN
    zgLimLL := LimLL;
ELSE
    zGd := TRUE;
    IF NOT ((zgLimLL > -3.0E38) AND (zgLimLL < 3.0E38)) THEN
        zgLimLL := 10.0;
    END_IF;
END_IF;
IF (Hyst > -1.1E12) AND (Hyst < 1.1E12) THEN
    zgHyst := Hyst;
ELSE
    zGd := TRUE;
    IF NOT ((zgHyst > -1.1E12) AND (zgHyst < 1.1E12)) THEN
        zgHyst := 1.0;
    END_IF;
END_IF;
IF (DlyHL > -1.1E12) AND (DlyHL < 1.1E12) THEN
    zgDlyHL := DlyHL;
ELSE
    zGd := TRUE;
    IF NOT ((zgDlyHL > -1.1E12) AND (zgDlyHL < 1.1E12)) THEN
        zgDlyHL := 5.0;
    END_IF;
END_IF;
IF (DlyHHLL > -1.1E12) AND (DlyHHLL < 1.1E12) THEN
    zgDlyHHLL := DlyHHLL;
ELSE
    zGd := TRUE;
    IF NOT ((zgDlyHHLL > -1.1E12) AND (zgDlyHHLL < 1.1E12)) THEN
        zgDlyHHLL := 2.0;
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
IF NOT ((Pv > -1.1E12) AND (Pv < 1.1E12)) THEN
    Pv := 0.0;
    IF (zF > -1.1E12) AND (zF < 1.1E12) THEN
        Pv := TO_REAL(zF);
    ELSE
        zInit := FALSE;    (* both spoiled: the filter starts again from the measurement *)
    END_IF;
END_IF;
IF NOT ((PvMeas > -1.1E12) AND (PvMeas < 1.1E12)) THEN
    PvMeas := 0.0;
END_IF;
IF NOT ((zFA > -1.1E12) AND (zFA < 1.1E12)) THEN
    zFA := 0.0;
END_IF;
IF NOT ((zFB > -1.1E12) AND (zFB < 1.1E12)) THEN
    zFB := 0.0;
END_IF;
IF NOT ((zFTol > -1.1E12) AND (zFTol < 1.1E12)) THEN
    zFTol := 0.0;
END_IF;
IF NOT ((zBadT > -0.000001) AND (zBadT < 1.1E12)) THEN
    zBadT := 0.0;
END_IF;
IF NOT ((zGoodT > -0.000001) AND (zGoodT < 1.1E12)) THEN
    zGoodT := 0.0;
END_IF;
IF NOT ((zSpan > -1.1E12) AND (zSpan < 1.1E12)) THEN
    zSpan := 0.0;
END_IF;
IF NOT ((zEu > -1.1E12) AND (zEu < 1.1E12)) THEN
    zEu := 0.0;
END_IF;
IF NOT ((zF > -1.1E12) AND (zF < 1.1E12)) THEN
    zF := 0.0;
    IF (Pv > -1.1E12) AND (Pv < 1.1E12) THEN
        zF := TO_LREAL(Pv);    (* the filter and a held value go on from the last output *)
    ELSE
        zInit := FALSE;
    END_IF;
END_IF;
IF NOT ((zTHH > -0.000001) AND (zTHH < 1.1E12)) THEN
    zTHH := 0.0;
END_IF;
IF NOT ((zTH > -0.000001) AND (zTH < 1.1E12)) THEN
    zTH := 0.0;
END_IF;
IF NOT ((zTL > -0.000001) AND (zTL < 1.1E12)) THEN
    zTL := 0.0;
END_IF;
IF NOT ((zTLL > -0.000001) AND (zTLL < 1.1E12)) THEN
    zTLL := 0.0;
END_IF;
IF NOT ((zF1 > -1.1E12) AND (zF1 < 1.1E12)) THEN
    zF1 := 0.0;
    zFN := 0;
END_IF;
IF NOT ((zF2 > -1.1E12) AND (zF2 < 1.1E12)) THEN
    zF2 := 0.0;
    zFN := 0;
END_IF;
IF NOT ((zR1 > -1.1E12) AND (zR1 < 1.1E12)) THEN
    zR1 := 0.0;
    zRN := 0;
END_IF;
IF NOT ((zR2 > -1.1E12) AND (zR2 < 1.1E12)) THEN
    zR2 := 0.0;
    zRN := 0;
END_IF;
IF NOT ((zRm > -1.1E12) AND (zRm < 1.1E12)) THEN
    zRm := 0.0;
END_IF;
IF NOT ((zEuM > -1.1E12) AND (zEuM < 1.1E12)) THEN
    zEuM := 0.0;
END_IF;
IF NOT ((zFilt > -1.1E12) AND (zFilt < 1.1E12)) THEN
    zFilt := 0.0;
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
IF (zFN < 0) OR (zFN > 2) THEN       (* the count of the kept values: outside 0..2 (written) nothing is kept *)
    zFN := 0;
END_IF;



IF zgOpAck OR zgOpReset THEN             (* a reset only acknowledges here: nothing is latched *)
    Unack := FALSE;
    zgOpAck := FALSE;
    zgOpReset := FALSE;
END_IF;
(* limits out of order or no raw span: each limit still acts on its own number, the scaled value is EuLo; shown *)
ParLim := NOT ((zgLimLL <= zgLimL) AND (zgLimL <= zgLimH) AND (zgLimH <= zgLimHH)) OR (ABS(zgRawHi - zgRawLo) < 0.000001);
IF (zgHyst < 0.0) OR (zgBadLo > zgBadHi) THEN   (* a negative hysteresis (alarms chatter) or the bad band upside down (always bad) *)
    ParLim := TRUE;
END_IF;
IF zGd THEN ParLim := TRUE; END_IF;   (* guards.py: a parameter that was no number shows *)
IF zCTsLim THEN ParLim := TRUE; END_IF;   (* steps.py: TS above 30 s, or between 0 and 0.0005 s *)
zFilt := zgFiltT;
IF zFilt > 60.0 THEN                 (* a filter above 60 s is cut to 60 s, and shown: a slower one hides an alarm (a step
                                        of 50 to 100 % passes 90 % after 97 s at 60 s) *)
    zFilt := 60.0;
    ParLim := TRUE;
END_IF;   (* guards.py: a parameter that was no number shows *)

(* ---- quality: out of the failure band, debounced both ways; a Raw that is no number is out of it (a NaN fails
   every strict comparison: NOT inside, not "below or above"). In the first call after a start a bad signal is bad
   at once: there is no good value to hold, and a device interlocked on Bad must not start in that call (A4b) ---- *)
zNum := (Raw > -1.1E12) AND (Raw < 1.1E12);
zOor := (NOT zNum) OR (Raw < zgBadLo) OR (Raw > zgBadHi);
IF zOor AND NOT zRan AND NOT Sim THEN
    Bad := TRUE;
    zBadT := zgBadDly;
END_IF;
zRan := TRUE;
Bad := Bad OR zBadC;                 (* Bad in two places: a write of FALSE into one of them alone changes nothing *)
zGoodK := MIN(zGoodN, zGoodN2);      (* good readings since the last bad one, two copies: the smaller one counts *)
IF (zGoodK < 0) OR (zGoodK > 3) THEN
    zGoodK := 0;
END_IF;
zGoodK0 := zGoodK;
zWaitK := zWait OR zWait2;
IF zWaitK AND NOT Sim THEN
    Bad := TRUE;                     (* F2: behind a fault Bad goes only by the release (not by Sim switched off, not by a
                                        client write): the filter waits for it *)
END_IF;
IF Sim THEN
    zBadT := 0.0;
    zGoodT := 0.0;
    Bad := FALSE;
ELSIF zOor THEN
    zGoodT := 0.0;
    zBadT := zBadT + zCyc;
    IF zBadT >= zgBadDly + zCyc - 0.001 THEN   (* counted from the cycle after the edge: never early *)
        Bad := TRUE;
        zBadT := zgBadDly;
    END_IF;
ELSE
    zBadT := 0.0;
    zGoodT := zGoodT + zCyc;
    IF zGoodT >= zgBadDly + zCyc - 0.001 THEN   (* counted from the cycle after the edge: never early *)
        (* and three good readings have come since the last bad one: two before this call and this one, so the
           middle one of three stands on readings since the fault only; nothing kept from before the fault enters it
           (2.1.0; 2.0.0: one call after BadDly was over) *)
        IF zGoodK >= 2 THEN
            Bad := FALSE;
        END_IF;
        zGoodT := zgBadDly;
    END_IF;
END_IF;
IF zOor THEN
    zGoodK := 0;
ELSIF zGoodK < 3 THEN
    zGoodK := zGoodK + 1;
END_IF;
zGoodN := zGoodK;
zGoodN2 := zGoodK;
zBadC := Bad;
(* F2 (2.1.0): behind a fault nothing from before it and no reading of the wait enters the filter: a bad reading while
   Bad is TRUE (or under Sim) starts the wait; in the good calls of the wait the filter is not fed, and in the call in
   which Bad goes (under Sim: the third good reading since the last bad one) it is SET to the middle of the last three
   good readings; the history of the held value starts again there *)
IF zOor AND (Bad OR Sim) THEN
    zWait := TRUE;
    zWait2 := TRUE;
    zWaitK := TRUE;
END_IF;

(* ---- the middle one of the last three good raw values goes into the filter, also with FiltT 0: one wrong reading never
   comes out. The two kept values stay over a fault and over a pause in the calls, so the first call after a pause
   passes an old good value. Price: one call later. The first two calls after a start show the signal as it is; the
   filter starts again with the third ---- *)
IF (zRN < 0) OR (zRN > 2) THEN
    zRN := 0;
END_IF;
zFirst := NOT (zMid AND zMid2);
zRm := Raw;
IF NOT zOor THEN
    IF zRN >= 2 THEN
        zRm := MAX(MIN(Raw, zR1), MIN(MAX(Raw, zR1), zR2));
        zMid := TRUE;
        zMid2 := TRUE;
    END_IF;
    zR2 := zR1;
    zR1 := Raw;
    IF zRN < 2 THEN
        zRN := zRN + 1;
    END_IF;
END_IF;

(* ---- the value to hold: out of the band, from the first such call on (also while BadDly runs), the middle one of
   the filter values of the last three good calls. Kept only from good calls in a row since the filter has a value,
   and not across a pause in the calls (a block that is always called late keeps them) ---- *)
IF NOT zOor THEN
    zF2 := zF1;
    zF1 := zF;
    IF zInit AND NOT (zCGap AND NOT zGapOld) AND NOT zFirst AND NOT zWaitK THEN   (* F2: the history of the held
                                     value starts again with the filter: nothing from before a fault *)
        IF zFN < 2 THEN
            zFN := zFN + 1;
        END_IF;
    ELSE
        zFN := 0;
    END_IF;
ELSIF zFN = 2 THEN
    zF := MAX(MIN(zF, zF1), MIN(MAX(zF, zF1), zF2));
    zF1 := zF;                       (* the same value in every call of the fault *)
    zF2 := zF;
END_IF;
zGapOld := zCGap;

(* ---- scaling and filter; the filter takes only in-band values, so a bad signal never pulls the value ---- *)
zSpan := zgRawHi - zgRawLo;
IF ABS(zSpan) < 0.000001 THEN
    zEu := zgEuLo;
ELSIF NOT zNum THEN
    zEu := TO_REAL(zF);              (* no number: the last good value (the filter takes none while out of the band) *)
ELSE
    zEu := zgEuLo + (Raw - zgRawLo) * (zgEuHi - zgEuLo) / zSpan;
END_IF;
IF (zEu < 0.0) AND (zEu > -0.0001 * ABS(zgEuHi - zgEuLo)) THEN
    zEu := 0.0;                      (* a rounding residue below zero is zero (shown as -0.0 otherwise) *)
END_IF;
PvMeas := zEu;
(* the value for the filter: the middle one of three, scaled the same way *)
IF ABS(zSpan) < 0.000001 THEN
    zEuM := zgEuLo;
ELSIF NOT zNum THEN
    zEuM := zEu;
ELSE
    zEuM := zgEuLo + (zRm - zgRawLo) * (zgEuHi - zgEuLo) / zSpan;
END_IF;
IF (zEuM < 0.0) AND (zEuM > -0.0001 * ABS(zgEuHi - zgEuLo)) THEN
    zEuM := 0.0;
END_IF;
(* the filter's range: it works towards the measurement, so it lies where a GOOD signal scales to,
   Eu(BadLo)..Eu(BadHi). Outside it, it was written: 1E11 took 25 min to decay at FiltT 60 s, showing a value far
   off. It starts again from the measurement; on a bad signal it holds the nearest value of that range *)
IF ABS(zSpan) >= 0.000001 THEN
    zFA := zgEuLo + (zgBadLo - zgRawLo) * (zgEuHi - zgEuLo) / zSpan;
    zFB := zgEuLo + (zgBadHi - zgRawLo) * (zgEuHi - zgEuLo) / zSpan;
    zFTol := 0.0001 * ABS(zgEuHi - zgEuLo) + 0.0001;
    IF zInit AND ((zF < TO_LREAL(MIN(zFA, zFB) - zFTol)) OR (zF > TO_LREAL(MAX(zFA, zFB) + zFTol))) THEN
        IF zOor THEN
            zF := TO_LREAL(LIMIT(MIN(zFA, zFB), TO_REAL(zF), MAX(zFA, zFB)));
        ELSE
            zF := TO_LREAL(zEuM);
        END_IF;
    END_IF;
END_IF;
IF NOT zInit THEN
    IF NOT zOor THEN                 (* the filter starts from the first GOOD value, never from a broken signal *)
        zF := TO_LREAL(zEuM);
        zInit := TRUE;
    END_IF;
ELSIF NOT zOor THEN
    IF zFirst THEN
        zF := TO_LREAL(zEuM);        (* no middle one yet: the signal as it is *)
        IF zWaitK AND NOT Bad AND (zGoodK0 >= 2) THEN
            zWait := FALSE;          (* a start into a fault: the first middle is the release call's middle *)
            zWait2 := FALSE;
        END_IF;
    ELSIF zWaitK THEN
        IF NOT Bad AND (zGoodK0 >= 2) THEN
            zF := TO_LREAL(zEuM);    (* F2: the release call: set to the middle of the last three good readings *)
            zWait := FALSE;
            zWait2 := FALSE;
        END_IF;                      (* else: a good call of the wait, the filter is not fed *)
    ELSIF zFilt > 0.001 THEN
        (* exact first order: 63.2 % after FiltT. The memory is an LREAL: in a REAL the step falls below half a unit of
           its last place before it reaches the input (FiltT 900 s at a 1 ms cycle: 0.84 units short for good) *)
        zF := zF + (TO_LREAL(zEuM) - zF) * (1.0 - EXP(-TO_LREAL(zCyc) / TO_LREAL(zFilt)));
    ELSE
        zF := TO_LREAL(zEuM);
    END_IF;
END_IF;
IF Sim THEN
    Pv := zgSimVal;
ELSIF Bad THEN
    IF SubstMode = 1 THEN
        Pv := zgSubstVal;
    ELSE
        Pv := TO_REAL(zF);           (* the last good value: the filter has not moved since the signal left the band *)
    END_IF;
ELSE
    Pv := TO_REAL(zF);
END_IF;

(* ---- limits: set after the on-delay without a break, clear at the limit minus / plus the hysteresis ---- *)
IF NOT Bad THEN
    IF HH THEN
        zTHH := 0.0;
        IF Pv < zgLimHH - zgHyst THEN
            HH := FALSE;
        END_IF;
    ELSIF Pv > zgLimHH THEN
        zTHH := zTHH + zCyc;
        IF zTHH >= zgDlyHHLL + zCyc - 0.001 THEN   (* counted from the cycle after the edge: never early *)
            HH := TRUE;
        END_IF;
    ELSE
        zTHH := 0.0;
    END_IF;
    IF H THEN
        zTH := 0.0;
        IF Pv < zgLimH - zgHyst THEN
            H := FALSE;
        END_IF;
    ELSIF Pv > zgLimH THEN
        zTH := zTH + zCyc;
        IF zTH >= zgDlyHL + zCyc - 0.001 THEN   (* counted from the cycle after the edge: never early *)
            H := TRUE;
        END_IF;
    ELSE
        zTH := 0.0;
    END_IF;
    IF L THEN
        zTL := 0.0;
        IF Pv > zgLimL + zgHyst THEN
            L := FALSE;
        END_IF;
    ELSIF Pv < zgLimL THEN
        zTL := zTL + zCyc;
        IF zTL >= zgDlyHL + zCyc - 0.001 THEN   (* counted from the cycle after the edge: never early *)
            L := TRUE;
        END_IF;
    ELSE
        zTL := 0.0;
    END_IF;
    IF LL THEN
        zTLL := 0.0;
        IF Pv > zgLimLL + zgHyst THEN
            LL := FALSE;
        END_IF;
    ELSIF Pv < zgLimLL THEN
        zTLL := zTLL + zCyc;
        IF zTLL >= zgDlyHHLL + zCyc - 0.001 THEN   (* counted from the cycle after the edge: never early *)
            LL := TRUE;
        END_IF;
    ELSE
        zTLL := 0.0;
    END_IF;
END_IF;

(* ---- annunciated alarms ---- *)
AlmHH := HH AND NOT Supp;
AlmH := H AND NOT Supp;
AlmL := L AND NOT Supp;
AlmLL := LL AND NOT Supp;
AlmBad := Bad AND NOT Supp;
IF (AlmHH AND NOT zO1) OR (AlmH AND NOT zO2) OR (AlmL AND NOT zO3) OR (AlmLL AND NOT zO4) OR (AlmBad AND NOT zO5) THEN
    Unack := TRUE;
END_IF;
zO1 := AlmHH;
zO2 := AlmH;
zO3 := AlmL;
zO4 := AlmLL;
zO5 := AlmBad;

Status := 0;
IF Bad THEN Status := Status + 2; END_IF;
IF Sim THEN Status := Status + 32; END_IF;
IF Unack THEN Status := Status + 64; END_IF;
IF Supp THEN Status := Status + 256; END_IF;
IF ParLim THEN Status := Status + 1024; END_IF;

(* ---- in-out pins back: written by guards.py ---- *)
IF (zgOpReset <> ziOpReset) AND (OpReset = ziOpReset) THEN
    OpReset := zgOpReset;
END_IF;
IF (zgOpAck <> ziOpAck) AND (OpAck = ziOpAck) THEN
    OpAck := zgOpAck;
END_IF;
(* ---- end of the in-out pins ---- *)
