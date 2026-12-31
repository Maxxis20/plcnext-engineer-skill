(* One conference room: occupancy mode, heating valve - dead band - cooling valve, airflow demand for the VAV box,
   alarms. The same type for every room; everything that differs comes in through the inputs.
   Order: mode, set values, sensor checks, the two loops, operator level, THEN the interlocks on the values that
   go to the valves, airflow, alarms. *)

(* ---- occupancy: PIR with an off-delay ---- *)
IF PIR THEN
    rHold := PIR_HOLD;
ELSIF rHold > 0.0 THEN
    rHold := rHold - TS;
END_IF;
IF rHold > PIR_HOLD THEN            (* a shortened delay counts at once *)
    rHold := PIR_HOLD;
END_IF;
IF rHold < 0.0 THEN
    rHold := 0.0;
END_IF;
OCC := rHold > 0.0;
HOLD_LEFT := rHold;

(* ---- mode override: an enumeration that ends by itself ---- *)
OVR_CLR := FALSE;
IF (MODE_OVR < 0) OR (MODE_OVR > 3) THEN
    iOvr := 0;
    OVR_CLR := TRUE;
ELSE
    iOvr := MODE_OVR;
END_IF;
IF iOvr <> iOvrOld THEN
    tOvr := 0.0;
END_IF;
iOvrOld := iOvr;
OVR_LEFT := 0.0;
IF iOvr <> 0 THEN
    tOvr := tOvr + TS;
    IF OVR_TIME > 0.0 THEN
        OVR_LEFT := OVR_TIME - tOvr;
        IF tOvr >= OVR_TIME THEN
            iOvr := 0;
            OVR_LEFT := 0.0;
            OVR_CLR := TRUE;
        END_IF;
    END_IF;
END_IF;
OVR_ACT := iOvr;
IF iOvr <> 0 THEN
    MODE := iOvr;
ELSIF OCC THEN
    MODE := 1;
ELSIF SCHED THEN
    MODE := 2;
ELSE
    MODE := 3;
END_IF;
IF MODE <> iModeOld THEN
    IF iModeOld <> 0 THEN
        tMode := 0.0;
    END_IF;
    iModeOld := MODE;
ELSIF tMode < 99999.0 THEN
    tMode := tMode + TS;
END_IF;

(* ---- set values in force ---- *)
rOfs := OFFSET;
IF rOfs > 3.0 THEN rOfs := 3.0; END_IF;
IF rOfs < -3.0 THEN rOfs := -3.0; END_IF;
IF MODE = 1 THEN
    SP_H := H_OCC + rOfs;
    SP_C := C_OCC + rOfs;
    Q_MIN := Q_OCC;
ELSIF MODE = 2 THEN
    SP_H := H_STBY + rOfs;
    SP_C := C_STBY + rOfs;
    Q_MIN := Q_STBY;
ELSE
    SP_H := H_UNOCC;
    SP_C := C_UNOCC;
    Q_MIN := Q_UNOCC;
END_IF;
IF SP_C < SP_H + 1.0 THEN
    SP_C := SP_H + 1.0;
END_IF;

(* ---- sensor checks. A value is BAD (safe positions, fallback airflow, out of the aggregates, sensor alarm) only
   when its source says so (status bad or stale) or when it is outside its physical range (written so that a
   not-a-number fails too). A value at the CO2 limit for hours is a crowded room, not a fault. A value that does
   not move is NOT a fault either (a real sensor in a quiet room reads flat for hours): it gives the warning
   FLAT_W, nothing more, after FLAT_D of OCCUPIED time without a movement of one sensor resolution.
   T_BAD at once; T_FLT (safe positions) after the debounce ---- *)
IF ABS(RT - rRefT) >= RES_T THEN
    rRefT := RT;
    tFlT := 0.0;
ELSIF (MODE = 1) AND (tFlT < 999999.0) THEN
    tFlT := tFlT + TS;
END_IF;
IF ABS(CO2 - rRefC) >= RES_C THEN
    rRefC := CO2;
    tFlC := 0.0;
ELSIF (MODE = 1) AND (tFlC < 999999.0) THEN
    tFlC := tFlC + TS;
END_IF;
IF ABS(RH - rRefH) >= RES_H THEN
    rRefH := RH;
    tFlH := 0.0;
ELSIF (MODE = 1) AND (tFlH < 999999.0) THEN
    tFlH := tFlH + TS;
END_IF;
FLAT_W := (tFlT >= FLAT_D) OR (tFlC >= FLAT_D) OR (tFlH >= FLAT_D);
(* strict compares: on PLCnext >= and <= are TRUE for NaN, so NOT ((RT >= 0.0) AND (RT <= 50.0)) took a NaN for a
   good value (found by reading); > and < are FALSE for NaN *)
T_BAD := RT_BAD OR NOT ((RT > -0.0001) AND (RT < 50.0001));
CO2_BAD := CO2_SBAD OR NOT ((CO2 > 249.9999) AND (CO2 < CO2_RANGE + 0.0001));
RH_BAD := RH_SBAD OR NOT ((RH > 0.9999) AND (RH < 100.0001));
IF T_BAD THEN
    IF tTb < 99999.0 THEN
        tTb := tTb + TS;
    END_IF;
ELSE
    tTb := 0.0;
    rTg := RT;                      (* the loops only ever see a good value *)
END_IF;
T_FLT := T_BAD AND (tTb >= T_BAD_D + TS);   (* + TS: counted from the cycle after the edge, never early *)
(* the start of a loop: a loop that is let go, and a blocked loop that follows its valve, take the error
   from the MIDDLE ONE of the last three good temperatures (rTm), not from one sample: one wrong value at the return
   of the sensor, or in the call a hand valve or the condensation guard lets go, set the integral or shut the valve
   (TIA's room controller: 99.6 % of the valve). After a sensor fault (T_FLT) the loops stay blocked until three
   good values have come (xTHold). Not covered: two wrong values of three *)
IF NOT ((ABS(rT1) < 1.0E12) AND (ABS(rT2) < 1.0E12) AND (iTN >= 0) AND (iTN <= 3)) THEN
    iTN := 0;                       (* a memory written with no number or out of range: begin again *)
END_IF;
IF T_BAD THEN
    iTN := 0;
ELSE
    IF iTN >= 2 THEN
        rTm := MAX(MIN(RT, rT1), MIN(MAX(RT, rT1), rT2));
    ELSE
        rTm := RT;
    END_IF;
    rT2 := rT1;
    rT1 := RT;
    IF iTN < 3 THEN
        iTN := iTN + 1;
    END_IF;
END_IF;
IF iTN < 3 THEN
    rTm := rTg;
END_IF;
xTHold := T_FLT OR (xTHold AND (iTN < 3));

(* ---- dew point (Magnus) and the condensation guard of the cooling radiator: on when the dew point is within
   DEW_MARGIN of the chilled water (0.5 K and COND_D both ways), and on when it cannot be known (temperature or
   humidity bad for T_BAD_D: no COND_D on top; off again COND_D after the value is back and dry) ---- *)
IF T_BAD OR RH_BAD THEN
    tCb := tCb + TS;                (* a spike is filtered by the fault's debounce, then the guard is on at once: *)
    IF tCb >= T_BAD_D + TS THEN          (* with the sensor known bad there is nothing to wait COND_D for *)
        xCraw := TRUE;
        xCond := TRUE;
    END_IF;
ELSE
    tCb := 0.0;
    rG := LN(RH / 100.0) + 17.62 * RT / (243.12 + RT);
    TDEW := 243.12 * rG / (17.62 - rG);
    IF TDEW > T_CHW - DEW_MARGIN THEN
        xCraw := TRUE;
    ELSIF TDEW < T_CHW - DEW_MARGIN - 0.5 THEN
        xCraw := FALSE;
    END_IF;
END_IF;
IF xCraw <> xCond THEN
    tCond := tCond + TS;
    IF tCond >= COND_D + TS THEN
        xCond := xCraw;
        tCond := 0.0;
    END_IF;
ELSE
    tCond := 0.0;
END_IF;
COND_ON := xCond;

(* ---- the two loops: one PI per valve. A loop follows the value that really goes to its valve (bumpless) only
   while the valve is not its own: sensor fault (safe position), valve by hand, condensation guard (cooling).
   Released, it starts from there and moves at most VLV_RATE: it never steps OPEN. Released without demand (the room
   is already past the set value) it shuts at once: a heating valve left open in a warm room is the fault to avoid.
   Change-over: a SHUT valve opens only when the other valve has been shut for CO_WAIT (120 s). While it
   waits it stays shut and its integral stands still; it does not track. An open valve always stays with its loop.
   Before, the other valve's opening made a loop track: a room temperature several K wrong for a few seconds ran the
   heating valve under 0.5 %, the wrong value was cooling demand, the cooling valve opened and the heating loop lost
   its integral (offline: 81 % of its opening at low load, l29check.py). The price: a real change-over comes up to
   CO_WAIT later. Anti wind-up by conditional integration: the integral stands still while the output is at the limit
   P pushes towards, at either end; only the output is limited (the plain law). ---- *)
IF CV > 0.5 THEN zShutC := 0.0; ELSIF zShutC < CO_WAIT THEN zShutC := zShutC + TS; END_IF;
IF HV > 0.5 THEN zShutH := 0.0; ELSIF zShutH < CO_WAIT THEN zShutH := zShutH + TS; END_IF;
xRel := xBlkH;
xBlkH := xTHold OR HV_MAN_EN;
xWaitH := (HV <= 0.5) AND (zShutC < CO_WAIT) AND NOT xBlkH;
rE := SP_H - rTg;
rEm := SP_H - rTm;
IF xBlkH THEN
    rOutH := HV;
    rIH := HV - KP * rEm;
    IF rIH > HV THEN rIH := HV; END_IF;
    IF rIH < 0.0 THEN rIH := 0.0; END_IF;
ELSIF xWaitH THEN
    rOutH := 0.0;
ELSE
    IF xRel AND (rEm <= 0.0) THEN
        rOutH := 0.0;
        rIH := 0.0;
    END_IF;
    rY := KP * rE + rIH;
    IF (TI > 0.0) AND NOT (((rY >= 100.0) AND (rE > 0.0)) OR ((rY <= 0.0) AND (rE < 0.0))) THEN
        rIH := rIH + KP * rE * TS / TI;
    END_IF;
    rY := KP * rE + rIH;
    IF rY > 100.0 THEN rY := 100.0; END_IF;
    IF rY < 0.0 THEN rY := 0.0; END_IF;
    rD := rY - rOutH;
    IF rD > VLV_RATE * TS THEN rD := VLV_RATE * TS; END_IF;
    IF rD < -VLV_RATE * TS THEN rD := -VLV_RATE * TS; END_IF;
    rOutH := rOutH + rD;
END_IF;
xRel := xBlkC;
xBlkC := xTHold OR CV_MAN_EN OR xCond;
xWaitC := (CV <= 0.5) AND (zShutH < CO_WAIT) AND NOT xBlkC;
rE := rTg - SP_C;
rEm := rTm - SP_C;
IF xBlkC THEN
    rOutC := CV;
    rIC := CV - KP * rEm;
    IF rIC > CV THEN rIC := CV; END_IF;
    IF rIC < 0.0 THEN rIC := 0.0; END_IF;
ELSIF xWaitC THEN
    rOutC := 0.0;
ELSE
    IF xRel AND (rEm <= 0.0) THEN
        rOutC := 0.0;
        rIC := 0.0;
    END_IF;
    rY := KP * rE + rIC;
    IF (TI > 0.0) AND NOT (((rY >= 100.0) AND (rE > 0.0)) OR ((rY <= 0.0) AND (rE < 0.0))) THEN
        rIC := rIC + KP * rE * TS / TI;
    END_IF;
    rY := KP * rE + rIC;
    IF rY > 100.0 THEN rY := 100.0; END_IF;
    IF rY < 0.0 THEN rY := 0.0; END_IF;
    rD := rY - rOutC;
    IF rD > VLV_RATE * TS THEN rD := VLV_RATE * TS; END_IF;
    IF rD < -VLV_RATE * TS THEN rD := -VLV_RATE * TS; END_IF;
    rOutC := rOutC + rD;
END_IF;

(* ---- operator level ---- *)
IF HV_MAN_EN THEN
    rHc := HV_MAN;
ELSE
    rHc := rOutH;
END_IF;
IF CV_MAN_EN THEN
    rCc := CV_MAN;
ELSE
    rCc := rOutC;
END_IF;
IF rHc > 100.0 THEN rHc := 100.0; END_IF;
IF NOT (rHc >= 0.0) THEN rHc := 0.0; END_IF;
IF rCc > 100.0 THEN rCc := 100.0; END_IF;
IF NOT (rCc >= 0.0) THEN rCc := 0.0; END_IF;

(* ---- interlocks: after the operator level, on the values that leave for the valves ---- *)
ILK := 0;
xCw := FALSE;
IF T_FLT THEN                       (* no temperature: frost-safe heating, no cooling, whatever was asked *)
    rHc := HV_FAULTPOS;
    rCc := 0.0;
    ILK := 2;
ELSE
    IF xCond THEN                   (* condensation risk: cooling valve shut *)
        IF (rCc > 0.5) OR (rTg > SP_C) THEN
            ILK := 3;
            xCw := TRUE;
        END_IF;
        rCc := 0.0;
    END_IF;
    IF (rHc > 0.5) AND (rCc > 0.5) THEN                     (* never both: heating stays, cooling shut *)
        rCc := 0.0;
        ILK := 1;
    ELSIF HV_MAN_EN AND (rHc > 0.5) AND (rTg > SP_C) THEN   (* a forced valve keeps the other loop off *)
        ILK := 1;
    ELSIF CV_MAN_EN AND (rCc > 0.5) AND (rTg < SP_H) THEN
        ILK := 1;
    END_IF;
END_IF;
HV := rHc;
CV := rCc;
(* the alarm only when the guard really holds a wanted cooling back, and not on top of the sensor alarm *)
ALM_COND := xCond AND xCw AND NOT (T_BAD OR RH_BAD);
IF MON_RST THEN
    BOTH := FALSE;
END_IF;
IF (HV > 0.5) AND (CV > 0.5) THEN
    BOTH := TRUE;
END_IF;

(* ---- airflow: the largest demand, between the mode's minimum and the room's maximum.
   A faulted CO2 or RH value gives a fixed demand instead: half the span in occupied, the minimum otherwise ---- *)
rSpan := Q_MAX - Q_MIN;
IF rSpan < 0.0 THEN
    rSpan := 0.0;
END_IF;
rFb := Q_MIN;
IF MODE = 1 THEN
    rFb := Q_MIN + 0.5 * rSpan;
END_IF;
IF CO2_BAD THEN
    D_CO2 := rFb;
ELSE
    rX := 0.0;
    IF CO2_LIM > CO2_SP THEN
        rX := (CO2 - CO2_SP) / (CO2_LIM - CO2_SP);
    END_IF;
    IF rX > 1.0 THEN rX := 1.0; END_IF;
    IF rX < 0.0 THEN rX := 0.0; END_IF;
    D_CO2 := Q_MIN + rSpan * rX;
END_IF;
rX := (CV - 80.0) / 20.0;
IF rX > 1.0 THEN rX := 1.0; END_IF;
IF rX < 0.0 THEN rX := 0.0; END_IF;
D_COOL := Q_MIN + rSpan * rX;
IF RH_BAD THEN
    D_RH := rFb;
ELSE
    rX := (RH - RH_LIM) / 10.0;
    IF rX > 1.0 THEN rX := 1.0; END_IF;
    IF rX < 0.0 THEN rX := 0.0; END_IF;
    D_RH := Q_MIN + rSpan * rX;
END_IF;
VAV_SP := Q_MIN;
IF D_CO2 > VAV_SP THEN VAV_SP := D_CO2; END_IF;
IF D_COOL > VAV_SP THEN VAV_SP := D_COOL; END_IF;
IF D_RH > VAV_SP THEN VAV_SP := D_RH; END_IF;
IF VAV_SP > Q_MAX THEN VAV_SP := Q_MAX; END_IF;

(* ---- comfort word for the floor plan ---- *)
IF rTg < SP_H - 0.5 THEN
    COMFORT := 0;
ELSIF rTg > SP_C + 0.5 THEN
    COMFORT := 2;
ELSE
    COMFORT := 1;
END_IF;

(* ---- alarms, each after its delay ---- *)
IF CO2_BAD THEN                     (* not from a faulted value; 50 ppm hysteresis on the way back *)
    xCo2Hi := FALSE;
ELSIF CO2 > CO2_ALM THEN
    xCo2Hi := TRUE;
ELSIF CO2 < CO2_ALM - 50.0 THEN
    xCo2Hi := FALSE;
END_IF;
IF xCo2Hi THEN
    IF tCo2 < 99999.0 THEN tCo2 := tCo2 + TS; END_IF;
ELSE
    tCo2 := 0.0;
END_IF;
ALM_CO2 := xCo2Hi AND (tCo2 >= CO2_ALM_D + TS);
IF NOT T_BAD AND (tMode >= TEMP_HOLD) AND ((RT < SP_H - 2.0) OR (RT > SP_C + 2.0)) THEN   (* in every mode: 16 degC at night is the frost guard *)
    IF tTemp < 99999.0 THEN tTemp := tTemp + TS; END_IF;
ELSE
    tTemp := 0.0;
END_IF;
ALM_TEMP := tTemp >= TEMP_ALM_D + TS;
IF T_BAD OR CO2_BAD OR RH_BAD OR FLOW_BAD OR DMP_BAD THEN
    IF tSen < 99999.0 THEN tSen := tSen + TS; END_IF;
ELSE
    tSen := 0.0;
END_IF;
ALM_SENSOR := tSen >= SEN_ALM_D + TS;
rBand := 0.2 * VAV_SP;
IF rBand < 10.0 THEN
    rBand := 10.0;
END_IF;
IF NOT VAV_INH AND NOT FLOW_BAD AND (ABS(FLOW - VAV_SP) > rBand) THEN   (* an unknown airflow is the sensor alarm, not this one *)
    IF tVav < 99999.0 THEN tVav := tVav + TS; END_IF;
ELSE
    tVav := 0.0;
END_IF;
ALM_VAV := tVav >= VAV_ALM_D + TS;
ALM_HV := HV_FAULT;
ALM_CV := CV_FAULT;
IF (DAMPER > 95.0) AND ALM_VAV AND NOT DMP_BAD THEN
    IF tRog < 99999.0 THEN tRog := tRog + TS; END_IF;
ELSE
    tRog := 0.0;
END_IF;
ROGUE := (tRog >= ROGUE_D + TS) OR ALM_SENSOR OR T_FLT OR DMP_BAD;   (* an unknown damper position never steers the reset *)
iAlm := 0;
IF ALM_CO2 THEN iAlm := iAlm + 1; END_IF;
IF ALM_TEMP THEN iAlm := iAlm + 1; END_IF;
IF ALM_SENSOR THEN iAlm := iAlm + 1; END_IF;
IF ALM_VAV THEN iAlm := iAlm + 1; END_IF;
IF ALM_HV THEN iAlm := iAlm + 1; END_IF;
IF ALM_CV THEN iAlm := iAlm + 1; END_IF;
IF ALM_COND THEN iAlm := iAlm + 1; END_IF;
ANY_ALM := iAlm > 0;
IF iAlm > iAlmOld THEN              (* a new alarm asks for a new acknowledgement *)
    xUnack := TRUE;
END_IF;
iAlmOld := iAlm;
IF ACK THEN
    xUnack := FALSE;
END_IF;
IF ANY_ALM AND xUnack THEN
    ALM_ST := 1;
ELSIF ANY_ALM THEN
    ALM_ST := 2;
ELSIF xUnack THEN
    ALM_ST := 3;
ELSE
    ALM_ST := 0;
END_IF;
