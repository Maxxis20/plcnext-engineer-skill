(* FB_METER: one energy register (import, export, PV, a sub-meter), booked in whole Wh. A reading is judged once
   per model second (Tick): its step Reg - Last is booked when 0 <= step <= (1.2 x seconds since the last booked
   reading (at most GapMax) + 2 s margin) x MaxKW / 3.6 Wh. A negative step with the old reading above 90 % of
   RegMax is a roll-over: step + RegMax + 1 is booked when it fits the same limit (Rolls + 1). Any other negative
   step, or one too large, is not booked: the hour is flagged, Alm, Last stays, until a reading fits again or a
   meter replacement is applied (ReplOld - Last when >= 0, plus Reg - ReplNew when the new meter already reads; a
   new meter not yet in place (Reg below ReplNew) makes ReplNew the base). Nothing negative is ever booked.
   Start: for Grace s every reading becomes the base silently. After the grace a base of 0 that never booked
   anything is replaced silently by the first reading that does not fit (a link that brought its value late):
   it is not taken as a reading (a fault found on another platform). A reading that does not move the register
   (step 0) fits but does not restart the time since the last booked reading, so a stale link may catch up.
   Totals: whole kWh in a DINT plus the Wh above it (0..999), retained; hour, day, month and their previous
   values as DINT Wh. The step is booked into the hour it closes: booking comes before the period pulses. *)

DeltaWh := 0;
IF NOT zFirst THEN
    zFirst := TRUE;
    zUp := 0.0;
    zSince := 0;
    zBooked := FALSE;
    Last := Reg;
    TRollS := -1;
    TRejS := -1;
END_IF;
zB := 0;

(* ---- meter replacement (operator, any call) ---- *)
IF ReplApply THEN
    ReplApply := FALSE;
    zA := ReplOld - Last;
    IF zA > 0 THEN
        zB := zA;
    END_IF;
    IF Reg >= ReplNew THEN
        zB := zB + (Reg - ReplNew);
        Last := Reg;
    ELSE
        Last := ReplNew;
    END_IF;
    zSince := 0;
    Alm := FALSE;
    zBooked := TRUE;
    zUp := Grace + 1.0;                  (* a replacement ends the grace *)
END_IF;

(* ---- the reading, once per model second ---- *)
IF Tick THEN
    IF zUp <= Grace THEN
        zUp := zUp + 1.0;
    END_IF;
    IF zUp <= Grace THEN
        Last := Reg;                     (* start grace: the base, silently *)
        zSince := 0;
    ELSE
        zSince := zSince + 1;
        zEl := zSince;
        IF zEl > GapMax THEN
            zEl := GapMax;
        END_IF;
        zLim := (1.2 * TO_REAL(zEl) + 2.0) * MaxKW / 3.6;
        zD := Reg - Last;
        zOk := FALSE;
        zRoll := FALSE;
        IF zD < 0 THEN
            IF TO_REAL(Last) > 0.9 * TO_REAL(RegMax) THEN
                zD := zD + RegMax + 1;
                IF (zD >= 0) AND (TO_REAL(zD) <= zLim) THEN
                    zOk := TRUE;
                    zRoll := TRUE;
                END_IF;
            END_IF;
        ELSIF TO_REAL(zD) <= zLim THEN
            zOk := TRUE;
        END_IF;
        IF zOk THEN
            IF zRoll THEN
                zrRolls := zrRolls + 1;
                TRollS := NowS;
            END_IF;
            zB := zB + zD;
            Last := Reg;
            Alm := FALSE;
            IF zD > 0 THEN
                zSince := 0;
                zBooked := TRUE;
            END_IF;
        ELSIF (Last = 0) AND NOT zBooked THEN
            Last := Reg;                 (* a 0 base that never booked: replaced, not taken as a reading *)
            zSince := 0;
        ELSE
            Flag := TRUE;
            Alm := TRUE;
            Rejects := Rejects + 1;
            TRejS := NowS;
        END_IF;
    END_IF;
END_IF;

(* ---- book ---- *)
IF zB > 0 THEN
    DeltaWh := zB;
    HourWh := HourWh + zB;
    DayWh := DayWh + zB;
    MonthWh := MonthWh + zB;
    zrWh := zrWh + zB;
    IF zrWh >= 1000 THEN
        zK := zrWh / 1000;
        zrKWh := zrKWh + zK;
        zrWh := zrWh - zK * 1000;
    END_IF;
END_IF;

(* ---- periods: after the booking, so the step that ends an hour belongs to it ---- *)
IF HourP THEN
    PrevHourWh := HourWh;
    HourWh := 0;
    PrevFlag := Flag;
    Flag := Alm;                         (* the new hour misses energy too while the alarm stands *)
END_IF;
IF DayP THEN
    PrevDayWh := DayWh;
    DayWh := 0;
END_IF;
IF MonthP THEN
    PrevMonthWh := MonthWh;
    MonthWh := 0;
END_IF;

(* ---- outputs ---- *)
TotKWh := zrKWh;
TotWh := TO_INT(zrWh);
TotKWhR := TO_REAL(zrKWh) + TO_REAL(zrWh) / 1000.0;
Rolls := zrRolls;
InGrace := zUp <= Grace;
