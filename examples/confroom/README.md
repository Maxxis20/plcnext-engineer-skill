# Conference room floor: one function block type, eight rooms, a floor plan

State (2026-12-10): the eight-room project is written and running on a Virtual PLCnext Control 2000 (x86,
firmware 2026.6.1), PLCnext Engineer 2026.6, beside the skill's AHU01 example, which supplies the floor. The
table under "Tests" is the record of the results; see "How the results came about" for what failed on the way and
which tests ran on which build. Screenshots: taken 2026-12-10 on the last build.

Eight conference rooms, every room one instance of the same function block type `FB_ROOM` (control) with its own
plant model `FB_ROOM_SIM`, generated from `rooms.json` into one program `FLOOR` that runs in the same 100 ms task
as AHU01's program `MAIN` and is connected to it by ports. One operator page with the floor plan, a floor card and
one room panel shared by all rooms; AHU01's own five pages behind it. Tests are a Python script over the page
server's REST interface with PASS / FAIL per check.

**Repaired: a room temperature that is wrong for a few seconds no longer takes a loop out of its
integral.** The published version before had this as a known fault. A wrong value still inside the sensor range,
held for a few seconds, did two things. It ran the heating valve under 0.5 %, the wrong value looked like cooling
demand, the cooling valve opened and the heating loop, now blocked, followed its valve and lost its integral. And the
loops integrated at the lower limit. Offline, at low load, a value 10 K too high held 5 s left the heating valve 7.5
percentage points (81 % of its opening) below a plain PI for about 6.5 minutes. Now a shut valve opens only when the
other one has been shut for 120 s, an open valve stays with its loop, and the integral stops at both limits. The
same test (`l29check.py`: the block and its room model beside a plain PI, one call and held 2, 5, 10 s, +-10 K and
+-3 K, low, small and half load and cooling) passes. After the first minute the valve is at most 2.3 percentage
points below the plain PI: that is the rate limit of 2 %/s catching up after a 10 s hold. The price is the wait: a
real change-over between heating and cooling comes up to 2 minutes later (measured 120.3 s). What the wait must not
break is tested beside it: change-over both ways and never both valves open, sensor fault (safe positions at once),
manual cooling in a cold room (when the hand goes the cooling valve shuts at once, it is not held open), manual
heating, restart (no wait). The controller run follows.

**Known faults in this version: one wrong sample, a hand-over and a restart.** Measured offline on the
sources as published, each beside a twin that runs the same sources without the event (AHU01's `MAIN` with its plant
model; `FB_ROOM` with its room model, room time constant 300 s and 30 min, outdoor 5 degC: valve at about 68 %):

- **A damper's OPEN end switch wrong for one call stops both fans.** The fans' interlock is the two OPEN switches as
  they are read (`NOT (FZ1_OPN AND FZ2_OPN)`). FZ01's switch FALSE for one call of 0.1 s, 0.5 s or 2 s in RUN: supply
  fan speed 45.9 points off, extract 34.2, supply duct pressure up to 41 Pa off (set 80 Pa), fan speeds more than 1
  point off for 126 to 127 s, one more start counted on each fan; no trip, the step chain stayed in RUN.
- **Pre-heat is decided from one outdoor sample.** `PH_NEED` is set from the outdoor reading of the one call that
  enters step 1. That reading 15 degC in that call, the real outdoor -10 degC: no pre-heat, supply air down to 7.2
  degC (18.6 with pre-heat); at -20 degC: supply air 6.0 degC, the freeze protection latched at 338 s and stopped the
  unit until a reset by hand.
- **A loop released with the room past its set value shuts and empties its integral.** Heating valve by hand at 100 %
  for 3 min, then auto with the room above 21 degC: the valve goes to 0 and the integral to 0 (`FB_ROOM`, `IF xRel
  AND (rE <= 0.0)`); beside a plain PI whose integral stood still while the valve was by hand: valve up to 44.6
  points off and more than 1 point for 522 s, the room up to 1.9 K colder (room 300 s); 63.7 points, 4329 s, 1.3 K
  (room 30 min). The same at the end of a sensor fault. (Still so in this version; the decision is now taken from the
  middle one of three temperatures, see below.)
- **A restart starts every loop from 0.** No value of the example is retained: after a restart of the program each
  valve loop, the stage flags and the step chain start from 0 (the unit runs its start sequence again). A fresh room
  block on the room as it was, against the block that ran on: valve 69.3 points off, more than 1 point for 5521 s
  (room 300 s) and 6867 s (room 30 min), the room up to 2.2 K colder.

Repairs follow: the fans and the step chain on end switches that have been wrong for a time, pre-heat from a filtered
outdoor value, a release that takes the loop's output from where it was, and retained loop states.

**Repaired in this version: a fan fault stops BOTH fans at the device, beside the step chain, and the chain's page
values cannot hold it.** Before, a supply or extract fan whose running feedback was lost was stopped by its own module
(feedback supervision 15 s, a latched fault), and the other fan only through the chain: the run step's supervision
(5 s) raised the sequence alarm and the chain went to its stop steps; in the start steps after that step's supervision
time (19 to 130 s). One page write held the chain and the other fan ran on for good: `SUP_T` (the step's
supervision time) := -1E9, or `SUP_T` := 0 repeated at least every 5 s; `SQ_STEP` := 4 held it about 140 s, repeated
for good (offline and on a Virtual PLCnext Control 2000, values written over the page's REST interface). Now:
- a fault of either fan module (`FAN_FLT`, the faults of the last call) is in BOTH fans' interlock: the other fan's
  command goes off one call (0.1 s) after the faulted fan's fault, in every step, also with the chain held; the chain
  still raises its alarm and goes through its stop steps for the order of the stop (dampers closed after the run-on);
- `SUP_T` below 0 (or no number) is set to 0 in the step: the supervision cannot be switched off by a write (strict
  compares: on PLCnext `>=` and `<=` are TRUE for NaN);
- the step itself is a memory of the program (`zSqStep`); `SQ_STEP` is its copy for the page, overwritten in every
  call: a client's write never reaches the chain. `TMAX` needs nothing: the step sets it in every call.
Test `../confroom/fancheck.py` (offline, the unit's `MAIN` with its plant model, the ladder sheet `FB_PROTECT`
translated): a fault of each fan in each step it runs in, and in run with the chain held four ways (`SUP_T` := 0 every
1 s, `SUP_T` := -1E9 once, `SQ_STEP` := 4 once and every 1 s): the other fan's command off within 0.3 s and still off
at the end; `SUP_T` := -1E9 still gives the alarm; `SQ_STEP` := 4 without a fault leaves the unit in run; the stop
command and a freeze still stop both. 18 of 18 on this version; on the version before 3 of 18 (the three controls),
`checks/fancheck*.txt` in `../confroom` (the version before: the published `5a46fc4`). On the controller (`fanctl.py` over REST, build `CONFROOM_154120` on the virtual controller): a
supply fan fault in run with no write, `SUP_T` := -1E9 once, `SQ_STEP` := 4 once, `SUP_T` := 0 every 1 s, and the stop
command as control: the extract fan's command off in the same poll, off at the end, 5 of 5
(`checks/fanctl-CONFROOM_154120.txt`); the room and floor tests (`test.py room`, `test.py floor`) all passed on the same
build (`checks/room-CONFROOM_154120.txt`, `checks/floor-CONFROOM_154120.txt`). The published sources
differ from the ones built for these runs by comments only (internal references taken out of comments in `MAIN`,
`FB_PI` and, in the room, `FB_ROOM`: with every comment removed the code is the same as built).
Still true: a client that reaches the page server can write the operating mode and the devices' modes; keep the page
server out of reach of untrusted clients (login on, REST off where it is not needed).

**Changed in this version: the law of the unit's own PI loops (`FB_PI`), in two places.**
- Anti wind-up: the integral now stands still while the output is at the limit the P part pushes towards (conditional
  integration); only the output is limited. Before, at a limit the integral was SET to "HI - P" (or "LO - P"): one
  bad sample of the measurement went into the integral, and the output sat at the limit until TI had worked it back.
- The start: while a loop is not in control its integral is set so that the first call in control gives the tracked
  output, now from the error of the middle one of the last three measured values; before, of the one last call.
Offline, `FB_PI` on a first-order plant beside a twin (`../confroom/pistart.py`): 7 of 7 on this version; on the
published version before (`5a46fc4`, `checks/pistart-before.txt`) 4 of 7: one value 10 K wrong in the last tracking
call stayed in the integral (the output up to 50 % off the twin, more than 1 % off for the whole 600 s watched), and so
did +10 K wrong in the release call itself (40 %, 600 s). Now a wrong value in the release call costs one call of P
part. Not covered: the first two calls after a restart, two wrong values of three.

The example was built from a written specification of an office floor and refined in several passes; the table "Requirements, item by item"
says for each item how it is done and which test proves it. The prompt a stranger with the public skill would give
for this result: [`PROMPT.md`](PROMPT.md).

| File | What |
|---|---|
| `rooms.json` | the floor: title, schedule and holidays, AHU01's ports, model environment, default set values and bindings, controller, one entry per room |
| `src/FB_ROOM` | the room type, written by hand: occupancy and mode, set values, sensor checks, condensation guard, two valve loops, operator level, interlocks, airflow demand, alarms |
| `src/FB_ROOM_SIM` | plant model of one room, written by hand, with test inputs |
| `gen.py` | writes `src/FLOOR` (one `FB_ROOM` + `FB_ROOM_SIM` per room, clock, schedule, step chain, aggregates, pressure reset, pop-up copy), copies AHU01 from `../ahu01` into `src/` and adds the floor connections to its `MAIN`, writes `program.json` and `.gen.json`. `--only CR103`: a floor of one room, project `CONFONE` |
| `src/FLOOR`, `src/MAIN`, `src/FB_*` (AHU01's) | generated or copied by `gen.py`: do not edit |
| `program.json` | generated: POUs, task `Cyclic100` (100 ms) with instances `M` (MAIN) and `F` (FLOOR), the port links, page server without login and with REST |
| `hmi.py` | the page `Floor` (plan, floor card, room panel), then AHU01's pages with a button back |
| `px.py` | read, write and wait on variables over `https://<controller>/_pxc_api/api/variables` |
| `sets.py` | saves the operators' values (per room and of the floor) before a download and writes them back after it |
| `test.py` | the tests: `room` and `floor`; writes one file per test into `results/` (made at the first run) |
| `deploy_keep.py` | the operator values around two real downloads, with a ninth room added and taken away again |
| `PROMPT.md` | the example prompt |

## Build and run

```bash
export PLC_HOST=<controller> PLC_SECRET=<name of the password variable> PXC_URL=https://<controller>
P=../../scripts/pxe.sh
$P check                                          # Engineer running, controller answers
python3 sets.py save                              # when a floor is already on the controller
python3 gen.py [--only CR103] && $P build . && $P open CONFROOM.plcnx2    # CONFONE.plcnx2 with --only
$P write                                          # Write and Start: every variable back to its initial value
python3 sets.py restore
python3 test.py room [names]                      # room tests, on room CR103 (ROOM=CR10x for another)
python3 test.py floor [names]                     # floor tests (needs the eight-room project)
python3 test.py list
```

The controller's base project and address are in `rooms.json` (`controller`), copied into `program.json`;
`PLC_HOST`, when set, takes the place of the address. The
page server runs without login and with REST on: anyone on the network can read and write the page variables. For
a test bench only. A build gives 0 errors, 0 warnings.

## The room (`src/FB_ROOM`)

One cycle, in this order: occupancy, mode, set values, sensor checks, dew point and condensation guard, the two
loops, the operator level, then the interlocks on the values that go to the valves, airflow, comfort word,
alarms. Everything that differs between rooms comes in through the inputs; the defaults below are the type's
initial values and the floor's parameters (`F.*`, one value for all rooms).

- **Occupancy**: `PIR` held by an off-delay `PIR_HOLD` 900 s (`OCC`, `HOLD_LEFT`); a shortened hold counts at once.
- **Mode**: 1 occupied while `OCC`, else 2 standby while the building schedule says in use, else 3 unoccupied.
  Movement at night gives occupied.
- **Mode override** `MODE_OVR` (per room `F.<room>_OVR`): an enumeration, 0 auto, 1 / 2 / 3 force that mode.
  Any other value counts as auto and the program writes the variable back to 0 (`OVR_CLR`). A force ends by itself
  after `OVR_TIME` 14400 s (4 h; 0 = never), `OVR_LEFT` counts down. `OVR_ACT` shows it on the plan ("forced").
- **Set values** heating / cooling: occupied 21 / 24, standby 19 / 26, unoccupied 16 / 28 degC (`H_OCC` ...
  `C_UNOCC`). Offset `OFFSET` limited to +-3 K (page: `F.<room>_OFS10` in tenths of a K, steps of 0.5 K), not
  applied in unoccupied. The cooling set value stays at least 1 K above the heating one.
- **Sensor fault** (`T_BAD`, `CO2_BAD`, `RH_BAD`, at once) only from the source or the range: status bad
  (`RT_BAD`, `CO2_SBAD`, `RH_SBAD`: a stale external value, or the test inputs), or out of range (T 0..50 degC, CO2
  250..`CO2_RANGE` 5000 ppm, RH 1..100 %RH; written as `NOT (x >= lo AND x <= hi)` so that a not-a-number fails
  too). A CO2 value at the limit for hours is a crowded room, not a fault.
- **Flat line is a warning only** (`FLAT_W`, item 3): a value that has not moved by one sensor resolution
  (`RES_T` 0.1 K, `RES_C` 1 ppm, `RES_H` 0.1 %RH) for `FLAT_D` 28800 s (8 h) of **occupied** time. No safe
  position, no fallback, still in the aggregates, not a rogue zone; the panel shows "sensor value flat (warning)".
  The reference is taken only when the value moves, so the warning clears by itself when it moves again.
- **The temperature the loops see** (`rTg`): the last good value, frozen from the first cycle the value is bad.
  `T_FLT` (safe positions) after the debounce `T_BAD_D` 5 s.
- **Condensation guard** of the cooling radiator: dew point `TDEW` by Magnus (17.62, 243.12 degC) from the
  temperature and RH. Raw state on above `T_CHW - DEW_MARGIN` (15 - 2 = 13 degC), off below 12.5 degC; the guard
  follows the raw state after `COND_D` 60 s, both ways (`ALM_COND`). With the temperature or RH bad the dew point
  is not known: the guard is on as soon as the fault has lasted `T_BAD_D` 5 s (a spike is filtered by that
  debounce; the 60 s do not come on top), and goes off `COND_D` after the value is back and dry.
- **Two PI loops** (`KP` 20 %/K, `TI` 300 s), heating on `SP_H - rTg`, cooling on `rTg - SP_C`: sequence heating
  valve - dead band - cooling valve. A loop is **blocked** while its valve is not its own: temperature fault, valve
  by hand, condensation guard (cooling). Blocked, it tracks the value that really went to the valve (output = that
  value, integrator back-calculated and limited to it). **Change-over**: a shut valve opens only when the other valve
  has been shut for `CO_WAIT` 120 s; while it waits it stays shut and its integrator stands still (it does not
  track), and an open valve always stays with its loop. The price: a real change-over between heating and cooling
  comes up to 2 minutes later. Free, a loop integrates only while its output is not at a limit with the error
  pushing further, at 0 % as at 100 % (conditional integration), and its output moves at most
  `VLV_RATE` 2 %/s: released from a block it starts from the applied value and never steps open. Released
  **without demand** (the room is already past its set value) the valve shuts at once and the integrator is
  cleared: a heating valve left open in a warm room is the fault to avoid.
- **"Open" is above 0.5 %** for the loops' blocking and for the interlock.
- **Operator level**: `HV_MAN_EN` / `HV_MAN`, `CV_MAN_EN` / `CV_MAN` (page: Auto / Hand, steps of 10 %). In Auto
  the hand value follows the valve (in `FLOOR`), so a switch to Hand is bumpless.
- **Interlocks after the operator level, on the values that leave for the valves** (`ILK`, shown on the plan and in
  the panel): temperature fault -> heating `HV_FAULTPOS` 30 %, cooling 0, whatever was asked (`ILK` 2: the fault position, its own
  state, shown as "fault" on the tile and "SENSOR FAULT" in the panel, not as an interlock); else the
  condensation guard shuts the cooling valve (`ILK` 3 when it acts against a command or the room is above its
  cooling set value); both above 0.5 % -> heating stays, cooling 0 (`ILK` 1); a valve by hand that keeps the other
  loop off is shown as `ILK` 1 too.
- **Test monitor `BOTH`**: latches when heating and cooling are both above 0.5 % in the same cycle; reset by
  `F.MON_RST`.
- **Airflow** `VAV_SP` (l/s) = the largest of: CO2 demand (mode minimum at `CO2_SP` 800 ppm to `Q_MAX` at `CO2_LIM`
  1000 ppm), cooling assist (cooling valve 80 -> 100 %), RH demand (`RH_LIM` 60 -> 70 %RH), the mode minimum
  (`Q_OCC`, `Q_STBY`, `Q_UNOCC`); at most `Q_MAX`. A faulted CO2 or RH gives a fixed demand for that quantity
  instead: occupied the minimum + half the span, else the minimum. `FLOOR` keeps the CO2 limit at least 50 ppm
  above the CO2 set value whatever is written (the room variable itself is corrected).
- **Comfort word** for the plan colour: 0 below `SP_H - 0.5`, 2 above `SP_C + 0.5`, else 1 (from `rTg`).
- **Alarms** (flags, each with its delay; seven in all):
  - `ALM_CO2`: above `CO2_ALM` 1200 ppm for `CO2_ALM_D` 600 s; back to normal below 1150 ppm; never from a faulted
    value;
  - `ALM_TEMP`: more than 2 K below `SP_H` or above `SP_C` (the set values in force) for `TEMP_ALM_D` 900 s; not
    with a bad temperature, not within `TEMP_HOLD` 3600 s of a mode change; in every mode (at night: below 14
    degC);
  - `ALM_SENSOR`: T, CO2 or RH bad for `SEN_ALM_D` 30 s;
  - `ALM_VAV`: airflow off its set value by more than 20 % (at least 10 l/s) for `VAV_ALM_D` 300 s, not while
    `VAV_INH` (from the floor: AHU stopped, its start not 5 min past, or duct pressure below `P_MIN` 30 Pa);
  - `ALM_HV`, `ALM_CV`: valve fault placeholders (inputs `HV_FAULT`, `CV_FAULT`);
  - `ALM_COND`: the condensation guard holds back a cooling that is wanted (by its command or by a room above its
    cooling set value). No alarm while nothing is held back, and none on top of the sensor alarm when the guard is
    on only because temperature or humidity is bad. `COND_ON` is the guard's own state ("guard on" in the panel).
  - `ALM_ST`: 0 normal, 1 active not acknowledged, 2 active acknowledged, 3 gone not acknowledged; a new alarm asks
    for a new acknowledgement.
- **Rogue zone** `ROGUE`: damper above 95 % with the airflow alarm for `ROGUE_D` 1800 s, or a sensor alarm, or a
  temperature fault. The room then does not drive the pressure reset.

### Plant model (`src/FB_ROOM_SIM`, numbers per m2)

- Heat: 2 W/K per m2 to the outdoor (`OT`), 100 W per person, light 10 W/m2 while somebody is in, radiator 60 W/m2
  and cooling radiator 80 W/m2 at 100 % (each valve a 60 s lag of its command), supply air 1.2 W per l/s and K at
  `T_SUP`: T -> (UA OT + 1.2 Flow T_Sup + gains + heat - cooling) / (UA + 1.2 Flow), a 300 s lag (a real room:
  hours).
- CO2 -> `CO2_OUT` 420 + 5200 ppm l/s per person / (Flow + 2 l/s leakage), 300 s lag.
- Moisture **content**, kept as "%RH at 21 degC" -> `RH_BASE` 35 + 74 per person / (Flow + 5) + `RH_ADD`, 300 s
  lag; the sensor's RH is that content at the room's own temperature (x psat(21) / psat(T), Magnus with `EXP`): a
  room that warms up reads drier and keeps its dew point.
- VAV box: a fully open damper passes 1.25 `Q_MAX` sqrt(P_duct / `P_REF` 80 Pa); the damper position is the set
  value over that (no actuator lag), the flow a 20 s lag of what the damper passes. No duct pressure: damper 100 %,
  no air.
- Sensor movement: saw-tooth waves of +-0.06 K, +-0.4 %RH, +-4 ppm (periods 97, 131, 61 s), so a model value is
  never flat.
- Test inputs per room (`F.<room>_*`): `PPL` people (PIR = people > 0), `GAIN` extra heat W, `RHADD` extra
  moisture, `TBRK` temperature reads -40 degC, `VFAIL` branch blocked (damper fully open, no air), `CO2STK` CO2
  value frozen; in `FLOOR`: `TSB`, `CSB`, `HSB` the temperature's, CO2's, RH's status bad. `F.FF`: time lapse of
  the rooms, control and model alike (1 = real time).

## The floor (`src/FLOOR`, generated)

- **Clock**: `RTC` is UTC. Days since 1970 from the UTC date, European summer time (last Sunday of March and of
  October, 01:00 UTC, `DST_EU`), local = UTC + `TZ_H` (2) + 1 h in summer; back to local date, time and weekday
  (`CAL_Y`, `CAL_MO`, `CAL_D`, `CLK_H`, `CLK_M`, `DOW` 0 = Sunday). `TCLK` takes the UTC date and time from `TC_*`
  instead (the test clock). `rooms.json` `clock.utc_offset_h` and `clock.dst_eu` set the zone (default 2, EU rule).
- **Schedule**: Mon-Fri 07:00-18:00 (`SCH_ON` 420, `SCH_OFF` 1080 minutes), holidays New Year (1.1.), May Day
  (1.5.), Christmas 24.-26.12., compared as month x 100 + day, so a range may cross a month end and (written as OR)
  the year's end; an empty list gives `HOLIDAY := FALSE`. `SCH_OVR`: 0 auto, 1 in use, 2 closed (page banner).
- **AHU01**: `T_SUP`, `P_DUCT`, `AHU_RUN` from AHU01's ports (`AHU_LINK` FALSE: stand-ins 19 degC, 80 Pa, running).
- **Rooms**: per room the model, then the bindings, then the CO2 limit guard, then `FB_ROOM`, then its outputs to
  `F.<room>_*`, the override reset, hand values following in Auto, and the trend value `TR_<room>` (the last good
  temperature).
- **Aggregates**: low / average / high of temperature, CO2 and RH over the rooms whose value is good (`T_BAD`,
  `CO2_BAD`, `RH_BAD` false), and how many count (`T_N`, `CO2_N`, `RH_N`). With no good room the values are 0 and
  the card shows "no value" instead. `N_OCC` (mode occupied), `N_ALM`, `N_UNACK`, `Q_TOT` measured airflow,
  `QSP_TOT`, `DMP_MAX`, `N_ROGUE`, `ANY_BOTH`.
- **Run request** `AHU_REQ` = schedule, or any room in the occupied mode (by PIR or forced), or forced to standby
  (`N_REQ`). Outside the schedule `AFTER_H` shows on the card.
- **Start / stop order**, a step chain in ST shown on the page (step, what it waits for, step time, time left):
  0 closed -> request -> 1 AHU01 requested, waits for the supply fan (`FSQ_SUP` 300 s, then "fan did not start") ->
  2 hold-off `HOLDOFF` 300 s -> 3 in operation (pressure reset and airflow alarms released) -> request gone -> 4
  run-on `RUNON` 900 s if the request came from a room outside the schedule, else straight to 0. At night the
  room's own 15 min PIR hold comes first: **AHU01 stops 30 min after the last movement** (15 + 15, by choice). A
  new request in the run-on goes back to 3 (or 1 if the fan stopped). `BLDG_OUT` = step 1 or above.
- **Duct pressure reset**, trim and respond: one step every `RST_T` 120 s while in step 3 and the fan runs; most
  open damper of the rooms that count (`DMP_REQ`, rogue zones left out) above `RST_UP` 90 % -> +`RST_UPS` 4 Pa,
  below `RST_DN` 70 % -> -`RST_DNS` 2 Pa, else hold; both steps clamped to 4 Pa; `P_LO` 50 .. `P_HI` 150 Pa; every
  room rogue -> hold. Frozen (the value stays) outside step 3; `RST_EN` off -> `P_DEF` 80 Pa. `RST_MAXSTEP` keeps
  the largest step seen (test monitor).
- **AHU01's side** (`gen.py ahu_main`): `SCHED_ON := BLDG_SCHED` (its own time window is not used while
  `FLOOR_LINK`), duct pressure set value `SP_PE1_ACT` = the floor's value clamped 50..150 Pa while the reset is
  enabled, its model's duct pressure drops with the floor's airflow: PE1 x (1 - 0.4 (Q / `Q_DESIGN`)^2), `Q_DESIGN`
  = the sum of the rooms' `q_max` (912 l/s). Its FANS OFF step waits for the fans to coast down.
- **Room panel copy**: `SELR` is the room in the panel (0 = none). Each cycle the selected room's values are copied
  to `P_*`; a set value changed on the page (`P_x` differs from last cycle's copy `PO_x`) is written to the room.
  For `POP_LOCK` 2 s after a selection change no write is taken ("loading ..." in the panel). The panel closes by
  itself after `POP_CLOSE` 300 s without a change.

## Values that come over a link

Nothing that comes from another program or from outside is taken as a plain number. What a dead link does:

| Input | From | How "bad" is seen | What bad does |
|---|---|---|---|
| Room temperature, CO2, humidity | the room's sensor (model, or `ext:<NAME>`) | the source's status, the value's range; an external value also by its beat `<NAME>_N` standing still for `FEED_STALE` 60 s | temperature: fault position after 5 s; CO2 / humidity: fallback airflow; out of the floor's averages; sensor alarm after its delay; rogue zone |
| Measured airflow | the room's VAV box | status (`ext:` beat, test input `<room>_FSB`) | left out of the floor's total; no airflow alarm from it; sensor alarm after its delay |
| Damper feedback | the room's VAV box | status (`ext:` beat, test input `<room>_DSB`) | the room is left out of the pressure reset at once (a rogue zone), whatever number it shows |
| Supply air temperature | AHU01's program, port `T_SUP_IN` | the beat `HB_IN` from AHU01 standing still for `LINK_D` 2 s, or the value outside -30..80 degC | "no value" on the floor card and in the panel |
| Duct pressure | AHU01's program, port `P_DUCT_IN` | the same beat, or outside -100..2000 Pa | airflow alarms stay inhibited (as with too little pressure); "no value" |
| Supply fan running | AHU01's program, port `AHU_RUN_IN` | the same beat | taken as not running: the start order does not go on, the pressure reset is frozen |
| PIR | the room's sensor | no status of its own | a dead PIR reads "nobody": the room falls to standby or unoccupied by the schedule |

AHU01's program counts `HB_OUT` up every cycle (added by `gen.py` to the copy it makes of AHU01). Test `links`
holds the beat (`HB_HOLD`) and sets the two status inputs.

## Bindings

Per room in `rooms.json`, over `defaults.bindings`:

| Key | Values | What |
|---|---|---|
| `T`, `RH`, `CO2`, `PIR`, `Flow`, `Damper` | `sim`, `ext:<NAME>` | `sim`: the room's own model; `ext:<NAME>`: a REAL `F.<NAME>` written from outside, with a beat `F.<NAME>_N` the writer counts up with every value; no new beat for `FEED_STALE` 60 s -> `<NAME>_BAD`, which for `T`, `CO2` and `RH` is the room's status input (`RT_BAD`, `CO2_SBAD`, `RH_SBAD`) |
| `HV_Fault`, `CV_Fault` | `none` | valve fault placeholders, FALSE |

Now: every room on its model, except **CR105**, whose temperature is `ext:EXT_T1`. This bench has no live room
sensor; a script writes the value over REST to prove the binding (test `floor`). Without a writer CR105's
temperature goes stale: the room runs on its safe positions, is a rogue zone and is left out of the temperature
aggregate ("7 of 8"); its RH, CO2 and PIR still come from its model.

Every room: supply air, duct pressure and fan running from AHU01, the building schedule from `FLOOR`.

Ports between the programs (`program.json` `links`, IN port: OUT port):

| IN | OUT | What |
|---|---|---|
| `F.T_SUP_IN` | `M.AHU_TE2` | supply air temperature |
| `F.P_DUCT_IN` | `M.AHU_PE1` | duct pressure |
| `F.AHU_RUN_IN` | `M.AHU_SF_RUN` | supply fan running |
| `M.BLDG_IN` | `F.BLDG_OUT` | run request |
| `M.P_EXT_IN` | `F.P_SP_OUT` | duct pressure set value from the reset |
| `M.P_RST_EN_IN` | `F.RST_EN_OUT` | reset enabled |
| `M.Q_FLOOR_IN` | `F.Q_TOT_OUT` | the floor's measured airflow, for AHU01's model |

Variables per room: `F.<room>_<suffix>` (lists `INP`, `STAT`, `SETS` in `gen.py`), the last good temperature
`F.TR_<room>` and its trend samples `H_<room>` (120 values, one every 15 s: the last 30 minutes).

## Add a room

1. An entry in `rooms.json` `rooms`: `name`, `label`, `size`, `people`, `area`, `q_max` (12 l/s per seat), `q_occ`
   (0.4 `q_max`), `q_stby` (about 0.5 l/s per m2), `q_unocc`, `plan` (`[x, y, w, h]` on the page), `bindings` (only
   those that differ from the defaults).
2. The plan rectangle must lie inside the drawn floor (x 24..728, y 120..792), clear of the core and the lounge, on
   the north side (bottom at most 336), the south side (top at least 576) or the west side (right edge at most
   184): that is where the supply ducts are. `hmi.py` stops with an error for any other place (there is no east
   duct).
3. `python3 sets.py save`, `python3 gen.py`, `pxe.sh build . && pxe.sh open CONFROOM.plcnx2 && pxe.sh write`,
   `python3 sets.py restore`. The new room starts on its defaults; a room that is gone is skipped.

Nothing else is tied to eight rooms: the instances, aggregates, run request, reset, panel copy, trend samples and
AHU01's design airflow follow the list. The panel has one trend drawing; the program copies the selected room's
samples into it.

## The page

![Floor plan](img/floor.png)

- **Banner**: building in use / closed, holiday, schedule Auto / In use / Closed, local time, weekday and date,
  outdoor temperature of the models (+-5 K), rooms in alarm with Ack, time lapse x1 / x5 / x10, a button to AHU01.
- **Plan**: rooms coloured blue / green / orange by the comfort word, grey while the temperature is bad; green
  frame occupied, red frame alarm, teal frame the room in the panel. Per room: name, label and seats, temperature
  (or "fault"), a person mark (green while occupied), CO2 (or "CO2 fault"), "rogue", mode word and "forced", RH (or
  "RH fault"), airflow, heating and cooling valve bars (0..100 %), "ALARM", "interlock". A click opens the panel.
- **Supply duct**: a riser from the AHU01 shaft in the core, the north and south corridor runs and a link on the
  west side; air marks move in three phases (`ANIM`, 0.6 s) while AHU01's fan runs. A branch into each room with
  its VAV damper (blade across = below 5 %, slanted = 5..60 %, along = from 60 %), marks in the branch while the
  room's airflow is above 1 l/s.
- **Floor card**: average / low / high of temperature, CO2 and RH with "N of 8" (or "no value"); occupied rooms,
  rooms in alarm, airflow measured and set; the start / stop step with what it waits for, step time and time left;
  after hours; AHU01 fan, supply air, duct pressure; the reset (active or frozen, set value, most open damper, last
  step, rogue zones by name, On / Off).
- **Room panel** (one for all rooms): occupancy (PIR, mode, hold time, people for the model, mode override with the
  time left), temperature (or "fault"), comfort word, set values in force, offset +-0.5 K, both valves with Auto /
  Hand and +-10 %, the interlock acting in words; comfort set values per mode; CO2 and RH (or "fault"), dew point,
  chilled water, CO2 set value, CO2 limit and RH limit with +/- ; airflow against its set value with a bar to the
  room's own maximum, supply air, minimum, damper; seven alarm lamps with Ack and "not acknowledged"; the room
  temperature of the last 30 minutes.
- **The panel's trend** is drawn by the page, not by the chart object: the program keeps 120 samples per room
  (every 15 s of real time, the last good value while the sensor is bad) and the page shows the selected room's as
  120 columns in a 180 px plot. The axis runs from the unoccupied heating set value - 1 K to the unoccupied cooling
  set value + 1 K (15..29 degC with the defaults), labelled with one decimal; the strip beside it marks the set
  values in force in the plan's colours (blue below heating, green between, orange above cooling); the time labels
  are the local time in 24 h, 30 / 20 / 10 minutes back and now. After a download the plot is empty and fills from
  the right. The chart object was tried first and dropped: its time axis is 12 hour only, it prints the recorded
  port's name and brings a scroll bar, and none of that can be set.

![Panel of CR103](img/popup-CR103.png)

![Panel of CR104, its heating valve by hand: "hand" on the tile](img/popup-CR104-hand.png)

![The link from AHU01 dead (test input): "link lost", "no value" for supply air and duct pressure](img/link-lost.png)

CR105 is bound to an external temperature (`ext:EXT_T1`) that nothing writes on the bench: sensor fault, safe
positions, "fault", "rogue" and "ALARM" on its tile, the sensor fault line in its panel, left out of the reset and
the aggregates. Its
trend draws the last good value (the large value says "fault").

![Panel of CR105 with the marks](img/popup-CR105-marks.png)

## Tests

`test.py`: every test sets its own stage (`stage()`: schedule, time lapse, AHU01 in operation, the room in Auto
with no test input), restores every value it changed and reads the restore back (one more check). Alarm delays are
checked from both sides. All results below are from the eight-room floor (room tests on CR103). The table has 26
rows but 23 distinct tests: the `floor-*` rows are the room tests `reset`, `rogue` and `night` run a second time
with all eight rooms watched. FF = time lapse.

| # | Test | What it proves | RESULT |
|---|---|---|---|
| 1 | `cycle` | the task really runs every 100 ms (program seconds counted with `TS` against real seconds, 0.97..1.03 over 30 s) | pass |
| 2 | `1-unocc` | closed, empty: mode unoccupied, set values 16 / 28, airflow 0; the room settles at 15.7..16.3 degC, cooling shut (FF 10) | pass |
| 3 | `2-occ` | empty in the schedule: standby; 4 people: occupied, 21 / 24, airflow set value = `q_occ`, measured airflow follows, room reaches 21 degC | pass |
| 4 | `3-co2` | 8 people: CO2 above its set value, airflow above the occupied minimum, CO2 held between set value and limit | pass |
| 5 | `4-seq` | heating -> dead band -> cooling -> dead band -> heating, each valve above 20 % in turn with the other at most 0.5 %; latch `BOTH` reset at the start and still false at the end | pass |
| 6 | `5-standby` | off-delay shortened to 30 s: still occupied after 20 s, standby after 28..36 s, set values 19 / 26, airflow set value = the standby airflow and the measured airflow within 5 % of it inside 120 s (the model's box has a 20 s lag) (FF 1) | pass |
| 7 | `6-alarms` | CO2 alarm: delay not zero, absent 12 s before its end, present after; CO2 not called faulted; gone below 1150 ppm. Temperature sensor -40: bad at once, no safe positions in the 5 s debounce, valves move at most 2 %; then 30 % / 0 and interlock 2; sensor alarm absent before 30 s, present after. Sensor back WITH demand (valve at rest above 90 % before the fault): the heating valve goes on from 30 %, within 4 % after 0.6 s, then at most 2.5 %/s. A second fault, sensor back WITHOUT demand: shut at once | pass |
| 8 | `spike` | a 3 s spike of -40 degC moves no valve by more than 2 %, no safe positions (FF 1) | pass |
| 9 | `interlock` | stage: condensation guard not on (it holds 60 s after the sensor fault of test 7); both valves by hand: cooling held shut, heating stays, interlock 1; cooling alone by hand opens; heating by hand to 30 % then shuts it; hand 60 % -> automatic with demand: no step, at most 2.5 %/s read over REST (the loop's pace is 2 %/s); without demand: shut at once; `BOTH` false | pass |
| 10 | `override` | override 7 and -1 refused (back to 0, automatic, not "forced"); 1 / 3 / 2 force the mode and its set values; a 12 s limit ends it; offset +2 K, +5 limited to +3, none in unoccupied; CO2 limit written equal to the set value is pushed to set value + 50 | pass |
| 11 | `assist` | hot room, cooling valve 100 %: airflow set value at the maximum with CO2 below its set value; humid room above 70 %RH: maximum; each back to the occupied minimum | pass |
| 12 | `cond` | dry room: guard off; dew point within 2 K: guard not on after 35 s, on after 60 s, cooling shut, interlock 3; held 10 min with the room above its cooling set value; dry again: the cooling valve opens from 0 with no step above 10 %; RH status bad (`COND_D` 60 s, FF 1): guard not on inside the 5 s debounce, on within 7 s, cooling shut | pass |
| 13 | `crowd` | three times the seats for two hours (FF 20): airflow at the maximum throughout, CO2 alarm, no sensor fault, the room always in the CO2 aggregate | pass |
| 14 | `flat` | CO2 frozen in standby: no fault, no warning; frozen through the warning time of occupied time (120 s for the test, FF 10): warning only, not before, no fault, no alarm, not rogue, still in the aggregate, airflow unchanged; clears when it moves. Status bad: CO2 faulted at once, fallback airflow = minimum + half the span, out of the aggregate, sensor alarm from both sides of its delay; RH: guard on; temperature: no safe positions in the debounce, then 30 % / 0 | pass |
| 15 | `talarm` | temperature alarm: room held 2 K above its cooling set value; no alarm inside the hold-off after a mode change although the deviation has lasted longer than the delay; none before hold-off + delay, there after; a new mode change holds it off again (300 s / 100 s for the test, FF 10) | pass |
| 16 | `clock` | test clock, UTC in, local out: both summer time changes, a Monday the 1st across midnight, 31 Dec -> 1 Jan, New Year and 24 Dec holidays, a working day in and out of hours, Saturday, 29 Feb 2028; the schedule follows | pass |
| 17 | `night` | building closed: a room forced to occupied starts AHU01 (step 1, after hours, request at AHU01, airflow alarm held off, reset frozen), steps 2 and 3, the room gets air; released: run-on (20 s for the test) then step 0; a person at night requests again; left before the fan ran: step 0 (FF 1) | pass |
| 18 | `reset` | empty floor: down in steps of exactly 2 Pa to 50 Pa, AHU01 takes it, duct pressure follows; full rooms: up until the most open damper is inside 70..90 %, largest step at most 4 Pa (controller's monitor); frozen while AHU01 is stopped and during the hold-off; then steps again (one step every 6 s) | pass |
| 19 | `rogue` | blocked branch: damper 100 %, airflow alarm absent before its delay and present after, not rogue before its time, then rogue: left out of the reset's damper and counted; with no room left the reset holds; a sensor fault makes a rogue zone too (delays 30 s, FF 1) | pass |
| 20 | `floor` | two rooms occupied: only they change mode, the total airflow set value rises by their share, measured total = sum of the rooms and reaches AHU01's model; aggregates computed by the test and compared, all rooms good and with one room at -40 (left out, count one lower, lowest not -40); CR105 takes the external value | pass |
| 21 | `schedule` | closed: all rooms unoccupied, AHU01 loses its request and stops; in use: all standby, AHU01 runs, step 3 | pass |
| 22 | `supply` | AHU01's supply set value curve 4 K lower: the rooms' supply air falls more than 2.5 K, three rooms' heating valves open further, the rooms hold 20.5..21.6 degC | pass |
| 23 | `keep` | `sets.py save` / `restore`: two changed set values of two rooms and two floor values (`T_CHW`, `SEN_ALM_D`) come back | pass |
| 24 | `floor-reset` | test 18 with eight rooms | pass |
| 25 | `floor-rogue` | test 19 with eight rooms (the other rooms' most open damper takes over) | pass |
| 26 | `floor-night` | test 17 with eight rooms | pass |
| 27 | `ilkmark` | added later, run alone on a later download of the same sources: heating by hand at 30 %, room above its cooling set value, cooling in automatic: cooling shut and interlock 1 shown, and still shown through 3 min of real time (176 samples) | pass |
| 28 | `links` | the beat from AHU01 held: link bad after 2 s, airflow alarms inhibited (none in 12 s with a failed box and a 5 s delay), fan not taken as running, reset frozen, supply air and duct pressure marked bad; back when the beat is back. Damper feedback bad: the room out of the reset at once. Measured airflow bad: out of the floor's total, no airflow alarm, sensor alarm after its delay | pass |
| 29 | `delays` | five delays counted in the controller from the condition's own edge: sensor fault debounce 5 s, sensor alarm 8 s, airflow alarm 6 s, rogue zone 9 s, temperature alarm 7 s: each one sample after its time, none early | pass |

How the results came about. On an earlier build the last full run passed 22 of 26; `6-alarms`, `flat`, `talarm` and `floor` failed on their own
stages. The stages were corrected and rerun alone: `floor` passed, the room rerun passed `6-alarms` and `flat`
but still showed `talarm` FAILED; `talarm` passed only in a later single run. No run in one piece
existed at that point.

On the last build (guard at once on a bad sensor, drawn trend; new checks in `5-standby`,
`6-alarms`, `interlock`, `cond`, `keep`), three full runs in one piece on that build:

| Run | Result | What failed, and what was changed |
|---|---|---|
| 1 | 24 of 26 | `5-standby`: the new airflow check allowed 60 s and 10 %; the model's box has a 20 s lag and stood at 13.3 against 12.0 l/s (steady state read later: 12.0). Check changed to 5 % inside 120 s. `floor-night`: "after hours shown, AHU01 has the request" was read in the instant step 1 appeared and was not yet true; the check now waits up to 2 s for each (a changed check: at once -> within 2 s) |
| 2 | 25 of 26 | `interlock`: with both valves by hand the page showed interlock 3 (condensation guard), not 1. The guard, new in this build, was on for 60 s after the sensor fault that ends `6-alarms`, 20 s before. The cooling valve was shut as required; control unchanged. The test now first waits for the guard to be off (stage), the check itself is unchanged |
| 3 | 26 of 26 | - |

Control code was not changed between the three runs, only `test.py`. In run 3 the guard was already off when
`interlock` started (wait 0 s), so its new stage line was not exercised with the guard on. One earlier test found a
fault outside the floor: AHU01's plant model latched a false fan fault after a stop from full speed
(its run feedback followed the coasting wheel for longer than the motor module's supervision time), fixed in
the AHU01 example.

Later, on later downloads of changed sources (condensation alarm only when cooling is wanted, sensor fault as its
own state, the "hand" mark, timers counted from the cycle after the edge, status on the linked values): the whole
set once more (27 of 27, without `links` and `delays`), then `links` and `delays` (both passed at their first run)
and `rogue`, `floor`, `floor-rogue` again on the build with the linked-value changes. The other tests did not run
on that last build.

Not in `test.py`: `deploy_keep.py`, around two real downloads (2026-12-10, passed): the first 45 s after a download
read every half second: no room with its own sensor at the fault position, no valve stepping (largest change
1.2 %/s against the loops' 2 %/s). Five operator values changed
(a CO2 set value, a heating set value, a forced mode, the chilled water temperature, an alarm delay) and saved
with `sets.py`; the floor downloaded with a ninth room added to `rooms.json`: the controller back on its initial
values, the ninth room there on its defaults, the five values written back and read back (166 values); then the
eight-room floor again and the values of before. A run before it stopped at the first download: the tool's
`write` gave up waiting 36 s before the controller reported the new project; the script now waits longer itself.

## Requirements, item by item

The requirements beyond the specification came in three groups: A control, B tests, C page; items 2.1 to 2.12; and
3 (the flat line withdrawn as a fault). `test.py` names them the same way.

| Item | How it is done | Test |
|---|---|---|
| A1 faulted sensor out of the aggregates | `FLOOR` aggregates skip a room whose `T_BAD` / `CO2_BAD` / `RH_BAD` is set; `T_N` ... "N of 8" on the card | `floor`, `crowd` |
| A2 interlock against every command | `FB_ROOM` section "interlocks" after "operator level"; `ILK` on plan and panel | `interlock`, `4-seq` |
| A3 occupied outside the schedule gets air | `N_REQ` -> `AHU_REQ`, step chain step 4 run-on 900 s, `AFTER_H` on the card | `night`, `floor-night` |
| A4 alarm inhibits | `VAV_INH` (step < 3, fan off, `P_DUCT < P_MIN`); `TEMP_HOLD` after a mode change, set values in force; `xCo2Hi` 50 ppm hysteresis, not with `CO2_BAD` | `6-alarms`, `talarm`, `night`, `rogue` |
| A5 slow reset, freeze, rogue zone | trim and respond in `FLOOR`, steps clamped to 4 Pa, `RST_ACT` only in step 3; `ROGUE`, `DMP_REQ`, `N_ROGUE`, names on the card | `reset`, `rogue`, `floor-*` |
| A6 CO2 / RH fault reaction | `rFb` fallback demand in `FB_ROOM` "airflow" | `flat` (CO2 status bad; RH fallback not tested) |
| A7 override as enumeration, shown, expiring | `MODE_OVR` check, `OVR_CLR`, `OVR_TIME`; "forced" on the plan | `override` |
| A8 condensation guard | `TDEW` (Magnus), `xCraw` / `xCond`, `T_CHW` 15 degC parameter, `ALM_COND`, `ILK` 3 | `cond` |
| A9 debounce, bumpless return | `T_BAD` at once / `T_FLT` after `T_BAD_D` 5 s; loops tracked, rate 2 %/s | `6-alarms`, `spike` |
| B1 interlock latched | `BOTH` in `FB_ROOM` (both above 0.5 % in one cycle), `MON_RST` | `4-seq`, `interlock` |
| B2 alarm delays from both sides | checks before and after each delay; a zero delay fails | `6-alarms`, `rogue` |
| B3 aggregates asserted | `agg_check()` in `test.py`, all good and one faulted | `floor` |
| B4 new tests | override, night, reset rate and freeze, rogue, CO2 stuck, bad override, guard, offset, assist, RH demand, holidays, supply in three rooms | `override`, `night`, `reset`, `rogue`, `crowd`, `cond`, `assist`, `clock`, `supply` |
| B5 order-independent tests | `stage()`, `T.set()` remembers, `T.restore()` writes back and reads back | every test |
| C1 trend not cut off | drawn by the page as 120 columns in a 180 px plot, axis from the set values, 24 h time labels (section "The page") | screenshots |
| C2 bars to the room | `P_VPCT` / `P_QPCT` in % of the room's `QMAX`; valve bars 0..100 % | screenshots |
| C3 readable text | `SMALL` dark grey on the tinted rooms, no text below 11 px | screenshots |
| C4 plan marks | one mark per cause: "forced" (mode override), "hand" (a valve by hand), "interlock" (never both / condensation guard), "fault" / "CO2 fault" / "RH fault" instead of the number, "rogue" | screenshots |
| C5 screenshots after the last page change | date at the top of this file | - |
| 2.1 crowded room is not a fault | no "stuck high" rule; the flat-line fault of this item is replaced by item 3 | `crowd` |
| 2.2 no wind-up, no bad measurement | blocked loops track the applied value, conditional integration at both limits, change-over wait 120 s for a shut valve (`l29check.py`), `rTg` last good value, rate 2 %/s when opening, shut at once when released without demand | `cond`, `interlock`, `spike`, `6-alarms` |
| 2.3 interlock on the final commands, one threshold | interlock on `rHc` / `rCc` after the hand values; 0.5 % in the loops, the interlock and the test latch | `interlock`, `4-seq` |
| 2.4 run request from the mode, run-on stated | `N_REQ` counts mode occupied (and forced standby); 15 min hold + 15 min run-on = 30 min, by choice | `night`, `floor-night` |
| 2.5 guard fails safe, no chatter | dew point: 0.5 K, `COND_D` 60 s both ways; temperature or RH bad for `T_BAD_D` 5 s: guard on at once, without the 60 s on top; off `COND_D` after the value is back and dry | `cond`, `flat` |
| 2.6 clock | days-since-1970 arithmetic, EU summer time in ST, MMDD ranges, empty list = FALSE | `clock` |
| 2.7 operator-proof guards | CO2 limit >= set value + 50, `SP_C >= SP_H + 1`, span >= 0, `P_REF >= 1`, NaN out of range, "no value", all rogue -> hold | `override` (CO2 limit), `rogue` |
| 2.8 shared panel writes | `SELR` one value; `POP_LOCK` 2 s blocks writes after a change, "loading ..." (deviation) | not tested |
| 2.9 operator values survive | `sets.py` around a download: per room `gen.KEEP` (set values, offset, override, airflow limits, hand values), for the floor `sets.FLOOR` (schedule override and times, reset switch and steps, off-delay, chilled water temperature, alarm limits and delays). A running override starts its time again at the restore; a power cycle without a restore loses everything | `keep`, `deploy_keep.py` |
| 2.10 tests set their own stage | `stage()` sets mode, both hand switches, test inputs | every test |
| 2.11 total airflow is what the AHU delivers | `Q_TOT_OUT` -> `M.Q_FLOOR_IN`, AHU01's duct pressure drops with it | `floor`, `reset` |
| 2.12 room humidity follows temperature | moisture content in `FB_ROOM_SIM`, RH derived with Magnus | `cond`, `assist` |
| 3.1 fault only from status or range | `T_BAD` / `CO2_BAD` / `RH_BAD` = status input OR out of range (NaN included) | `flat`, `6-alarms` |
| 3.2 flat line a warning only | `FLAT_W`: `RES_*`, `FLAT_D` 8 h, counted only in mode 1; nothing acts on it | `flat` |
| 3.3 every bound value brings its status | `gen.py`: `ext:` binding of `T`, `CO2`, `RH` -> `RT_BAD`, `CO2_SBAD`, `RH_SBAD`; test inputs `TSB`, `CSB`, `HSB` | `flat` (test inputs), `floor` (external T) |
| 3.4 crowded room rule stands | as 2.1 | `crowd` |
| 3.5 tests | steady value in standby, status bad, frozen through the occupied warning time (shortened to 120 s) | `flat` |

## Deviations

- **Start / stop order is a step chain in ST, not SFC.** SFC needs its own licence in PLCnext Engineer
  (`LIC001 No license for SFC found`, `../../reference/sequence-st.md`); an accepted deviation. The
  page shows the step, what it waits for, the step time and the time left.
- **Alarms are flags with an acknowledge state (`ALM_ST`), not a platform alarm system**: no alarm list with time
  stamps, no history. Ack (`ACK_CMD`) acknowledges every room's alarms at once.
- **One panel selection in the controller for all browsers** (`SELR`): two operator stations steer each other's
  panel. Writes are refused for 2 s after a selection change (`POP_LOCK`) and the panel says "loading ...", so a
  value set for one room cannot land in the room another station just picked; whose selection it is cannot be
  shown.
- **No retain.** `{ Retain }` is not taken from a generated source, so a download (Write and Start) puts every
  value back to its initial value: `sets.py` saves the operators' values before and writes them back after. A
  restart of the controller without `sets.py restore` loses them. The panel's
  trend samples are program variables too: the plot starts empty after every download.
- **Local time and summer time are computed in ST** from the UTC `RTC` (zone UTC + 2, EU rule), not taken from a
  time zone service of the controller.
- **Chilled water temperature is a parameter** (`T_CHW` 15 degC): the bench has no such point.
- **The task cycle is assumed**: every timer counts `TS` = 0.1 s; test `cycle` checks it.
- **The time lapse `FF` scales control and model alike**: alarm delays and holds run faster in a test too.
- The temperature alarm also acts in unoccupied (below 14 degC at night); a room forced to standby also requests
  AHU01.
- **No live sensor on this bench**: CR105's temperature is an external value written over REST; without a writer
  it is in fault.
- The supply air temperature is not an input of `FB_ROOM`: only the model uses it; the panel shows the floor's.

- **The panel's trend is not the platform's chart object** but columns drawn from samples the program keeps
  (30 minutes, one value every 15 s, lost at a download): the chart object's time axis is 12 hour only and its
  legend and scroll bar cannot be switched off. No zoom, no longer history.
- **On-delay alarms compare a running counter with their delay**: raising a delay while the cause is still there
  drops the alarm until the counter has caught up (no action hangs on it).
- CR105, bound to an external temperature that does not answer its valves, shows what such a binding does to a
  model room: the loop winds against a value it cannot move and the model's own temperature runs away (its RH
  and airflow with it). With a real sensor in a real room this does not arise.

## Not tested

- The airflow alarm's inhibit by low duct pressure.
- The RH fallback airflow (only the CO2 one); a not-a-number or infinite input; the card's "no value" (no good
  room).
- Two browsers at once on the panel (the 2 s write lock); the panel's auto close; the acknowledge states.
- An operator forcing a valve variable past the program (Engineer's force in online mode). A write over REST to
  `F.<room>_HV` is overwritten in the next cycle by construction.
- A power cycle of the controller.
- Valve fault placeholders. A binding `ext:<NAME>` for `HV_Fault` / `CV_Fault` would be declared REAL by
  `gen.py`: not supported yet.
- "Fan did not start" (`FSQ_ALM`), AHU01's step chain with a fan fault while the floor runs.
- `interlock` started while the condensation guard is still on after a sensor fault (the stage wait was 0 s in the
  passing run).
- The device a stranger has: everything ran on the virtual controller only.
