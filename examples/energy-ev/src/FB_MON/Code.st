(* FB_MON: test monitor. The tests arm it, apply a stimulus and read what it latched afterwards: the highest main,
   time over the set value, the last moment over it, the actual EV imbalance and reversals of the total offer. *)

IF Arm AND NOT zArmOld THEN
    ArmS := NowS;
    MaxM := -1000.0;
    OverFuse := 0;
    OverS := 0.0;
    TLastOver := -1;
    MaxImbAct := 0.0;
    Revs := 0;
    MaxRunS := 0.0;
    runT := 0.0;
    zLast := OfferSum;
    zDir := 0;
END_IF;
zArmOld := Arm;
m := MAX(M1, MAX(M2, M3));
MaxM := MAX(MaxM, m);
IF m > Fuse THEN
    OverFuse := OverFuse + 1;
END_IF;
IF m > ISet + Tol THEN
    OverS := OverS + TS;
    TLastOver := NowS;
    runT := runT + TS;
    MaxRunS := MAX(MaxRunS, runT);
ELSE
    runT := 0.0;
END_IF;
MaxImbAct := MAX(MaxImbAct, MAX(E1, MAX(E2, E3)) - MIN(E1, MIN(E2, E3)));
IF OfferSum > zLast + 0.5 THEN
    IF zDir = -1 THEN
        Revs := Revs + 1;
    END_IF;
    zDir := 1;
    zLast := OfferSum;
ELSIF OfferSum < zLast - 0.5 THEN
    IF zDir = 1 THEN
        Revs := Revs + 1;
    END_IF;
    zDir := -1;
    zLast := OfferSum;
END_IF;
