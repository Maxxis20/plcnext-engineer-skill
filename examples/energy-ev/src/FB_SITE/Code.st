(* FB_SITE: plant model of the building, its sheddable loads, the PV plant and the energy registers.
   Building: weekday NightKW / DayKW (DayFrom..DayTo), kitchen KitKW (KitFrom..KitTo), lift runs of LiftKW for
   LiftS at random (LiftPerH an hour), UnmKW unmetered, +-NoisePct noise filtered 60 s, phases L1 +10 % / L2 0 /
   L3 -10 %, cos phi CosPhi. Sheddable, all on the HVAC meter: hot water 2 x 9 kW on a 1000 l tank thermostat
   (on below HwSet - 5, off at HwSet), electric heating 3 x 15 kW on demand (test inputs), ventilation 15 kW at
   100 % or 70 % speed (fan law: 0.7^3 = 0.34), part of the base load at full speed. PV: Kwp x Loss x sin(pi (h - SunRise) / DayLen)^1.5 x (1 - 0.75
   cloud), cloud filtered 30 s, at cos phi 1. Main current per phase = building + EV - PV (signed).
   Registers in whole Wh, 0..RegMax then 0, like a meter's counter. *)

IF NOT first THEN
    first := TRUE;
    TankT := 60.0;
    CloudF := Cloud;
END_IF;

(* clock *)
day := NowS / 86400;
wdd := day MOD 7;
Wd := TO_INT(wdd);
HourF := TO_REAL(NowS MOD 86400) / 3600.0;

(* random numbers: Park-Miller minimal standard, Schrage's method (no DINT overflow) *)
IF Tick THEN
    hi := seed / 127773;
    lo := seed MOD 127773;
    seed := 16807 * lo - 2836 * hi;
    IF seed <= 0 THEN
        seed := seed + 2147483647;
    END_IF;
    rnd := TO_REAL(seed) / 2147483647.0;
    IF rnd < LiftPerH / 3600.0 AND liftT <= 0.0 AND NOT NoNoise THEN
        liftT := LiftS;
    END_IF;
    IF TO_INT(NowS MOD 20) = 0 THEN
        ntgt := (rnd * 2.0 - 1.0) * NoisePct / 100.0;
    END_IF;
END_IF;
IF NoNoise THEN
    ntgt := 0.0;
    noise := 0.0;
END_IF;
noise := noise + (ntgt - noise) * MIN(1.0, TS / 60.0);
IF liftT > 0.0 THEN
    liftT := liftT - TS;
    LiftsKW := LiftKW;
ELSE
    LiftsKW := 0.0;
END_IF;

(* base, kitchen, unmetered *)
IF Wd < 5 AND HourF >= DayFrom AND HourF < DayTo THEN
    BaseKW := DayKW;
ELSE
    BaseKW := NightKW;
END_IF;
BaseKW := BaseKW * (1.0 + noise);
IF Wd < 5 AND HourF >= KitFrom AND HourF < KitTo THEN
    KitchKW := KitKW;
ELSE
    KitchKW := 1.0;
END_IF;
UnmetKW := UnmKW;

(* hot water: 1000 l, 4186 kJ/K *)
IF HwShed OR TankT >= HwSet THEN
    HwOn := FALSE;
ELSIF TankT < HwSet - 5.0 THEN
    HwOn := TRUE;
END_IF;
IF HwOn THEN
    HwKW := 18.0;
ELSE
    HwKW := 0.0;
END_IF;
IF Wd < 5 AND HourF >= DayFrom AND HourF < DayTo THEN
    f := HwDrawKW;
ELSE
    f := HwDrawKW / 3.0;
END_IF;
TankT := TankT + (HwKW - f) * TS / 4186.0;

(* heating, ventilation *)
EhOn1 := EhDem1 AND NOT EhShed1;
EhOn2 := EhDem2 AND NOT EhShed2;
EhOn3 := EhDem3 AND NOT EhShed3;
EhKW := 0.0;
IF EhOn1 THEN
    EhKW := EhKW + 15.0;
END_IF;
IF EhOn2 THEN
    EhKW := EhKW + 15.0;
END_IF;
IF EhOn3 THEN
    EhKW := EhKW + 15.0;
END_IF;
IF NOT VentOn THEN
    VentKW := 0.0;
ELSIF VentSetback THEN
    VentKW := 15.0 * 0.343;
ELSE
    VentKW := 15.0;
END_IF;

HvacKW := BaseKW * ShHvac + StepKW + HwKW + EhKW + VentKW - 15.0;    (* the base load includes the ventilation at full speed *)
LightKW := BaseKW * (1.0 - ShHvac);
BldKW := HvacKW + LightKW + KitchKW + LiftsKW + UnmetKW;

(* PV *)
CloudF := CloudF + (Cloud - CloudF) * MIN(1.0, TS / 30.0);
x := (HourF - SunRise) / DayLen;
IF x > 0.0 AND x < 1.0 THEN
    s := SIN(3.14159265 * x);
    PvKW := Kwp * Loss * s * SQRT(s) * (1.0 - 0.75 * CloudF);
ELSE
    PvKW := 0.0;
END_IF;

(* currents *)
EvKW := (E1 + E2 + E3) * 0.23;
iph := BldKW * 1000.0 / (3.0 * 230.0 * CosPhi);
B1 := iph * 1.1;
B2 := iph;
B3 := iph * 0.9;
I1 := B1 + E1 - PvKW * 1000.0 / 690.0;
I2 := B2 + E2 - PvKW * 1000.0 / 690.0;
I3 := B3 + E3 - PvKW * 1000.0 / 690.0;
ImpKW := BldKW + EvKW - PvKW;

(* registers: import, export, PV, HVAC, lighting, kitchen, EV, lifts *)
p[1] := MAX(ImpKW, 0.0);
p[2] := MAX(-ImpKW, 0.0);
p[3] := PvKW;
p[4] := HvacKW;
p[5] := LightKW;
p[6] := KitchKW;
p[7] := EvKW;
p[8] := LiftsKW;
FOR k := 1 TO 8 DO
    acc[k] := acc[k] + p[k] * TS / 3.6;          (* kW x s / 3.6 = Wh *)
    IF acc[k] >= 1.0 THEN
        w := TO_DINT(acc[k]);
        IF TO_REAL(w) > acc[k] THEN
            w := w - 1;
        END_IF;
        acc[k] := acc[k] - TO_REAL(w);
        reg[k] := reg[k] + w;
        TrueWh[k] := TrueWh[k] + w;
        IF reg[k] > RegMax THEN
            reg[k] := reg[k] - RegMax - 1;
        END_IF;
    END_IF;
END_FOR;
IF SetIdx >= 1 AND SetIdx <= 8 THEN
    reg[SetIdx] := SetVal;
    SetIdx := 0;
END_IF;
RegImp := reg[1];
RegExp := reg[2];
RegPv := reg[3];
RegHvac := reg[4];
RegLight := reg[5];
RegKit := reg[6];
RegEv := reg[7];
RegLift := reg[8];

(* forecast of the building per hour, today and tomorrow: the profile without noise, lifts as their mean,
   hot water as its draw, ventilation inside the base load, no heating *)
h := TO_INT((NowS MOD 86400) / 3600);
IF h <> hOld THEN
    hOld := h;
    FOR k := 0 TO 47 DO
        dd := day + TO_DINT(k / 24);
        wdd := dd MOD 7;
        hh := TO_REAL(k MOD 24) + 0.5;
        IF wdd < 5 AND hh >= DayFrom AND hh < DayTo THEN
            f := DayKW;
        ELSE
            f := NightKW;
        END_IF;
        IF wdd < 5 AND hh >= KitFrom AND hh < KitTo THEN
            f := f + KitKW;
        ELSE
            f := f + 1.0;
        END_IF;
        IF wdd < 5 AND hh >= DayFrom AND hh < DayTo THEN
            f := f + HwDrawKW;
        ELSE
            f := f + HwDrawKW / 3.0;
        END_IF;
        BldFc[k] := f + UnmKW + LiftKW * LiftS * LiftPerH / 3600.0;
    END_FOR;
END_IF;
