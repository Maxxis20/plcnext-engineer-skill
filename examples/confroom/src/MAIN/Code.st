(* AHU01 air handling unit: supply and extract fans, rotary heat recovery, heating coil with pump, cooling
   coil. Device control modules (FB_MOTOR, FB_VALVE, FB_DAMPER), start / stop step chain, staged supply
   temperature sequence, protection chain in ladder (FB_PROTECT), alarms A / B / C, plant model (FB_AHU_PLANT).
   Task 100 ms. Description: DESCRIPTION.md of the AHU01 example in ebo-workstation-skill (night modes and
   low speed mode left out). *)

(* ---- first cycle: alarm delays, s ---- *)
IF NOT INIT THEN
    FOR iA := 1 TO 25 DO
        ALDLY[iA] := 0.0;
    END_FOR;
    ALDLY[17] := 300.0;          (* supply temperature deviation *)
    ALDLY[18] := 300.0;          (* supply pressure deviation *)
    ALDLY[19] := 300.0;          (* extract pressure deviation *)
    ALDLY[20] := 180.0;          (* outdoor sensor *)
    ALDLY[21] := 180.0;          (* rotor icing *)
    ALDLY[22] := 30.0;           (* filters (bench: 30 s instead of 300 s) *)
    ALDLY[23] := 30.0;
    ALDLY[24] := 30.0;
    INIT := TRUE;
END_IF;

(* ---- page commands: one pulse each ---- *)
RST := RESET_CMD;
RESET_CMD := FALSE;
ACK := ACK_CMD;
ACK_CMD := FALSE;

(* ---- clock, time program, extended run, daily outdoor mean ---- *)
CLK_H := (TO_INT(RTC.HOURS) + TZ_H + 24) MOD 24;
CLK_M := TO_INT(RTC.MINUTES);
CLK_MIN := CLK_H * 60 + CLK_M;
IF SCH_START < 0 THEN SCH_START := 0; END_IF;
IF SCH_START > 24 THEN SCH_START := 24; END_IF;
IF SCH_STOP < 0 THEN SCH_STOP := 0; END_IF;
IF SCH_STOP > 24 THEN SCH_STOP := 24; END_IF;
IF SCH_START <= SCH_STOP THEN
    SCHED_ON := CLK_MIN >= SCH_START * 60 AND CLK_MIN < SCH_STOP * 60;
ELSE
    SCHED_ON := CLK_MIN >= SCH_START * 60 OR CLK_MIN < SCH_STOP * 60;
END_IF;
HB_OUT := HB_OUT + 1;
IF HB_OUT > 30000 THEN
    HB_OUT := 0;
END_IF;
(* the floor: the unit runs when the floor asks for it (its own time window is not used then); the duct pressure set value
   comes from the floor's reset while that is enabled *)
BLDG_SCHED := BLDG_IN;
IF FLOOR_LINK THEN
    SCHED_ON := BLDG_SCHED;
END_IF;
IF FLOOR_LINK AND P_RST_EN_IN THEN
    SP_PE1_ACT := P_EXT_IN;
    IF SP_PE1_ACT > 150.0 THEN SP_PE1_ACT := 150.0; END_IF;
    IF SP_PE1_ACT < 50.0 THEN SP_PE1_ACT := 50.0; END_IF;
ELSE
    SP_PE1_ACT := SP_PE1;
END_IF;
IF HS10 THEN
    HS10_T := HS10_RUN;
    HS10 := FALSE;
ELSIF HS10_T > 0.0 THEN
    HS10_T := HS10_T - TS;
END_IF;
IF CLK_M <> MIN_PREV THEN
    IF MIN_PREV >= 0 AND OT_OK THEN
        DM_SUM := DM_SUM + OT;
        DM_CNT := DM_CNT + 1;
    END_IF;
    IF CLK_H < H_PREV THEN                     (* midnight: yesterday's mean *)
        DM_HSUM := DM_SUM;
        DM_HCNT := DM_CNT;
        DM_SUM := 0.0;
        DM_CNT := 0;
    END_IF;
    MIN_PREV := CLK_M;
    H_PREV := CLK_H;
END_IF;
IF DM_HCNT > 0 THEN
    OT_DAY := DM_HSUM / TO_REAL(DM_HCNT);
ELSE
    OT_DAY := 5.0;
END_IF;

(* ---- plant model: the unit has no I/O; it closes the loops with last cycle's outputs ---- *)
fbPlant(FZ01_CMD := fbFZ1.CMD, FZ02_CMD := fbFZ2.CMD, SF_CMD := fbSF.CMD, SF_SPD := fbSF.SPD,
        EF_CMD := fbEF.CMD, EF_SPD := fbEF.SPD, RO_CMD := fbRO.CMD, RO_SPD := fbRO.SPD, P1_CMD := fbP1.CMD,
        TV1 := fbTV1.POS, TV2 := fbTV2.POS, HEAT_MODE := HEAT_MODE, TOUT := TOUT, DT_LOAD := DT_LOAD,
        FF := FF, TS := TS, INJ_FREEZE := INJ_FREEZE, INJ_FIRE := INJ_FIRE, INJ_ESTOP := INJ_ESTOP,
        INJ_P1 := INJ_P1, INJ_SF := INJ_SF, INJ_EF := INJ_EF, INJ_FILTER := INJ_FILTER, INJ_ROTOR := INJ_ROTOR);
TE00 := fbPlant.TE00;
TE1 := fbPlant.TE1;
TE2 := fbPlant.TE2;
TE3 := fbPlant.TE3;
TE4 := fbPlant.TE4;
TE5 := fbPlant.TE5;
TE6 := fbPlant.TE6;
TE7 := fbPlant.TE7;
TE8 := fbPlant.TE8;
TE10_1 := fbPlant.TE10_1;
TE10_2 := fbPlant.TE10_2;
TE10_3 := fbPlant.TE10_3;
PE1 := fbPlant.PE1;
IF FLOOR_LINK THEN                  (* model: the open VAV boxes pull the duct pressure down; the fan control answers *)
    Q_FLOOR := Q_FLOOR_IN;
    rQn := Q_FLOOR / Q_DESIGN;
    IF rQn > 1.2 THEN rQn := 1.2; END_IF;
    IF rQn < 0.0 THEN rQn := 0.0; END_IF;
    PE1 := PE1 * (1.0 - PE1_DROP * rQn * rQn);
END_IF;
PE2 := fbPlant.PE2;
PDE1 := fbPlant.PDE1;
PDE2 := fbPlant.PDE2;
PDE3 := fbPlant.PDE3;
PDE4 := fbPlant.PDE4;
PDE10 := fbPlant.PDE10;
PDE20 := fbPlant.PDE20;
FA01 := fbPlant.FA01;
SB01 := fbPlant.SB01;
SF_FDB := fbPlant.SF_FDB;
EF_FDB := fbPlant.EF_FDB;
P1_FDB := fbPlant.P1_FDB;
SC3_OK := fbPlant.SC3_OK;
FZ1_POS := fbPlant.FZ01_POS;
FZ2_POS := fbPlant.FZ02_POS;
FZ1_OPN := fbPlant.FZ01_OPEN;
FZ1_CLS := fbPlant.FZ01_CLOSED;
FZ2_OPN := fbPlant.FZ02_OPEN;
FZ2_CLS := fbPlant.FZ02_CLOSED;
TV1_FB := fbPlant.TV1_FB;
TV2_FB := fbPlant.TV2_FB;
NSF := fbPlant.NSF;
NEF := fbPlant.NEF;
NRO := fbPlant.NRO;
FLOW := fbPlant.FLOW;

(* ---- inputs: sensor faults, outdoor value, room mean, flows, efficiency ---- *)
BAD_TE00 := TE00 < -120.0 OR TE00 > 120.0;
BAD_TE1 := TE1 < -120.0 OR TE1 > 120.0;
BAD_TE2 := TE2 < -120.0 OR TE2 > 120.0;
BAD_TE7 := TE7 < -120.0 OR TE7 > 120.0;
OT_OK := NOT BAD_TE00;
IF OT_OK THEN OT := TE00; ELSE OT := 0.0; END_IF;
ROOM_AVG := (TE10_1 + TE10_2 + TE10_3) / 3.0;
IF UNIT_RUN THEN
    Q_SUP := 350.0 * SQRT(MAX(PDE10, 0.0)) / 1000.0;
    Q_EXT := 350.0 * SQRT(MAX(PDE20, 0.0)) / 1000.0;
ELSE
    Q_SUP := 0.0;
    Q_EXT := 0.0;
END_IF;
IF UNIT_RUN AND SC3_CTRL >= 50.0 AND (TE7 - TE6) >= 3.0 THEN
    HRU_EFF := LIMIT(0.0, (TE3 - TE6) * 100.0 / (TE7 - TE6), 100.0);
ELSE
    HRU_EFF := 0.0;
END_IF;

(* ---- season and supply set value (extract air compensation) ---- *)
IF OT_DAY >= 11.0 THEN SEAS_AUTO := TRUE; END_IF;
IF OT_DAY <= 9.0 THEN SEAS_AUTO := FALSE; END_IF;
SEASON := SEASON_SEL = 2 OR (SEASON_SEL = 0 AND SEAS_AUTO);
IF BAD_TE7 THEN
    ACTIVE_SP := ST_FAULT_SP;
ELSIF TE7 <= ET_X1 THEN
    ACTIVE_SP := SP_Y1;
ELSIF TE7 >= ET_X2 THEN
    ACTIVE_SP := SP_Y2;
ELSE
    ACTIVE_SP := SP_Y1 + (TE7 - ET_X1) * (SP_Y2 - SP_Y1) / (ET_X2 - ET_X1);
END_IF;

(* ---- protection chain: ladder sheet FB_PROTECT ---- *)
fbProt(FA01 := FA01, SB01 := SB01, TE1 := TE1, TE2 := TE2, TE7 := TE7, RUN := UNIT_RUN, BAD_TE1 := BAD_TE1,
       BAD_TE2 := BAD_TE2, P1_FAULT := fbP1.FAULT, HN_PRES := HN_PRES, HN_TEMP := HN_TEMP,
       FREEZE_SP := FREEZE_SP, FIRE_T_SUP := FIRE_T_SUP, FIRE_T_EXT := FIRE_T_EXT, RESET := RST);
FRZ_L := fbProt.FRZ_L;
FIRE_L := fbProt.FIRE_L;
STOP_L := fbProt.STOP_L;
P1_L := fbProt.P1_L;
HNP_L := fbProt.HNP_L;
HNT_L := fbProt.HNT_L;
SFIRE_L := fbProt.SFIRE_L;
EFIRE_L := fbProt.EFIRE_L;
C_FRZ := fbProt.C_FRZ;
C_FIRE := fbProt.C_FIRE;
C_STOP := fbProt.C_STOP;
C_P1 := fbProt.C_P1;
C_HNP := fbProt.C_HNP;
C_HNT := fbProt.C_HNT;
C_SFIRE := fbProt.C_SFIRE;
C_EFIRE := fbProt.C_EFIRE;
TRIP := fbProt.TRIP;
FREEZE_GRP := fbProt.FREEZE_GRP;

(* ---- unit demand ---- *)
DEMAND := NOT TRIP AND (AOM = 1 OR (AOM = 2 AND (SCHED_ON OR HS10_T > 0.0)));
IF RST THEN
    SQ_ALARM := FALSE;
END_IF;

(* ---- start / stop step chain ---- *)
(* the step is a memory of the program (zSqStep); SQ_STEP is its copy for the page: a client's write into SQ_STEP
   is overwritten here and never reaches the chain (one write of 4 held the start step for good) *)
SQ_STEP := zSqStep;
IF TRIP THEN
    SQ_STEP := 0;                                   (* class A: stop at once, the interlocks close everything *)
ELSE
    IF SQ_STEP = 0 AND DEMAND AND NOT SQ_ALARM THEN
        SQ_STEP := 1;
    END_IF;
    IF SQ_STEP >= 1 AND SQ_STEP <= 6 AND NOT DEMAND THEN
        SQ_STEP := 7;
    END_IF;
END_IF;
IF SQ_STEP <> SQ_PREV THEN
    CASE SQ_PREV OF                                 (* how long the step just left took, s *)
    1: ST_D1 := SQ_T;
    2: ST_D2 := SQ_T;
    3: ST_D3 := SQ_T;
    4: ST_D4 := SQ_T;
    5: ST_D5 := SQ_T;
    6: ST_D6 := SQ_T;
    7: ST_D7 := SQ_T;
    8: ST_D8 := SQ_T;
    END_CASE;
    SQ_T := 0.0;
    SUP_T := 0.0;
    SETTLE_T := 0.0;
    RQ_AT := 1;
    TICK := 0.0;
    IF SQ_STEP = 1 THEN
        PH_NEED := OT <= PH_ST AND NOT SEASON;      (* pre-heat decided at the start *)
    END_IF;
    SQ_PREV := SQ_STEP;
END_IF;
SQ_T := SQ_T + TS;
RQ1 := FALSE;
RQ2 := FALSE;
RQ3 := FALSE;
RQ4 := FALSE;
RQ5 := FALSE;
CASE SQ_STEP OF
1:  (* DAMPERS OPEN *)
    SQ_N := 2; SETTLE := 2.0; TMAX := 60.0;
    RQ1 := fbFZ1.OPENED;
    RQ2 := fbFZ2.OPENED;
2:  (* EXTRACT FAN *)
    SQ_N := 2; SETTLE := 3.0; TMAX := 20.0;
    RQ1 := fbEF.STATE = 1;
    RQ2 := PE2 >= 10.0;
3:  (* SUPPLY FAN *)
    SQ_N := 2; SETTLE := 3.0; TMAX := 20.0;
    RQ1 := fbSF.STATE = 1;
    RQ2 := PE1 >= 10.0;
4:  (* PRESSURE UP *)
    SQ_N := 2; SETTLE := 5.0; TMAX := 120.0;
    RQ1 := ABS(PE2 - SP_PE2) <= 0.2 * SP_PE2;
    RQ2 := ABS(PE1 - SP_PE1_ACT) <= 0.2 * SP_PE1_ACT;
5:  (* PRE-HEAT when cold *)
    SQ_N := 2; SETTLE := 3.0; TMAX := 300.0;
    RQ1 := NOT PH_NEED OR fbP1.STATE = 1;
    RQ2 := NOT PH_NEED OR TE2 >= ACTIVE_SP - 2.0;
6:  (* RUN: holds; a lost requirement is supervised *)
    SQ_N := 3; SETTLE := 0.0; TMAX := 5.0;
    RQ1 := NOT fbEF.FAULT AND (fbEF.STATE = 1 OR fbEF.STATE = 3);     (* the fan module supervises its feedback *)
    RQ2 := NOT fbSF.FAULT AND (fbSF.STATE = 1 OR fbSF.STATE = 3);
    RQ3 := fbFZ1.OPENED AND fbFZ2.OPENED;
7:  (* FANS OFF *)
    SQ_N := 2; SETTLE := 2.0; TMAX := 40.0;
    RQ1 := NOT SF_FDB AND NSF <= 5.0;           (* no run feedback and the wheel has coasted down *)
    RQ2 := NOT EF_FDB AND NEF <= 5.0;
8:  (* RUN-ON, DAMPERS CLOSED *)
    SQ_N := 3; SETTLE := 1.0; TMAX := RUNON_S + 60.0;
    RQ1 := SQ_T >= RUNON_S;
    RQ2 := FZ1_CLS;
    RQ3 := FZ2_CLS;
ELSE
    SQ_N := 0; SETTLE := 0.0; TMAX := 0.0;
END_CASE;
IF SQ_N >= 1 AND NOT RQ1 THEN FBAD := 1;
ELSIF SQ_N >= 2 AND NOT RQ2 THEN FBAD := 2;
ELSIF SQ_N >= 3 AND NOT RQ3 THEN FBAD := 3;
ELSIF SQ_N >= 4 AND NOT RQ4 THEN FBAD := 4;
ELSIF SQ_N >= 5 AND NOT RQ5 THEN FBAD := 5;
ELSE FBAD := SQ_N + 1;
END_IF;
TICK := TICK + TS;
IF RQ_AT > FBAD THEN
    RQ_AT := FBAD;
ELSIF RQ_AT < FBAD AND TICK >= 0.5 THEN
    RQ_AT := RQ_AT + 1;
    TICK := 0.0;
END_IF;
IF SQ_STEP > 0 THEN
    IF NOT ((SUP_T > -0.001) AND (SUP_T < 1.0E6)) THEN
        SUP_T := 0.0;                               (* a written time below 0 (or no number) must not switch the
                                                       supervision off: -1E9 held it for good; strict compares,
                                                       true for no NaN *)
    END_IF;
    IF FBAD <= SQ_N THEN
        SUP_T := SUP_T + TS;
    ELSIF SQ_STEP = 6 THEN
        SUP_T := 0.0;
    END_IF;
    IF TMAX > 0.0 AND SUP_T >= TMAX AND NOT SQ_ALARM THEN
        SQ_ALARM := TRUE;                           (* class B: orderly stop, held until Reset *)
        AL_STEP := SQ_STEP;
        AL_REQ := FBAD;
        IF SQ_STEP <= 6 THEN
            SQ_STEP := 7;
        END_IF;
    END_IF;
    IF RQ_AT > SQ_N AND SQ_N > 0 AND SQ_STEP <> 6 AND SQ_STEP = SQ_PREV THEN
        SETTLE_T := SETTLE_T + TS;
        IF SETTLE_T >= SETTLE THEN
            IF SQ_STEP >= 8 THEN
                SQ_STEP := 0;
            ELSE
                SQ_STEP := SQ_STEP + 1;
            END_IF;
        END_IF;
    ELSE
        SETTLE_T := 0.0;
    END_IF;
END_IF;
IF SETTLE > 0.0 THEN SETTLE_PCT := SETTLE_T / SETTLE * 100.0; ELSE SETTLE_PCT := 0.0; END_IF;
IF TMAX > 0.0 THEN SUP_PCT := SUP_T / TMAX * 100.0; ELSE SUP_PCT := 0.0; END_IF;
UNIT_RUN := SQ_STEP >= 1 AND SQ_STEP <= 6;
zSqStep := SQ_STEP;
IF TRIP THEN UNIT_ST := 4;
ELSIF SQ_ALARM THEN UNIT_ST := 5;
ELSIF SQ_STEP = 6 THEN UNIT_ST := 2;
ELSIF SQ_STEP >= 1 AND SQ_STEP <= 5 THEN UNIT_ST := 1;
ELSIF SQ_STEP >= 7 THEN UNIT_ST := 3;
ELSE UNIT_ST := 0;
END_IF;
PREHEAT := PH_NEED AND SQ_STEP >= 1 AND SQ_STEP <= 5;
IF PREHEAT THEN
    HRU_HOLD_T := HRU_HOLD_S;
ELSIF HRU_HOLD_T > 0.0 THEN
    HRU_HOLD_T := HRU_HOLD_T - TS;
END_IF;
IF NOT UNIT_RUN THEN
    HRU_HOLD_T := 0.0;
END_IF;
HRU_HOLD := UNIT_RUN AND HRU_HOLD_T > 0.0 AND NOT SEASON;

(* ---- supply temperature sequence: one PI per stage, hand-over after 100 % / 0 % for 30 s ---- *)
TEMP_EN := SQ_STEP >= 4 AND SQ_STEP <= 6;
HEAT_ACT := NOT SEASON AND TEMP_EN;
COOL_ACTV := SEASON AND TEMP_EN;
IF OT_OK AND NOT BAD_TE7 AND TE7 <= OT - COOL_REC_H THEN COOL_REC := TRUE; END_IF;
IF TE7 >= OT + COOL_REC_H OR BAD_TE7 OR NOT OT_OK THEN COOL_REC := FALSE; END_IF;
ROT_COOLS := COOL_REC AND SEASON;
CCH_AVAIL := NOT SEASON AND HEAT_MODE;
HEAT_SIDE := (HEAT_ACT OR COOL_ACTV OR PREHEAT) AND NOT COOL_SIDE;
(* timers on last cycle's stage outputs. "Rotor at 100 %" counts only while the rotor stage itself controls:
   a higher stage holds the rotor at 100 %, and a timer that went on counting then would set that stage again
   in the cycle after it gave control back *)
IF HEAT_SIDE AND ((HRU_ACT AND SC3_SEQ >= 99.5) OR ROT_COOLS) THEN T_UP1 := T_UP1 + TS; ELSE T_UP1 := 0.0; END_IF;
IF HEAT_SIDE AND ST_CCH AND TV2_HEAT_SEQ >= 99.5 THEN T_UP2 := T_UP2 + TS; ELSE T_UP2 := 0.0; END_IF;
IF ST_CCH AND NOT ST_HC AND TV2_HEAT_SEQ <= 0.5 THEN T_DN_CCH := T_DN_CCH + TS; ELSE T_DN_CCH := 0.0; END_IF;
IF ST_HC AND NOT PREHEAT AND TV1_SEQ <= 0.5 THEN T_DN_HC := T_DN_HC + TS; ELSE T_DN_HC := 0.0; END_IF;
IF COOL_SIDE AND HRU_ACT AND SC3_SEQ >= 99.5 THEN T_UPC := T_UPC + TS; ELSE T_UPC := 0.0; END_IF;
IF ST_COOL AND TV2_COOL_SEQ <= 0.5 THEN T_DN_COOL := T_DN_COOL + TS; ELSE T_DN_COOL := 0.0; END_IF;
IF COOL_ACTV AND TV1_SEQ <= 0.5 AND TV2_HEAT_SEQ <= 0.5 AND (ROT_COOLS OR SC3_SEQ <= 0.5)
   AND TE2 > ACTIVE_SP + NZ THEN
    T_CSET := T_CSET + TS;
ELSE
    T_CSET := 0.0;
END_IF;
IF COOL_SIDE AND TV2_COOL_SEQ <= 0.5 AND (NOT ROT_COOLS OR SC3_SEQ <= 0.5) AND TE2 < ACTIVE_SP - NZ THEN
    T_CRES := T_CRES + TS;
ELSE
    T_CRES := 0.0;
END_IF;
(* stages: latches, reset dominant *)
IF HEAT_SIDE AND CCH_AVAIL AND (T_UP1 >= STAGE_UP OR PREHEAT) THEN ST_CCH := TRUE; END_IF;
IF (T_DN_CCH >= STAGE_DN AND NOT ROT_COOLS) OR NOT CCH_AVAIL OR NOT HEAT_SIDE THEN ST_CCH := FALSE; END_IF;
IF HEAT_SIDE AND (PREHEAT OR (CCH_AVAIL AND T_UP2 >= STAGE_UP) OR (NOT CCH_AVAIL AND T_UP1 >= STAGE_UP)) THEN
    ST_HC := TRUE;
END_IF;
IF (T_DN_HC >= STAGE_DN AND (CCH_AVAIL OR NOT ROT_COOLS)) OR NOT HEAT_SIDE THEN ST_HC := FALSE; END_IF;
IF T_CSET >= STAGE_UP THEN COOL_SIDE := TRUE; END_IF;
IF T_CRES >= STAGE_DN OR NOT COOL_ACTV THEN COOL_SIDE := FALSE; END_IF;
IF COOL_SIDE THEN HEAT_SIDE := FALSE; END_IF;
IF COOL_SIDE AND (NOT ROT_COOLS OR T_UPC >= STAGE_UP) THEN ST_COOL := TRUE; END_IF;
IF (ROT_COOLS AND T_DN_COOL >= STAGE_DN) OR NOT COOL_SIDE THEN ST_COOL := FALSE; END_IF;
HRU_ACT := (HEAT_SIDE AND NOT ROT_COOLS AND NOT ST_CCH AND NOT ST_HC) OR (COOL_SIDE AND ROT_COOLS AND NOT ST_COOL);
CCH_ACT := HEAT_SIDE AND ST_CCH AND NOT ST_HC;
HC_ACT := HEAT_SIDE AND ST_HC;
COOL_ACT := COOL_SIDE AND ST_COOL;
ROT_HELD := (HEAT_SIDE AND NOT ROT_COOLS AND (ST_CCH OR ST_HC)) OR (COOL_SIDE AND ROT_COOLS AND ST_COOL);
IF HEAT_MODE THEN rPhv := PH_VALVE_HM; ELSE rPhv := PH_VALVE; END_IF;
(* the controllers: a stage not in control, or whose device is not in Auto, follows (bumpless) *)
rRotFull := 1.0 - EXP(-(100.0 - ROT_N0) / ROT_NK);     (* recovery at full speed, as a part of the curve's end value *)
IF NOT ROT_LIN THEN                                     (* share of the full recovery at the actual speed *)
    rRotShare := fbRO.SPD;
ELSIF fbRO.SPD <= ROT_N0 THEN
    rRotShare := 0.0;
ELSE
    rRotShare := LIMIT(0.0, 100.0 * (1.0 - EXP(-(fbRO.SPD - ROT_N0) / ROT_NK)) / rRotFull, 100.0);
END_IF;
IF RO_MODE <> 2 THEN
    fbHRU(PV := TE2, SP := ACTIVE_SP, KP := HRU_KP, TI := HRU_TI, DZ := T_DZ, REV := COOL_SIDE, EN := FALSE,
          TRK := rRotShare, LO := 0.0, HI := 100.0, TS := TS);
ELSIF ROT_HELD THEN
    fbHRU(PV := TE2, SP := ACTIVE_SP, KP := HRU_KP, TI := HRU_TI, DZ := T_DZ, REV := COOL_SIDE, EN := HRU_ACT,
          TRK := 100.0, LO := 0.0, HI := 100.0, TS := TS);
ELSE
    fbHRU(PV := TE2, SP := ACTIVE_SP, KP := HRU_KP, TI := HRU_TI, DZ := T_DZ, REV := COOL_SIDE, EN := HRU_ACT,
          TRK := 0.0, LO := 0.0, HI := 100.0, TS := TS);
END_IF;
IF HRU_ACT THEN
    SC3_SEQ := fbHRU.Y;
ELSIF ROT_HELD THEN
    SC3_SEQ := 100.0;
ELSE
    SC3_SEQ := 0.0;
END_IF;
IF TV2_MODE <> 2 THEN
    fbCCH(PV := TE2, SP := ACTIVE_SP, KP := CCH_KP, TI := CCH_TI, DZ := T_DZ, REV := FALSE, EN := FALSE,
          TRK := fbTV2.POS, LO := 0.0, HI := 100.0, TS := TS);
    fbCOOL(PV := TE2, SP := ACTIVE_SP, KP := COOL_KP, TI := COOL_TI, DZ := T_DZ, REV := TRUE, EN := FALSE,
           TRK := fbTV2.POS, LO := 0.0, HI := 100.0, TS := TS);
ELSE
    IF ST_CCH AND ST_HC THEN
        fbCCH(PV := TE2, SP := ACTIVE_SP, KP := CCH_KP, TI := CCH_TI, DZ := T_DZ, REV := FALSE, EN := CCH_ACT,
              TRK := 100.0, LO := 0.0, HI := 100.0, TS := TS);
    ELSE
        fbCCH(PV := TE2, SP := ACTIVE_SP, KP := CCH_KP, TI := CCH_TI, DZ := T_DZ, REV := FALSE, EN := CCH_ACT,
              TRK := 0.0, LO := 0.0, HI := 100.0, TS := TS);
    END_IF;
    fbCOOL(PV := TE2, SP := ACTIVE_SP, KP := COOL_KP, TI := COOL_TI, DZ := T_DZ, REV := TRUE, EN := COOL_ACT,
           TRK := 0.0, LO := 0.0, HI := 100.0, TS := TS);
END_IF;
IF CCH_ACT THEN
    TV2_HEAT_SEQ := fbCCH.Y;
ELSIF ST_CCH AND ST_HC THEN
    TV2_HEAT_SEQ := 100.0;
ELSE
    TV2_HEAT_SEQ := 0.0;
END_IF;
IF COOL_ACT THEN
    TV2_COOL_SEQ := fbCOOL.Y;
ELSE
    TV2_COOL_SEQ := 0.0;
END_IF;
TV2_SEQ := TV2_HEAT_SEQ + TV2_COOL_SEQ;
IF TV1_MODE <> 2 THEN
    fbHC(PV := TE2, SP := ACTIVE_SP, KP := HC_KP, TI := HC_TI, DZ := T_DZ, REV := FALSE, EN := FALSE,
         TRK := fbTV1.POS, LO := 0.0, HI := 100.0, TS := TS);
ELSIF PREHEAT THEN
    fbHC(PV := TE2, SP := ACTIVE_SP, KP := HC_KP, TI := HC_TI, DZ := T_DZ, REV := FALSE, EN := FALSE,
         TRK := rPhv, LO := 0.0, HI := 100.0, TS := TS);
ELSIF xPhPrev THEN                 (* first cycle after the pre-heat: the controller starts from PH_START, not
                                      from the pre-heat load, which is far above what the running unit needs *)
    fbHC(PV := TE2, SP := ACTIVE_SP, KP := HC_KP, TI := HC_TI, DZ := T_DZ, REV := FALSE, EN := FALSE,
         TRK := MIN(rPhv, PH_START), LO := 0.0, HI := 100.0, TS := TS);
ELSE
    fbHC(PV := TE2, SP := ACTIVE_SP, KP := HC_KP, TI := HC_TI, DZ := T_DZ, REV := FALSE, EN := HC_ACT,
         TRK := 0.0, LO := 0.0, HI := 100.0, TS := TS);
END_IF;
xPhPrev := PREHEAT;
IF PREHEAT THEN
    TV1_SEQ := rPhv;
ELSIF HC_ACT THEN
    TV1_SEQ := fbHC.Y;
ELSE
    TV1_SEQ := 0.0;
END_IF;
IF PREHEAT THEN TSTAGE := 9;
ELSIF HRU_ACT AND NOT COOL_SIDE THEN TSTAGE := 1;
ELSIF CCH_ACT THEN TSTAGE := 2;
ELSIF HC_ACT THEN TSTAGE := 3;
ELSIF HRU_ACT THEN TSTAGE := 4;
ELSIF COOL_ACT THEN TSTAGE := 5;
ELSE TSTAGE := 0;
END_IF;
(* rotor: start-up hold, frost limit *)
(* The stage output SC3_SEQ is the wanted share of the rotor's full recovery; the speed for it comes from the
   inverse of the recovery curve (nothing below ROT_N0 % speed, steep just above, flat near full speed).
   With the speed as the stage output the loop gain changes many times over the range and the stage swings
   in mild weather. *)
IF (PREHEAT OR HRU_HOLD) AND NOT SEASON THEN
    SC3_FIN := 100.0;
ELSIF NOT ROT_LIN THEN
    SC3_FIN := SC3_SEQ;                                 (* curve not known: the stage output is the speed *)
ELSIF SC3_SEQ <= 0.0 THEN
    SC3_FIN := 0.0;
ELSE
    SC3_FIN := LIMIT(0.0, ROT_N0 - ROT_NK * LN(1.0 - rRotFull * MIN(SC3_SEQ, 100.0) / 100.0), 100.0);
END_IF;
PDE4_SP := 100.0 + 2.0 * fbEF.SPD;
FROST_COND := UNIT_RUN AND TE6 <= 0.0 AND PDE4 > PDE4_SP;
IF FROST_COND THEN
    FROST_T := 300.0;
ELSIF FROST_T > 0.0 THEN
    FROST_T := FROST_T - TS;
END_IF;
FROST_ACT := FROST_T > 0.0;
IF NOT UNIT_RUN THEN
    SC3_CTRL := 0.0;
ELSIF FROST_ACT THEN
    SC3_CTRL := MIN(SC3_FIN, FROST_LIM);
ELSE
    SC3_CTRL := SC3_FIN;
END_IF;
(* heating coil return water: kept above COIL_ST at all times; 100 % with the freeze group *)
IF TE1 - COIL_ST < 10.0 THEN COIL_EN := TRUE; END_IF;
IF TE1 - COIL_ST > 12.0 THEN COIL_EN := FALSE; END_IF;
IF FREEZE_GRP THEN
    fbCOIL(PV := TE1, SP := COIL_ST, KP := COIL_KP, TI := COIL_TI, DZ := 0.1, REV := FALSE, EN := FALSE,
           TRK := 100.0, LO := 0.0, HI := 100.0, TS := TS);
ELSE
    fbCOIL(PV := TE1, SP := COIL_ST, KP := COIL_KP, TI := COIL_TI, DZ := 0.1, REV := FALSE, EN := COIL_EN,
           TRK := 0.0, LO := 0.0, HI := 100.0, TS := TS);
END_IF;
IF FREEZE_GRP OR COIL_EN THEN
    COIL_CTRL := fbCOIL.Y;
ELSE
    COIL_CTRL := 0.0;
END_IF;

(* ---- pump P1 ---- *)
IF OT <= P1_START_OT THEN P1_OT_NEED := TRUE; END_IF;
IF OT >= P1_STOP_OT THEN P1_OT_NEED := FALSE; END_IF;
IF UNIT_RUN AND TE6 <= P1_START_OT THEN P1_AIR_NEED := TRUE; END_IF;
IF NOT UNIT_RUN OR TE6 >= P1_STOP_OT THEN P1_AIR_NEED := FALSE; END_IF;
IF TE1 <= P1_START_TE1 OR BAD_TE1 THEN P1_WAT_NEED := TRUE; END_IF;
IF NOT BAD_TE1 AND TE1 >= P1_STOP_TE1 THEN P1_WAT_NEED := FALSE; END_IF;
P1_NEED := P1_OT_NEED OR P1_AIR_NEED OR P1_WAT_NEED OR fbTV1.POS > 0.5 OR FREEZE_GRP OR PREHEAT;
IF P1_NEED THEN
    P1_OFF_T := P1_OFF_DELAY;
ELSIF P1_OFF_T > 0.0 THEN
    P1_OFF_T := P1_OFF_T - TS;
END_IF;
P1_AUTO := P1_NEED OR P1_OFF_T > 0.0;

(* ---- automatic commands of the devices ---- *)
FZ1_AC := (SQ_STEP >= 1 AND SQ_STEP <= 7) OR (SQ_STEP = 8 AND SQ_T < RUNON_S);
FZ2_AC := FZ1_AC;
EF_AC := SQ_STEP >= 2 AND SQ_STEP <= 6;
SF_AC := SQ_STEP >= 3 AND SQ_STEP <= 6;
(* duct pressure: speed of a fan in Auto from its PI; out of Auto the PI follows the fan *)
IF SF_MODE = 2 THEN
    fbPSF(PV := PE1, SP := SP_PE1_ACT, KP := FAN_KP, TI := FAN_TI, DZ := 1.0, REV := FALSE, EN := fbSF.CMD,
          TRK := FAN_MIN, LO := FAN_MIN, HI := FAN_MAX, TS := TS);
ELSE
    fbPSF(PV := PE1, SP := SP_PE1_ACT, KP := FAN_KP, TI := FAN_TI, DZ := 1.0, REV := FALSE, EN := FALSE,
          TRK := fbSF.SPD, LO := FAN_MIN, HI := FAN_MAX, TS := TS);
END_IF;
IF EF_MODE = 2 THEN
    fbPEF(PV := PE2, SP := SP_PE2, KP := FAN_KP, TI := FAN_TI, DZ := 1.0, REV := FALSE, EN := fbEF.CMD,
          TRK := FAN_MIN, LO := FAN_MIN, HI := FAN_MAX, TS := TS);
ELSE
    fbPEF(PV := PE2, SP := SP_PE2, KP := FAN_KP, TI := FAN_TI, DZ := 1.0, REV := FALSE, EN := FALSE,
          TRK := fbEF.SPD, LO := FAN_MIN, HI := FAN_MAX, TS := TS);
END_IF;
SF_AV := fbPSF.Y;
EF_AV := fbPEF.Y;
RO_AC := SC3_CTRL > 1.0;
RO_AV := SC3_CTRL;
P1_AC := P1_AUTO;
P1_AV := 100.0;
IF UNIT_RUN THEN
    TV1_AV := MAX(TV1_SEQ, COIL_CTRL);
    TV2_AV := TV2_SEQ;
ELSE
    TV1_AV := COIL_CTRL;
    TV2_AV := 0.0;
END_IF;

(* ---- device control modules; interlocks win over Manual ---- *)
fbFZ1(MODE := FZ1_MODE, AUTO_CMD := FZ1_AC, ILK := TRIP, FB_OPEN := FZ1_OPN, FB_CLOSED := FZ1_CLS, SUP_T := 45.0,
      RESET := RST, TS := TS, MAN_CMD := FZ1_MCMD);
fbFZ2(MODE := FZ2_MODE, AUTO_CMD := FZ2_AC, ILK := TRIP, FB_OPEN := FZ2_OPN, FB_CLOSED := FZ2_CLS, SUP_T := 45.0,
      RESET := RST, TS := TS, MAN_CMD := FZ2_MCMD);
(* fans: never against a closed damper (end switches), never on a trip, and a fault of either fan stops BOTH at the
   device, beside the step chain (before, the other fan stopped only through the chain's supervision and step 7:
   a held chain kept it running). FAN_FLT is the faults of the last call: the other fan
   stops one call (0.1 s) after the faulted one *)
FAN_FLT := fbEF.FAULT OR fbSF.FAULT;
fbEF(MODE := EF_MODE, AUTO_CMD := EF_AC, AUTO_SPD := EF_AV, ILK := TRIP OR NOT (FZ1_OPN AND FZ2_OPN) OR FAN_FLT,
     ILK_CMD := FALSE, ILK_SPD := 0.0, FDB := EF_FDB, DRV_OK := TRUE, SUP_T := 15.0, MIN_SPD := 0.0,
     MAX_SPD := 100.0, RESET := RST, TS := TS, MAN_CMD := EF_MCMD, MAN_SPD := EF_MSPD);
fbSF(MODE := SF_MODE, AUTO_CMD := SF_AC, AUTO_SPD := SF_AV, ILK := TRIP OR NOT (FZ1_OPN AND FZ2_OPN) OR FAN_FLT,
     ILK_CMD := FALSE, ILK_SPD := 0.0, FDB := SF_FDB, DRV_OK := TRUE, SUP_T := 15.0, MIN_SPD := 0.0,
     MAX_SPD := 100.0, RESET := RST, TS := TS, MAN_CMD := SF_MCMD, MAN_SPD := SF_MSPD);
(* rotor: only with supply air moving *)
fbRO(MODE := RO_MODE, AUTO_CMD := RO_AC, AUTO_SPD := RO_AV, ILK := TRIP OR NOT SF_FDB,
     ILK_CMD := FALSE, ILK_SPD := 0.0, FDB := NRO > 2.0, DRV_OK := SC3_OK, SUP_T := 40.0, MIN_SPD := 0.0,
     MAX_SPD := 100.0, RESET := RST, TS := TS, MAN_CMD := RO_MCMD, MAN_SPD := RO_MSPD);
(* pump: the freeze group forces it on *)
fbP1(MODE := P1_MODE, AUTO_CMD := P1_AC, AUTO_SPD := 100.0, ILK := FREEZE_GRP, ILK_CMD := TRUE, ILK_SPD := 100.0,
     FDB := P1_FDB, DRV_OK := TRUE, SUP_T := 15.0, MIN_SPD := 100.0, MAX_SPD := 100.0, RESET := RST, TS := TS,
     MAN_CMD := P1_MCMD, MAN_SPD := P1_MSPD);
(* heating valve: the freeze group opens it fully; cooling valve: a trip closes it *)
fbTV1(MODE := TV1_MODE, AUTO_POS := TV1_AV, ILK := FREEZE_GRP, ILK_POS := 100.0, FDB_POS := TV1_FB,
      RESET := RST, TS := TS, MAN_POS := TV1_MPOS, SUP_T := 150.0, TOL := 5.0);
fbTV2(MODE := TV2_MODE, AUTO_POS := TV2_AV, ILK := TRIP, ILK_POS := 0.0, FDB_POS := TV2_FB,
      RESET := RST, TS := TS, MAN_POS := TV2_MPOS, SUP_T := 150.0, TOL := 5.0);

(* ---- device states for the page ---- *)
SF_CMD := fbSF.CMD; SF_SPD := fbSF.SPD; SF_ST := fbSF.STATE; SF_FLT := fbSF.FAULT; SF_ILK := fbSF.ILK_ON;
SF_H := fbSF.HOURS; SF_N := fbSF.STARTS; SF_SUP := fbSF.SUP;
EF_CMD := fbEF.CMD; EF_SPD := fbEF.SPD; EF_ST := fbEF.STATE; EF_FLT := fbEF.FAULT; EF_ILK := fbEF.ILK_ON;
EF_H := fbEF.HOURS; EF_N := fbEF.STARTS; EF_SUP := fbEF.SUP;
P1_CMD := fbP1.CMD; P1_SPD := fbP1.SPD; P1_ST := fbP1.STATE; P1_FLT := fbP1.FAULT; P1_ILK := fbP1.ILK_ON;
P1_H := fbP1.HOURS; P1_N := fbP1.STARTS; P1_SUP := fbP1.SUP;
RO_CMD := fbRO.CMD; RO_SPD := fbRO.SPD; RO_ST := fbRO.STATE; RO_FLT := fbRO.FAULT; RO_ILK := fbRO.ILK_ON;
RO_H := fbRO.HOURS; RO_N := fbRO.STARTS; RO_SUP := fbRO.SUP;
TV1_POS := fbTV1.POS; TV1_ST := fbTV1.STATE; TV1_FLT := fbTV1.FAULT; TV1_ILK := fbTV1.ILK_ON;
TV1_H := fbTV1.HOURS; TV1_N := fbTV1.STARTS; TV1_SUP := fbTV1.SUP;
TV2_POS := fbTV2.POS; TV2_ST := fbTV2.STATE; TV2_FLT := fbTV2.FAULT; TV2_ILK := fbTV2.ILK_ON;
TV2_H := fbTV2.HOURS; TV2_N := fbTV2.STARTS; TV2_SUP := fbTV2.SUP;
FZ1_CMD := fbFZ1.CMD; FZ1_ST := fbFZ1.STATE; FZ1_FLT := fbFZ1.FAULT; FZ1_ILK := fbFZ1.ILK_ON;
FZ1_H := fbFZ1.HOURS; FZ1_N := fbFZ1.STARTS; FZ1_SUP := fbFZ1.SUP;
FZ2_CMD := fbFZ2.CMD; FZ2_ST := fbFZ2.STATE; FZ2_FLT := fbFZ2.FAULT; FZ2_ILK := fbFZ2.ILK_ON;
FZ2_H := fbFZ2.HOURS; FZ2_N := fbFZ2.STARTS; FZ2_SUP := fbFZ2.SUP;
N_MAN := 0;
IF SF_MODE <> 2 THEN N_MAN := N_MAN + 1; END_IF;
IF EF_MODE <> 2 THEN N_MAN := N_MAN + 1; END_IF;
IF P1_MODE <> 2 THEN N_MAN := N_MAN + 1; END_IF;
IF RO_MODE <> 2 THEN N_MAN := N_MAN + 1; END_IF;
IF TV1_MODE <> 2 THEN N_MAN := N_MAN + 1; END_IF;
IF TV2_MODE <> 2 THEN N_MAN := N_MAN + 1; END_IF;
IF FZ1_MODE <> 2 THEN N_MAN := N_MAN + 1; END_IF;
IF FZ2_MODE <> 2 THEN N_MAN := N_MAN + 1; END_IF;

(* ---- alarms: 1-8 class A (stop the unit), 9-21 class B (fault), 22-25 class C (service) ---- *)
ALC[1] := FRZ_L;
ALC[2] := FIRE_L;
ALC[3] := STOP_L;
ALC[4] := P1_L;
ALC[5] := HNP_L;
ALC[6] := HNT_L;
ALC[7] := SFIRE_L;
ALC[8] := EFIRE_L;
ALC[9] := SF_FLT;
ALC[10] := EF_FLT;
ALC[11] := RO_FLT;
ALC[12] := FZ1_FLT;
ALC[13] := FZ2_FLT;
ALC[14] := TV1_FLT;
ALC[15] := TV2_FLT;
ALC[16] := SQ_ALARM;
ALC[17] := SQ_STEP = 6 AND ABS(TE2 - ACTIVE_SP) > 5.0;
ALC[18] := SQ_STEP = 6 AND ABS(PE1 - SP_PE1_ACT) > 0.25 * SP_PE1_ACT;
ALC[19] := SQ_STEP = 6 AND ABS(PE2 - SP_PE2) > 0.25 * SP_PE2;
ALC[20] := BAD_TE00;
ALC[21] := FROST_COND;
ALC[22] := SQ_STEP = 6 AND PDE3 > 10.0 + 1.4 * SF_SPD;
ALC[23] := SQ_STEP = 6 AND PDE1 > 10.0 + 1.4 * SF_SPD;
ALC[24] := SQ_STEP = 6 AND PDE2 > 10.0 + 1.4 * EF_SPD;
ALC[25] := N_MAN > 0;
N_A := 0;
N_B := 0;
N_C := 0;
N_UNACK := 0;
FOR iA := 1 TO 25 DO
    IF ALC[iA] THEN
        ALD[iA] := ALD[iA] + TS;
    ELSE
        ALD[iA] := 0.0;
    END_IF;
    IF ALC[iA] AND ALD[iA] >= ALDLY[iA] THEN
        IF NOT ALA[iA] THEN
            ALU[iA] := TRUE;                        (* a new alarm waits for acknowledgement *)
        END_IF;
        ALA[iA] := TRUE;
    ELSE
        ALA[iA] := FALSE;
    END_IF;
    IF ACK THEN
        ALU[iA] := FALSE;
    END_IF;
    IF ALA[iA] AND ALU[iA] THEN
        ALS[iA] := 1;
    ELSIF ALA[iA] THEN
        ALS[iA] := 2;
    ELSIF ALU[iA] THEN
        ALS[iA] := 3;
    ELSE
        ALS[iA] := 0;
    END_IF;
    IF ALA[iA] THEN
        IF iA <= 8 THEN
            N_A := N_A + 1;
        ELSIF iA <= 21 THEN
            N_B := N_B + 1;
        ELSE
            N_C := N_C + 1;
        END_IF;
    END_IF;
    IF ALU[iA] THEN
        N_UNACK := N_UNACK + 1;
    END_IF;
END_FOR;
AL01 := ALS[1]; AL02 := ALS[2]; AL03 := ALS[3]; AL04 := ALS[4]; AL05 := ALS[5];
AL06 := ALS[6]; AL07 := ALS[7]; AL08 := ALS[8]; AL09 := ALS[9]; AL10 := ALS[10];
AL11 := ALS[11]; AL12 := ALS[12]; AL13 := ALS[13]; AL14 := ALS[14]; AL15 := ALS[15];
AL16 := ALS[16]; AL17 := ALS[17]; AL18 := ALS[18]; AL19 := ALS[19]; AL20 := ALS[20];
AL21 := ALS[21]; AL22 := ALS[22]; AL23 := ALS[23]; AL24 := ALS[24]; AL25 := ALS[25];

(* ---- fan blades on the page: two phases while running ---- *)
ANIM_T := ANIM_T + TS;
IF ANIM_T >= 0.5 THEN
    ANIM_T := 0.0;
    ANIM := NOT ANIM;
END_IF;
(* panel on the Overview page: closes by itself 5 min after it was opened or changed *)
IF POP <> POP_OLD THEN POP_T := 0.0; POP_OLD := POP; END_IF;
IF POP <> 0 THEN
    POP_T := POP_T + TS;
    IF POP_T >= 300.0 THEN POP := 0; END_IF;
END_IF;
ANIM_NT := ANIM_NT + TS;
IF ANIM_NT >= 0.4 THEN
    ANIM_NT := 0.0;
    ANIM_N := ANIM_N + 1;
    IF ANIM_N > 2 THEN ANIM_N := 0; END_IF;
END_IF;
(* fans and rotor on the page: one phase step per 0.3 s at full speed (the page reads values about every 0.25 s),
   slower with the actual speed; the fans keep a base rate so a slow fan still visibly turns *)
IF NSF > 1.0 THEN SF_PHT := SF_PHT + TS * (0.3 + 0.7 * NSF / 100.0); END_IF;
IF SF_PHT >= 0.3 THEN SF_PHT := 0.0; SF_PH := SF_PH + 1; IF SF_PH > 3 THEN SF_PH := 0; END_IF; END_IF;
IF NEF > 1.0 THEN EF_PHT := EF_PHT + TS * (0.3 + 0.7 * NEF / 100.0); END_IF;
IF EF_PHT >= 0.3 THEN EF_PHT := 0.0; EF_PH := EF_PH + 1; IF EF_PH > 3 THEN EF_PH := 0; END_IF; END_IF;
IF NRO > 1.0 THEN RO_PHT := RO_PHT + TS * NRO / 100.0; END_IF;
IF RO_PHT >= 0.3 THEN RO_PHT := 0.0; RO_PH := RO_PH + 1; IF RO_PH > 3 THEN RO_PH := 0; END_IF; END_IF;

(* ---- values out over MQTT ---- *)
AHU_TE00 := TE00;
AHU_TE2 := TE2;
AHU_SP := ACTIVE_SP;
AHU_TE1 := TE1;
AHU_TE7 := TE7;
AHU_ROOM := ROOM_AVG;
AHU_PE1 := PE1;
AHU_PE2 := PE2;
AHU_SF := SF_SPD;
AHU_EF := EF_SPD;
AHU_SC3 := RO_SPD;
AHU_TV1 := TV1_POS;
AHU_TV2 := TV2_POS;
AHU_STEP := TO_REAL(SQ_STEP);
AHU_STATE := TO_REAL(UNIT_ST);
AHU_STAGE := TO_REAL(TSTAGE);
AHU_NA := TO_REAL(N_A);
AHU_NB := TO_REAL(N_B);
AHU_NC := TO_REAL(N_C);
AHU_TRIP := TRIP;
AHU_SF_RUN := SF_ST = 1;
AHU_EF_RUN := EF_ST = 1;
AHU_P1_RUN := P1_ST = 1;
AHU_DMP_OPEN := FZ1_OPN AND FZ2_OPN;
