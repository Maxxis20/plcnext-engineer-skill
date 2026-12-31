(* FB_PUMP: one pump unit of the wastewater pumping station (the pump unit of the written task, see the README).
   1. Vsd selects the drive: LibMotorVsd or LibMotor. Only that one is called (every call); outputs come from it.
   2. Operator mode / start / stop / reset / ack / speed go to the drive. In Auto the drive's AutoCmd is the
      station's Req, gated by the protections, held for MinRun after a start, taken over by the anti-ragging chain.
   3. Thermal trip (OvlOk FALSE) = drive fault 4, stop at once; auto reset ThAutoRst after OvlOk is back; the 3rd
      trip inside ThWin = lockout ThLock (code 10, operator reset). Seal leak: warning only.
   4. Dry run: current below 50 % of the EXPECTED current (baseline x (speed / 100)^3; a fixed baseline would trip
      a healthy pump at n_min, where it draws about 56 %: correction to the task) for 10 s at speed >= SpdMinCtl,
      or the low float while a run is requested: stop, retry after DryRetry; 3rd in a row = fault 11.
   5. Start limit MaxStarts per StartWin (inside the drive), minimum run MinRun, minimum rest MinRest. Force (well
      beats motor) and the chain pass MaxStarts 0 to the drive and skip the rest.
   6. Anti-ragging: flow < 50 % of baseline for 30 s at speed >= 95 % with current >= 80 % of the baseline current:
      stop, rest 15 s, reverse 10 s at 30 % (VSD), 100 % for 60 s; fixed pump: stop, 15 s, restart. A blockage
      found with 3 cycles inside 1800 s = Blocked (code 12, lockout, operator reset); the station takes the next.
   7. Rev: TRUE from the start of the reverse step until the speed is down again; it changes only at <= 5 % speed.
   8. Capacity: CapStb puts CapVal in a ring of 10; baseline = median of the first 10 (and of the current then).
   9. Times count TS (model s per call, 0.1..1.0) from the call after the edge; histories are ages advanced by TS.
  10. Retained: latches, counters, histories, ring and baseline (VAR RETAIN); outputs are rebuilt from them.

   Anti-ragging chain: steps and the transition each waits for (SeqCond; the page shows the text):
     step 0 idle         SeqCond 0  not armed: not running in Auto
                         SeqCond 1  blockage: flow < 50 % of baseline for 30 s at speed >= 95 %, current >= 80 %
     step 1 stop         SeqCond 2  drive stopped: run feedback off and speed <= 5 %
     step 2 rest         SeqCond 3  rest 15 s over (VSD -> step 3, fixed pump -> step 4)
     step 3 reverse      SeqCond 4  reverse run 10 s at 30 % over
     step 5 stop (rev.)  SeqCond 5  drive stopped after reverse: run feedback off and speed <= 5 %
     step 4 flush        SeqCond 6  run 60 s at 100 % over (-> step 0, normal running)
   Any step -> 0 (abort): not Auto, Req off, no supply, a fault, a dry-run stop, a lockout. An abort to Man or Off
   stops the drive (it would keep the reverse run by hand). Steps 1 and 5 wait at most 30 s for standstill, then
   fault 13 (locked, operator reset). No blockage search while the station does not trust the meter (FlowOk).
   StartOk from the station is a start permissive in every mode: the supply allows this pump.
   Drive / starter ready (DrvOk): not ready stops the pump at once without a latch (a process interlock); with the
   supply on for 30 s it is passed over (NotReady, not Avail) and becomes fault 5 after 15 s, or at the third time in
   30 min. Drives that lose "ready" with the voltage and come back some seconds after it are no fault (found in
   another build: all pumps in fault after an outage). DipOut from the station latches fault 14 (kept out, operator
   reset). Little current at the high float is no dry run (a shut main); with a Spare pump the pump gives its place
   (a lost impeller) without counting a dry-run stop. *)

(* ==== first call after a program start ==== *)
IF NOT zFirst THEN
    IF NOT zrInit THEN
        FOR zI := 1 TO 32 DO
            zrSA[zI] := 1000000.0;
        END_FOR;
        FOR zI := 1 TO 8 DO
            zrTA[zI] := 1000000.0;
            zrRA[zI] := 1000000.0;
        END_FOR;
        FOR zI := 1 TO 10 DO
            zrCR[zI] := 0.0;
            zrIR[zI] := 0.0;
        END_FOR;
        zrCapN := 0;
        zrCapBase := 0.0;
        zrIBase := 0.0;
        zrCapB2 := 0.0;
        zrCapB3 := 0.0;
        zrIB2 := 0.0;
        zrIB3 := 0.0;
        zrThLock := FALSE;
        zrBlocked := FALSE;
        zrDryFlt := FALSE;
        zrDryCnt := 0;
        zrRdyFlt := FALSE;
        zrDipFlt := FALSE;
        zrRagTot := 0;
        zrStartsDay := 0;
        zrInit := TRUE;
    END_IF;
    zOvlOld := OvlOk;               (* a protection already open at the start is no new trip (the drive kept its fault) *)
    zFbOld := RunFb;
    zDayOld := DayPulse;
    zRestT := MinRest;              (* comes up rested *)
    zStep := 0;
    FOR zI := 1 TO 3 DO
        zRdyA[zI] := 1000000.0;
    END_FOR;
    zFirst := TRUE;
END_IF;

(* ---- operator pulses of this call (start / stop / ack / speed go to the drive below). Each button and the mode
   is read ONCE, here; a button is cleared only if it was seen, so a press a client writes inside the call stays
   for the next one (OPC UA writes land inside a call: ../devlib/midtest.py) ---- *)
ziOpMode := OpMode;
ziOpStart := OpStart;
ziOpStop := OpStop;
ziOpAck := OpAck;
ziOpReset := OpReset;
ziOpCapRst := OpCapRst;
zRstOp := ziOpReset;
IF ziOpReset THEN
    OpReset := FALSE;
END_IF;
zCapRst := ziOpCapRst AND (ziOpMode = 0);
IF ziOpCapRst THEN
    OpCapRst := FALSE;               (* taken in Off, dropped in any other mode: seen either way *)
END_IF;

(* ---- ages of the histories ---- *)
FOR zI := 1 TO 32 DO
    IF zrSA[zI] < 1000000.0 THEN
        zrSA[zI] := zrSA[zI] + TS;
    END_IF;
END_FOR;
FOR zI := 1 TO 8 DO
    IF zrTA[zI] < 1000000.0 THEN
        zrTA[zI] := zrTA[zI] + TS;
    END_IF;
    IF zrRA[zI] < 1000000.0 THEN
        zrRA[zI] := zrRA[zI] + TS;
    END_IF;
END_FOR;
FOR zI := 1 TO 3 DO
    IF zRdyA[zI] < 1000000.0 THEN
        zRdyA[zI] := zRdyA[zI] + TS;
    END_IF;
END_FOR;

(* ---- the capacity memories, checked in every call (they are retained and a client may write them). A baseline
   is good when it is a number above 0 and below 1E6 (strict: on PLCnext a NaN makes >= and <= TRUE); two of the
   three copies that are good and agree win and are written back into all three. Learned = the capacity baseline is
   good. Learned: the count is 10 at least (the ring is full). Not learned: a count of 10 or more, or one below 0,
   starts the learning again at 0 (the baseline is made at the 10th measurement and nowhere else). A ring value that
   is no number takes the baseline when learned (stated: that one measurement is lost), else the learning starts
   again. Before: one write of 0 made CapWarn / CapAlm dead for good, a NaN too; a count written past 10 before the
   baseline, or to -32768, likewise (capcheck.py) ---- *)
zCapOk := FALSE;
IF (zrCapBase > 0.0) AND (zrCapBase < 1000000.0) AND ((zrCapBase = zrCapB2) OR (zrCapBase = zrCapB3)) THEN
    zCapOk := TRUE;
ELSIF (zrCapB2 > 0.0) AND (zrCapB2 < 1000000.0) AND (zrCapB2 = zrCapB3) THEN
    zrCapBase := zrCapB2;
    zCapOk := TRUE;
END_IF;
IF zCapOk THEN
    zrCapB2 := zrCapBase;
    zrCapB3 := zrCapBase;
ELSE
    zrCapBase := 0.0;
    zrCapB2 := 0.0;
    zrCapB3 := 0.0;
END_IF;
IF (zrIBase > 0.0) AND (zrIBase < 1000000.0) AND ((zrIBase = zrIB2) OR (zrIBase = zrIB3)) THEN
    zrIB2 := zrIBase;
    zrIB3 := zrIBase;
ELSIF (zrIB2 > 0.0) AND (zrIB2 < 1000000.0) AND (zrIB2 = zrIB3) THEN
    zrIBase := zrIB2;
ELSE
    zrIBase := 0.0;                  (* no current baseline: the nominal current is used (INom) *)
    zrIB2 := 0.0;
    zrIB3 := 0.0;
END_IF;
IF zCapOk THEN
    IF (zrCapN < 10) OR (zrCapN > 10000) THEN
        zrCapN := 10;
    END_IF;
ELSIF (zrCapN < 0) OR (zrCapN >= 10) THEN
    zrCapN := 0;
END_IF;
FOR zI := 1 TO 10 DO
    IF NOT ((zrCR[zI] > -0.000001) AND (zrCR[zI] < 1000000.0)) THEN
        IF zCapOk THEN
            zrCR[zI] := zrCapBase;
        ELSE
            zrCR[zI] := 0.0;
            zrCapN := 0;
        END_IF;
    END_IF;
    IF NOT ((zrIR[zI] > -0.000001) AND (zrIR[zI] < 1000000.0)) THEN
        zrIR[zI] := 0.0;
    END_IF;
END_FOR;

(* ---- what the unit works with: speed, baselines, expected current, power ---- *)
IF Vsd THEN
    zSpd := ABS(SpdFb);
ELSIF RunFb THEN
    zSpd := 100.0;
ELSE
    zSpd := 0.0;
END_IF;
IF (zrCapN >= 10) AND (zrCapBase > 0.0) THEN
    zQBase := zrCapBase;
ELSE
    zQBase := QNom;
END_IF;
IF (zrCapN >= 10) AND (zrIBase > 0.0) THEN
    zIBase := zrIBase;
ELSE
    zIBase := INom;
END_IF;
zR := zSpd / 100.0;
zIExp := zIBase * zR * zR * zR;
IF RunFb AND (zIExp > 0.01) THEN
    zCurRel := Cur / zIExp * 100.0;
ELSE
    zCurRel := 0.0;
END_IF;
IF PwrDrv >= 0.0 THEN
    zPwr := PwrDrv;
ELSE
    zPwr := 1.7320508 * 400.0 * Cur * 0.85 / 1000.0;
END_IF;
IF zPwr < 0.0 THEN
    zPwr := 0.0;
END_IF;

(* ==================== 1. protections (drive state of the last call) ==================== *)

(* ---- drive / starter ready: counted only once the supply has been on for 30 s ---- *)
IF Supply THEN
    IF zSupT < 1000.0 THEN
        zSupT := zSupT + TS;
    END_IF;
ELSE
    zSupT := 0.0;
END_IF;
zNRdy := (NOT DrvOk) AND (zSupT >= 30.0 - 0.001);
IF zNRdy AND NOT zNRdyOld THEN
    FOR zI := 1 TO 2 DO
        zRdyA[4 - zI] := zRdyA[3 - zI];
    END_FOR;
    zRdyA[1] := 0.0;
END_IF;
zNRdyOld := zNRdy;
IF zNRdy THEN
    IF zRdyT < 1000.0 THEN
        zRdyT := zRdyT + TS;
    END_IF;
ELSE
    zRdyT := 0.0;
END_IF;
zRdyN := 0;
FOR zI := 1 TO 3 DO
    IF zRdyA[zI] < 1800.0 THEN
        zRdyN := zRdyN + 1;
    END_IF;
END_FOR;
IF (zRdyT >= 15.0 - 0.001) OR (zNRdy AND (zRdyN >= 3)) THEN
    zrRdyFlt := TRUE;
END_IF;
IF zRstOp AND DrvOk THEN
    zrRdyFlt := FALSE;
    FOR zI := 1 TO 3 DO
        zRdyA[zI] := 1000000.0;
    END_FOR;
END_IF;
(* ---- kept out by the station (it pulled the supply down at its starts) ---- *)
IF DipOut THEN
    zrDipFlt := TRUE;
END_IF;
IF zRstOp THEN
    zrDipFlt := FALSE;
END_IF;

(* ---- thermal: count the trip, lockout at the 3rd inside ThWin, auto reset ThAutoRst after the input is back ---- *)
zTripNew := (NOT OvlOk) AND zOvlOld;
zOvlOld := OvlOk;
IF zTripNew THEN
    FOR zI := 1 TO 7 DO
        zrTA[9 - zI] := zrTA[8 - zI];
    END_FOR;
    zrTA[1] := 0.0;
END_IF;
IF zRstOp AND zrThLock AND OvlOk THEN
    zrThLock := FALSE;              (* the operator has seen the motor: the trip history starts again *)
    FOR zI := 1 TO 8 DO
        zrTA[zI] := 1000000.0;
    END_FOR;
END_IF;
zThN := 0;
FOR zI := 1 TO 8 DO
    IF zrTA[zI] < ThWin THEN
        zThN := zThN + 1;
    END_IF;
END_FOR;
IF zTripNew AND (zThN >= 3) THEN
    zrThLock := TRUE;
END_IF;
zAutoRst := FALSE;
zThWaitOn := zDrvFlt AND (zDrvCode = 4) AND NOT zrThLock;
IF zThWaitOn AND OvlOk THEN
    IF zThT >= ThAutoRst - 0.001 THEN
        zAutoRst := TRUE;           (* rising edge on the drive's ResetIn; the drive clears code 4 *)
    END_IF;
    zThT := zThT + TS;
ELSE
    zThT := 0.0;
END_IF;
IF zThWaitOn THEN
    ThWait := ThAutoRst - zThT;
    IF ThWait < 0.0 THEN
        ThWait := 0.0;
    END_IF;
ELSE
    ThWait := 0.0;
END_IF;

(* ---- dry run: low current for 10 s at speed, or the low float with a run requested ---- *)
zDryEv := FALSE;
zDryCur := RunFb AND (zSpd >= SpdMinCtl) AND (zCurRel < 50.0) AND (zStep <> 3) AND (zStep <> 5) AND NOT HiFloat;
(* little current at the high float: a shut main (no dry run, run on) or a lost impeller: with a spare pump this one
   gives its place for DryRetry s, not counted (found in another build: the only place on the generator kept) *)
zYieldC := RunFb AND (zDrvMode = 2) AND (zSpd >= SpdMinCtl) AND (zCurRel < 50.0) AND (zStep = 0) AND HiFloat
           AND Spare;
IF zYieldC THEN
    IF zYieldT >= 10.0 - 0.001 THEN
        zYield := TRUE;
        zYieldWT := 0.0;
    END_IF;
    zYieldT := zYieldT + TS;
ELSE
    zYieldT := 0.0;
END_IF;
IF zYield THEN
    IF (zYieldWT >= DryRetry - 0.001) OR zRstOp THEN
        zYield := FALSE;
    ELSE
        zYieldWT := zYieldWT + TS;
    END_IF;
END_IF;
IF zDryCur THEN
    IF zDryCT >= 10.0 - 0.001 THEN
        zDryEv := TRUE;
    END_IF;
    zDryCT := zDryCT + TS;
ELSE
    zDryCT := 0.0;
END_IF;
IF (NOT LoFloat) AND (((zDrvMode = 2) AND Req) OR ((zDrvMode = 1) AND zDrvCmd)) THEN
    zDryEv := TRUE;
END_IF;
IF zRstOp THEN
    zrDryFlt := FALSE;
    zrDryCnt := 0;
    zDryWait := FALSE;
    zDryWT := 0.0;
END_IF;
IF zDryEv AND NOT zDryWait AND NOT zrDryFlt THEN
    zrDryCnt := zrDryCnt + 1;
    zDryCT := 0.0;
    IF zrDryCnt >= 3 THEN
        zrDryFlt := TRUE;
    ELSE
        zDryWait := TRUE;
        zDryWT := 0.0;
    END_IF;
END_IF;
IF zDryWait THEN
    IF zDryWT >= DryRetry - 0.001 THEN
        zDryWait := FALSE;
        zDryWT := 0.0;
    ELSE
        zDryWT := zDryWT + TS;
    END_IF;
END_IF;
IF zDryWait THEN
    DryWait := DryRetry - zDryWT;
ELSE
    DryWait := 0.0;
END_IF;

(* ---- anti-ragging: detection (chain idle), cycles in the last 1800 s; operator reset of Blocked ---- *)
IF zRstOp THEN
    zrSeqFlt := FALSE;
END_IF;
IF zRstOp AND zrBlocked THEN
    zrBlocked := FALSE;             (* pump cleaned: the cycle history starts again *)
    FOR zI := 1 TO 8 DO
        zrRA[zI] := 1000000.0;
    END_FOR;
END_IF;
zRagN := 0;
FOR zI := 1 TO 8 DO
    IF zrRA[zI] < 1800.0 THEN
        zRagN := zRagN + 1;
    END_IF;
END_FOR;
zRagDet := FALSE;
zRagCond := (zStep = 0) AND (zDrvMode = 2) AND RunFb AND (zSpd >= 95.0) AND (zQBase > 0.0)
            AND (QShare < 0.5 * zQBase) AND (Cur >= 0.8 * zIBase) AND FlowOk;   (* no search without a trusted meter *)
IF zRagCond THEN
    IF zRagT >= 30.0 - 0.001 THEN
        zRagDet := TRUE;
        zRagT := 0.0;
    ELSE
        zRagT := zRagT + TS;
    END_IF;
ELSE
    zRagT := 0.0;
END_IF;

(* ---- what holds the pump off; minimum run ---- *)
zProtOk := NOT zrThLock AND NOT zrBlocked AND NOT zrDryFlt AND NOT zDryWait AND LoFloat AND NOT zDrvFlt
           AND NOT zDrvTrip AND NOT zrSeqFlt AND NOT zrRdyFlt AND NOT zrDipFlt AND NOT zYield AND NOT zNRdy;
zMinHold := zDrvCmd AND (zRunT < MinRun - 0.001) AND NOT NoMinRun;   (* a pump-down ends at the snore level, not after MinRun *)

(* ==================== 2. anti-ragging chain (moves only the step) ==================== *)
IF zStep <> 0 THEN
    zSeqT := zSeqT + TS;           (* time in the step: 0 in the call of the transition, then + TS per call *)
END_IF;
(* a stop step that does not end: the drive did not report standstill in 30 s (speed feedback hangs?). The
   cleaning is given up and the pump locked, fault 13 (found in another build: a cleaning that never ended) *)
zSeqStuck := ((zStep = 1) OR (zStep = 5)) AND (zSeqT >= 30.0 - 0.001);
IF zSeqStuck THEN
    zrSeqFlt := TRUE;
    zProtOk := FALSE;
END_IF;
zAbort := (zStep <> 0) AND ((zDrvMode <> 2) OR (NOT Req) OR (NOT Supply) OR (NOT zProtOk));
zAbStep := 0;
IF zAbort THEN
    zAbStep := zStep;
    zStep := 0;
ELSIF zStep = 0 THEN
    IF zRagDet AND Req AND Supply AND zProtOk THEN
        IF zRagN >= 3 THEN
            zrBlocked := TRUE;      (* 3 cycles inside 30 min did not clear it *)
        ELSE
            FOR zI := 1 TO 7 DO
                zrRA[9 - zI] := zrRA[8 - zI];
            END_FOR;
            zrRA[1] := 0.0;
            zRagN := zRagN + 1;
            zrRagTot := zrRagTot + 1;
            zStep := 1;
        END_IF;
    END_IF;
ELSIF zStep = 1 THEN
    IF (NOT RunFb) AND (zSpd <= 5.0) THEN
        zStep := 2;
    END_IF;
ELSIF zStep = 2 THEN
    IF zSeqT >= 15.0 - 0.001 THEN
        IF Vsd THEN
            zStep := 3;
        ELSE
            zStep := 4;             (* fixed pump: no reverse, restart *)
        END_IF;
    END_IF;
ELSIF zStep = 3 THEN
    IF zSeqT >= 10.0 - 0.001 THEN
        zStep := 5;
    END_IF;
ELSIF zStep = 5 THEN
    IF (NOT RunFb) AND (zSpd <= 5.0) THEN
        zStep := 4;
    END_IF;
ELSIF zStep = 4 THEN
    IF zSeqT >= 60.0 - 0.001 THEN
        zStep := 0;
    END_IF;
ELSE
    zStep := 0;
END_IF;
IF zStep <> zStepOld THEN
    zSeqT := 0.0;
    zStepOld := zStep;
END_IF;

(* ==================== 3. request to the drive (from the step and the protections) ==================== *)
(* direction: changes only while the speed is at or below 5 %; reverse only for the reverse step *)
IF zSpd <= 5.0 THEN
    zRevDir := Vsd AND (zStep = 3);
END_IF;
zProtOk := zProtOk AND NOT zrBlocked;
zRunReq := Req OR (zMinHold AND LoFloat);
IF zStep = 0 THEN
    zAutoCmd := zRunReq AND NOT zRevDir;
    zAutoSpd := SpdReq;
ELSIF zStep = 3 THEN
    zAutoCmd := zRevDir;            (* runs only once the direction is reverse *)
    zAutoSpd := 30.0;
ELSIF zStep = 4 THEN
    zAutoCmd := NOT zRevDir;
    zAutoSpd := 100.0;
ELSE
    zAutoCmd := FALSE;              (* steps 1, 2, 5: stopped *)
    zAutoSpd := SpdReq;
END_IF;
zAutoCmd := zAutoCmd AND Supply AND zProtOk;
IF (zStep <> 0) OR Force THEN
    zMaxSt := 0;                    (* the drive's start limit does not hold the chain or a forced start *)
ELSE
    zMaxSt := MaxStarts;
END_IF;
zPerm2 := (NOT zResting) OR Force OR (zStep <> 0);     (* minimum rest, Man and Auto *)
zPerm3 := (NOT zRevDir) OR (zStep = 3);               (* no forward start while still turning in reverse *)
zPrc1 := LoFloat AND NOT zDryWait AND NOT zrDryFlt;   (* dry-run stop in Man and Auto *)
zPrc4 := DrvOk AND NOT zrRdyFlt AND NOT zrDipFlt;     (* not ready, or kept out: stop at once, Man and Auto *)
IF zStep = 3 THEN
    zDevLim := 0.0;                 (* no speed supervision in reverse *)
ELSE
    zDevLim := 10.0;
END_IF;

(* ==================== 4. drive call: only the selected block ==================== *)
zOpMode := ziOpMode;
zOpStart := ziOpStart;
zOpStop := ziOpStop;
IF zAbort AND (zDrvMode <> 2) THEN
    zOpStop := TRUE;                (* the chain left for Man / Off: stop (a reverse run must not go on by hand;
                                       found in another build: reverse at full speed without end) *)
END_IF;
zOpAck := ziOpAck;
ziOpSpd := OpSpd;                   (* the hand speed, read once *)
zOpSpd := ziOpSpd;
IF zAbort AND (zDrvMode <> 2) AND ((zAbStep = 3) OR (zAbStep = 5)) THEN
    zOpSpd := 100.0;                (* the hand speed had followed the 30 % of the reverse run (found in another build) *)
END_IF;
zDrvRst := zRstOp;
zSvc := FALSE;
zCntSet := FALSE;
zCmdPrev := zDrvCmd;
IF Vsd THEN
    zVsd(AutoCmd := zAutoCmd, RunFb := RunFb, OvlOk := OvlOk, ResetIn := zAutoRst,
         PrcIlk1 := zPrc1, PrcIlk2 := Supply, PrcIlk3 := NOT zrBlocked, PrcIlk4 := zPrc4,
         Perm1 := Supply AND StartOk, Perm2 := zPerm2, Perm3 := zPerm3,
         AutoSpd := zAutoSpd, SpdFb := SpdFb, DrvOk := TRUE,      (* ready: zPrc4 and fault 5 here *)
         FbLoss := 3.0, MaxStarts := zMaxSt, StartWin := StartWin,
         SpdMin := 25.0, RampUp := 20.0, RampDn := 20.0, RampStop := FALSE, SpdDevLim := zDevLim, TS := TS,
         OpMode := zOpMode, OpStart := zOpStart, OpStop := zOpStop, OpSvcDone := zSvc,
         OpReset := zDrvRst, OpAck := zOpAck, CntSet := zCntSet, OpSpd := zOpSpd,
         (* every pin set in every call, the unused ones to their defaults: a client write to an
            unassigned pin would stay for good (LocRem FALSE = local, ignoring interlocks; Sim TRUE; Perm4 FALSE) *)
         LocRem := TRUE, LocStart := FALSE, LocStop := TRUE, SafIlk1 := TRUE, SafIlk2 := TRUE, SafIlk3 := TRUE,
         SafIlk4 := TRUE, Perm4 := TRUE, Sim := FALSE, FbTime := 5.0, MaintHrs := 4000.0, MaintStarts := 10000,
         SetHrs := 0.0, SetHrsSvc := 0.0, SetStarts := 0, SetStartSvc := 0,
         DrvReady := TRUE, SpdMax := 100.0, SpdDevTime := 10.0, AtSpdBand := 2.0);
    zDrvOut := zVsd.Out;
    zDrvCmd := zVsd.RunCmd;
    zDrvFlt := zVsd.Fault;
    zDrvTrip := zVsd.Tripped;
    zDrvCode := zVsd.FaultCode;
    zDrvMode := zVsd.Mode;
    zDrvSpdRef := zVsd.SpdRef;
    RunHrs := zVsd.RunHrs;
    Starts := zVsd.Starts;
    IF (zOpSpd <> ziOpSpd) AND (OpSpd = ziOpSpd) THEN
        OpSpd := zOpSpd;            (* back only where the page still holds what was read: a client's speed written
                                       inside the call stays *)
    END_IF;
ELSE
    zMot(AutoCmd := zAutoCmd, RunFb := RunFb, OvlOk := OvlOk, ResetIn := zAutoRst,
         PrcIlk1 := zPrc1, PrcIlk2 := Supply, PrcIlk3 := NOT zrBlocked, PrcIlk4 := zPrc4,
         Perm1 := Supply AND StartOk, Perm2 := zPerm2, Perm3 := zPerm3,
         FbLoss := 3.0, MaxStarts := zMaxSt, StartWin := StartWin, TS := TS,
         OpMode := zOpMode, OpStart := zOpStart, OpStop := zOpStop, OpSvcDone := zSvc,
         OpReset := zDrvRst, OpAck := zOpAck, CntSet := zCntSet,
         (* every pin set in every call, the unused ones to their defaults: a client write to an
            unassigned pin would stay for good (LocRem FALSE = local, ignoring interlocks; Sim TRUE; Perm4 FALSE) *)
         LocRem := TRUE, LocStart := FALSE, LocStop := TRUE, SafIlk1 := TRUE, SafIlk2 := TRUE, SafIlk3 := TRUE,
         SafIlk4 := TRUE, Perm4 := TRUE, Sim := FALSE, FbTime := 5.0, MaintHrs := 4000.0, MaintStarts := 10000,
         SetHrs := 0.0, SetHrsSvc := 0.0, SetStarts := 0, SetStartSvc := 0);
    zDrvOut := zMot.Out;
    zDrvCmd := zMot.RunCmd;
    zDrvFlt := zMot.Fault;
    zDrvTrip := zMot.Tripped;
    zDrvCode := zMot.FaultCode;
    zDrvMode := zMot.Mode;
    IF zDrvCmd THEN
        zDrvSpdRef := 100.0;
    ELSE
        zDrvSpdRef := 0.0;
    END_IF;
    RunHrs := zMot.RunHrs;
    Starts := zMot.Starts;
END_IF;
(* the drive may have corrected the mode and cleared the pulses: written back only where the page still holds what
   was read, so a client's write inside the call is not overwritten *)
IF (zOpMode <> ziOpMode) AND (OpMode = ziOpMode) THEN
    OpMode := zOpMode;
END_IF;
IF (zOpStart <> ziOpStart) AND (OpStart = ziOpStart) THEN
    OpStart := zOpStart;
END_IF;
IF (zOpStop <> ziOpStop) AND (OpStop = ziOpStop) THEN
    OpStop := zOpStop;
END_IF;
IF (zOpAck <> ziOpAck) AND (OpAck = ziOpAck) THEN
    OpAck := zOpAck;
END_IF;

(* ---- feedback lost while commanded: the station sees it in the next call, before the drive's fault (3 s) ---- *)
IF zDrvCmd AND RunFb THEN
    zFbSeen := TRUE;
END_IF;
IF NOT zDrvCmd THEN
    zFbSeen := FALSE;
END_IF;
FbLost := zDrvCmd AND zFbSeen AND NOT RunFb;

(* ==================== 5. counters and capacity ==================== *)
(* ---- start history (same moment as the drive's: the rising run command) ---- *)
IF zDrvCmd AND NOT zCmdPrev THEN
    FOR zI := 1 TO 31 DO
        zrSA[33 - zI] := zrSA[32 - zI];
    END_FOR;
    zrSA[1] := 0.0;
END_IF;
StartsHr := 0;
FOR zI := 1 TO 32 DO
    IF zrSA[zI] < 3600.0 THEN
        StartsHr := StartsHr + 1;
    END_IF;
END_FOR;
zMx := MaxStarts;
IF zMx > 32 THEN
    zMx := 32;
END_IF;
StartLim := FALSE;
StartWait := 0.0;
IF zMx >= 1 THEN
    IF zrSA[zMx] < StartWin THEN
        StartLim := TRUE;
        StartWait := StartWin - zrSA[zMx];
    END_IF;
END_IF;

(* ---- run time since the start, rest time since the stop (read by the next call) ---- *)
IF zDrvCmd THEN
    IF zRunT < 1000000.0 THEN
        zRunT := zRunT + TS;
    END_IF;
ELSE
    zRunT := 0.0;
END_IF;
IF zDrvCmd OR RunFb THEN
    zRestT := 0.0;
    zResting := FALSE;
ELSE
    zResting := zRestT < MinRest - 0.001;
    IF zResting THEN
        zRestT := zRestT + TS;
    END_IF;
END_IF;
IF zResting THEN
    RestWait := MinRest - zRestT;
    IF RestWait < 0.0 THEN
        RestWait := 0.0;
    END_IF;
ELSE
    RestWait := 0.0;
END_IF;
IF RunFb AND (zRunT >= MinRun - 0.001) THEN
    zrDryCnt := 0;                  (* a completed minimum run: dry-run stops no longer in a row *)
END_IF;

(* ---- starts today ---- *)
IF DayPulse AND NOT zDayOld THEN
    zrStartsDay := 0;
END_IF;
zDayOld := DayPulse;
IF RunFb AND NOT zFbOld THEN
    zrStartsDay := zrStartsDay + 1;
END_IF;
zFbOld := RunFb;

(* ---- totals: m3 (l/s / 1000) and kWh (kW / 3600); today's move to "previous" at midnight ---- *)
zTRst1 := FALSE;
zTAck1 := FALSE;
zTRst2 := FALSE;
zTAck2 := FALSE;
zTotM3(Flow := QShare, Run := RunFb AND NOT zRevDir, ResetIn := DayPulse, TimeBase := 1000.0,
       PulseQty := 0.0, TS := TS, OpReset := zTRst1, OpAck := zTAck1, FlowBad := FALSE, Sim := FALSE, SimFlow := 0.0, Cutoff := 0.0, BadMode := 0, SubstVal := 0.0, Preset := 0.0,
       RollOver := 1000000, Unit := 'm3');
zTotKwh(Flow := zPwr, Run := TRUE, ResetIn := DayPulse, TimeBase := 3600.0,
        PulseQty := 0.0, TS := TS, OpReset := zTRst2, OpAck := zTAck2, FlowBad := FALSE, Sim := FALSE, SimFlow := 0.0, Cutoff := 0.0, BadMode := 0, SubstVal := 0.0, Preset := 0.0,
       RollOver := 1000000, Unit := 'kWh');

(* ---- capacity: ring of 10, baseline = median of the first 10 (capacity and current) ---- *)
IF zCapRst THEN
    FOR zI := 1 TO 10 DO
        zrCR[zI] := 0.0;
        zrIR[zI] := 0.0;
    END_FOR;
    zrCapN := 0;
    zrCapBase := 0.0;
    zrIBase := 0.0;
    zrCapB2 := 0.0;
    zrCapB3 := 0.0;
    zrIB2 := 0.0;
    zrIB3 := 0.0;
END_IF;
IF CapStb THEN
    FOR zI := 1 TO 9 DO
        zrCR[11 - zI] := zrCR[10 - zI];
        zrIR[11 - zI] := zrIR[10 - zI];
    END_FOR;
    zrCR[1] := CapVal;
    zrIR[1] := Cur;
    IF zrCapN < 10000 THEN
        zrCapN := zrCapN + 1;
    END_IF;
    IF zrCapN = 10 THEN
        (* the first 10 are in the ring: medians by an insertion sort of a copy; zK 1 capacity, 2 current *)
        FOR zK := 1 TO 2 DO
            FOR zI := 1 TO 10 DO
                IF zK = 1 THEN
                    zS[zI] := zrCR[zI];
                ELSE
                    zS[zI] := zrIR[zI];
                END_IF;
            END_FOR;
            FOR zI := 2 TO 10 DO
                zKey := zS[zI];
                zJ := zI - 1;
                zGo := TRUE;
                WHILE zGo DO
                    IF zJ < 1 THEN
                        zGo := FALSE;
                    ELSIF zS[zJ] > zKey THEN
                        zS[zJ + 1] := zS[zJ];
                        zJ := zJ - 1;
                    ELSE
                        zGo := FALSE;
                    END_IF;
                END_WHILE;
                zS[zJ + 1] := zKey;
            END_FOR;
            IF zK = 1 THEN
                zrCapBase := (zS[5] + zS[6]) / 2.0;
                zrCapB2 := zrCapBase;
                zrCapB3 := zrCapBase;
            ELSE
                zrIBase := (zS[5] + zS[6]) / 2.0;
                zrIB2 := zrIBase;
                zrIB3 := zrIBase;
            END_IF;
        END_FOR;
    END_IF;
END_IF;
zN := zrCapN;
IF zN > 10 THEN
    zN := 10;
END_IF;
zSum := 0.0;
FOR zI := 1 TO 10 DO
    IF zI <= zN THEN
        zSum := zSum + zrCR[zI];
    END_IF;
END_FOR;
IF zN > 0 THEN
    CapAvg := zSum / TO_REAL(zN);
ELSE
    CapAvg := 0.0;
END_IF;
IF (zrCapN >= 10) AND (zrCapBase > 0.0) THEN
    CapRel := CapAvg / zrCapBase * 100.0;
ELSE
    CapRel := 0.0;
END_IF;
CapWarn := (CapRel > 0.0) AND (CapRel <= 85.0);
CapAlm := (CapRel > 0.0) AND (CapRel <= 75.0);
CapBase := zrCapBase;
CapLast := zrCR[1];
CapN := zrCapN;
C1 := zrCR[1];
C2 := zrCR[2];
C3 := zrCR[3];
C4 := zrCR[4];
C5 := zrCR[5];
C6 := zrCR[6];
C7 := zrCR[7];
C8 := zrCR[8];
C9 := zrCR[9];
C10 := zrCR[10];

(* ==================== 6. state for the page ==================== *)
Out := zDrvOut;
SpdRef := zDrvSpdRef;
Rev := zRevDir;
Running := RunFb;
Mode := zDrvMode;
Busy := zStep <> 0;
ThLock := zrThLock;
Blocked := zrBlocked;
DryRun := zDryWait OR zrDryFlt;
DryCnt := zrDryCnt;
SealWarn := SealLeak;
ThTrips := zThN;
RagCnt := zRagN;
RagTot := zrRagTot;
StartsDay := zrStartsDay;
Pwr := zPwr;
CurRel := zCurRel;
CurBase := zIBase;
M3 := zTotM3.Total;
M3Day := zTotM3.TotalDay;
Kwh := zTotKwh.Total;
KwhDay := zTotKwh.TotalDay;
Fault := zrThLock OR zrBlocked OR zrDryFlt OR zrSeqFlt OR zDrvTrip OR (zDrvFlt AND (zDrvCode <> 4)) OR zrRdyFlt
         OR zrDipFlt;
KeptOut := zrDipFlt;
NotReady := zNRdy;
IF zrDipFlt THEN
    FaultCode := 14;
ELSIF zrRdyFlt THEN
    FaultCode := 5;
ELSIF zrThLock THEN
    FaultCode := 10;
ELSIF zrBlocked THEN
    FaultCode := 12;
ELSIF zrSeqFlt THEN
    FaultCode := 13;
ELSIF zrDryFlt THEN
    FaultCode := 11;
ELSIF zDrvFlt THEN
    FaultCode := zDrvCode;          (* 4 here = thermal trip waiting for its auto reset (Fault FALSE) *)
ELSE
    FaultCode := 0;
END_IF;
Avail := (zDrvMode = 2) AND NOT zDrvFlt AND NOT zDrvTrip AND NOT zrThLock AND NOT zrBlocked AND NOT zrDryFlt
         AND NOT zDryWait AND NOT zrSeqFlt AND NOT zrRdyFlt AND NOT zrDipFlt AND NOT zYield AND NOT zNRdy;
Ready := Avail AND (RunFb OR Busy OR Force OR ((NOT StartLim) AND NOT zResting));
IF Fault THEN
    State := 2;
ELSIF Busy THEN
    State := 4;
ELSIF RunFb THEN
    State := 1;
ELSIF zDryWait OR zYield OR zNRdy OR (zDrvFlt AND (zDrvCode = 4)) OR ((zDrvMode = 2) AND zResting) THEN
    State := 5;
ELSIF zDrvMode <> 2 THEN
    State := 3;
ELSE
    State := 0;
END_IF;
SeqStep := zStep;
SeqTime := zSeqT;
IF zStep = 0 THEN
    IF (zDrvMode = 2) AND RunFb AND NOT zrBlocked THEN
        SeqCond := 1;
    ELSE
        SeqCond := 0;
    END_IF;
ELSIF zStep = 1 THEN
    SeqCond := 2;
ELSIF zStep = 2 THEN
    SeqCond := 3;
ELSIF zStep = 3 THEN
    SeqCond := 4;
ELSIF zStep = 5 THEN
    SeqCond := 5;
ELSE
    SeqCond := 6;
END_IF;
