(* TuneCore 1.0: relay auto-tuner (Astrom and Hagglund), the maths and the step chain only (pin Cancel: Abort is an enumeration value in the firmware), plain IEC 61131-3 ST.
   Everything in normalised form: E and the band in % of the PV span, the output in %. No platform calls, no
   timers, no strings: it ports as it is (SCL). The binding block converts to the controller's own units.
   Steps: 0 Idle -> 1 Check -> 2 Settle -> 3 Relay -> 4 Result; from 1 back to 0 when the start is refused;
   from 2 or 3 to 9 Aborted. 4 and 9 stay until the next Start, or Cancel (close) -> 0.
   Relay: output Out0 + Dz while E > -Hz, Out0 - Dz while E < +Hz (switch when E crosses the other side).
   Ku = 4 Dz / (pi sqrt(a^2 - h^2)); Tu = period. Discard the first cycle, then 3 in a row within 10 %; a result only with a >= 2 h (else reason 10). *)

Event := 0;
zAb := 0;
zHB := FALSE;
TrkOn := FALSE;
IF zFirst THEN                          (* after a restart: the last result again *)
    Ku := rKu;
    Tu := rTu;
    Amp := rAmp;
    Hz := rH;
    Dz := rD;
    Out0 := rOut0;
    Valid := rValid;
    zFirst := FALSE;
END_IF;

(* ---- commands ---- *)
IF Start THEN
    IF Running THEN
        Refused := 17;
        Event := 4;
    ELSE
        Step := 1;
        RunT := 0.0;
        Reason := 0;
        Refused := 0;
        Event := 1;
        Cycle := 0;
        Good := 0;
        HalfMin := 0.0;
        SetT := 0.0;
    END_IF;
ELSIF Cancel THEN
    IF Running THEN
        zAb := 1;
        zHB := Step = 3;
    ELSE
        Step := 0;                      (* close Result / Aborted *)
    END_IF;
END_IF;

IF Running OR (Step = 1) THEN
    RunT := RunT + TS;
END_IF;

(* ---- 1 Check ---- *)
IF Step = 1 THEN
    IF NOT Auto THEN
        Refused := 11;
    ELSIF PvBad THEN
        Refused := 12;
    ELSIF Held THEN
        Refused := 15;
    ELSIF GroupBusy THEN
        Refused := 16;
    ELSE
        zX := MIN(D0, MIN(U - OutLo, OutHi - U));
        IF zX < 2.0 THEN
            Refused := 14;
        END_IF;
    END_IF;
    IF Refused > 0 THEN
        Step := 0;
        Event := 4;
    ELSE
        Step := 2;
        SetT := 0.0;
        zSumU := 0.0;
        zNU := 0.0;
        zEF := E;
        zN := 0.0;
        zNIni := FALSE;
    END_IF;
END_IF;

(* ---- aborts common to Settle and Relay ---- *)
IF (Step = 2) OR (Step = 3) THEN
    IF zAb = 0 THEN
        IF PvBad THEN
            zAb := 2;                   (* the controller's own bad-value action rules: no hand-back *)
        ELSIF NOT Auto THEN
            zAb := 5;                   (* the operator's mode and manual output stand *)
        ELSIF Held THEN
            zAb := 6;
        END_IF;
    END_IF;
END_IF;

(* ---- 2 Settle: steady for TSet, mean output and noise ---- *)
IF (Step = 2) AND (zAb = 0) THEN
    zEF := zEF + (E - zEF) * TS / (5.0 + TS);
    IF ABS(E) < Band THEN
        SetT := SetT + TS;
        zSumU := zSumU + U * TS;
        zNU := zNU + TS;
        IF SetT > 5.0 THEN              (* noise = half the peak-to-peak of E minus its slow filter: a drift cancels *)
            zX := E - zEF;
            IF zNIni THEN
                zNHi := MAX(zNHi, zX);
                zNLo := MIN(zNLo, zX);
            ELSE
                zNHi := zX;
                zNLo := zX;
                zNIni := TRUE;
            END_IF;
            zN := (zNHi - zNLo) / 2.0;
        END_IF;
    ELSE
        SetT := 0.0;
        zSumU := 0.0;
        zNU := 0.0;
        zN := 0.0;
        zNIni := FALSE;
    END_IF;
    IF (SetT >= TSet) AND (zNU > 0.0) THEN
        Out0 := zSumU / zNU;
        Noise := zN;
        Hz := MAX(H0, 3.0 * zN);
        Dz := MIN(D0, MIN(Out0 - OutLo, OutHi - Out0));
        IF Dz < 2.0 THEN
            zAb := 9;
        ELSE
            Step := 3;
            zHi := E >= 0.0;
            zUp := FALSE;
            zSw1 := FALSE;
            zTSw := RunT;
            zEMax := E;
            zEMin := E;
            Cycle := 0;
        END_IF;
    ELSIF RunT >= TMax THEN
        zAb := 8;
    END_IF;
END_IF;

(* ---- 3 Relay ---- *)
IF (Step = 3) AND (zAb = 0) THEN
    IF (E > Guard) OR (E < -Guard) THEN
        zAb := 3;
        zHB := TRUE;
    ELSE
        zSwUp := FALSE;
        zSw := FALSE;
        IF zHi AND (E < -Hz) THEN
            zHi := FALSE;
            zSw := TRUE;
        ELSIF (NOT zHi) AND (E > Hz) THEN
            zHi := TRUE;
            zSw := TRUE;
            zSwUp := TRUE;
        END_IF;
        IF zSw THEN
            IF zSw1 THEN                (* a whole half cycle lies behind this switch *)
                zX := RunT - zTSw;
                IF (HalfMin <= 0.0) OR (zX < HalfMin) THEN
                    HalfMin := zX;
                END_IF;
            END_IF;
            zSw1 := TRUE;
            zTSw := RunT;
        END_IF;
        IF zSwUp THEN
            IF zUp THEN
                Cycle := Cycle + 1;
                zP1 := zP2;
                zP2 := zP3;
                zP3 := RunT - zTUp;
                zA1 := zA2;
                zA2 := zA3;
                zA3 := (zEMax - zEMin) / 2.0;
                IF Cycle >= 4 THEN      (* cycle 1 discarded, the last three compared *)
                    zPm := (zP1 + zP2 + zP3) / 3.0;
                    zAm := (zA1 + zA2 + zA3) / 3.0;
                    zOk := (MAX(zP1, MAX(zP2, zP3)) - MIN(zP1, MIN(zP2, zP3)) <= 0.1 * zPm)
                       AND (MAX(zA1, MAX(zA2, zA3)) - MIN(zA1, MIN(zA2, zA3)) <= 0.1 * zAm);
                    IF zOk AND (zAm >= 2.0 * Hz) THEN   (* a result only with a >= 2 h: else Ku is the root of noise *)
                        Tu := zPm;
                        Amp := zAm;
                        Ku := 4.0 * Dz / (3.14159265 * SQRT(Amp * Amp - Hz * Hz));
                        Valid := TRUE;
                        Step := 4;
                        Event := 2;
                        rKu := Ku;
                        rTu := Tu;
                        rAmp := Amp;
                        rH := Hz;
                        rD := Dz;
                        rOut0 := Out0;
                        rValid := TRUE;
                        TrkOn := TRUE;  (* this call at Out0, the next one the controller takes over *)
                        TrkVal := Out0;
                    ELSIF zOk THEN      (* repeatable, but a < 2 h: hardly wider than the hysteresis, no dead time to measure *)
                        zAb := 10;
                        zHB := TRUE;
                    ELSIF Cycle >= 10 THEN
                        zAb := 7;
                        zHB := TRUE;
                    END_IF;
                END_IF;
            END_IF;
            zUp := TRUE;
            zTUp := RunT;
            zEMax := E;
            zEMin := E;
        END_IF;
        zEMax := MAX(zEMax, E);
        zEMin := MIN(zEMin, E);
        IF Step = 3 THEN
            IF RunT >= TMax THEN
                zAb := 4;
                zHB := TRUE;
            ELSE
                TrkOn := TRUE;
                IF zHi THEN
                    TrkVal := Out0 + Dz;
                ELSE
                    TrkVal := Out0 - Dz;
                END_IF;
            END_IF;
        END_IF;
    END_IF;
END_IF;

(* ---- aborted: hand back at Out0 where the tuner drove the output, else let go at once ---- *)
IF zAb > 0 THEN
    Reason := zAb;
    Step := 9;
    Event := 3;
    IF zHB THEN
        TrkOn := TRUE;
        TrkVal := Out0;
    ELSE
        TrkOn := FALSE;
    END_IF;
END_IF;

(* ---- the proposal by the selected rule ---- *)
Clamp := FALSE;
IF Valid AND (Ku > 0.0) THEN
    IF Rule = 2 THEN
        PKp := 0.45 * Ku;
        PTi := Tu / 1.2;
        PTd := 0.0;
    ELSIF Rule = 3 THEN
        PKp := Ku / 2.2;
        PTi := 2.2 * Tu;
        PTd := Tu / 6.3;
    ELSE
        PKp := Ku / 3.2;
        PTi := 2.2 * Tu;
        PTd := 0.0;
    END_IF;
    IF PKp < KpMin THEN
        PKp := KpMin;
        Clamp := TRUE;
    ELSIF PKp > KpMax THEN
        PKp := KpMax;
        Clamp := TRUE;
    END_IF;
    IF PTi < TiMin THEN
        PTi := TiMin;
        Clamp := TRUE;
    ELSIF PTi > TiMax THEN
        PTi := TiMax;
        Clamp := TRUE;
    END_IF;
ELSE
    PKp := 0.0;
    PTi := 0.0;
    PTd := 0.0;
END_IF;

(* ---- display ---- *)
Running := (Step >= 1) AND (Step <= 3);
IF Step = 3 THEN
    Good := MIN(3, MAX(0, Cycle - 1));
END_IF;
IF Step = 2 THEN
    Progress := 20.0 * MIN(1.0, SetT / MAX(TSet, 1.0));
ELSIF Step = 3 THEN
    Progress := 20.0 + 20.0 * TO_REAL(MIN(Cycle, 4));
ELSIF Step = 4 THEN
    Progress := 100.0;
ELSE
    Progress := 0.0;
END_IF;
IF Step <> zStepOld THEN
    StepT := 0.0;
    zStepOld := Step;
ELSE
    StepT := StepT + TS;
END_IF;
