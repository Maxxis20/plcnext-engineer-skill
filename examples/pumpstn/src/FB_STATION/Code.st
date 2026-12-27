(* FB_STATION: control of one wastewater pumping station with three pumps (the station control of the
   written task, PROMPT.md, with the downstream-full interlock). In one sentence per rule:
   - Level logic: duty at LStart1, assist at LStart2 once the duty pump has run AssistDly s at 100 %, second
     assist at LStart3, all off at LStop; starts StagOn s apart, releases StagOff s apart (one timer since the
     last change of a wanted flag zOn[p]; Req<p> = zOn[p]).
   - Duty rotates at every duty start to the next Ready pump (AltMode 1: the Ready one with fewest hours);
     assists are the next Ready pumps after the lead; at LHigh or in float backup Force<p> lets start-limited
     and resting pumps start (the well beats the motor).
   - VSD pumps: FullTime s at 100 % after a VSD start (FlushTime when a flush is due), then the LIC output
     (shared speed, never below NMin, computed from the main and the pump curve); 100 % while a pump runs that the
     level control does not set (the fixed-speed pump, or a pump in Man).
   - Transmitter fault (signal 10 s, frozen, contradiction with a float): level logic off, the float backup
     (FB_FLOATBK, its pump count BkCnt) runs the pumps at 100 %; the low float stops everything at once.
   - Storm: above LStart3, all available pumps running, level rising StormTime s -> all 100 % until LStart2.
   - Downstream hold: duty start HoldStart, one pump at NMin; own LHigh ends it until the well is at LStop.
   - Supply chain PwrStep: mains or the supply at the pumps lost -> nothing; stable supply PwrStab s -> pumps
     released PwrStag s apart up to GenMax on the generator, 3 on mains; pumps in Man count (StartOk<p>; MAIN
     adds the commands of the other pumps in the same call).
   - Flow meter: its status, or it reads less than the falling well shows (60 s), or below 1 l/s while the main's
     pressure (pump curves as the limit) expects 5 l/s (30 s): latched, alarm; below 1 l/s against the pressure
     for 5 s: not trusted yet. Not trusted: no capacity, no blockage search. Capacity = the meter's mean 15..60 s
     after a single start. Pump-down chain PdStep: daily at PdHour one pump at 100 % to
     LSnore / low current / PdMax. Calculations: slope (120 s ring), inflow, capacity, shares, totals, overflow.

   PwrCond (what the supply step waits for):
     1  mains or the supply at the pumps lost                 (step 0 -> 1)
     2  mains back or generator ready, with supply            (step 1 -> 2)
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
zCmd[1] := Cmd1;
zCmd[2] := Cmd2;
zCmd[3] := Cmd3;
zLost[1] := Lost1;
zLost[2] := Lost2;
zLost[3] := Lost3;
zDry[1] := Dry1;
zDry[2] := Dry2;
zDry[3] := Dry3;
zKept[1] := Kept1;
zKept[2] := Kept2;
zKept[3] := Kept3;
(* power of the pumps: an output a client could overwrite between two calls (no number, 3E38): 0..10000 kW *)
FOR i := 1 TO 3 DO
    IF NOT ((zPw[i] >= 0.0) AND (zPw[i] < 10000.0)) THEN
        zPw[i] := 0.0;
    END_IF;
END_FOR;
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
zRst := OpReset;                     (* each read ONCE; cleared only if seen *)
IF zRst THEN
    OpReset := FALSE;
END_IF;
zAckIn := OpAck;                     (* not used by the station (the alarm list acknowledges): cleared when seen *)
IF zAckIn THEN
    OpAck := FALSE;
END_IF;
zPdReq := OpPdNow;
IF zPdReq THEN
    OpPdNow := FALSE;
END_IF;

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
(* code 2: frozen, change below 5 mm in 600 s although the pumped flow rose: more pumps running, or the meter
   up by more than 10 % (at least 2 l/s), both from their lowest point in the window, at least 120 s ago (a pump
   just started has not moved the level yet: found in S4, the float backup's start), and a pump still runs. A level that stands still with a steady pumped flow
   is no fault: in a storm the inflow can equal what the pumps give (found in another build of the same brief); nor
   after pumps stopped: with no inflow the level stands still (found in the start-limit test S3). Not while the
   overflow sensor is on: the weir holds the level still (found in the storm test S5) *)
IF NOT LvlBad AND NOT OvfSens THEN
    IF ABS(Lvl - zFrzRef) >= 0.005 THEN
        zFrzRef := Lvl;
        zFrzT := 0.0;
        zFrzQ0 := Flow;
        zFrzN0 := zNR;
        zFrzChg := FALSE;
    ELSE
        IF zFrzT < 1000000.0 THEN
            zFrzT := zFrzT + TS;
        END_IF;
        IF (zNR > zFrzN0) OR (FlowOk AND (Flow - zFrzQ0 > MAX(2.0, 0.1 * ABS(zFrzQ0)))) THEN
            IF NOT zFrzChg THEN
                zFrzRiseT := 0.0;
            END_IF;
            zFrzChg := TRUE;
        END_IF;
        IF zFrzChg AND (zFrzRiseT < 1000000.0) THEN
            zFrzRiseT := zFrzRiseT + TS;
        END_IF;
        IF zNR < zFrzN0 THEN            (* a rise is counted from the lowest point of the window: pumps stopped by *)
            zFrzN0 := zNR;              (* the low float and started again are a rise *)
        END_IF;
        IF Flow < zFrzQ0 THEN
            zFrzQ0 := Flow;
        END_IF;
    END_IF;
ELSE
    zFrzRef := Lvl;
    zFrzT := 0.0;
    zFrzQ0 := Flow;
    zFrzN0 := zNR;
    zFrzChg := FALSE;
END_IF;
IF (zFrzT >= 600.0) AND zFrzChg AND (zFrzRiseT >= 120.0) AND (zNR > 0) THEN   (* 120 s for the level to answer *)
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

(* ==== a dip of the voltage that no signal shows: two or more commanded pumps lose their feedback together and
   none keeps it. The pumps lose their supply for 3 s (their commands drop before the drive's feedback fault), the
   supply chain restarts them one after the other. A single pump that loses its feedback is its own fault. The pump
   started last, within 30 s before two such dips in a row, is kept out (fault 14): it pulls the supply down. Never
   more than one pump: dips of another cause must not stop the station (found in another build: a guard against
   drive faults after such dips hid the pump that caused them, 109 restarts in 6 h) ==== *)
FOR i := 1 TO 3 DO
    IF zRun[i] AND NOT zRunOld[i] THEN
        zLastP := i;
        zLastT := 0.0;
    END_IF;
    IF zRun[i] THEN
        IF zRunT[i] < 1000000.0 THEN
            zRunT[i] := zRunT[i] + TS;
        END_IF;
        IF zRunT[i] >= 120.0 THEN
            zDipRow[i] := 0;         (* a good run: the dips are no longer in a row *)
        END_IF;
    ELSE
        zRunT[i] := 0.0;
    END_IF;
END_FOR;
IF zLastT < 1000000.0 THEN
    zLastT := zLastT + TS;
END_IF;
zNLost := 0;
zNFbOn := 0;
zAnyKept := FALSE;
FOR i := 1 TO 3 DO
    IF zLost[i] THEN
        zNLost := zNLost + 1;
    ELSIF zCmd[i] AND zRun[i] THEN
        zNFbOn := zNFbOn + 1;
    END_IF;
    IF zKept[i] THEN
        zAnyKept := TRUE;
    END_IF;
END_FOR;
zDipNow := (zNLost >= 2) AND (zNFbOn = 0) AND Supply;
zDipP := 0;
IF zDipNow AND (zDipHoldT <= 0.0) THEN
    Dips := Dips + 1;
    IF Dips > 30000 THEN
        Dips := 0;
    END_IF;
    zDipAlmT := 600.0;
    IF (zLastP >= 1) AND (zLastP <= 3) AND (zLastT <= 30.0) THEN
        FOR i := 1 TO 3 DO
            IF i <> zLastP THEN
                zDipRow[i] := 0;
            END_IF;
        END_FOR;
        zDipRow[zLastP] := zDipRow[zLastP] + 1;
        IF (zDipRow[zLastP] >= 2) AND NOT zAnyKept THEN
            zDipP := zLastP;
            zDipRow[zLastP] := 0;
        END_IF;
    END_IF;
END_IF;
IF zDipNow THEN
    zDipHoldT := 3.0;
ELSIF zDipHoldT > 0.0 THEN
    zDipHoldT := zDipHoldT - TS;
END_IF;
IF zDipAlmT > 0.0 THEN
    zDipAlmT := zDipAlmT - TS;
END_IF;
zSup := Supply AND (zDipHoldT <= 0.0);
SupOk := zSup;
DipOut1 := zDipP = 1;
DipOut2 := zDipP = 2;
DipOut3 := zDipP = 3;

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
    IF (NOT Mains) OR (NOT zSup) THEN
        zPwrNext := 1;               (* also the supply at the pumps alone (mains signal on): the same stop and restart *)
    END_IF;
1:  PwrCond := 2;                    (* no supply *)
    IF Mains AND zSup THEN
        zSrcGen := FALSE;
        zPwrNext := 2;
    ELSIF GenReady AND zSup THEN
        zSrcGen := TRUE;
        zPwrNext := 2;
    END_IF;
2:  PwrCond := 3;                    (* supply stabilising *)
    IF zSrcGen AND Mains THEN
        zSrcGen := FALSE;            (* mains back while waiting on the generator: stabilise on mains *)
        PwrTime := 0.0;
    ELSIF NOT zSup THEN
        PwrTime := 0.0;              (* the 2 s transfer gap or a supply that comes and goes: count again *)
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
    ELSIF (zSrcGen AND NOT GenReady) OR ((NOT zSrcGen) AND (NOT Mains)) OR (NOT zSup) THEN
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
    ELSIF (NOT GenReady) OR (NOT zSup) THEN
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
zNLvl := zN;
(* a pump holds a place of the supply when it is commanded (Man, the minimum run after the station let it go, a
   cleaning) or turns with current (a welded contactor); a running feedback without current holds none. Those the
   station does not want count against what the supply allows (found in other builds: three pumps on a generator
   for one; a pump in its minimum run beside a new duty pump; a hanging feedback that kept the only place on the
   generator: no pump, 199 m3 over the weir in 3 h) *)
zNOth := 0;
FOR i := 1 TO 3 DO
    zPl[i] := zCmd[i] OR (zRun[i] AND (zCurR[i] >= 10.0));
    IF zPl[i] AND NOT zOn[i] THEN
        zNOth := zNOth + 1;
    END_IF;
END_FOR;
zNAllowA := NAllow - zNOth;
IF zNAllowA < 0 THEN
    zNAllowA := 0;
END_IF;
IF zN > zNAllowA THEN
    zN := zNAllowA;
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
(* a pump in Auto that still runs (its minimum run) is wanted again before another one starts; its place moves
   from "others" to the station's own *)
FOR i := 1 TO 3 DO
    IF (zCnt < zNLvl) AND (NOT zOn[i]) AND zAv[i] AND (NOT zBusy[i]) AND zPl[i] THEN
        zOn[i] := TRUE;
        zSeqN := zSeqN + 1;
        zSeq[i] := zSeqN;
        zCnt := zCnt + 1;
        zNOth := zNOth - 1;
        zStagT := 0.0;
    END_IF;
END_FOR;
zNAllowA := NAllow - zNOth;
IF zNAllowA < 0 THEN
    zNAllowA := 0;
END_IF;
NWant := MIN(zNLvl, zNAllowA);
IF zCnt > NWant THEN
    (* release the newest first: at once without supply or at the low float, else StagOff apart *)
    zDone := FALSE;
    WHILE (zCnt > NWant) AND NOT zDone DO
        IF (NOT LoFloat) OR (zCnt > zNAllowA) OR (zStagT >= StagOff - 0.001) THEN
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
            IF LoFloat AND (zCnt <= zNAllowA) THEN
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
(* a start by hand only while the supply allows one more pump; a pump the station wants may start *)
zNPl := 0;
Spare := FALSE;
FOR i := 1 TO 3 DO
    IF zOn[i] OR zPl[i] THEN
        zNPl := zNPl + 1;
    END_IF;
    IF zAv[i] AND zRdy[i] AND NOT (zOn[i] OR zPl[i] OR zRun[i]) THEN
        Spare := TRUE;
    END_IF;
END_FOR;
StartOk1 := zOn[1] OR zPl[1] OR (zNPl < NAllow);
StartOk2 := zOn[2] OR zPl[2] OR (zNPl < NAllow);
StartOk3 := zOn[3] OR zPl[3] OR (zNPl < NAllow);
Force1 := zOn[1] AND zFrc;
Force2 := zOn[2] AND zFrc;
Force3 := zOn[3] AND zFrc;
Lead := zrLead;

(* ==== speed and PID tracking ==== *)
zVsdRun := FALSE;
zVsdStart := FALSE;
zLowSpd := FALSE;
(* a pump runs that the level control does not set: the fixed-speed pump, or any pump not in Auto. A VSD pump at a
   lower speed beside it has too little head and gives no flow (found in another build: false dry run) *)
zFixRun := FALSE;
FOR i := 1 TO 3 DO
    IF zRun[i] AND ((NOT zVsd[i]) OR NOT (zAv[i] OR zBusy[i])) THEN
        zFixRun := TRUE;
    END_IF;
END_FOR;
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
ELSIF Storm OR BkAct OR LtFault OR (PdStep = 1) OR (PdStep = 2) OR zFixRun THEN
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
ELSIF PhaseTime < 1000000.0 THEN         (* an upper stop: a REAL sum stands still from 2.1E6 s at 0.1 s *)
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

(* -- flow meter check: its own status, or it reads less than the falling well shows. With the pumps running the
   meter (mean over the 120 s window) is the inflow plus A x the fall, so it cannot be below A x the fall. Only
   while the well falls by at least 5 l/s worth and the level is well below the weir (the weir also lowers the
   well). A meter stuck at 0 while the well does not fall (inflow near what the pumps give) is not found: its
   status must be wired. Latched until the meter agrees with a falling well for 120 s (or its status is back and
   nothing was implausible). Found in another build: a meter at 0 had healthy pumps cleaned and locked -- *)
zFmQ := -Area * Slope * 1000.0;
IF SlopeOk AND (zNR > 0) AND (zFmQ >= 5.0) AND (Lvl < LWeir - 0.10) AND NOT OvfSens THEN
    IF zFMean < 0.5 * zFmQ - 2.0 THEN
        zFmT := zFmT + TS;
        zFmGoodT := 0.0;
    ELSE
        zFmT := 0.0;
        IF zFMean >= 0.8 * zFmQ THEN
            zFmGoodT := zFmGoodT + TS;
        END_IF;
    END_IF;
ELSE
    zFmT := 0.0;
END_IF;
IF zFmT >= 60.0 THEN
    zFmLat := TRUE;
END_IF;
IF (zFmLat AND (zFmGoodT >= 120.0)) OR zRst THEN    (* or the operator's reset, after a repair of the meter *)
    zFmLat := FALSE;
    zFmT := 0.0;
END_IF;
IF zFmGoodT > 1000000.0 THEN
    zFmGoodT := 1000000.0;
END_IF;
(* meter at 0 against the pressure of the rising main: the pressure above the outlet height is friction, so it
   gives a flow (Kmain); a half shut main raises the pressure, so the running pumps' curves at their speed and that
   head are the upper limit (a shut main: no flow expected). 30 s of a meter below 1 l/s against 5 l/s or more
   latches the meter fault as the falling-well check does (found in another build: a meter stuck at 0 with a good
   status was not found while the inflow is near one pump's capacity, the well then does not fall) *)
zFpH := Press / 9.81 - (ZOut - ZGauge);
zFpQm := 0.0;
IF (zFpH > 0.0) AND (Kmain > 0.000001) THEN
    zFpQm := SQRT(zFpH / Kmain);
END_IF;
zFpHp := Press / 9.81 + ZGauge - Lvl;
zFpQc := 0.0;
FOR i := 1 TO 3 DO
    IF zRun[i] AND (Apc > 0.000001) THEN
        zX := H0 * (zSpd[i] / 100.0) * (zSpd[i] / 100.0) - zFpHp;
        IF zX > 0.0 THEN
            zFpQc := zFpQc + SQRT(zX / Apc);
        END_IF;
    END_IF;
END_FOR;
zFpQ := MIN(zFpQm, zFpQc);
IF LvlBad OR LtFault THEN                       (* the pump curves need the level: with a bad or frozen level the *)
    zFpQ := 0.0;                                (* pressure blames nothing (found in another build) *)
END_IF;
IF (zNR > 0) AND (zFpQ >= 5.0) AND (Flow < 1.0) AND NOT LvlBad THEN
    IF zFpT < 1000000.0 THEN
        zFpT := zFpT + TS;
    END_IF;
ELSE
    zFpT := 0.0;
END_IF;
IF zFpT >= 30.0 THEN
    zFmLat := TRUE;
END_IF;
IF zFmLat AND (zFpQ >= 5.0) AND (Flow >= 0.5 * zFpQ) AND (zFmGoodT < 1000000.0) THEN
    zFmGoodT := zFmGoodT + TS;                  (* the meter agrees with the pressure again *)
END_IF;
(* a meter at zero for 5 s while the pressure and the pump curves expect 5 l/s or more is not trusted at once (no
   blockage search, no capacity), before the 30 s above latch it: a pump with a rag still gives some flow (about
   12 l/s in the model). Not "a pump at full speed": a shut main gives 0 l/s at full speed (found in F17) *)
IF (zFpQ >= 5.0) AND (Flow < 1.0) THEN
    IF zFmZT < 1000000.0 THEN
        zFmZT := zFmZT + TS;
    END_IF;
ELSE
    zFmZT := 0.0;
END_IF;
FlowOk := FlowSt AND NOT zFmLat AND (zFmZT < 5.0);
IF SlopeOk THEN
    QInEst := zFMean + Area * Slope * 1000.0;    (* meter (mean over the same window) + A x dL/dt *)
ELSE
    Slope := 0.0;
    QInEst := Flow;
END_IF;

(* -- capacity from the flow meter: a start with no other pump running, the mean of the meter 15..60 s after it
   at 100 % speed. Not from the level: at a station downstream the inflow is the pumped flow of the station above,
   which switches while it is measured (found in another build: Station 3 at 28 to 58 %, alarm). Needs a trusted
   meter; 120 s with all pumps off before the start, as before -- *)
FOR i := 1 TO 3 DO
    IF zRun[i] AND NOT zRunOld[i] THEN
        IF (zNR = 1) AND (zOffT >= 120.0) AND FlowOk AND NOT zBusy[i] THEN
            CapP := i;
            zCapT := 0.0;
            zCapQ0 := QInEst;
            zCapN := 0.0;
            zCapF := 0.0;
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
    IF (NOT zRun[CapP]) OR zBusy[CapP] OR (zNR > 1) OR NOT FlowOk THEN
        CapP := 0;
    ELSIF zCapT >= 15.0 - 0.001 THEN
        IF zSpd[CapP] < 99.0 THEN
            CapP := 0;
        ELSE
            zCapN := zCapN + 1.0;
            zCapF := zCapF + Flow;
            IF zCapT >= 60.0 - 0.001 THEN
                IF zCapN >= 5.0 THEN
                    CapVal := zCapF / zCapN;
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
fbM3(Flow := Flow, TimeBase := 1000.0, ResetIn := DayPulse, PulseQty := 0.0, TS := TS, OpReset := zTR1, OpAck := zTA1,
    Run := TRUE, FlowBad := FALSE, Sim := FALSE, SimFlow := 0.0, Cutoff := 0.0, BadMode := 0, SubstVal := 0.0, Preset := 0.0,
       RollOver := 1000000, Unit := 'm3');  (* every pin in every call *)
fbKwh(Flow := zPwSum, TimeBase := 3600.0, ResetIn := DayPulse, PulseQty := 0.0, TS := TS, OpReset := zTR2, OpAck := zTA2,
    Run := TRUE, FlowBad := FALSE, Sim := FALSE, SimFlow := 0.0, Cutoff := 0.0, BadMode := 0, SubstVal := 0.0, Preset := 0.0,
       RollOver := 1000000, Unit := 'kWh');  (* every pin in every call *)
fbIn(Flow := QInEst, TimeBase := 1000.0, ResetIn := DayPulse, PulseQty := 0.0, TS := TS, OpReset := zTR3, OpAck := zTA3,
    Run := TRUE, FlowBad := FALSE, Sim := FALSE, SimFlow := 0.0, Cutoff := 0.0, BadMode := 0, SubstVal := 0.0, Preset := 0.0,
       RollOver := 1000000, Unit := 'm3');  (* every pin in every call *)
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
   integral of 1.84 x WeirB x h^1.5 m3/s, h = Lvl - LWeir; with a transmitter fault duration only, flagged. The
   running event lives in retained variables: a warm start in the middle of it goes on with it (found in another
   build: the event was lost in a restart) ==== *)
IF OvfSens THEN
    IF zrOvOnT < 1000000.0 THEN
        zrOvOnT := zrOvOnT + TS;
    END_IF;
    zrOvOffT := 0.0;
ELSE
    IF zrOvOffT < 1000000.0 THEN
        zrOvOffT := zrOvOffT + TS;
    END_IF;
    zrOvOnT := 0.0;
END_IF;
IF OvfSens AND NOT zOvOld AND NOT zrOvf THEN       (* a new candidate event *)
    zrOvSt := Clk;
    zrOvDayR := DayNo;
    zrOvfDur := 0.0;
    zrOvfVol := 0.0;
    zrOvfFlag := FALSE;
END_IF;
IF zOvOld AND NOT OvfSens THEN                   (* the sensor's last fall is the end *)
    zrOvEn := Clk;
    zrOvEnDur := zrOvfDur;
END_IF;
zOvOld := OvfSens;
zOvTrack := OvfSens OR zrOvf;
IF zOvTrack THEN
    IF zrOvfDur < 1000000.0 THEN
        zrOvfDur := zrOvfDur + TS;    (* an upper stop, as every age here *)
    END_IF;
    IF LtFault THEN
        zrOvfFlag := TRUE;
    ELSIF Lvl > LWeir THEN
        zH := Lvl - LWeir;
        zrOvfVol := zrOvfVol + 1.84 * WeirB * zH * SQRT(zH) * TS;
    END_IF;
END_IF;
IF (NOT zrOvf) AND (zrOvOnT >= 10.0 + TS - 0.001) THEN
    zrOvf := TRUE;
END_IF;
IF zrOvf AND (zrOvOffT >= 60.0 + TS - 0.001) THEN   (* end: log it, newest first *)
    zrOvf := FALSE;
    FOR k := 1 TO 2 DO
        i := 4 - k;
        zrOvDay[i] := zrOvDay[i - 1];
        zrOvStart[i] := zrOvStart[i - 1];
        zrOvEnd[i] := zrOvEnd[i - 1];
        zrOvDur[i] := zrOvDur[i - 1];
        zrOvVol[i] := zrOvVol[i - 1];
        zrOvFlag[i] := zrOvFlag[i - 1];
    END_FOR;
    zrOvDay[1] := zrOvDayR;
    zrOvStart[1] := zrOvSt;
    zrOvEnd[1] := zrOvEn;
    zrOvDur[1] := zrOvEnDur;
    IF zrOvfFlag THEN
        zrOvVol[1] := 0.0;
    ELSE
        zrOvVol[1] := zrOvfVol;
    END_IF;
    zrOvFlag[1] := zrOvfFlag;
    zrOvN := zrOvN + 1;
END_IF;
Ovf := zrOvf;
OvfDur := zrOvfDur;
OvfVol := zrOvfVol;
OvfFlag := zrOvfFlag;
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

(* ==== end of the float backup and the low float: the backup ends at the snore level while the transmitter is good,
   and at the first dry-run stop (the low float did not drop: the others are kept for the next filling). Found in
   another build: a low float that never makes ran every pump dry in turn, all locked, the well overflowed ==== *)
zDryNew := FALSE;
FOR i := 1 TO 3 DO
    IF zDry[i] AND NOT zDryOld[i] THEN
        zDryNew := TRUE;
    END_IF;
    zDryOld[i] := zDry[i];
END_FOR;
BkRel := BkAct AND (((NOT LtFault) AND (Lvl <= LSnore)) OR zDryNew);
IF zDryNew AND LoFloat AND BkAct THEN
    zLoFl := TRUE;                   (* ran dry with the low float lifted *)
END_IF;
IF LoFloat AND (NOT LvlBad) AND (NOT LtFault) AND (Lvl < LSnore - 0.10) THEN
    IF zLoLowT < 1000000.0 THEN
        zLoLowT := zLoLowT + TS;
    END_IF;
ELSE
    zLoLowT := 0.0;
END_IF;
IF zLoLowT >= 10.0 THEN
    zLoFl := TRUE;                   (* lifted below its own height *)
END_IF;
IF zRst OR (zLoFlOld AND NOT LoFloat) THEN
    zLoFl := FALSE;                  (* the float dropped: it works *)
END_IF;
zLoFlOld := LoFloat;
AlmLoFl := zLoFl;
(* low float down 30 min while the transmitter is out: a broken wire (the well fills in that time), no pump can run *)
IF (NOT LoFloat) AND LtFault THEN
    IF zLoDnT < 1000000.0 THEN
        zLoDnT := zLoDnT + TS;
    END_IF;
ELSE
    zLoDnT := 0.0;
END_IF;

(* ==== alarms: on-delay inside, drop when the cause is gone (acknowledged in the alarm list) ==== *)
AlmOvf := zrOvOnT >= 10.0 + TS - 0.001;
AlmHiFloat := HiFloat;
(* no pump can run: none available, or the low float holds every pump off although the transmitter (healthy)
   reads above the stop level or the high float is lifted: a broken float wire or a transmitter frozen high --
   either way nothing pumps, a call-out (found in another build: a broken low float wire stopped every pump
   without a call-out) *)
zLoBlk := (NOT LoFloat) AND (((NOT LvlBad) AND (Lvl > LStop + 0.05)) OR HiFloat OR (zLoDnT >= 1800.0));
IF (zNAv = 0) OR zLoBlk THEN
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
AlmFm := (NOT FlowSt) OR zFmLat;               (* the meter's status, or a check latched it (30 s against the
                                                pressure, 60 s against the falling well); the 5 s rule only stops trusting it *)
IF Mains AND NOT Supply THEN         (* mains signal on, the pumps without supply *)
    IF zPsT < 1000000.0 THEN
        zPsT := zPsT + TS;
    END_IF;
ELSE
    zPsT := 0.0;
END_IF;
AlmPSup := (zPsT >= 10.0 + TS - 0.001) OR (zDipAlmT > 0.0);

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
