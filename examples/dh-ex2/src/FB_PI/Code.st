(* PI controller, heating direction (output rises when PV is below SP).
   Gain = 100 / proportional band. Anti wind-up by conditional integration: the integral stands still while the
   output is at the limit the P part pushes towards; only the output is limited, never the integral (before,
   the integral SET to "limit - P" took one bad sample of the measurement into the integral, and the output sat at
   0 or 100 % until TI had worked it back; devlib/picheck.py runs the block side by side with the plain law) *)
IF NOT ENABLE THEN
    rI := 0.0;
    Y := 0.0;
ELSE
    rErr := SP - PV;
    IF ABS(rErr) < DZ THEN
        rErr := 0.0;
    END_IF;
    IF PBAND > 0.0 THEN
        rKp := 100.0 / PBAND;
    ELSE
        rKp := 0.0;
    END_IF;
    rP := rKp * rErr;
    IF TI > 0.0 THEN
        rU := TO_REAL(TO_LREAL(rP) + rI);
        IF NOT (((rU >= 100.0) AND (rP > 0.0)) OR ((rU <= 0.0) AND (rP < 0.0))) THEN
            (* the integral is an LREAL: in a REAL it stands still for small errors (PB 40, TI 3600 s, 100 ms: below
               0.03 K; at 1 ms below 2.8 K) *)
            rI := rI + TO_LREAL(rKp * rErr) * TO_LREAL(TS) / TO_LREAL(TI);
        END_IF;
    ELSE
        rI := 0.0;
    END_IF;
    rU := TO_REAL(TO_LREAL(rP) + rI);
    IF rU > 100.0 THEN
        rU := 100.0;
    ELSIF rU < 0.0 THEN
        rU := 0.0;
    END_IF;
    Y := rU;
END_IF;
