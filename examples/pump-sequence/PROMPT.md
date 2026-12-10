# Example prompt: a pump start sequence over Profinet, with interlocks, trends and a database

What a user with the public PLCnext Engineer skill installed would type to get this example: controller A runs a
pump start sequence in Structured Text; controller B, a Profinet device, simulates the drive and the safety chain
so every fault can be switched on from a script; A also reads a Modbus RTU room sensor (a start permissive),
draws four pages, records trends on the controller and stores ten values a second in ClickHouse.

Tried with: `plcnext-engineer-skill` as of 2026-12-10, PLCnext Engineer 2026.6, two AXC F 2152, a Modbus RTU room
sensor and a ClickHouse server. The example was built interactively over several sessions, on top of the room
sensor, Profinet and ClickHouse examples; the prompt as written has not been re-run from scratch.

## Short

```text
Build a pump start sequence on my PLCnext controller: idle, pre-check, start drive, running, stop, with
supervision times and alarms held until reset. Interlocks shown as a ladder on the page. My second controller is
a Profinet device: let it simulate the drive and the safety chain so we can test faults. Use the room sensor's
temperature as a start permissive, add trends, log the speed to ClickHouse, and test it with a script.
```

## Full

```text
Build a pump start sequence with the PLCnext Engineer skill on two controllers: A runs the sequence, B is a
Profinet device that simulates the pump's drive and the safety chain. Structured Text.

Drive simulator on B: speed ramps at 200 per mille a second to the set value while run is on and the drive is
ready; "running" at 90 % of the set value; a fault latched until a reset bit; ready = no fault and safety chain
closed. Test switches writable over REST: drive trip, safety chain open, no running feedback, local switch with
its own run, speed and reset. Without valid Profinet data B takes no commands. Bytes each way documented in a
byte map (16 of 512).

Sequence on A, steps 0 idle, 1 PRECHECK, 2 START DRIVE, 3 RUNNING, 4 STOP:
- Each step has a list of requirements checked in order, one row every 0.5 s, falling back at once to a row
  that is lost; then a settle time; a supervision time that runs while a row is not met.
- PRECHECK: Profinet link, safety chain, drive ready, drive not in Local, room temperature below the limit;
  settle 3 s, supervision 15 s. START DRIVE (run on): no forced stop, speed above 0, running feedback; 1 s / 10 s.
  RUNNING: no forced stop, running feedback; supervision 3 s, counted only while a row is lost. STOP (run off):
  no running feedback, speed 0; 1 s / 15 s.
- On a supervision alarm: run off, the step held, the alarm names the step and the first row not met. Reset
  goes to idle with a 1 s reset pulse to the drive; Continue retries the same step.
- Forced stop (Profinet link, safety chain, drive fault) in START DRIVE and RUNNING raises the alarm at once, in
  every mode.
- Commands as one integer: Start, Stop, Continue, Next, Go to chosen step, Reset. A Manual mode where nothing
  advances by itself; Next and Go to are counted and still rank below the forced stop.
- Drive mode Auto / Manual (start, stop, speed in rpm in steps of 50) / Local; bumpless Auto -> Manual. Speed
  set value 600 per mille, shown in rpm with 1450 rpm nominal.
- Interlocks as one boolean each, TRUE = fulfilled: forced stop group and start permissive group. Room
  temperature limit 30.0 degC, settable in 0.5 steps.

Room sensor: the Modbus RTU room sensor on A's serial module (from the room sensor example).

Pages: Pump (state in words, steps as a flow of chips, the drive with mode switch and a speed bar, the active
step's checklist with settle and supervision bars, the interlocks drawn as a ladder with one contact per
condition), Trends (speed set and actual, room temperature and limit, last 15 minutes, recorded on the
controller), History (average speed of each of the last 24 minutes, read back from ClickHouse), Room (the
sensor).

ClickHouse: ten values a second, batched inserts, the password from an environment variable at build time.

Tests as a script over REST, every test from a clean state, pass / fail per check: normal start and stop; safety
chain opens while running; no running feedback then Continue; drive trip latched until Reset; room too warm;
Manual with Next and Go to and a drive fault in Manual.
```

## What the builder added by hand or found out that the prompt alone would not produce

- A's base project (serial module plus B as a Profinet device) and B's name on the network were made by hand in
  Engineer, as in `../profinet-pair`; the room sensor's register quirks came from `../modbus-rtu-room-sensor`.
- The requirement cursor, settle and supervision times, held alarms and Continue are the builder's design,
  written down afterwards in the skill's sequence reference; the full prompt spells them out, the short one
  leaves them to the agent.
- The page cannot step a REAL by 0.5, so the limit is an integer x 10. The page's veils over the manual buttons
  may not block a click; the program ignores those commands outside Manual anyway.
- The ClickHouse link needed a fix for dropped rows before it ran without gaps (in `../clickhouse-log`).
- Not tested: Profinet lost during a run (the script has the test, it was not run), the room sensor pulled and
  reconnected, a power cycle of either controller, drive Manual and Local from the script. The pages were looked
  at, no script checks a page.

## What you need

- Two PLCnext controllers (AXC F 2152 in the example), one with an AXL F RS UNI 1H and a Modbus RTU room sensor
  (or drop the room sensor and its permissive).
- PLCnext Engineer on a Windows machine the agent can drive, with a network adapter on the controllers' network
  for the Profinet naming. Python 3 and a shell on the machine the agent runs on.
- A ClickHouse server reachable from A (optional: the client counts errors and the pump does not care), and a
  secret manager or environment variable for its password.
