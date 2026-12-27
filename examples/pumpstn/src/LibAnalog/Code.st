(* LibAnalog 1.0: one measurement. Value source in priority Sim > bad (hold or substitute) > measured. Limits with
   on-delay and hysteresis (no off-delay); while bad the limits hold and their delays stop. *)

IF OpAck OR OpReset THEN             (* a reset only acknowledges here: nothing is latched *)
    Unack := FALSE;
    OpAck := FALSE;
    OpReset := FALSE;
END_IF;
(* limits out of order or no raw span: each limit still acts on its own number, the scaled value is EuLo; shown *)
ParLim := NOT ((LimLL <= LimL) AND (LimL <= LimH) AND (LimH <= LimHH)) OR (ABS(RawHi - RawLo) < 0.000001);
IF (Hyst < 0.0) OR (BadLo > BadHi) THEN   (* a negative hysteresis (alarms chatter) or the bad band upside down (always bad) *)
    ParLim := TRUE;
END_IF;

(* ---- quality: out of the failure band, debounced both ways ---- *)
zOor := (Raw < BadLo) OR (Raw > BadHi);
IF Sim THEN
    zBadT := 0.0;
    zGoodT := 0.0;
    Bad := FALSE;
ELSIF zOor THEN
    zGoodT := 0.0;
    zBadT := zBadT + TS;
    IF zBadT >= BadDly + TS - 0.001 THEN   (* counted from the cycle after the edge: never early *)
        Bad := TRUE;
        zBadT := BadDly;
    END_IF;
ELSE
    zBadT := 0.0;
    zGoodT := zGoodT + TS;
    IF zGoodT >= BadDly + TS - 0.001 THEN   (* counted from the cycle after the edge: never early *)
        Bad := FALSE;
        zGoodT := BadDly;
    END_IF;
END_IF;

(* ---- scaling and filter; the filter takes only in-band values, so a bad signal never pulls the value ---- *)
zSpan := RawHi - RawLo;
IF ABS(zSpan) < 0.000001 THEN
    zEu := EuLo;
ELSE
    zEu := EuLo + (Raw - RawLo) * (EuHi - EuLo) / zSpan;
END_IF;
IF (zEu < 0.0) AND (zEu > -0.0001 * ABS(EuHi - EuLo)) THEN
    zEu := 0.0;                      (* a rounding residue below zero is zero (shown as -0.0 otherwise) *)
END_IF;
PvMeas := zEu;
IF NOT zInit THEN
    IF NOT zOor THEN                 (* the filter starts from the first GOOD value, never from a broken signal *)
        zF := zEu;
        zInit := TRUE;
    END_IF;
ELSIF NOT zOor THEN
    IF FiltT > 0.001 THEN
        zF := zF + (zEu - zF) * (1.0 - EXP(-TS / FiltT));   (* exact first order: 63.2 % after FiltT *)
    ELSE
        zF := zEu;
    END_IF;
END_IF;
IF Sim THEN
    Pv := SimVal;
ELSIF Bad THEN
    IF SubstMode = 1 THEN
        Pv := SubstVal;
    ELSE
        Pv := zF;                    (* the last good value: the filter has not moved since the signal left the band *)
    END_IF;
ELSE
    Pv := zF;
END_IF;

(* ---- limits: set after the on-delay without a break, clear at the limit minus / plus the hysteresis ---- *)
IF NOT Bad THEN
    IF HH THEN
        zTHH := 0.0;
        IF Pv < LimHH - Hyst THEN
            HH := FALSE;
        END_IF;
    ELSIF Pv > LimHH THEN
        zTHH := zTHH + TS;
        IF zTHH >= DlyHHLL + TS - 0.001 THEN   (* counted from the cycle after the edge: never early *)
            HH := TRUE;
        END_IF;
    ELSE
        zTHH := 0.0;
    END_IF;
    IF H THEN
        zTH := 0.0;
        IF Pv < LimH - Hyst THEN
            H := FALSE;
        END_IF;
    ELSIF Pv > LimH THEN
        zTH := zTH + TS;
        IF zTH >= DlyHL + TS - 0.001 THEN   (* counted from the cycle after the edge: never early *)
            H := TRUE;
        END_IF;
    ELSE
        zTH := 0.0;
    END_IF;
    IF L THEN
        zTL := 0.0;
        IF Pv > LimL + Hyst THEN
            L := FALSE;
        END_IF;
    ELSIF Pv < LimL THEN
        zTL := zTL + TS;
        IF zTL >= DlyHL + TS - 0.001 THEN   (* counted from the cycle after the edge: never early *)
            L := TRUE;
        END_IF;
    ELSE
        zTL := 0.0;
    END_IF;
    IF LL THEN
        zTLL := 0.0;
        IF Pv > LimLL + Hyst THEN
            LL := FALSE;
        END_IF;
    ELSIF Pv < LimLL THEN
        zTLL := zTLL + TS;
        IF zTLL >= DlyHHLL + TS - 0.001 THEN   (* counted from the cycle after the edge: never early *)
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
