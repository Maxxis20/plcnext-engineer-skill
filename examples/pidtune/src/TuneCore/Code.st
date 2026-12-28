(* TuneCore 1.0: relay auto-tuner (Astrom and Hagglund), the maths and the step chain only (pin Cancel: Abort is an enumeration value in the firmware), plain IEC 61131-3 ST.
   Everything in normalised form: E and the band in % of the PV span, the output in %. No platform calls, no
   timers, no strings: it ports as it is (SCL). The binding block converts to the controller's own units.
   Steps: 0 Idle -> 1 Check -> 2 Settle -> 3 Relay -> 4 Result; from 1 back to 0 when the start is refused;
   from 2 or 3 to 9 Aborted. 4 and 9 stay until the next Start, or Cancel (close) -> 0.
   Relay: output Out0 + Dz while E > -Hz, Out0 - Dz while E < +Hz (switch when E crosses the other side).
   Ku = 4 Dz / (pi sqrt(a^2 - h^2)); Tu = period. Discard the first cycle, then 3 in a row within 10 %; a result only with a >= 2 h (else reason 10).
   Values that are no number (NaN, infinity, beyond 1E12): a setting or a limit refuses the start or ends the test
   (18); memory (a client can write it where the controller publishes block internals) is thrown away, a running
   test ends (20); a kept result is void. Only strict comparisons: on PLCnext >= and <= are TRUE for a NaN. *)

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
    Dead := rDead;
    zFirst := FALSE;
END_IF;

(* ---- memory and settings that are no number ---- *)
zMem := TRUE;
zMem := zMem AND (zRunT > -1.0E12) AND (zRunT < 1.0E12);
zMem := zMem AND (SetT > -1.0E12) AND (SetT < 1.0E12);
zMem := zMem AND (zStepT > -1.0E12) AND (zStepT < 1.0E12);
zMem := zMem AND (Out0 > -1.0E12) AND (Out0 < 1.0E12);
zMem := zMem AND (Dz > -1.0E12) AND (Dz < 1.0E12);
zMem := zMem AND (Hz > -1.0E12) AND (Hz < 1.0E12);
zMem := zMem AND (Noise > -1.0E12) AND (Noise < 1.0E12);
zMem := zMem AND (HalfMin > -1.0E12) AND (HalfMin < 1.0E12);
zMem := zMem AND (Progress > -1.0E12) AND (Progress < 1.0E12);
zMem := zMem AND (zTUp > -1.0E12) AND (zTUp < 1.0E12);
zMem := zMem AND (zTSw > -1.0E12) AND (zTSw < 1.0E12);
zMem := zMem AND (zEMax > -1.0E12) AND (zEMax < 1.0E12);
zMem := zMem AND (zEMin > -1.0E12) AND (zEMin < 1.0E12);
zMem := zMem AND (zP1 > -1.0E12) AND (zP1 < 1.0E12);
zMem := zMem AND (zP2 > -1.0E12) AND (zP2 < 1.0E12);
zMem := zMem AND (zP3 > -1.0E12) AND (zP3 < 1.0E12);
zMem := zMem AND (zA1 > -1.0E12) AND (zA1 < 1.0E12);
zMem := zMem AND (zA2 > -1.0E12) AND (zA2 < 1.0E12);
zMem := zMem AND (zA3 > -1.0E12) AND (zA3 < 1.0E12);
zMem := zMem AND (zPm > -1.0E12) AND (zPm < 1.0E12);
zMem := zMem AND (zAm > -1.0E12) AND (zAm < 1.0E12);
zMem := zMem AND (zSumU > -1.0E12) AND (zSumU < 1.0E12);
zMem := zMem AND (zNU > -1.0E12) AND (zNU < 1.0E12);
zMem := zMem AND (zEF > -1.0E12) AND (zEF < 1.0E12);
zMem := zMem AND (zN > -1.0E12) AND (zN < 1.0E12);
zMem := zMem AND (zNHi > -1.0E12) AND (zNHi < 1.0E12);
zMem := zMem AND (zNLo > -1.0E12) AND (zNLo < 1.0E12);
zMem := zMem AND (zX > -1.0E12) AND (zX < 1.0E12);
zBadMem := NOT zMem;
zOut0Ok := (Out0 > -1.0E12) AND (Out0 < 1.0E12);   (* else no hand-back at Out0 *)
IF zBadMem THEN                         (* thrown away; a running test ends below (20) *)
    zRunT := 0.0;
    SetT := 0.0;
    zStepT := 0.0;
    Dz := 0.0;
    Hz := 0.0;
    Noise := 0.0;
    HalfMin := 0.0;
    Progress := 0.0;
    zTUp := 0.0;
    zTSw := 0.0;
    zEMax := 0.0;
    zEMin := 0.0;
    zP1 := 0.0;
    zP2 := 0.0;
    zP3 := 0.0;
    zA1 := 0.0;
    zA2 := 0.0;
    zA3 := 0.0;
    zPm := 0.0;
    zAm := 0.0;
    zSumU := 0.0;
    zNU := 0.0;
    zEF := 0.0;
    zN := 0.0;
    zNHi := 0.0;
    zNLo := 0.0;
    zX := 0.0;
    IF NOT zOut0Ok THEN
        Out0 := 0.0;
    END_IF;
END_IF;
zKeep := Valid OR rValid;
zKeep := zKeep AND (rKu > -1.0E12) AND (rKu < 1.0E12);
zKeep := zKeep AND (rTu > -1.0E12) AND (rTu < 1.0E12);
zKeep := zKeep AND (rAmp > -1.0E12) AND (rAmp < 1.0E12);
zKeep := zKeep AND (rH > -1.0E12) AND (rH < 1.0E12);
zKeep := zKeep AND (rD > -1.0E12) AND (rD < 1.0E12);
zKeep := zKeep AND (rOut0 > -1.0E12) AND (rOut0 < 1.0E12);
zKeep := zKeep AND (Ku > -1.0E12) AND (Ku < 1.0E12);
zKeep := zKeep AND (Dead > -1.0E12) AND (Dead < 1.0E12) AND (rDead > -1.0E12) AND (rDead < 1.0E12);
zKeep := zKeep AND (Tu > -1.0E12) AND (Tu < 1.0E12);
zKeep := zKeep AND (Amp > -1.0E12) AND (Amp < 1.0E12);
IF (Valid OR rValid) AND NOT zKeep THEN   (* a kept result that is no number: void *)
    Valid := FALSE;
    rValid := FALSE;
    Ku := 0.0;
    Tu := 0.0;
    Amp := 0.0;
    rKu := 0.0;
    rTu := 0.0;
    rAmp := 0.0;
    rH := 0.0;
    rD := 0.0;
    rOut0 := 0.0;
    Dead := 0.0;
    rDead := 0.0;
    IF Step = 4 THEN
        Step := 0;
    END_IF;
END_IF;
IF NOT ((Step = 0) OR (Step = 1) OR (Step = 2) OR (Step = 3) OR (Step = 4) OR (Step = 9)) THEN
    Step := 0;                          (* a step that does not exist *)
END_IF;
zPvBad := PvBad OR NOT ((E > -1.0E12) AND (E < 1.0E12));
zLimOk := ((OutLo > -1.0E12) AND (OutLo < 1.0E12)) AND ((OutHi > -1.0E12) AND (OutHi < 1.0E12)) AND (OutLo < OutHi);
zSetOk := ((D0 > -1.0E12) AND (D0 < 1.0E12)) AND (D0 > 0.0) AND ((H0 > -1.0E12) AND (H0 < 1.0E12)) AND (H0 > -0.000001) AND ((TSet > -1.0E12) AND (TSet < 1.0E12)) AND (TSet > -0.000001)
    AND ((Band > -1.0E12) AND (Band < 1.0E12)) AND (Band > 0.0) AND ((TMax > -1.0E12) AND (TMax < 1.0E12)) AND (TMax > 0.0) AND ((Guard > -1.0E12) AND (Guard < 1.0E12)) AND (Guard > 0.0)
    AND ((KpMin > -1.0E12) AND (KpMin < 1.0E12)) AND (KpMin > 0.0) AND ((KpMax > -1.0E12) AND (KpMax < 1.0E12)) AND (KpMax > KpMin) AND ((TiMin > -1.0E12) AND (TiMin < 1.0E12)) AND (TiMin > 0.0) AND ((TiMax > -1.0E12) AND (TiMax < 1.0E12)) AND (TiMax > TiMin)
    AND (TS > 0.0) AND (TS < 60.0) AND ((U > -1.0E12) AND (U < 1.0E12));

(* ---- commands ---- *)
IF Start THEN
    IF Running THEN
        Refused := 17;                  (* shown until this test ends *)
        Event := 4;
    ELSE
        zStepB := Step;                 (* a refused start goes back here: a waiting result stays *)
        Step := 1;
        Refused := 0;
        Event := 1;
    END_IF;
ELSIF Cancel THEN
    IF Running THEN
        zAb := 1;
        zHB := (Step = 3) AND Auto AND NOT zPvBad AND NOT Held;   (* Man, PV bad or held in the same call: let go *)
    ELSE
        Step := 0;                      (* close Result / Aborted *)
    END_IF;
END_IF;

IF Running THEN
    zRunT := zRunT + TO_LREAL(TS);   (* LREAL: a REAL sum of TS runs late (1800 s at 1 ms: 1828 s) and moves Tu *)
END_IF;

(* ---- 1 Check ---- *)
IF Step = 1 THEN
    IF NOT Auto THEN
        Refused := 11;
    ELSIF zPvBad THEN
        Refused := 12;
    ELSIF Held THEN
        Refused := 15;
    ELSIF GroupBusy THEN
        Refused := 16;
    ELSIF NOT (zSetOk AND zLimOk) THEN
        Refused := 18;
    ELSE
        zX := MIN(D0, MIN(U - OutLo, OutHi - U));
        IF zX < 2.0 THEN
            Refused := 14;
        END_IF;
    END_IF;
    IF Refused > 0 THEN
        IF (zStepB = 4) OR (zStepB = 9) THEN
            Step := zStepB;             (* the waiting result (or the abort) stays *)
        ELSE
            Step := 0;
        END_IF;
        Event := 4;
    ELSE
        Step := 2;
        zRunT := TO_LREAL(TS);
        Reason := 0;
        Cycle := 0;
        Good := 0;
        zRun := 0;
        HalfMin := 0.0;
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
        IF zPvBad THEN
            zAb := 2;                   (* in the relay: handed back at Out0 in this call, so a PID that holds on a
                                           bad PV holds the output from before the test; then its own action rules *)
            zHB := Step = 3;
        ELSIF NOT Auto THEN
            zAb := 5;                   (* the operator's mode and manual output stand *)
        ELSIF Held THEN
            zAb := 6;
        ELSIF zBadMem THEN
            zAb := 20;                  (* the tuner's own memory was no number: thrown away, the test ends *)
            zHB := (Step = 3) AND zOut0Ok;
        ELSIF NOT (zSetOk AND zLimOk) THEN
            zAb := 18;                  (* a setting or a limit gone bad: hand back only into good limits *)
            zHB := (Step = 3) AND zLimOk;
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
        IF 2.0 * Hz >= Guard THEN
            zAb := 19;                  (* too noisy for the guard: a swing of 2 h would reach it; nothing moved *)
        ELSIF Dz < 2.0 THEN
            zAb := 9;
        ELSE
            Step := 3;
            zHi := E >= 0.0;
            zUp := FALSE;
            zSw1 := FALSE;
            zTSw := zRunT;
            zEMax := E;
            zEMin := E;
            Cycle := 0;
            zRun := 0;
            zXe := E;
            zTx := zRunT;
            zDl1 := 0.0;
            zDl2 := 0.0;
        END_IF;
    ELSIF zRunT >= TO_LREAL(TMax) THEN
        zAb := 8;
    END_IF;
END_IF;

(* ---- 3 Relay ---- *)
IF (Step = 3) AND (zAb = 0) THEN
    IF (Out0 + Dz > OutHi + 0.001) OR (Out0 - Dz < OutLo - 0.001) THEN
        zAb := 9;                       (* an output limit closed into the relay: the swing would be clipped *)
        zHB := TRUE;
    ELSIF (E > Guard) OR (E < -Guard) THEN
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
                zX := TO_REAL(zRunT - zTSw);
                IF (HalfMin <= 0.0) OR (zX < HalfMin) THEN
                    HalfMin := zX;
                END_IF;
                zDl1 := zDl2;           (* the time from that half's switch to the turn of the PV *)
                zDl2 := TO_REAL(zTx - zTSw);
            END_IF;
            zSw1 := TRUE;
            zTSw := zRunT;
            zXe := E;
            zTx := zRunT;
        ELSIF (zHi AND (E > zXe)) OR ((NOT zHi) AND (E < zXe)) THEN
            zXe := E;                   (* the error still runs on the old way: the turn has not come yet *)
            zTx := zRunT;
        ELSIF ABS(E - zXe) <= 0.7 * Hz THEN
            zTx := zRunT;               (* the LAST moment still within 0.7 h of the extreme: with noise on a flat top
                                           the highest point comes early and the turn read short *)
        END_IF;
        IF zSwUp THEN
            IF zUp THEN
                Cycle := Cycle + 1;
                zP1 := zP2;
                zP2 := zP3;
                zP3 := TO_REAL(zRunT - zTUp);
                zA1 := zA2;
                zA2 := zA3;
                zA3 := (zEMax - zEMin) / 2.0;
                IF Cycle >= 3 THEN      (* shown as alike: only cycles in a row that agree within 10 % *)
                    IF (ABS(zP3 - zP2) <= 0.05 * (zP3 + zP2)) AND (ABS(zA3 - zA2) <= 0.05 * (zA3 + zA2)) THEN
                        zRun := MIN(zRun + 1, 3);
                    ELSE
                        zRun := 1;
                    END_IF;
                ELSIF Cycle = 2 THEN
                    zRun := 1;
                END_IF;
                IF Cycle >= 4 THEN      (* cycle 1 discarded, the last three compared *)
                    zPm := (zP1 + zP2 + zP3) / 3.0;
                    zAm := (zA1 + zA2 + zA3) / 3.0;
                    zOk := (MAX(zP1, MAX(zP2, zP3)) - MIN(zP1, MIN(zP2, zP3)) <= 0.1 * zPm)
                       AND (MAX(zA1, MAX(zA2, zA3)) - MIN(zA1, MIN(zA2, zA3)) <= 0.1 * zAm);
                    IF zOk AND (zAm >= 2.0 * Hz) THEN   (* a result only with a >= 2 h: else Ku is the root of noise *)
                        Tu := zPm;
                        Amp := zAm;
                        Ku := 4.0 * Dz / (3.14159265 * SQRT(Amp * Amp - Hz * Hz));
                        Dead := (zDl1 + zDl2) / 2.0;
                        rDead := Dead;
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
                        Refused := 0;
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
            zTUp := zRunT;
            zEMax := E;
            zEMin := E;
        END_IF;
        zEMax := MAX(zEMax, E);
        zEMin := MIN(zEMin, E);
        IF Step = 3 THEN
            IF zRunT >= TO_LREAL(TMax) THEN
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
    Refused := 0;
    IF zHB THEN
        TrkOn := TRUE;
        TrkVal := Out0;
    ELSE
        TrkOn := FALSE;
    END_IF;
END_IF;
(* never drive a value that is no number, nor past the controller's present limits *)
IF TrkOn THEN
    IF NOT ((TrkVal > -1.0E12) AND (TrkVal < 1.0E12)) THEN
        TrkOn := FALSE;
    ELSIF zLimOk THEN
        TrkVal := LIMIT(OutLo, TrkVal, OutHi);
    END_IF;
END_IF;

(* ---- the proposal by the selected rule ---- *)
Clamp := FALSE;
NoTd := FALSE;
IF Valid AND (Ku > 0.0) THEN
    IF Rule = 2 THEN
        PKp := 0.45 * Ku;
        PTi := Tu / 1.2;
        PTd := 0.0;
    ELSIF Rule = 3 THEN
        PKp := Ku / 2.2;
        PTi := 2.2 * Tu;
        PTd := Tu / 6.3;
        (* with a dead time much longer than the lag the PID rule makes the loop unstable (LibPid's D
           filter Td / 10: gain 11 x Kp at high frequency, above 1 at the second and third -180 degree crossing; lag
           5 s, dead time 30 s: the loop swung between the output limits for good, tests.py T15). Where the PV turns
           later than 0.34 Tu after a relay switch, no D: the same Kp and Ti, Td 0 (tests.py T15, T15b, T15c: settles).
           The turn is read at the LAST moment the error is still within 0.7 h of its extreme: with noise on a flat
           top the highest point comes early and reads the dead time short. *)
        IF Dead > 0.34 * Tu THEN
            PTd := 0.0;
            NoTd := TRUE;
        END_IF;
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
    Good := zRun;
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
    zStepT := 0.0;
    zStepOld := Step;
ELSE
    zStepT := zStepT + TO_LREAL(TS);
END_IF;
RunT := TO_REAL(zRunT);                (* the outputs from the 64-bit sums *)
StepT := TO_REAL(zStepT);
