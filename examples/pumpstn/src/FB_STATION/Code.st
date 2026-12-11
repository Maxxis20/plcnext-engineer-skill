(* FB_STATION: control of one wastewater pumping station with three pumps (the station control of the
   written task, PROMPT.md, with the downstream-full interlock). In one sentence per rule:
   - Level logic: duty at LStart1, assist at LStart2 once the duty pump has run AssistDly s at 100 %, second
     assist at LStart3, all off at LStop; starts StagOn s apart, releases StagOff s apart (one timer since the
     last change of a wanted flag zOn[p]; Req<p> = zOn[p]).
   - Duty rotates at every duty start to the next Ready pump (AltMode 1: the Ready one with fewest hours);
     assists are the next Ready pumps after the lead; at LHigh or in float backup Force<p> lets start-limited
     and resting pumps start (the well beats the motor).
   - VSD pumps: FullTime s at 100 % after a VSD start (FlushTime when a flush is due), then the LIC output
     (shared speed, never below NMin, computed from the main and the pump curve).
   - Transmitter fault (signal 10 s, frozen, contradiction with a float): level logic off, the float backup
     (FB_FLOATBK, its pump count BkCnt) runs the pumps at 100 %; the low float stops everything at once.
   - Storm: above LStart3, all available pumps running, level rising StormTime s -> all 100 % until LStart2.
   - Downstream hold: duty start HoldStart, one pump at NMin; own LHigh ends it until the well is at LStop.
   - Supply chain PwrStep: mains lost -> nothing; stable supply PwrStab s -> pumps released PwrStag s apart up
     to GenMax on the generator, 3 on mains. Pump-down chain PdStep: daily at PdHour one pump at 100 % to
     LSnore / low current / PdMax. Calculations: slope (120 s ring), inflow, capacity, shares, totals, overflow.

   PwrCond (what the supply step waits for):
     1  mains lost                                            (step 0 -> 1)
     2  mains back or generator ready                         (step 1 -> 2)
     3  supply stable for PwrStab s                           (step 2 -> 3; supply lost -> 1; mains back on generator -> 2 anew)
     4  one more pump every PwrStag s, up to the allowed      (step 3 -> 0 on mains, -> 4 on the generator)
     5  mains back (transfer stops the pumps) or generator lost   (step 4 -> 2 / 1)
   PdCond (what the pump-down step waits for):
     1  03:00 (PdHour) or operator, station free (no storm, hold, backup, transmitter fault, on mains), pump ready
     2  pump running at full speed (30 s at most)
     3  snore level, current below 70 % for 5 s, or PdMax s
     4  pump stopped (10 s at most) *)

(* ==== first call ==== *)
IF NOT zFirst THEN
    zClkOld := Clk;
    zStartT := 1000000.0;
    zStagT := 1000000.0;
    zOffT := 0.0;
    zSmpT := 0.0;
    zNs := 0;
    zRi := 0;
    FOR i := 1 TO 3 DO
        zOn[i] := FALSE;
        zSeq[i] := 0;
        zRunOld[i] := FALSE;
    END_FOR;
    IF Mains THEN
        PwrStep := 0;
    ELSE
        PwrStep := 1;
    END_IF;
    zPwrOld := PwrStep;
    zSrcGen := FALSE;
    PdStep := 0;
    zPdOld := 0;
    zPhOld := -1;
    zFirst := TRUE;
END_IF;
IF (zrLead < 1) OR (zrLead > 3) THEN
    zrLead := 3;                     (* the first duty start takes pump 1 *)
END_IF;

(* ==== inputs to arrays ==== *)
zAv[1] := Avail1;
zAv[2] := Avail2;
zAv[3] := Avail3;
zRdy[1] := Ready1;
zRdy[2] := Ready2;
zRdy[3] := Ready3;
zRun[1] := Run1;
zRun[2] := Run2;
zRun[3] := Run3;
zBusy[1] := Busy1;
zBusy[2] := Busy2;
zBusy[3] := Busy3;
zVsd[1] := Vsd1;
zVsd[2] := Vsd2;
zVsd[3] := Vsd3;
zSL[1] := StartLim1;
zSL[2] := StartLim2;
zSL[3] := StartLim3;
zHrs[1] := Hrs1;
zHrs[2] := Hrs2;
zHrs[3] := Hrs3;
zSpd[1] := Spd1;
zSpd[2] := Spd2;
zSpd[3] := Spd3;
zCurR[1] := CurRel1;
zCurR[2] := CurRel2;
zCurR[3] := CurRel3;
zPw[1] := Pwr1;
zPw[2] := Pwr2;
zPw[3] := Pwr3;
zQN[1] := QNom1;
zQN[2] := QNom2;
zQN[3] := QNom3;
zNAv := 0;
zNR := 0;
zNRAv := 0;
zFullAny := FALSE;
zAnySL := FALSE;
zPwSum := 0.0;
FOR i := 1 TO 3 DO
    IF NOT zVsd[i] THEN              (* fixed pump: 100 % while running *)
        IF zRun[i] THEN
            zSpd[i] := 100.0;
        ELSE
            zSpd[i] := 0.0;
        END_IF;
    END_IF;
    IF zAv[i] THEN
        zNAv := zNAv + 1;
    END_IF;
    IF zRun[i] OR zBusy[i] THEN
        zNR := zNR + 1;
        IF zAv[i] THEN
            zNRAv := zNRAv + 1;
        END_IF;
    END_IF;
    IF zRun[i] AND (zSpd[i] >= 99.0) THEN
        zFullAny := TRUE;
    END_IF;
    IF zSL[i] THEN
        zAnySL := TRUE;
    END_IF;
    zPwSum := zPwSum + zPw[i];
    zStb[i] := FALSE;
END_FOR;

(* operator pulses *)
zRst := OpReset;
OpReset := FALSE;
OpAck := FALSE;
zPdReq := OpPdNow;
OpPdNow := FALSE;

(* minimum speed from the data: Q_min = VelMin x pi D^2 / 4; n where one pump gives Q_min at the stop level:
   H0 n^2 = (ZOut - LStop) + (Kmain + Apc) Q^2, plus 2 % *)
QMin := VelMin * 3.14159265 * MainD * MainD / 4.0 * 1000.0;
zHm := (ZOut - LStop) + (Kmain + Apc) * QMin * QMin;
IF (H0 > 0.0) AND (zHm > 0.0) THEN
    NMin := SQRT(zHm / H0) * 100.0 + 2.0;
ELSE
    NMin := 50.0;
END_IF;
IF NMin > 100.0 THEN
    NMin := 100.0;
END_IF;

(* ==== transmitter supervision ==== *)
(* code 1: signal bad 10 s; clears by itself 60 s after the signal is good again *)
IF LvlBad THEN
    IF zBadT < 1000000.0 THEN
        zBadT := zBadT + TS;
    END_IF;
    zGoodT := 0.0;
ELSE
    IF zGoodT < 1000000.0 THEN
        zGoodT := zGoodT + TS;
    END_IF;
    zBadT := 0.0;
END_IF;
IF zBadT >= 10.0 + TS - 0.001 THEN
    zLt1 := TRUE;
END_IF;
IF zLt1 AND (zGoodT >= 60.0 + TS - 0.001) THEN
    zLt1 := FALSE;
END_IF;
(* code 2: frozen, change below 5 mm in 600 s while a pump runs at full speed. Not while the overflow sensor is on:
   the weir holds the level still with every pump at full speed (found in the storm test: the overflow volume was
   flagged invalid by a false frozen fault) *)
IF zFullAny AND NOT LvlBad AND NOT OvfSens THEN
    IF ABS(Lvl - zFrzRef) >= 0.005 THEN
        zFrzRef := Lvl;
        zFrzT := 0.0;
    ELSIF zFrzT < 1000000.0 THEN
        zFrzT := zFrzT + TS;
    END_IF;
ELSE
    zFrzRef := Lvl;
    zFrzT := 0.0;
END_IF;
IF zFrzT >= 600.0 THEN
    zrLt2 := TRUE;
END_IF;
(* code 3: high float lifted while the transmitter reads below 2.0 m (2 s, float splash) *)
IF HiFloat AND (Lvl < 2.0) AND NOT LvlBad THEN
    IF zConT < 1000000.0 THEN
        zConT := zConT + TS;
    END_IF;
ELSE
    zConT := 0.0;
END_IF;
IF zConT >= 2.0 + TS - 0.001 THEN
    zrLt3 := TRUE;
END_IF;
(* code 4: low float down while the transmitter reads above the stop level (a transmitter frozen high would
   otherwise keep the pumps cycling on the low float and the high float would never come) *)
IF (NOT LoFloat) AND (Lvl > LStop) AND NOT LvlBad THEN
    IF zConLoT < 1000000.0 THEN
        zConLoT := zConLoT + TS;
    END_IF;
ELSE
    zConLoT := 0.0;
END_IF;
IF zConLoT >= 2.0 + TS - 0.001 THEN
    zrLt4 := TRUE;
END_IF;
IF zRst THEN                         (* 2, 3, 4 latch until the operator resets; a cause still there latches again *)
    zrLt2 := FALSE;
    zrLt3 := FALSE;
    zrLt4 := FALSE;
    zFrzT := 0.0;
    zConT := 0.0;
    zConLoT := 0.0;
END_IF;
LtFault := zLt1 OR zrLt2 OR zrLt3 OR zrLt4;
IF zLt1 THEN
    LtCode := 1;
ELSIF zrLt2 THEN
    LtCode := 2;
ELSIF zrLt3 THEN
    LtCode := 3;
ELSIF zrLt4 THEN
    LtCode := 4;
ELSE
    LtCode := 0;
END_IF;
(* own high level, undelayed (LT.HH may carry the alarm's on-delay); not trusted while the transmitter is faulty *)
zHigh := (NOT LtFault) AND (LvlHigh OR (Lvl >= LHigh));

(* ==== supply chain (step chain) ==== *)
zGenN := GenMax;
IF zGenN < 0 THEN
    zGenN := 0;
END_IF;
IF zGenN > 3 THEN
    zGenN := 3;
END_IF;
IF PwrStep <> zPwrOld THEN           (* step entry *)
    PwrTime := 0.0;
    zPwrOld := PwrStep;
ELSE
    PwrTime := PwrTime + TS;
END_IF;
IF zSrcGen THEN
    zMaxN := zGenN;
ELSE
    zMaxN := 3;
END_IF;
zPwrNext := PwrStep;
CASE PwrStep OF
0:  PwrCond := 1;                    (* on mains, normal *)
    IF NOT Mains THEN
        zPwrNext := 1;
    END_IF;
1:  PwrCond := 2;                    (* no supply *)
    IF Mains THEN
        zSrcGen := FALSE;
        zPwrNext := 2;
    ELSIF GenReady THEN
        zSrcGen := TRUE;
        zPwrNext := 2;
    END_IF;
2:  PwrCond := 3;                    (* supply stabilising *)
    IF zSrcGen AND Mains THEN
        zSrcGen := FALSE;            (* mains back while waiting on the generator: stabilise on mains *)
        PwrTime := 0.0;
    ELSIF (zSrcGen AND NOT GenReady) OR ((NOT zSrcGen) AND (NOT Mains)) THEN
        zPwrNext := 1;
    ELSIF PwrTime >= PwrStab - 0.001 THEN
        zPwrNext := 3;
    END_IF;
3:  PwrCond := 4;                    (* staggered release *)
    IF PwrTime >= TO_REAL(zRelN) * PwrStag - 0.001 THEN
        zRelN := zRelN + 1;
    END_IF;
    IF zSrcGen AND Mains THEN
        zSrcGen := FALSE;
        zPwrNext := 2;
    ELSIF (zSrcGen AND NOT GenReady) OR ((NOT zSrcGen) AND (NOT Mains)) THEN
        zPwrNext := 1;
    ELSIF zRelN >= zMaxN THEN
        IF zSrcGen THEN
            zPwrNext := 4;
        ELSE
            zPwrNext := 0;
        END_IF;
    END_IF;
4:  PwrCond := 5;                    (* running on the generator *)
    IF Mains THEN
        zSrcGen := FALSE;            (* transfer back: the pumps stop, then the same staggered restart *)
        zPwrNext := 2;
    ELSIF NOT GenReady THEN
        zPwrNext := 1;
    END_IF;
ELSE
    zPwrNext := 1;
END_CASE;
IF (zPwrNext = 3) AND (PwrStep <> 3) THEN
    zRelN := 1;                      (* the first pump at once *)
END_IF;
PwrStep := zPwrNext;
(* output from the step *)
CASE PwrStep OF
0:  NAllow := 3;
3:  NAllow := MIN(zRelN, zMaxN);
4:  NAllow := zGenN;
ELSE
    NAllow := 0;
END_CASE;

(* ==== modes ==== *)
(* -- float backup: FB_FLOATBK decides, the station only follows -- *)
Backup := BkAct;

(* -- storm: above LStart3, every available pump running, level still rising, StormTime s -- *)
IF (NOT LtFault) AND (Lvl > LStart3) AND (zNAv > 0) AND (zNRAv >= zNAv) AND SlopeOk AND (Slope > 0.0) THEN
    IF zStormT < 1000000.0 THEN
        zStormT := zStormT + TS;
    END_IF;
ELSE
    zStormT := 0.0;
END_IF;
IF zStormT >= StormTime + TS - 0.001 THEN
    Storm := TRUE;
END_IF;
IF Storm AND (LtFault OR (Lvl < LStart2)) THEN
    Storm := FALSE;                  (* end below the assist start (the task gives no end) *)
END_IF;

(* -- downstream-full hold: own LHigh overrides it until the well is down at LStop -- *)
zHoldReq := DsValid AND DsHigh AND (DsAge < HoldStale);
IF NOT zHoldReq THEN
    HoldOvr := FALSE;
ELSIF zHigh THEN
    HoldOvr := TRUE;
ELSIF HoldOvr AND (NOT LtFault) AND (Lvl <= LStop) THEN
    HoldOvr := FALSE;
END_IF;
Hold := zHoldReq AND (NOT HoldOvr) AND (NOT LtFault) AND (NOT Storm);

(* -- pump-down (step chain) -- *)
zPdS := PdHour * 3600.0;
IF (Clk >= zPdS) AND ((zClkOld < zPdS) OR DayPulse) THEN
    zPdDue := TRUE;                  (* the hour has come (also right across midnight) *)
    zPdDueT := 0.0;
END_IF;
zClkOld := Clk;
IF zPdReq THEN
    zPdDue := TRUE;
    zPdDueT := 0.0;
END_IF;
IF zPdDue THEN                       (* a request that cannot run within an hour lapses (inflow rises in the morning) *)
    zPdDueT := zPdDueT + TS;
    IF zPdDueT >= 3600.0 THEN
        zPdDue := FALSE;
    END_IF;
END_IF;
zPdAbort := Storm OR Hold OR BkAct OR LtFault OR (PwrStep <> 0) OR (NOT LoFloat);
zPdFree := (NOT zPdAbort) AND (Lvl > LSnore + 0.02) AND (zRdy[1] OR zRdy[2] OR zRdy[3]);
IF PdStep <> zPdOld THEN             (* step entry *)
    PdTime := 0.0;
    zPdOld := PdStep;
ELSE
    PdTime := PdTime + TS;
END_IF;
IF (PdStep = 1) OR (PdStep = 2) THEN
    zPdTot := zPdTot + TS;
END_IF;
zPdFull := FALSE;                    (* the pump-down pump at full speed, its current low (no array index 0) *)
zPdLowI := FALSE;
IF zPdP > 0 THEN
    zPdFull := zRun[zPdP] AND (zSpd[zPdP] >= 99.0);
    zPdLowI := zCurR[zPdP] < 70.0;
END_IF;
zPdNext := PdStep;
zPdCode := 0;
CASE PdStep OF
0:  PdCond := 1;
    IF zPdDue AND zPdFree THEN
        zPdDue := FALSE;
        zPdTot := 0.0;
        zPdCurT := 0.0;
        zPdNext := 1;
    END_IF;
1:  PdCond := 2;
    IF zPdAbort THEN
        zPdCode := 4;
    ELSIF zPdFull THEN
        zPdNext := 2;
    ELSIF PdTime >= 30.0 THEN
        zPdCode := 4;                (* no pump came *)
    END_IF;
2:  PdCond := 3;
    IF zPdLowI THEN
        IF zPdCurT < 1000000.0 THEN
            zPdCurT := zPdCurT + TS;
        END_IF;
    ELSE
        zPdCurT := 0.0;
    END_IF;
    IF zPdAbort OR (zPdP = 0) THEN
        zPdCode := 4;
    ELSIF Lvl <= LSnore THEN
        zPdCode := 1;
    ELSIF zPdCurT >= 5.0 + TS - 0.001 THEN
        zPdCode := 2;
    ELSIF zPdTot >= PdMax - 0.001 THEN
        zPdCode := 3;
    END_IF;
3:  PdCond := 4;
    IF (zNR = 0) OR (PdTime >= 10.0) THEN
        zPdNext := 0;
    END_IF;
ELSE
    zPdNext := 0;
END_CASE;
IF zPdCode > 0 THEN                  (* end of a pump-down: event outputs in this call *)
    PdLvl := Lvl;
    PdEnd := zPdCode;
    IF zPdCode < 4 THEN
        zrNPd := zrNPd + 1;          (* aborted ones are not counted *)
    END_IF;
    zPdNext := 3;
END_IF;
PdStep := zPdNext;

(* ==== pumps wanted ==== *)
zLvlOld := zLvlN;
IF LtFault OR (Lvl <= LStop) THEN
    zLvlN := 0;
ELSE
    IF Hold THEN
        zS1 := HoldStart;
    ELSE
        zS1 := LStart1;
    END_IF;
    IF zLvlN = 0 THEN
        IF Lvl >= zS1 THEN
            zLvlN := 1;
        END_IF;
    ELSIF zLvlN = 1 THEN
        IF (NOT Hold) AND (Lvl >= LStart2) AND (zFullT >= AssistDly - 0.001) THEN
            zLvlN := 2;
        END_IF;
    ELSIF zLvlN = 2 THEN
        IF (NOT Hold) AND (Lvl >= LStart3) THEN
            zLvlN := 3;
        END_IF;
    END_IF;
    IF Hold AND (zLvlN > 1) THEN
        zLvlN := 1;
    END_IF;
END_IF;
IF (zLvlOld > 0) AND (zLvlN = 0) AND (NOT LtFault) AND (PdStep = 0) THEN
    EvStop := Lvl;                   (* the common stop *)
END_IF;
zN := zLvlN;
IF (PdStep = 1) OR (PdStep = 2) THEN
    zN := MAX(zN, 1);
END_IF;
IF Storm THEN
    zN := 3;
END_IF;
zN := MAX(zN, BkCnt);
IF NOT LoFloat THEN
    zN := 0;                         (* the low float stops everything, in every mode *)
END_IF;
IF zN > NAllow THEN
    zN := NAllow;
END_IF;
IF zN < 0 THEN
    zN := 0;
END_IF;
NWant := zN;

(* ==== pump choice and stagger ==== *)
zFrc := zHigh OR BkAct;              (* the well beats the motor *)
IF zStagT < 1000000.0 THEN
    zStagT := zStagT + TS;
END_IF;
(* a wanted pump that is no longer available is dropped (another one is taken after StagOn) *)
FOR i := 1 TO 3 DO
    IF zOn[i] AND NOT (zAv[i] OR zBusy[i]) THEN
        zOn[i] := FALSE;
        zStagT := 0.0;
    END_IF;
END_FOR;
zCnt := 0;
FOR i := 1 TO 3 DO
    IF zOn[i] THEN
        zCnt := zCnt + 1;
    END_IF;
END_FOR;
IF zCnt > NWant THEN
    (* release the newest first: at once without supply or at the low float, else StagOff apart *)
    zDone := FALSE;
    WHILE (zCnt > NWant) AND NOT zDone DO
        IF (NOT LoFloat) OR (zCnt > NAllow) OR (zStagT >= StagOff - 0.001) THEN
            zPick := 0;
            zBestS := -1;
            FOR i := 1 TO 3 DO
                IF zOn[i] AND (zSeq[i] > zBestS) THEN
                    zBestS := zSeq[i];
                    zPick := i;
                END_IF;
            END_FOR;
            IF zPick > 0 THEN
                zOn[zPick] := FALSE;
                zCnt := zCnt - 1;
                zStagT := 0.0;
            ELSE
                zDone := TRUE;
            END_IF;
            IF LoFloat AND (zCnt <= NAllow) THEN
                zDone := TRUE;       (* a staggered release: one per call at most *)
            END_IF;
        ELSE
            zDone := TRUE;
        END_IF;
    END_WHILE;
ELSIF (zCnt < NWant) AND (zStagT >= StagOn - 0.001) THEN
    (* one more pump: a candidate is available and Ready, or any available one when forced *)
    zPick := 0;
    IF (zCnt = 0) AND NOT ((PdStep = 1) OR (PdStep = 2)) THEN
        (* duty start: the lead moves on *)
        zBestH := 1000000000.0;
        FOR k := 1 TO 3 DO
            j := ((zrLead - 1 + k) MOD 3) + 1;
            IF (NOT zOn[j]) AND zAv[j] AND (zRdy[j] OR zFrc) THEN
                IF AltMode = 1 THEN
                    IF zHrs[j] < zBestH THEN
                        zBestH := zHrs[j];
                        zPick := j;
                    END_IF;
                ELSIF zPick = 0 THEN
                    zPick := j;
                END_IF;
            END_IF;
        END_FOR;
        IF zPick > 0 THEN
            zrLead := zPick;
            zrNStart := zrNStart + 1;
            EvStart1 := Lvl;
            EvPump1 := zPick;
        END_IF;
    ELSIF zCnt = 0 THEN
        (* pump-down from a stopped station: the lead itself if it can, the lead does not move *)
        FOR k := 0 TO 2 DO
            j := ((zrLead - 1 + k) MOD 3) + 1;
            IF (zPick = 0) AND (NOT zOn[j]) AND zAv[j] AND zRdy[j] THEN
                zPick := j;
            END_IF;
        END_FOR;
    ELSE
        (* assist: the next pumps after the lead *)
        FOR k := 1 TO 3 DO
            j := ((zrLead - 1 + k) MOD 3) + 1;
            IF (zPick = 0) AND (NOT zOn[j]) AND zAv[j] AND (zRdy[j] OR zFrc) THEN
                zPick := j;
            END_IF;
        END_FOR;
        IF zPick > 0 THEN
            IF zCnt = 1 THEN
                EvStart2 := Lvl;
                EvPump2 := zPick;
            ELSE
                EvStart3 := Lvl;
                EvPump3 := zPick;
            END_IF;
        END_IF;
    END_IF;
    IF zPick > 0 THEN
        zOn[zPick] := TRUE;
        zSeqN := zSeqN + 1;
        zSeq[zPick] := zSeqN;
        zCnt := zCnt + 1;
        zStagT := 0.0;
    END_IF;
END_IF;
(* the duty pump (wanted, started first) and its time at 100 % *)
zDuty := 0;
zBestS := 2147483647;
FOR i := 1 TO 3 DO
    IF zOn[i] AND (zSeq[i] < zBestS) THEN
        zBestS := zSeq[i];
        zDuty := i;
    END_IF;
END_FOR;
IF zDuty <> zDutyOld THEN
    zFullT := 0.0;
    zDutyOld := zDuty;
ELSIF zDuty > 0 THEN
    IF zRun[zDuty] AND (zSpd[zDuty] >= 99.0) AND (zFullT < 1000000.0) THEN
        zFullT := zFullT + TS;
    END_IF;
END_IF;
zPdP := zDuty;                       (* during a pump-down only one pump is wanted *)
Req1 := zOn[1];
Req2 := zOn[2];
Req3 := zOn[3];
Force1 := zOn[1] AND zFrc;
Force2 := zOn[2] AND zFrc;
Force3 := zOn[3] AND zFrc;
Lead := zrLead;

(* ==== speed and PID tracking ==== *)
zVsdRun := FALSE;
zVsdStart := FALSE;
zLowSpd := FALSE;
FOR i := 1 TO 3 DO
    IF zVsd[i] AND zRun[i] THEN
        zVsdRun := TRUE;
        IF zSpd[i] < 90.0 THEN
            zLowSpd := TRUE;
        END_IF;
        IF NOT zRunOld[i] THEN
            zVsdStart := TRUE;
        END_IF;
    END_IF;
END_FOR;
IF zVsdStart THEN                    (* a VSD start: full speed again; the flush comes with the next run *)
    zStartT := 0.0;
    IF (zrFlushAcc >= FlushHrs) AND NOT zFlushRun THEN
        zFlushRun := TRUE;
        zFlushT := 0.0;
    END_IF;
ELSIF zStartT < 1000000.0 THEN
    zStartT := zStartT + TS;
END_IF;
IF NOT zVsdRun THEN
    zFlushRun := FALSE;              (* stopped before the flush was done: still due *)
END_IF;
IF NOT zVsdRun THEN
    Phase := 0;
ELSIF Storm OR BkAct OR LtFault OR (PdStep = 1) OR (PdStep = 2) THEN
    Phase := 4;
ELSIF Hold THEN
    Phase := 5;
ELSIF zFlushRun THEN
    Phase := 3;
ELSIF zStartT < FullTime - 0.001 THEN
    Phase := 1;
ELSE
    Phase := 2;
END_IF;
IF Phase <> zPhOld THEN
    PhaseTime := 0.0;
    zPhOld := Phase;
ELSE
    PhaseTime := PhaseTime + TS;
END_IF;
(* flush: accumulated low-speed running, then FlushTime s at 100 % *)
IF zVsdRun AND zLowSpd THEN
    zrFlushAcc := zrFlushAcc + TS / 3600.0;
END_IF;
IF zFlushRun AND ((Phase = 3) OR (Phase = 4)) THEN
    zFlushT := zFlushT + TS;
    IF zFlushT >= FlushTime - 0.001 THEN
        zFlushRun := FALSE;
        zrFlushAcc := 0.0;
        zrNFlush := zrNFlush + 1;
    END_IF;
END_IF;
Flush := zFlushRun;
FlushAcc := zrFlushAcc;
CASE Phase OF
2:  SpdReq := MIN(100.0, MAX(NMin, PidOut));
5:  SpdReq := NMin;
ELSE
    SpdReq := 100.0;
END_CASE;
TrkOn := Phase <> 2;
IF Phase = 5 THEN
    TrkVal := NMin;
ELSE
    TrkVal := 100.0;
END_IF;

(* ==== calculations ==== *)
(* -- level slope: ring of 60 samples 2 s apart, least squares over the ring, once per new sample. Times centred:
   t_k - mean = 2k - 59 for k = 0 (oldest) .. 59 (newest); sum of their squares 4 x 60 x 3599 / 12 = 71980 -- *)
zSmpT := zSmpT + TS;
IF zSmpT >= 2.0 - 0.0001 THEN
    zSmpT := zSmpT - 2.0;
    IF LtFault THEN
        zNs := 0;
    ELSE
        zRi := (zRi MOD 60) + 1;     (* slot of the newest sample *)
        zRL[zRi] := Lvl;
        zRF[zRi] := Flow;
        IF zNs < 60 THEN
            zNs := zNs + 1;
        END_IF;
        IF zNs >= 60 THEN
            zSty := 0.0;
            zSf := 0.0;
            FOR k := 0 TO 59 DO
                j := ((zRi + k) MOD 60) + 1;     (* k = 0: the oldest, the slot after the newest *)
                zSty := zSty + TO_REAL(2 * k - 59) * (zRL[j] - zRL[zRi]);
                zSf := zSf + zRF[j];
            END_FOR;
            Slope := zSty / 71980.0;
            zFMean := zSf / 60.0;
        END_IF;
    END_IF;
END_IF;
SlopeOk := (zNs >= 60) AND NOT LtFault;
IF SlopeOk THEN
    QInEst := zFMean + Area * Slope * 1000.0;    (* meter (mean over the same window) + A x dL/dt *)
ELSE
    Slope := 0.0;
    QInEst := Flow;
END_IF;

(* -- capacity: a start with no other pump running; level regression 15..60 s after it at 100 % speed, running
   sums (t centred on 37.5 s); flow = -A x slope + the inflow estimate frozen at the start (valid only if all
   pumps were off for the 120 s before it) -- *)
FOR i := 1 TO 3 DO
    IF zRun[i] AND NOT zRunOld[i] THEN
        IF (zNR = 1) AND (zOffT >= 120.0) AND SlopeOk AND NOT zBusy[i] THEN
            CapP := i;
            zCapT := 0.0;
            zCapQ0 := QInEst;
            zCapN := 0.0;
            zCapSx := 0.0;
            zCapSy := 0.0;
            zCapSxx := 0.0;
            zCapSxy := 0.0;
        ELSE
            CapP := 0;               (* a second start spoils a running measurement *)
        END_IF;
    END_IF;
END_FOR;
IF zNR = 0 THEN
    IF zOffT < 1000000.0 THEN
        zOffT := zOffT + TS;
    END_IF;
ELSE
    zOffT := 0.0;
END_IF;
IF CapP > 0 THEN
    IF zRunOld[CapP] THEN            (* from the call after the start *)
        zCapT := zCapT + TS;
    END_IF;
    IF (NOT zRun[CapP]) OR zBusy[CapP] OR (zNR > 1) OR LtFault THEN
        CapP := 0;
    ELSIF zCapT >= 15.0 - 0.001 THEN
        IF zSpd[CapP] < 99.0 THEN
            CapP := 0;
        ELSE
            IF zCapN < 0.5 THEN
                zCapY0 := Lvl;
            END_IF;
            zX := zCapT - 37.5;
            zY := Lvl - zCapY0;
            zCapN := zCapN + 1.0;
            zCapSx := zCapSx + zX;
            zCapSy := zCapSy + zY;
            zCapSxx := zCapSxx + zX * zX;
            zCapSxy := zCapSxy + zX * zY;
            IF zCapT >= 60.0 - 0.001 THEN
                zCapD := zCapN * zCapSxx - zCapSx * zCapSx;
                IF (zCapN >= 5.0) AND (zCapD > 0.0) THEN
                    CapVal := -Area * (zCapN * zCapSxy - zCapSx * zCapSy) / zCapD * 1000.0 + zCapQ0;
                    zStb[CapP] := TRUE;
                END_IF;
                CapP := 0;
            END_IF;
        END_IF;
    END_IF;
END_IF;
CapStb1 := zStb[1];
CapStb2 := zStb[2];
CapStb3 := zStb[3];

(* -- shares of the meter: alone = the meter, several = split by QNom x speed -- *)
zWt := 0.0;
zNRun1 := 0;
FOR i := 1 TO 3 DO
    zShr[i] := 0.0;
    IF zRun[i] THEN
        zNRun1 := zNRun1 + 1;
        zWt := zWt + zQN[i] * zSpd[i] / 100.0;
    END_IF;
END_FOR;
FOR i := 1 TO 3 DO
    IF zRun[i] THEN
        IF zNRun1 = 1 THEN
            zShr[i] := Flow;
        ELSIF zWt > 0.0 THEN
            zW := zQN[i] * zSpd[i] / 100.0;
            zShr[i] := Flow * zW / zWt;
        END_IF;
    END_IF;
END_FOR;
QShare1 := zShr[1];
QShare2 := zShr[2];
QShare3 := zShr[3];

(* -- totals: pumped m3, kWh, inflow m3; the day's totals move to "yesterday" at midnight -- *)
fbM3(Flow := Flow, TimeBase := 1000.0, ResetIn := DayPulse, PulseQty := 0.0, TS := TS, OpReset := zTR1, OpAck := zTA1);
fbKwh(Flow := zPwSum, TimeBase := 3600.0, ResetIn := DayPulse, PulseQty := 0.0, TS := TS, OpReset := zTR2, OpAck := zTA2);
fbIn(Flow := QInEst, TimeBase := 1000.0, ResetIn := DayPulse, PulseQty := 0.0, TS := TS, OpReset := zTR3, OpAck := zTA3);
M3Day := fbM3.TotalDay;
M3Prev := fbM3.TotalPrev;
M3Tot := fbM3.Total;
KwhDay := fbKwh.TotalDay;
KwhPrev := fbKwh.TotalPrev;
InDay := fbIn.TotalDay;
InPrev := fbIn.TotalPrev;
IF M3Day > 0.1 THEN
    SpecE := KwhDay / M3Day;
ELSE
    SpecE := 0.0;
END_IF;
IF M3Prev > 0.1 THEN
    SpecEPrev := KwhPrev / M3Prev;
ELSE
    SpecEPrev := 0.0;
END_IF;

(* ==== overflow: sensor on 10 s = start, off 60 s = end; start and end are the sensor's own edges; volume =
   integral of 1.84 x WeirB x h^1.5 m3/s, h = Lvl - LWeir; with a transmitter fault duration only, flagged ==== *)
IF OvfSens THEN
    IF zOvOnT < 1000000.0 THEN
        zOvOnT := zOvOnT + TS;
    END_IF;
    zOvOffT := 0.0;
ELSE
    IF zOvOffT < 1000000.0 THEN
        zOvOffT := zOvOffT + TS;
    END_IF;
    zOvOnT := 0.0;
END_IF;
IF OvfSens AND NOT zOvOld AND NOT Ovf THEN       (* a new candidate event *)
    zOvStart := Clk;
    zOvDay := DayNo;
    OvfDur := 0.0;
    OvfVol := 0.0;
    OvfFlag := FALSE;
END_IF;
IF zOvOld AND NOT OvfSens THEN                   (* the sensor's last fall is the end *)
    zOvEnd := Clk;
    zOvEndDur := OvfDur;
END_IF;
zOvOld := OvfSens;
zOvTrack := OvfSens OR Ovf;
IF zOvTrack THEN
    OvfDur := OvfDur + TS;
    IF LtFault THEN
        OvfFlag := TRUE;
    ELSIF Lvl > LWeir THEN
        zH := Lvl - LWeir;
        OvfVol := OvfVol + 1.84 * WeirB * zH * SQRT(zH) * TS;
    END_IF;
END_IF;
IF (NOT Ovf) AND (zOvOnT >= 10.0 + TS - 0.001) THEN
    Ovf := TRUE;
END_IF;
IF Ovf AND (zOvOffT >= 60.0 + TS - 0.001) THEN   (* end: log it, newest first *)
    Ovf := FALSE;
    FOR k := 1 TO 2 DO
        i := 4 - k;
        zrOvDay[i] := zrOvDay[i - 1];
        zrOvStart[i] := zrOvStart[i - 1];
        zrOvEnd[i] := zrOvEnd[i - 1];
        zrOvDur[i] := zrOvDur[i - 1];
        zrOvVol[i] := zrOvVol[i - 1];
        zrOvFlag[i] := zrOvFlag[i - 1];
    END_FOR;
    zrOvDay[1] := zOvDay;
    zrOvStart[1] := zOvStart;
    zrOvEnd[1] := zOvEnd;
    zrOvDur[1] := zOvEndDur;
    IF OvfFlag THEN
        zrOvVol[1] := 0.0;
    ELSE
        zrOvVol[1] := OvfVol;
    END_IF;
    zrOvFlag[1] := OvfFlag;
    zrOvN := zrOvN + 1;
END_IF;
OvN := zrOvN;
Ov1Day := zrOvDay[1];
Ov1Start := zrOvStart[1];
Ov1End := zrOvEnd[1];
Ov1Dur := zrOvDur[1];
Ov1Vol := zrOvVol[1];
Ov1Flag := zrOvFlag[1];
Ov2Day := zrOvDay[2];
Ov2Start := zrOvStart[2];
Ov2End := zrOvEnd[2];
Ov2Dur := zrOvDur[2];
Ov2Vol := zrOvVol[2];
Ov2Flag := zrOvFlag[2];
Ov3Day := zrOvDay[3];
Ov3Start := zrOvStart[3];
Ov3End := zrOvEnd[3];
Ov3Dur := zrOvDur[3];
Ov3Vol := zrOvVol[3];
Ov3Flag := zrOvFlag[3];

(* ==== alarms: on-delay inside, drop when the cause is gone (acknowledged in the alarm list) ==== *)
AlmOvf := zOvOnT >= 10.0 + TS - 0.001;
AlmHiFloat := HiFloat;
IF zNAv = 0 THEN
    IF zTNoPump < 1000000.0 THEN
        zTNoPump := zTNoPump + TS;
    END_IF;
ELSE
    zTNoPump := 0.0;
END_IF;
AlmNoPump := zTNoPump >= 5.0 + TS - 0.001;
AlmLt := LtFault;
IF NOT Mains THEN
    IF zTMains < 1000000.0 THEN
        zTMains := zTMains + TS;
    END_IF;
ELSE
    zTMains := 0.0;
END_IF;
AlmMains := zTMains >= 10.0 + TS - 0.001;
IF (NOT Mains) AND (NOT GenReady) THEN
    IF zTNoGen < 1000000.0 THEN
        zTNoGen := zTNoGen + TS;
    END_IF;
ELSE
    zTNoGen := 0.0;
END_IF;
AlmMainsNoGen := zTNoGen >= 300.0 + TS - 0.001;
AlmStorm := Storm;
AlmHold := Hold;
IF zAnySL THEN
    IF zTStarts < 1000000.0 THEN
        zTStarts := zTStarts + TS;
    END_IF;
ELSE
    zTStarts := 0.0;
END_IF;
AlmStarts := zTStarts >= 60.0 + TS - 0.001;

(* ==== state for the page ==== *)
NRun := zNR;
NStart := zrNStart;
NPd := zrNPd;
NFlush := zrNFlush;
IF PwrStep = 1 THEN
    State := 6;
ELSIF (PwrStep = 2) OR (PwrStep = 3) THEN
    State := 7;
ELSIF BkAct THEN
    State := 5;
ELSIF Storm THEN
    State := 4;
ELSIF PdStep > 0 THEN
    State := 2;
ELSIF Hold THEN
    State := 3;
ELSIF zNR > 0 THEN
    State := 1;
ELSE
    State := 0;
END_IF;
FOR i := 1 TO 3 DO
    zRunOld[i] := zRun[i];
END_FOR;
