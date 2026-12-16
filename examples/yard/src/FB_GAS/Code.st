(* Plant model of one garage zone (the task, PLANT MODEL): dc/dt = G/V - (Q/V) (c - c_out) per gas, G from the car
   movements; a leakage of LeakAch air changes per hour so a still garage does not fill without limit; a hold and
   sensor fault injections for the tests. *)
IF NOT xInit THEN
    CoTrue := CoBg;
    NoTrue := NoBg;
    xInit := TRUE;
END_IF;
k := (Speed / 100.0 * Q100 + LeakAch * Vol / 3600.0) / Vol;            (* 1/s *)
CoTrue := CoTrue + (MovesH * CoG * 1000.0 / 3600.0 / Vol / CoMg - k * (CoTrue - CoBg)) * TS;
NoTrue := NoTrue + (MovesH * NoG * 1000.0 / 3600.0 / Vol / NoMg - k * (NoTrue - NoBg)) * TS;
IF CoHold >= 0.0 THEN
    CoTrue := CoHold;
END_IF;
IF NoHold >= 0.0 THEN
    NoTrue := NoHold;
END_IF;
CO := CoTrue;
NO2 := NoTrue;
IF CoRngInj THEN
    CO := -50.0;
END_IF;
IF NoRngInj THEN
    NO2 := -5.0;
END_IF;
CoBad := CoBadInj;
NoBad := NoBadInj;
PkW := 4.0 * (Speed / 100.0) * (Speed / 100.0) * (Speed / 100.0);
