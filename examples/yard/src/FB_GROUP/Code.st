(* The outlet feeder's group limit (the full prompt, outlet feeder). Units: each place's engine heater
   (planned PlanKW: 0.6 kW, 0 with no load) and cabin socket (CabKW). Rank: engine heaters before cabin sockets,
   then the closest departure (by BinS), then the least served in this session, then the place number. Once per
   model second: requests that went away lose their grant; over the limit the worst-ranked granted unit is taken
   off at once; waiting units start in rank order where they fit, at most MaxStarts per StartsS. While a unit
   waits, every SliceS the set is planned again from the ranking (the served time moves the rest up): rotation. *)
IF NOT xInit THEN
    FOR j := 1 TO 8 DO
        st[j] := -1000000;
    END_FOR;
    xInit := TRUE;
END_IF;
IF Tick THEN
    (* units with a request, unit u <= 32 = engine heater of place u, u > 32 = cabin socket of place u - 32 *)
    nU := 0;
    FOR i := 1 TO N DO
        IF NOT Rq[i] THEN
            Grant[i] := FALSE;
        ELSE
            nU := nU + 1;
            ord[nU] := i;
        END_IF;
        IF NOT CabRq[i] THEN
            CabGrant[i] := FALSE;
        ELSE
            nU := nU + 1;
            ord[nU] := i + 32;
        END_IF;
    END_FOR;
    (* sort by rank, best first (selection sort, at most 64) *)
    FOR a := 1 TO nU - 1 DO
        FOR b := a + 1 TO nU DO
            i := ord[a];
            j := ord[b];
            IF i > 32 THEN
                ca := 1;
                i := i - 32;
            ELSE
                ca := 0;
            END_IF;
            IF j > 32 THEN
                cb := 1;
                j := j - 32;
            ELSE
                cb := 0;
            END_IF;
            ba := DepS[i] / BinS;
            bb := DepS[j] / BinS;
            sa := Served[i];
            sb := Served[j];
            IF cb < ca THEN
                better := TRUE;
            ELSIF cb > ca THEN
                better := FALSE;
            ELSIF bb < ba THEN
                better := TRUE;
            ELSIF bb > ba THEN
                better := FALSE;
            ELSIF sb < sa - 0.5 THEN
                better := TRUE;
            ELSIF sb > sa + 0.5 THEN
                better := FALSE;
            ELSE
                better := ord[b] < ord[a];
            END_IF;
            IF better THEN
                tmp := ord[a];
                ord[a] := ord[b];
                ord[b] := tmp;
            END_IF;
        END_FOR;
    END_FOR;
    (* planned sum of what is granted, waiting count *)
    PlanSum := 0.0;
    NWait := 0;
    NGrant := 0;
    FOR a := 1 TO nU DO
        u := ord[a];
        IF u > 32 THEN
            g := CabGrant[u - 32];
            kwA := CabKW;
        ELSE
            g := Grant[u];
            kwA := PlanKW[u];
        END_IF;
        IF g THEN
            PlanSum := PlanSum + kwA;
            NGrant := NGrant + 1;
        ELSE
            NWait := NWait + 1;
        END_IF;
    END_FOR;
    (* rotation: every slice while someone waits, the ranking decides the set again *)
    IF NWait > 0 THEN
        tSlice := tSlice + 1;
    ELSE
        tSlice := 0;
    END_IF;
    IF tSlice >= SliceS THEN
        tSlice := 0;
        Rotations := Rotations + 1;
        LastRot := NowS;
        RotOut := 0;
        sumW := 0.0;
        FOR a := 1 TO nU DO
            u := ord[a];
            IF u > 32 THEN
                kwA := CabKW;
            ELSE
                kwA := PlanKW[u];
            END_IF;
            want[a] := sumW + kwA <= LimitKW;
            IF want[a] THEN
                sumW := sumW + kwA;
            END_IF;
        END_FOR;
        FOR a := 1 TO nU DO
            u := ord[a];
            IF NOT want[a] THEN
                IF u > 32 THEN
                    IF CabGrant[u - 32] THEN
                        CabGrant[u - 32] := FALSE;
                        PlanSum := PlanSum - CabKW;
                        RotOut := RotOut + 1;
                    END_IF;
                ELSIF Grant[u] THEN
                    Grant[u] := FALSE;
                    PlanSum := PlanSum - PlanKW[u];
                    RotOut := RotOut + 1;
                END_IF;
            END_IF;
        END_FOR;
        RotIn := 0;
    END_IF;
    (* over the limit: the worst-ranked granted unit off at once *)
    a := nU;
    WHILE PlanSum > LimitKW + 0.001 AND a >= 1 DO
        u := ord[a];
        IF u > 32 THEN
            IF CabGrant[u - 32] THEN
                CabGrant[u - 32] := FALSE;
                PlanSum := PlanSum - CabKW;
                Drops := Drops + 1;
            END_IF;
        ELSIF Grant[u] THEN
            Grant[u] := FALSE;
            PlanSum := PlanSum - PlanKW[u];
            Drops := Drops + 1;
        END_IF;
        a := a - 1;
    END_WHILE;
    (* starts within the last StartsS *)
    nStart := 0;
    FOR j := 1 TO 8 DO
        IF st[j] > NowS THEN
            st[j] := -1000000;              (* the clock was set back: an old start, not a recent one *)
        END_IF;
        IF NowS - st[j] < StartsS THEN
            nStart := nStart + 1;
        END_IF;
    END_FOR;
    (* waiting units in rank order where they fit *)
    FOR a := 1 TO nU DO
        u := ord[a];
        IF u > 32 THEN
            g := CabGrant[u - 32];
            kwA := CabKW;
        ELSE
            g := Grant[u];
            kwA := PlanKW[u];
        END_IF;
        IF NOT g AND nStart < MaxStarts AND PlanSum + kwA <= LimitKW + 0.001 THEN
            IF u > 32 THEN
                CabGrant[u - 32] := TRUE;
            ELSE
                Grant[u] := TRUE;
            END_IF;
            PlanSum := PlanSum + kwA;
            nStart := nStart + 1;
            Starts := Starts + 1;
            RotIn := RotIn + 1;
            FOR j := 1 TO 7 DO
                st[j] := st[j + 1];
            END_FOR;
            st[8] := NowS;
        END_IF;
    END_FOR;
    IF nStart > MaxBurst THEN
        MaxBurst := nStart;
    END_IF;
    NGrant := 0;
    NWait := 0;
    FOR a := 1 TO nU DO
        u := ord[a];
        IF u > 32 THEN
            g := CabGrant[u - 32];
        ELSE
            g := Grant[u];
        END_IF;
        IF g THEN
            NGrant := NGrant + 1;
        ELSE
            NWait := NWait + 1;
        END_IF;
    END_FOR;
END_IF;
