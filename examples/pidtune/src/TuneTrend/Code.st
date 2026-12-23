(* The trend of one tuning test for the pop-up: 120 points of error and output. When the points are full, every
   second one is dropped and the interval doubles, so the whole test always fits (1 s per point for 2 min, then
   2 s for 4 min, 4 s for 8 min, ...). Plain ST, no platform calls. *)
IF Clear OR NOT zInit THEN          (* points not yet recorded are far below the scale: not drawn *)
    FOR k := 1 TO 120 DO
        PE[k] := -999.0;
        PU[k] := -999.0;
    END_FOR;
    zInit := TRUE;
    N := 0;
    Iv := MAX(Iv0, TS);
    zT := Iv;                       (* the first point at once *)
END_IF;
IF Rec THEN
    zT := zT + TS;
    IF zT >= Iv - 0.0001 THEN
        zT := 0.0;
        IF N >= 120 THEN
            FOR k := 1 TO 60 DO
                PE[k] := PE[2 * k];
                PU[k] := PU[2 * k];
            END_FOR;
            N := 60;
            Iv := Iv * 2.0;
        END_IF;
        N := N + 1;
        PE[N] := E;
        PU[N] := U;
    END_IF;
END_IF;
