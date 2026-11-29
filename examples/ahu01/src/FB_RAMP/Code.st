(* Rate limiter: Y moves toward X by at most RATE per second (actuator stroke, drive ramp). *)
rStep := RATE * TS;
IF X > Y + rStep THEN
    Y := Y + rStep;
ELSIF X < Y - rStep THEN
    Y := Y - rStep;
ELSE
    Y := X;
END_IF;
