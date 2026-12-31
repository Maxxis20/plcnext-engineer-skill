(* Positional PI with tracking. While not enabled the output follows TRK and the integral is set so that the
   first enabled cycle gives the same output: no bump at a take-over, a hand-over or a return from Manual.
   Anti wind-up by conditional integration: the integral stands still while the output is at the limit the P part
   pushes towards; only the output is limited, never the integral (before, the integral was SET to "HI - P" took one
   bad sample of the measurement into the integral, and the output sat at LO or HI until TI had worked it back;
   devlib/picheck.py runs the block side by side with the plain law).
   While not enabled the integral is set from the error of the MIDDLE ONE of the last three measured values, not of
   the last one alone: one wrong sample in the last call before the release stayed in the integral until TI had
   worked it back (as the device library's start of three values; here no wait: the unit tracks for many
   calls before any release; not covered: the first two calls after a restart, and two wrong values of three) *)
IF NOT ((ABS(rP1) < 1.0E12) AND (ABS(rP2) < 1.0E12) AND (iCnt >= 0) AND (iCnt <= 2)) THEN
    iCnt := 0;                                       (* a memory written with no number or out of range: begin again *)
END_IF;
IF iCnt = 2 THEN
    rXm := MAX(MIN(PV, rP1), MIN(MAX(PV, rP1), rP2));
ELSE
    rXm := PV;
END_IF;
IF ABS(PV) < 1.0E12 THEN
    rP2 := rP1;
    rP1 := PV;
    IF iCnt < 2 THEN
        iCnt := iCnt + 1;
    END_IF;
ELSE
    iCnt := 0;
END_IF;
IF REV THEN
    rE := PV - SP;
ELSE
    rE := SP - PV;
END_IF;
IF ABS(rE) < DZ THEN
    rE := 0.0;
END_IF;
IF NOT EN THEN
    rU := TRK;
    IF rU > HI THEN rU := HI; END_IF;
    IF rU < LO THEN rU := LO; END_IF;
    IF REV THEN
        rEm := rXm - SP;
    ELSE
        rEm := SP - rXm;
    END_IF;
    IF ABS(rEm) < DZ THEN
        rEm := 0.0;
    END_IF;
    rI := rU - KP * rEm;
    Y := rU;
ELSE
    IF TI > 0.0 THEN
        rU := KP * rE + rI;
        IF NOT (((rU >= HI) AND (KP * rE > 0.0)) OR ((rU <= LO) AND (KP * rE < 0.0))) THEN
            rI := rI + KP * rE * TS / TI;
        END_IF;
    END_IF;
    rU := KP * rE + rI;
    IF rU > HI THEN
        rU := HI;
    ELSIF rU < LO THEN
        rU := LO;
    END_IF;
    Y := rU;
END_IF;
