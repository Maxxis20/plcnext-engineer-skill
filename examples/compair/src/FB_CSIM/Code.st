(* FB_CSIM: plant model of one compressor package (oil-injected screw), called once per machine and sub-step.
   TS = model seconds per call (0.1..0.5).

   States: stopped -> starting (TStar s, star-delta) -> running.
   - Run permitted while Start AND Ready AND Remote; a fault, missing supply or Start FALSE stops it at once.
   - Starting: Running TRUE, Q = 0, power 30 % of the loaded power (variable machine: of its power at 100 %).
   - Fixed machine (Vsd FALSE) after the start: LoadCmd -> loaded, Q = Fad, P = PLoad; else unloaded, Q = 0,
     P = PUnl. Spd shows 100 while running.
   - Variable machine after the start: always delivering (no unloaded state); speed n ramps at 5 %/s from NMin
     towards MIN(100, MAX(NMin, SpdSet)); Q = QPct x n, P = PZero + PPerLs x Q.
   - Every power x (1 + 0.00065 x (PDis - 650)), PDis the discharge pressure in kPa.
   - Outlet temperature, first order, tau 120 s: TOut := TOut + (target - TOut) x MIN(1, TS / 120),
     target = 25 + 55 x load fraction (+30 K with a fouled cooler while loaded); load fraction: stopped 0,
     starting 0.3, fixed loaded 1.0, unloaded 0.3, variable n / 100.
   - Fault: set by the injection or by TOut >= 110 degC (the package's own trip); held until a rising edge of Rst
     while the injection is off and TOut < 105 degC. *)

(* ---- signals straight from the injections ---- *)
Remote := NOT InjLocal;
Warn := InjWarn;
SvcDue := InjSvc;

(* ---- fault: set by the cause, reset by a rising edge of Rst with the cause gone ---- *)
IF InjFault OR (TOut >= 110.0) THEN
    Fault := TRUE;
ELSIF Fault AND Rst AND (NOT zRstOld) AND (TOut < 105.0) THEN
    Fault := FALSE;
END_IF;
zRstOld := Rst;
Ready := Supply AND (NOT InjNotRdy) AND (NOT Fault);

(* ---- state: stopped / starting / running ---- *)
zGo := Start AND Ready AND Remote;
IF NOT zGo THEN
    zSt := 0;
    zStT := 0.0;
ELSIF zSt = 0 THEN
    zSt := 1;
    zStT := 0.0;
END_IF;
IF zSt = 1 THEN
    zStT := zStT + TS;
    IF zStT >= TStar - 0.001 THEN      (* small margin: a sum of TS steps may fall just short *)
        zSt := 2;
        Spd := NMin;                    (* the variable machine's ramp starts at its minimum speed *)
    END_IF;
END_IF;

(* ---- delivery, power and load fraction per state ---- *)
zP := 0.0;
Q := 0.0;
Loaded := FALSE;
zLf := 0.0;
IF zSt = 0 THEN
    Running := FALSE;
    Spd := 0.0;
ELSIF zSt = 1 THEN
    Running := TRUE;
    zLf := 0.3;
    IF Vsd THEN
        Spd := 0.0;
        zP := 0.3 * (PZero + PPerLs * QPct * 100.0);
    ELSE
        Spd := 100.0;
        zP := 0.3 * PLoad;
    END_IF;
ELSE
    Running := TRUE;
    IF Vsd THEN
        zTgt := MIN(100.0, MAX(NMin, SpdSet));
        IF Spd < zTgt THEN
            Spd := MIN(zTgt, Spd + 5.0 * TS);
        ELSE
            Spd := MAX(zTgt, Spd - 5.0 * TS);
        END_IF;
        Loaded := TRUE;
        Q := QPct * Spd;
        zP := PZero + PPerLs * Q;
        zLf := Spd / 100.0;
    ELSE
        Spd := 100.0;
        IF LoadCmd THEN
            Loaded := TRUE;
            Q := Fad;
            zP := PLoad;
            zLf := 1.0;
        ELSE
            zP := PUnl;
            zLf := 0.3;
        END_IF;
    END_IF;
END_IF;

(* ---- power with the discharge pressure factor ---- *)
zPf := 1.0 + 0.00065 * (PDis - 650.0);
IF zPf < 0.0 THEN zPf := 0.0; END_IF;
Pwr := zP * zPf;

(* ---- outlet temperature, first order, tau 120 s ---- *)
zTT := 25.0 + 55.0 * zLf;
IF InjFoul AND Loaded THEN
    zTT := zTT + 30.0;
END_IF;
TOut := TOut + (zTT - TOut) * MIN(1.0, TS / 120.0);
