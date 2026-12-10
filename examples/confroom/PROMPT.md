# Example prompt: a floor of conference rooms from one function block type

What a user with the public PLCnext Engineer skill installed would type to get this example: eight conference
rooms on one controller, every room an instance of the same function block type (`FB_ROOM`) with its own plant
model (`FB_ROOM_SIM`), generated from a room list into one program `FLOOR` that runs beside the AHU01 example and
is supplied by it; a floor plan page with one shared room panel; scripted tests over the page's REST interface.

Tried with: `plcnext-engineer-skill` as of 2026-12-10, PLCnext Engineer 2026.6, a Virtual PLCnext Control 2000
(x86, firmware 2026.6.1). The first build came from the short prompt and a few follow-ups; it was then refined in
several passes that added the requirements no prompt had produced. The full prompt asks for all of them.

## Short

```text
Build a repeatable conference room program on my PLCnext controller: room sensor (temperature, RH, CO2, PIR), a
VAV box and heating and cooling radiators with control valves. Verify one room first, then draw a floor plan and
copy the program to eight rooms, each with its own bindings. The operator page needs the floor plan with averages,
highs and lows, and a panel per room with occupancy, temperature and the air quality set values. No I/O: simulate
the rooms.
```

## Full

```text
Build a floor of conference rooms on my PLCnext controller with the PLCnext Engineer skill, beside the AHU01
example that is already there. Structured Text, 100 ms task, no I/O: a plant model per room.

One room = one function block type, one instance per room generated from a room list (JSON), not copy-paste.
Adding a room is one entry in the list and a regenerate.
- Inputs: temperature, RH, CO2, PIR, measured airflow, damper position, supply air temperature, duct pressure,
  building schedule. Outputs: VAV airflow set value (l/s), heating valve and cooling valve 0..100 %.
- Modes: occupied while the PIR is held (15 min off-delay), standby while the schedule says in use, otherwise
  unoccupied; movement at night makes the room occupied. Operator mode override: only 1, 2, 3 force a mode,
  anything else is automatic; it expires after 4 h (settable, 0 = never) and shows on the plan.
- Set values heating / cooling: occupied 21 / 24, standby 19 / 26, unoccupied 16 / 28 degC; offset +-3 K.
- Sequence heating valve - dead band - cooling valve, two PI controllers; never both open. The interlock and
  the safe positions act on the value that really goes to the valve, after the operator's hand value; "open" is
  above 0.5 % everywhere. Show on the plan when an interlock is acting.
- A loop whose valve is held by something else (interlock, guard, fault position, hand) must not wind up: it
  tracks the applied value, with conditional integration. When the hold ends the valve never steps open.
- The loops never see a bad temperature: they keep the last good value from the first bad moment; a 3 s spike
  of -40 degC must not move a valve by more than 2 %. A temperature fault acts after 5 s, bumpless return.
- Airflow = the largest of: CO2 demand (ramp from the mode minimum at 800 ppm to the maximum at 1000 ppm), cooling
  assist (cooling valve 80 -> 100 %), RH demand (60 -> 70 %RH), the mode minimum; at most the room maximum.
- Sensor fault = a bad or stale status (every bound value, temperature, CO2 and RH, brings its own) or out of
  range (not-a-number too), nothing else. A value that does not move for 8 h of occupied time (one sensor
  resolution: 0.1 K, 1 ppm, 0.1 %RH) is a maintenance warning only. A value that is high for a long time is NOT a
  fault: a crowded room gets maximum air and the CO2 alarm. Temperature fault: heating valve to 30 %, cooling
  shut. CO2 or RH fault: a fixed fallback airflow. A faulted sensor is left out of the floor's low / average /
  high, and the card shows how many count.
- Condensation guard on the cooling radiator: dew point from temperature and RH (Magnus); within 2 K of the
  chilled water temperature (15 degC) the cooling valve is shut, with an alarm; 0.5 K hysteresis, 60 s on and
  off; on when temperature or RH is faulted.
- The CO2 limit stays at least 50 ppm above the CO2 set value whatever the operator writes.
- Alarms with acknowledge: CO2 above 1200 ppm for 10 min (50 ppm hysteresis, never from a faulted value),
  temperature 2 K off its band for 15 min (not within 60 min of a mode change), sensor fault, airflow off its set
  value by 20 % for 5 min (not while the AHU is stopped, within 5 min of its start or with the duct pressure
  low), two valve fault placeholders, condensation risk.
- A plant model per room: heat balance (people, radiators, supply air, outdoor losses), CO2 from people diluted
  by the airflow, moisture content from people and airflow with RH derived from it and the room temperature, a
  VAV box that follows its set value as far as the duct pressure allows. Test inputs: people, extra heat, extra
  moisture, broken temperature sensor, blocked branch, frozen CO2 value, bad status of each sensor. A time lapse
  factor for the tests.

The floor: eight rooms CR101..CR108 (20, 16, 8, 8, 4, 4, 10 and 6 seats; 60, 45, 24, 24, 12, 12, 30, 16 m2), three
on the north side, four on the south, one on the west, a corridor ring, a core and a lounge. One room's
temperature comes from outside the program (a value with a beat counter that something else writes; stale after
60 s); the rest from their models. Aggregates: low / average / high of temperature, CO2 and RH, occupied rooms,
rooms in alarm, total airflow.

AHU01 supplies the floor: connect the two programs by ports. The rooms' supply air is its supply air temperature,
their duct pressure is its duct pressure, its model takes the floor's total airflow, and it runs when the floor
asks. A weekly schedule Mon-Fri 07:00-18:00 with holidays (New Year, May Day, 24-26 Dec), local time with
daylight saving computed in the program, with a test clock. A room in the occupied mode outside the schedule
(by movement or forced) also starts the AHU, with a 15 min run-on, and the card says "after hours". The floor's
start and stop is a step chain shown on the page with its step, what it waits for and the step time. Duct
pressure reset, trim and respond: most open damper above 90 % -> +4 Pa per 2 min, below 70 % -> -2 Pa, else
hold; 50..150 Pa; frozen while the AHU is stopped and for 5 min after its start. A rogue zone (damper above 95 %
for 30 min with its airflow alarm, or a sensor fault) is left out and named; if every room is rogue it holds.

A new download must not lose the operators' set values: save them before and write them back after.

Page: a floor plan with every room coloured blue / green / orange by its temperature band, occupancy marked,
name, temperature, CO2, mode, RH, airflow, valve bars; a card with the aggregates, the step chain, the AHU and
the reset. Subtle animation: air marks along a supply duct from the AHU through the corridors, a branch into
each room with its VAV damper drawn open or shut, running only while that room gets air. A click on a room
shows ONE panel shared by all rooms: occupancy and override, temperature with set values and offset, CO2 and RH
with their set values and +/- buttons, airflow against set value, damper, valves with Auto / Hand, alarms, a
temperature trend. A faulted sensor shows the word "fault", never a wrong number; forced mode, interlock and
rogue zone are marked on the room. Bars scaled to the room's own maximum, no text below 11 px. Nothing
overlapping, nothing cut off: show me screenshots.

Tests as a script over REST, pass / fail per check, results as files; one room alone on the controller first,
then the floor. Every test sets its own starting state, restores what it changed and reads the restore back.
"Never both open" is proven by a latch in the controller, not by sampling. An alarm delay is proven from both
sides. The aggregates are computed by the test from the rooms' values and compared. One test per requirement
above.
```

## What the builder added by hand that the prompt alone did not produce

- The short prompt gave the room type, the floor, the plan and the panel. By follow-up: AHU01 as the supply, the
  duct pressure reset, a real schedule with holidays, the animated duct with dampers.
- From those passes (the README's table "Requirements, item by item"): the interlock after the hand level, a
  faulted sensor out of the aggregates, air for a room used at night, alarm inhibits, a reset that cannot step,
  fallback airflow, the override as an enumeration, the condensation guard, the debounce, anti-windup by
  tracking, a crowded room is not a sensor fault, the clock with daylight saving, tests that prove instead of
  print.
- Worked out on this platform: a program has no local time and no retain flag from generated
  sources; the page has one selection for all browsers; an alarm system is not part of the page, so alarms are
  flags with an acknowledge state; SFC needs its own licence, so the start / stop order is a step chain in
  Structured Text; test scripts talk to the controller's REST interface directly (30 ms a read) instead of through
  the engineering tool.
- The room model's humidity had to become a moisture content: with RH from people and airflow only, a room that
  warms up keeps its RH, its dew point climbs and the condensation guard never lets go.
- A fault in the AHU01 example's plant model turned up only with a floor behind it: the fan's run feedback
  followed the coasting wheel, so a stop from full speed outlasted the motor module's supervision time and latched
  a fan fault. The feedback now follows the command, as a drive's does.
- Times to expect: the rooms' time constants are 300 s and most tests use a time lapse of 10 (1 for the tests
  that time a delay in real seconds, 20 for the two-hour crowd); the room tests take about 40 minutes, the floor
  tests about 25.

## What you need

- PLCnext Engineer on a Windows machine the agent can drive, and a controller or the virtual controller, set up
  as the skill's README describes (licences are yours to decide).
- The skill's AHU01 example (it is copied into the project by the generator).
- Python 3 on the machine the agent runs on. No I/O: the plant models stand in for it.
