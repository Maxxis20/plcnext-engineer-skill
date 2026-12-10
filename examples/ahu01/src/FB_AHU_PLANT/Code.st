(* AHU01 plant model (README.md, "Plant model"): algebra and first-order lags, 100 ms cycle.
   Simplified: no sensor noise, constant rotor efficiency curve, heating coil effectiveness EPS_H 0.35 instead
   of the weak fit 0.16 (with 0.16 the coil cannot reach the set value at -5 degC), damper stroke 30 s, intake
   sensor lag 120 s while running. FF speeds up the slow thermal lags (room, return water, sensors off). *)
rTsf := TS * FF;

(* ---- actuators ---- *)
IF FZ01_CMD THEN rX := 100.0; ELSE rX := 0.0; END_IF;
rFz1(X := rX, RATE := 100.0 / DAMP_T, TS := TS);
IF FZ02_CMD THEN rX := 100.0; ELSE rX := 0.0; END_IF;
rFz2(X := rX, RATE := 100.0 / DAMP_T, TS := TS);
FZ01_POS := rFz1.Y;
FZ02_POS := rFz2.Y;
FZ01_OPEN := FZ01_POS >= 98.0;
FZ01_CLOSED := FZ01_POS <= 2.0;
FZ02_OPEN := FZ02_POS >= 98.0;
FZ02_CLOSED := FZ02_POS <= 2.0;
IF SF_CMD THEN rX := SF_SPD; ELSE rX := 0.0; END_IF;
rSf(X := rX, RATE := 100.0 / 30.0, TS := TS);
NSF := rSf.Y;
IF EF_CMD THEN rX := EF_SPD; ELSE rX := 0.0; END_IF;
rEf(X := rX, RATE := 100.0 / 30.0, TS := TS);
NEF := rEf.Y;
IF RO_CMD THEN rX := RO_SPD; ELSE rX := 0.0; END_IF;
rRo(X := rX, RATE := 100.0 / 30.0, TS := TS);
NRO := rRo.Y;
rTv1(X := TV1, RATE := 100.0 / VALVE_T, TS := TS);
rTv2(X := TV2, RATE := 100.0 / VALVE_T, TS := TS);
TV1_FB := rTv1.Y;
TV2_FB := rTv2.Y;
(* run feedback as a drive gives it: gone with the command, not when the wheel has coasted down (a stop from
   full speed takes longer than the modules' supervision time and latched a false fault) *)
SF_FDB := SF_CMD AND NSF > 5.0 AND NOT INJ_SF;
EF_FDB := EF_CMD AND NEF > 5.0 AND NOT INJ_EF;
P1_FDB := P1_CMD AND NOT INJ_P1;
SC3_OK := NOT INJ_ROTOR;
FA01 := NOT INJ_FIRE;
SB01 := NOT INJ_ESTOP;

(* ---- air side: speed times damper opening; pressures with the square of the speed ---- *)
rFs := NSF * FZ01_POS / 100.0;
rFe := NEF * FZ02_POS / 100.0;
FLOW := rFs > 15.0 AND rFe > 15.0;
lPe1(X := 368.0 * (rFs / 100.0) * (rFs / 100.0) + 1.5, TAU := 5.0, TS := TS);
lPe2(X := 491.0 * (rFe / 100.0) * (rFe / 100.0) + 1.5, TAU := 5.0, TS := TS);
lPd10(X := 1627.0 * (rFs / 100.0) * (rFs / 100.0) + 8.0, TAU := 5.0, TS := TS);
lPd20(X := 2182.0 * (rFe / 100.0) * (rFe / 100.0) + 8.0, TAU := 5.0, TS := TS);
PE1 := lPe1.Y;
PE2 := lPe2.Y;
PDE10 := lPd10.Y;
PDE20 := lPd20.Y;
rDp := 2182.0 * (rFe / 100.0) * (rFe / 100.0);
IF rDp > 1.0 THEN
    rX := 4.908 * EXP(0.452 * LN(rDp)) + 1.5;
ELSE
    rX := 1.5;
END_IF;
lPd4(X := rX, TAU := 5.0, TS := TS);
PDE4 := lPd4.Y;
rX := 150.0 * (rFs / 100.0) * (rFs / 100.0);
PDE1 := rX + 1.0;
IF INJ_FILTER THEN
    PDE3 := 2.5 * rX + 1.0;
ELSE
    PDE3 := rX + 1.0;
END_IF;
PDE2 := 150.0 * (rFe / 100.0) * (rFe / 100.0) + 1.0;

(* room: base level and outdoor slope from the data, supply air coupling 0.3 and 3 h time constant assumed *)
rX := 20.69 + 0.057 * TOUT + DT_LOAD;
IF FLOW THEN
    rX := rX + 0.3 * (TE2 - 20.69) + 0.35;
END_IF;
lTr(X := rX, TAU := 10800.0, TS := rTsf);
TR := lTr.Y;
TE10_1 := TR + 0.8;
TE10_2 := TR + 0.2;
TE10_3 := TR - 1.0;

(* ---- temperatures: running targets from the model, stopped values from the data ---- *)
TE00 := TOUT;
IF FLOW THEN
    lTe6(X := TOUT, TAU := 120.0, TS := rTsf);
    lTe7(X := TR - 0.42, TAU := 300.0, TS := rTsf);
ELSE
    lTe6(X := 11.0 + 0.3 * TOUT, TAU := 3600.0, TS := rTsf);
    lTe7(X := TR - 3.2, TAU := 3000.0, TS := rTsf);
END_IF;
TE6 := lTe6.Y;
TE7 := lTe7.Y;
IF NRO <= 17.5 OR NOT FLOW THEN
    rEta := 0.0;
ELSE
    rEta := 0.616 * (1.0 - EXP(-(NRO - 17.5) / 10.0));
END_IF;
rEtaE := rEta * 0.713 / 0.616;
IF FLOW THEN
    lTe3(X := TE6 + rEta * (TE7 - TE6), TAU := 60.0, TS := TS);
    lTe8(X := TE7 - rEtaE * (TE7 - TE6), TAU := 60.0, TS := TS);
ELSE
    lTe3(X := 17.0, TAU := 1800.0, TS := rTsf);
    lTe8(X := 13.9, TAU := 1800.0, TS := rTsf);
END_IF;
TE3 := lTe3.Y;
TE8 := lTe8.Y;
(* heating coil: valve characteristic, heat only with the pump running *)
rH := (1.0 - EXP(-TV1_FB / 20.0)) / (1.0 - EXP(-5.0));
IF NOT P1_FDB THEN
    rH := 0.0;
END_IF;
IF FLOW THEN
    rX := TE3 + EPS_H * rH * (T_WH - TE3);
    IF P1_FDB THEN rX := rX + 0.73; END_IF;
    lTe4(X := rX, TAU := 90.0, TS := TS);
ELSE
    lTe4(X := 18.4, TAU := 1800.0, TS := rTsf);
END_IF;
TE4 := lTe4.Y;
(* coil return water *)
IF FLOW THEN
    rX := TE3 + 0.157 * (23.0 - TE3) + 0.27 * rH * (T_WH - TE3);
ELSE
    rX := 18.5 + 0.27 * rH * (T_WH - 18.5);
END_IF;
rTau := 780.0;
IF INJ_FREEZE THEN
    rX := 3.0;
    rTau := 20.0 * FF;           (* the injection acts in real time *)
END_IF;
lTe1(X := rX, TAU := rTau, TS := rTsf);
TE1 := lTe1.Y;
(* cooling coil: chilled water 7 degC, or warm water 30 degC with HEAT_MODE *)
IF HEAT_MODE THEN rTwc := 30.0; ELSE rTwc := 7.0; END_IF;
rHc := 1.0 - EXP(-TV2_FB / 5.0);
IF FLOW THEN
    rX := TE4 + 0.48 * rHc * (rTwc - TE4) - 0.06;
    IF NOT HEAT_MODE AND rX < rTwc + 3.0 AND TE4 > rTwc + 3.0 THEN
        rX := rTwc + 3.0;
    END_IF;
    lTe5(X := rX, TAU := 90.0, TS := TS);
    lTe2(X := TE5 + 0.1, TAU := 45.0, TS := TS);
ELSE
    lTe5(X := 19.1, TAU := 1800.0, TS := rTsf);
    lTe2(X := 19.6, TAU := 1800.0, TS := rTsf);
END_IF;
TE5 := lTe5.Y;
TE2 := lTe2.Y;
