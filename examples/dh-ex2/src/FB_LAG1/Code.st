(* First-order low-pass. The first cycle takes the input as it is. The memory is an LREAL: in a REAL the step
   (X - Y) * TS / TAU falls below half a unit of the last place before Y reaches X, and the filter stops short for
   good (TAU 900 s: 0.004 K at a 100 ms cycle, 0.04 K at 10 ms, 0.86 K at 1 ms). *)
IF NOT xInit THEN
    zY := TO_LREAL(X);
    xInit := TRUE;
END_IF;
IF TAU <= TS THEN
    zY := TO_LREAL(X);
ELSE
    zY := zY + (TO_LREAL(X) - zY) * TO_LREAL(TS) / TO_LREAL(TAU);
END_IF;
Y := TO_REAL(zY);
