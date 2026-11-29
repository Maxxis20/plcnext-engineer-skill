(* Positional PI with tracking. While not enabled the output follows TRK and the integral is set so that the
   first enabled cycle gives the same output: no bump at a take-over, a hand-over or a return from Manual. *)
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
    rI := rU - KP * rE;
    Y := rU;
ELSE
    IF TI > 0.0 THEN
        rI := rI + KP * rE * TS / TI;
    END_IF;
    rU := KP * rE + rI;
    IF rU > HI THEN
        rI := HI - KP * rE;
        rU := HI;
    ELSIF rU < LO THEN
        rI := LO - KP * rE;
        rU := LO;
    END_IF;
    Y := rU;
END_IF;
