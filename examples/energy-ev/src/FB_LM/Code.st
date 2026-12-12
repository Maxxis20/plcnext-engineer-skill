(* FB_LM: dynamic load management of the car park, the 1 s cycle (Tick). Budget per grid phase
   A[p] = ISet - (main[p] - EV actual on p) - failsafe reserve of lost chargers, >= 0; StaticA instead while the
   main meter is lost. Candidates in pause order (class 3 before 2 before 1; a car paused LongPause or more goes
   last; then most charged minutes in this episode; then latest arrival first (first-come) or latest departure
   first (earliest-departure-first), unknown departure = latest). Water-fill (FB_FILL); a share below 6 A pauses
   the first in pause order on that phase and fills again. The pause set is re-chosen every SlotS while a car is
   paused (rotation; a car that has run less than MinRun is not paused by a rotation, a car paused less than
   MinPause is not resumed), earlier only when a falling budget forces a pause; a paused car resumes before the
   slot only when it has fitted for UpHold. Imbalance above ImbMax pauses the first single-phase car on the
   highest phase. Offers go up only while the headroom has stayed above UpBand for UpHold (UpOK). *)

EpReset := FALSE;
IF Tick THEN
    (* ---- budget per grid phase ---- *)
    EV1 := 0.0;
    EV2 := 0.0;
    EV3 := 0.0;
    R1 := 0.0;
    R2 := 0.0;
    R3 := 0.0;
    FOR i := 1 TO N DO
        IF Lost[i] THEN
            IF U1[i] THEN
                R1 := R1 + Fs[i];
            END_IF;
            IF U2[i] THEN
                R2 := R2 + Fs[i];
            END_IF;
            IF U3[i] THEN
                R3 := R3 + Fs[i];
            END_IF;
        ELSE
            EV1 := EV1 + G1[i];
            EV2 := EV2 + G2[i];
            EV3 := EV3 + G3[i];
        END_IF;
    END_FOR;
    IF MainOK THEN
        A1 := ISet - (M1 - EV1) - R1;
        A2 := ISet - (M2 - EV2) - R2;
        A3 := ISet - (M3 - EV3) - R3;
    ELSE
        A1 := StaticA - R1;
        A2 := StaticA - R2;
        A3 := StaticA - R3;
    END_IF;
    A1 := MAX(A1, 0.0);
    A2 := MAX(A2, 0.0);
    A3 := MAX(A3, 0.0);

    (* ---- copies for the fill, the candidates ---- *)
    nk := 0;
    FOR i := 1 TO 16 DO
        zInc[i] := FALSE;
        zAl[i] := 0.0;
        zUsed[i] := FALSE;
    END_FOR;
    FOR i := 1 TO N DO
        zCap[i] := Cap[i];
        zU1[i] := U1[i];
        zU2[i] := U2[i];
        zU3[i] := U3[i];
        zChg[i] := Offer[i] >= 6.0;
        IF NOT Cand[i] THEN
            Pause[i] := FALSE;
            zImbV[i] := FALSE;
        ELSE
            nk := nk + 1;
        END_IF;
    END_FOR;
    NCand := nk;

    (* ---- pause order: zOrd[1..nk], first = paused first ---- *)
    FOR k := 1 TO nk DO
        b := 0;
        FOR j := 1 TO N DO
            IF Cand[j] AND NOT zUsed[j] THEN
                IF b = 0 THEN
                    b := j;
                ELSE
                    lj := Pause[j] AND PauseS[j] >= LongPause;
                    lb := Pause[b] AND PauseS[b] >= LongPause;
                    IF lj <> lb THEN
                        bf := lb;                           (* the long-paused one goes last *)
                    ELSIF Cls[j] <> Cls[b] THEN
                        bf := Cls[j] > Cls[b];
                    ELSIF ABS(ChMin[j] - ChMin[b]) > 0.05 THEN
                        bf := ChMin[j] > ChMin[b];
                    ELSIF Strat = 0 THEN
                        bf := Arr[j] > Arr[b];
                    ELSE
                        dj := Dep[j];
                        IF dj < 0 THEN
                            dj := 2147483647;
                        END_IF;
                        db := Dep[b];
                        IF db < 0 THEN
                            db := 2147483647;
                        END_IF;
                        bf := dj > db;
                    END_IF;
                    IF bf THEN
                        b := j;
                    END_IF;
                END_IF;
            END_IF;
        END_FOR;
        zOrd[k] := b;
        zUsed[b] := TRUE;
    END_FOR;
    IF nk > 0 THEN
        First := zOrd[1];
    ELSE
        First := 0;
    END_IF;

    (* ---- rotation slot ---- *)
    NPaused := 0;
    FOR i := 1 TO N DO
        IF Cand[i] AND Pause[i] THEN
            NPaused := NPaused + 1;
        END_IF;
    END_FOR;
    IF NPaused > 0 THEN
        SlotT := SlotT + 1.0;
    ELSE
        SlotT := 0.0;
    END_IF;
    rot := SlotT >= SlotS;
    IF rot THEN
        SlotT := 0.0;
        ResT := 0.0;
        Rotations := Rotations + 1;
        FOR i := 1 TO N DO
            IF Cand[i] AND Pause[i] AND PauseS[i] >= MinPause THEN
                Pause[i] := FALSE;
                zImbV[i] := FALSE;
            END_IF;
        END_FOR;
    END_IF;

    (* ---- early resume: the next to run (last paused in pause order) when it has fitted for UpHold ---- *)
    IF NOT rot AND NPaused > 0 THEN
        r := 0;
        FOR k := 1 TO nk DO
            i := zOrd[k];
            IF Pause[i] AND PauseS[i] >= MinPause THEN
                r := i;
            END_IF;
        END_FOR;
        IF r > 0 THEN
            FOR i := 1 TO N DO
                zInc[i] := Cand[i] AND (NOT Pause[i] OR i = r);
            END_FOR;
            FILL(N := N, A1 := A1, A2 := A2, A3 := A3, Inc := zInc, Cap := zCap, U1 := zU1, U2 := zU2, U3 := zU3,
                 Alloc := zAl);
            pmx := MAX(FILL.P1, MAX(FILL.P2, FILL.P3));
            pmn := MIN(FILL.P1, MIN(FILL.P2, FILL.P3));
            ok := NOT FILL.Fail AND (pmx - pmn) <= ImbMax;
            IF ok THEN
                ResT := ResT + 1.0;
            ELSE
                ResT := 0.0;
            END_IF;
            IF ResT >= UpHold THEN
                Pause[r] := FALSE;
                zImbV[r] := FALSE;
                ResT := 0.0;
            END_IF;
        ELSE
            ResT := 0.0;
        END_IF;
    ELSE
        ResT := 0.0;
    END_IF;

    (* ---- fit: fill, pause the first in order on the failing phase, fill again ---- *)
    done := FALSE;
    itr := 0;
    WHILE NOT done AND itr < 20 DO
        itr := itr + 1;
        FOR i := 1 TO N DO
            zInc[i] := Cand[i] AND NOT Pause[i];
        END_FOR;
        FILL(N := N, A1 := A1, A2 := A2, A3 := A3, Inc := zInc, Cap := zCap, U1 := zU1, U2 := zU2, U3 := zU3,
             Alloc := zAl);
        pmx := MAX(FILL.P1, MAX(FILL.P2, FILL.P3));
        pmn := MIN(FILL.P1, MIN(FILL.P2, FILL.P3));
        Imb := pmx - pmn;
        v := 0;
        IF FILL.Fail THEN
            (* a rotation first looks for a car that has run its minimum; a forced pause takes the first *)
            FOR pass := 1 TO 2 DO
                IF v = 0 AND (pass = 2 OR rot) THEN
                    FOR k := 1 TO nk DO
                        i := zOrd[k];
                        IF FILL.FailP = 1 THEN
                            on := zU1[i];
                        ELSIF FILL.FailP = 2 THEN
                            on := zU2[i];
                        ELSE
                            on := zU3[i];
                        END_IF;
                        elig := pass = 2 OR NOT zChg[i] OR RunS[i] >= MinRun;
                        IF v = 0 AND zInc[i] AND on AND elig THEN
                            v := i;
                        END_IF;
                    END_FOR;
                END_IF;
            END_FOR;
            IF v > 0 THEN
                Pause[v] := TRUE;
                IF NOT rot THEN
                    Forced := Forced + 1;
                END_IF;
            ELSE
                done := TRUE;
            END_IF;
        ELSIF Imb > ImbMax THEN
            IF FILL.P1 >= FILL.P2 AND FILL.P1 >= FILL.P3 THEN
                hi := 1;
            ELSIF FILL.P2 >= FILL.P3 THEN
                hi := 2;
            ELSE
                hi := 3;
            END_IF;
            FOR k := 1 TO nk DO
                i := zOrd[k];
                IF hi = 1 THEN
                    on := zU1[i];
                ELSIF hi = 2 THEN
                    on := zU2[i];
                ELSE
                    on := zU3[i];
                END_IF;
                IF v = 0 AND zInc[i] AND on AND Single[i] AND zAl[i] > 0.0 THEN
                    v := i;
                END_IF;
            END_FOR;
            IF v > 0 THEN
                Pause[v] := TRUE;
                zImbV[v] := TRUE;
                ImbPauses := ImbPauses + 1;
            ELSE
                done := TRUE;
            END_IF;
        ELSE
            done := TRUE;
        END_IF;
    END_WHILE;
    P1 := FILL.P1;
    P2 := FILL.P2;
    P3 := FILL.P3;
    FOR i := 1 TO N DO
        Alloc[i] := zAl[i];
    END_FOR;
    ImbAlm := Imb > ImbMax;
    FOR i := 1 TO N DO
        IF zImbV[i] AND Pause[i] THEN
            ImbAlm := TRUE;
        END_IF;
    END_FOR;

    (* ---- headroom: offers may go up when it has stayed above UpBand for UpHold on all the charger's phases ---- *)
    o1 := 0.0;
    o2 := 0.0;
    o3 := 0.0;
    FOR i := 1 TO N DO
        IF NOT Lost[i] THEN
            IF U1[i] THEN
                o1 := o1 + Offer[i];
            END_IF;
            IF U2[i] THEN
                o2 := o2 + Offer[i];
            END_IF;
            IF U3[i] THEN
                o3 := o3 + Offer[i];
            END_IF;
        END_IF;
    END_FOR;
    H1 := A1 - o1;
    H2 := A2 - o2;
    H3 := A3 - o3;
    IF H1 >= UpBand THEN
        ut1 := ut1 + 1.0;
    ELSE
        ut1 := 0.0;
    END_IF;
    IF H2 >= UpBand THEN
        ut2 := ut2 + 1.0;
    ELSE
        ut2 := 0.0;
    END_IF;
    IF H3 >= UpBand THEN
        ut3 := ut3 + 1.0;
    ELSE
        ut3 := 0.0;
    END_IF;
    FOR i := 1 TO N DO
        UpOK[i] := (NOT U1[i] OR ut1 >= UpHold) AND (NOT U2[i] OR ut2 >= UpHold) AND (NOT U3[i] OR ut3 >= UpHold);
    END_FOR;

    (* ---- counts, episode, class check ---- *)
    NPaused := 0;
    NChg := 0;
    c1p := FALSE;
    c2c := FALSE;
    FOR i := 1 TO N DO
        IF Cand[i] AND Pause[i] THEN
            NPaused := NPaused + 1;
            IF Cls[i] = 1 THEN
                c1p := TRUE;
            END_IF;
        END_IF;
        IF zChg[i] AND NOT Pause[i] THEN
            NChg := NChg + 1;
            IF Cls[i] >= 2 THEN
                c2c := TRUE;
            END_IF;
        END_IF;
    END_FOR;
    IF c1p AND c2c THEN
        ViolCls := ViolCls + 1;
    END_IF;
    IF NPaused > 0 THEN
        Episode := TRUE;
        quiet := 0.0;
    ELSIF Episode THEN
        quiet := quiet + 1.0;
        IF quiet >= EpQuiet OR nk = 0 THEN          (* no car left: the episode is over at once *)
            Episode := FALSE;
            EpReset := TRUE;
        END_IF;
    END_IF;
END_IF;
