(* FB_PVS: PV surplus per charger. Surplus = net export (signed: negative while importing) + the power of the
   cars in PV mode, i.e. PV less the building, handed out in charger
   order. A PV session starts when a car's share has held the start level (4.1 kW three-phase = 6 A x 3 x 230 V,
   1.4 kW single-phase) for StartS, and ends after StopS below the stop level (3.5 / 1.2 kW: clouds pass).
   Surplus only: the current follows the share (whole A, at most MaxA); a share below 6 A but above the stop
   level gives 6 A; below the stop level the current is 0 at once (no grid import), the session ends after
   StopS. Blend: 6 A from the grid at any time, the share on top when it is more. *)

IF Tick THEN
    SurplusKW := ExportKW;
    FOR i := 1 TO N DO
        IF Mode[i] > 0 AND Plug[i] THEN
            SurplusKW := SurplusKW + EvKW[i];
        END_IF;
    END_FOR;
    rem := SurplusKW;
    FOR i := 1 TO N DO
        cap := 0.0;
        IF Mode[i] > 0 AND Plug[i] THEN
            IF Single[i] THEN
                vph := 0.23;
                stk := StartKW1;
                spk := StopKW1;
            ELSE
                vph := 0.69;
                stk := StartKW3;
                spk := StopKW3;
            END_IF;
            IF NOT Act[i] THEN
                SpT[i] := 0.0;
                IF rem >= stk THEN
                    StT[i] := StT[i] + 1.0;
                ELSE
                    StT[i] := 0.0;
                END_IF;
                IF StT[i] >= StartS THEN
                    Act[i] := TRUE;
                END_IF;
            ELSE
                IF rem < spk THEN
                    SpT[i] := SpT[i] + 1.0;
                ELSE
                    SpT[i] := 0.0;
                END_IF;
                IF SpT[i] >= StopS THEN
                    Act[i] := FALSE;
                    StT[i] := 0.0;
                END_IF;
            END_IF;
            a := MAX(rem, 0.0) / vph;
            k := TO_DINT(a);
            IF TO_REAL(k) > a THEN
                k := k - 1;
            END_IF;
            a := MIN(TO_REAL(k), MaxA);
            IF Act[i] AND rem >= spk THEN
                cap := MAX(a, 6.0);
            END_IF;
            IF Mode[i] = 2 THEN
                cap := MAX(cap, 6.0);
            END_IF;
            rem := rem - cap * vph;
        ELSE
            Act[i] := FALSE;
            StT[i] := 0.0;
            SpT[i] := 0.0;
        END_IF;
        CapPV[i] := cap;
    END_FOR;
    LeftKW := rem;
END_IF;
