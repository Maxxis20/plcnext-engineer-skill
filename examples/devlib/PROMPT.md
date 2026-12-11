# Example prompt: device library with faceplates

What a user with the public PLCnext Engineer skill installed would type to get this example. Tried with:
`plcnext-engineer-skill` as of 2026-12-10, PLCnext Engineer 2026.6, a Virtual PLCnext Control 2000 (x86, firmware
2026.6.1). The example was built interactively from a written task with two rounds of corrections; the prompt as
written has not been re-run from scratch.

## Short

> Build me a small reusable device library for PLCnext: a DOL motor, an on/off valve with limit switches, an
> analog input with limits, and a PID. Each with Off / Man / Auto, interlocks with first-out, latched faults and a
> reset, and a faceplate on the eHMI page. Prove it on a one-tank demo with a feed pump, an outlet valve and level
> control, simulated, no I/O. Generate the instances from a JSON file.

## Full

> Make a device library, version 1.0, that later projects can reuse, so keep the type and pin names stable:
> `LibMotor`, `LibValve`, `LibAnalog`, `LibPid`. Interlock and "OK" inputs are 1 when healthy. 100 ms cycle.
>
> - Motor (direct on line): auto request, run feedback, overload OK, local / remote with local start and stop, four
>   safety interlocks (latch a trip), four process interlocks (stop in Man / Auto, no latch), four start
>   permissives. Priority: safety / trip / fault, then local, then manual, then auto. Faults: no feedback 5 s after
>   a start, feedback still there 5 s after a stop, feedback lost 1 s while running, overload. Reset only clears
>   what has no cause left and never starts the motor in Man. Starts limit: 6 per hour. Run hours and starts, total
>   and since service, maintenance due at 4000 h or 10000 starts.
> - Valve: spring return, fail closed or open, open / closed limit switches, 15 s travel supervision, faults for
>   not opened, not closed, both limits, left its end position.
> - Analog: 4..20 mA scaled, bad below 3.6 or above 21 mA (0.5 s), 2 s filter, HH / H / L / LL with 1 %
>   hysteresis and 5 s / 2 s on-delays, hold or substitute on bad, alarm suppression that hides alarms but not the
>   limit states.
> - PID: positional, error in % of span, Man / Auto / Cascade, tracking, bad PV goes to a safe output, set value
>   ramp 10 %/min, bumpless everywhere, anti-windup.
> - Each type can simulate its own field side.
>
> Demo: tank 0.5 m2, 2 m, feed pump 4 l/s, outlet valve plus control valve (8 l/s at full open and full tank),
> level transmitter, high-high switch at 95 %. Level control at 50 %, Kp 2, Ti 120 s. The pump stops on HH and on
> a bad level signal and trips on the HH switch. Write a plant model so it runs without I/O, and a test script over
> REST with pass / fail per test, results as JSON files.
>
> Page: an overview of the tank with simple drawn symbols (circle with a triangle for the pump, bow-ties for the
> valves, instrument bubbles), level as a fill, flow marks only where there is flow, an alarm strip. One faceplate
> per type with tabs for operation, interlocks, alarms / limits, maintenance and a trend. Show me two styles side
> by side: a grey high-performance one that only uses colour for abnormal states, and a traditional green / grey /
> red one.

## Second part (stage 5), given later as its own task

> Add three types to the library, same rules, same faceplate pattern, names kept stable: `LibMotorVsd` (the motor
> plus a speed reference in %, ramps up and down in %/s, speed limits, drive healthy and drive ready signals, a
> speed deviation fault, a choice between ramp stop and stop at once; a safety trip always stops at once),
> `LibValvePos` (a positioning valve: position reference 0..100 %, position feedback, deviation fault after a
> time, fail position, interlocks; a fault is reset only with the valve at its fail position) and `LibTotal` (a
> totaliser of a flow: a grand total that is never reset, a day / batch total with a reset that keeps the previous
> one, low flow cut-off, bad input, pulse output, exact at large counts). Put the positioning valve between the
> level controller and the tank outlet, a totaliser on the outflow, a spare speed-controlled pump, and one free
> test instance per type. Tests as before.

Built on 2026-12-11 with the pin names of the TIA Portal library of the same content (`tia-portal-skill`
repository, `examples/devlib`), so one device list can serve both.

## What the builder added by hand that the prompt alone did not produce

- The extra pins (README, "Pin tables as built"): `ParLim`, `Unack`, `OpAck`, the counters' set inputs, `TS`.
- Free test instances (`TM1`, `TV1`, `TA1`, `TP1`; stage 5: `TS1`, `TZ1`, `TQ1`) beside the demo devices, so single-device tests can write any
  input.
- The shared-faceplate pattern (selected device copied to page variables) and its known weakness.
- Retention through `VAR RETAIN` sections (latches and history in the blocks, operator values in the caller), the
  rule that the plant model is called before the devices, on-delays that are never early with a stopwatch in the
  program to prove it, and a limited parameter shown instead of silently corrected: none of these came from the
  prompt, all from tests and checks.
- Stage 5: the totals kept as whole units in a `DINT` plus a remainder in a `REAL` (a single REAL loses small
  additions at large counts), a roll-over count, the cap on owed pulses, a second fault of the positioning valve
  (feedback out of range).
