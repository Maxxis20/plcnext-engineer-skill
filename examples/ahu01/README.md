# AHU01: an air handling unit with device control modules, step sequences and a plant model

Example prompt for this result with the public skill: [PROMPT.md](PROMPT.md).

A complete air handling unit in one project: supply and extract fan with duct pressure control, rotary heat
recovery, heating coil with pump, cooling coil (chilled water, or warm water as a second heating stage), two
dampers. It is the unit of the AHU01 example in `ebo-workstation-skill` (its `DESCRIPTION.md` is the description of
operation: plant, I/O names, functions, set values, limits, alarms), rebuilt for PLCnext. The unit has no I/O: a
plant model in the controller closes every loop, so the whole example runs on a bare controller.

**Proven** on an AXC F 2152 (firmware 2026.6.1) and on a Virtual PLCnext Control 2000 (x86), PLCnext Engineer
2026.6: written and running, the tests below passed. What was not tried is at the end.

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
`checks/fancheck*.txt` in `../confroom` (the version before: the published `5a46fc4`). On the controller (`../confroom/fanctl.py` over REST, build `AHU01_171023` on the virtual
controller): a supply fan fault in run with no write, `SUP_T` := -1E9 once, `SQ_STEP` := 4 once, `SUP_T` := 0 every
1 s, and the stop command as control: the extract fan's command off in the same poll, off at the end, 5 of 5
(`checks/fanctl-AHU01_171023.txt` in `../confroom`). The published sources
differ from the ones built for these runs by comments only (internal references taken out of comments in `MAIN` and
`FB_PI`: with every comment removed the code is the same as built).
Still true: a client that reaches the page server can write the operating mode and the devices' modes; keep the page
server out of reach of untrusted clients (login on, REST off where it is not needed).

This version's `MAIN` and `FB_PI` ran on the virtual controller only: as the unit of the conference-room build
`CONFROOM_154120` (its room and floor tests all passed) and alone in `AHU01_171023` (`fanctl.py`). The AXC F 2152 runs
in the test table below are of the version before; its rows 5 and 17 show that version's fan-fault behaviour (the
other fan stopped through the step chain).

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

![Overview: the unit with live values, set value boxes, the stage in control](img/overview.png)

![Sequences: the start / stop step chain and the supply temperature stages](img/sequences.png)

| File | What |
|---|---|
| `program.json` | project `AHU01`: POU list, task `Cyclic100` (100 ms) with instance `M`, page server without login, REST on |
| `src/FB_MOTOR` | motor module (fans TF01 / PF01, rotor SC3, pump P1): Off / Manual / Auto, interlock over every mode, feedback supervision with a latched fault, run hours, starts, bumpless Auto -> Manual |
| `src/FB_VALVE` | modulating valve module (TV1, TV2): the same, position feedback supervision, hours open, openings |
| `src/FB_DAMPER` | open / closed damper module (FZ01, FZ02) with end switch supervision |
| `src/FB_PROTECT` | **ladder sheet** (`Code.ld.py`): protection chain, eight reset-dominant latches, trip and freeze group |
| `src/FB_PI` | positional PI with tracking (bumpless take-over, hand-over and return from Manual) |
| `src/FB_LAG`, `src/FB_RAMP` | first-order lag, rate limiter |
| `src/FB_AHU_PLANT` | plant model, with fault injections and a fast-forward factor |
| `src/MAIN` | the program in Structured Text: clock and time program, start / stop step chain, temperature sequence, pump logic, device calls, alarms, MQTT ports |
| `hmi.py` | five operator pages: Overview, Sequences, Devices, Alarms, Test |
| `fuxa_view.py` | FUXA view of the values published over MQTT |

## Build and run

```bash
P=../../scripts/pxe.sh
$P build . && $P open AHU01.plcnx2 && $P write     # 0 errors, 0 warnings; written and running
$P read M.SQ_STEP M.TE2 M.ACTIVE_SP M.UNIT_ST
$P hmi out.png                                      # https://192.168.1.10/ehmi/hmiapp.html
```

For the virtual controller set `"base": "VPLC2000X86-2026.0"` and its address in `program.json`
(`../../reference/virtual-control.md`). The page server runs without login and with REST on (`hmi_server`): anyone
on the network can read and write the page variables. For a test bench only.

## How it works

**Unit mode** (banner, every page): Off / Manual run / Auto. Auto runs on a time program from the controller's
clock (`RTC` system variable, UTC + `TZ_H`), start and stop hour on the Sequences page, plus an extended run
button (1 h). A class A alarm stops the unit in every mode.

**Start / stop step chain** (pattern of `../pump-sequence`: requirements walked one by one, settle time,
supervision time, alarm held until Reset): 1 dampers open (both end switches), 2 extract fan (running, duct
pressure above 10 Pa), 3 supply fan (the same), 4 pressure up (both within 20 %), 5 pre-heat (when the outdoor
temperature is 9 degC or less at the start: pump running, supply air at set value - 2 K; heating valve loaded
with 75 %, rotor 100 %), 6 run (supervises fans and dampers), 7 fans off, 8 run-on 10 s then dampers closed. A
trip (class A) sets the step to 0 at once and the interlocks close everything. A requirement not met in its time
is a class B alarm: the chain goes to step 7 and stops in order, and the unit waits for Reset.

**Temperature sequence**: one PI per stage on the supply air temperature TE2, set value compensated by the
extract air. Heating side: rotor -> cooling coil with warm water (only with "warm water") -> heating coil.
Cooling side (cooling season): rotor (only when the outdoor air is warmer than the extract air) -> cooling coil.
A stage is released after the one before has been at 100 % for 30 s and handed back after 0 % for 30 s; neutral
zone 0.5 K between the sides. A controller whose stage is not in control, or whose valve or rotor is not in Auto,
follows the actual output, so every take-over is bumpless. Also: pre-heat, a 20 min rotor hold after it, rotor
frost limit, coil return water control (at least 10 degC at all times), freeze group (heating valve 100 %, pump
on).

Two things in the sequence are worth copying, both found by a test (see "Two faults" below):

- **The "stage below at 100 %" timer counts only while that stage itself controls.** A higher stage holds the
  stage below at 100 %; a timer that looks only at the output goes on counting and releases the higher stage
  again in the cycle after it gave control back.
- **The rotor stage's output is a share of the full recovery, not a speed.** The speed comes from the inverse of
  the recovery curve (`ROT_N0`, `ROT_NK`; `ROT_LIN` = FALSE switches this off). A rotor recovers nothing below a
  minimum speed, most of it within the next 20 % and hardly more above 60 %: with the speed as controller output
  the loop gain changes many times over the range.

**Device modules**: every device has a mode Off / Manual / Auto on the Devices page, or in its panel on the
Overview (click the device). Auto takes command and speed / position from the sequences; Manual those of the page
(taken over from the running state at the switch); the interlock wins over every mode: fans stop on a trip or when
a damper is not open, the rotor stops without supply air, the pump is forced on and the heating valve to 100 % by
the freeze group, the cooling valve and the dampers close on a trip. Feedback supervision sets a fault that holds
until Reset; a faulted motor stops.

**Protection chain** (ladder, `src/FB_PROTECT/Code.ld.py`, 27 networks): freeze (coil return water or supply air
at 6 degC, or a sensor fault), fire alarm, emergency stop, pump fault, heat supply pressure / temperature, supply
/ extract air fire temperature (50 degC). Each cause sets its latch; Reset resets it only once the cause is gone.
Any latch = trip; freeze or pump latch = freeze group. `MAIN` (ST) calls the sheet and uses its outputs.

**Alarms**: 25, each with a name and a class: 8 A (the latches), 13 B (device faults, sequence alarm, deviations
of supply temperature and duct pressures, outdoor sensor, rotor icing), 4 C (three filters, a device not in Auto).
State per alarm 0 normal, 1 active not acknowledged, 2 active acknowledged, 3 gone not acknowledged.

![Alarms page after a freeze trip](img/alarms.png)

![Devices page: mode, command, feedback, hours and starts of every device](img/devices.png)

**Operator pages**: on the Overview a click on a device opens its control panel (mode, manual controls, state),
"All steps" a panel with every start / stop step, what it does, its requirements and their state. Which panel is
open is the variable `M.POP`, so every browser shows the same one; it closes by itself after 5 min.

![Device panel on the Overview](img/panel-device.png)

![Panel with all steps and their requirements](img/panel-steps.png)

## Plant model

`FB_AHU_PLANT`, algebra and first-order lags in the 100 ms task: fans with a 30 s ramp, pressures with the square
of the speed and the damper opening, rotor recovery curve (0.616 at full speed, nothing at or below 17.5 %),
heating coil with valve characteristic and pump, coil return water (780 s), cooling coil (chilled 7 degC or warm
30 degC water), supply fan heat, a room with a 3 h lag, extract air and three room sensors. Test inputs on the
Test page: outdoor temperature, room load step, fast-forward factor (slow thermal lags only) and ten fault
injections.

## MQTT and FUXA

24 ports `AHU_*` are flagged `{ OutputPort, PROFICLOUD }`; the controller's firmware client publishes them once
a second, `../../scripts/win/mqtt-flatten.js` makes one topic per value, FUXA shows them (`fuxa_view.py`). The
path is the one of `../dh-ex2` (described there); the view expects the topics `plcnext/dh/AHU_<NAME>`.

![The same values in FUXA, over MQTT](img/fuxa.png)

## Tests

On the AXC F 2152, values read over REST while the model ran:

| # | Test | Result |
|---|---|---|
| 1 | Start in Auto, outdoor 0 degC (with pre-heat) | steps 32.0 / 9.8 / 10.6 / 80.4 / 4.0 s, running after 137 s; duct pressures 77-79 of 80 Pa and 59 of 60 Pa |
| 2 | Stop | fans off 14.1 s, run-on and dampers 40.8 s; rotor and cooling valve off, heating valve on return water control, pump on |
| 3 | Outdoor -5 degC | rotor held at 100 %, heating coil in control; supply air 19.3 at set value 19.1 degC, valve 18-19 % |
| 4 | Outdoor +28 degC, cooling season | rotor as cooling recovery to 100 %, after 30 s the cooling coil; supply air 22.1 -> 19.5 degC |
| 5 | Supply fan feedback lost | device fault after 16 s, sequence alarm, orderly stop; restart after Reset |
| 6 | Freeze | trip at 5.5 degC return water: step 0 at once, heating valve 100 %, pump on. Reset has no effect while the cause is present |
| 7 | Heating valve to Manual and back | no bump either way (18.20 % taken over; back in Auto from 44.9 %) |
| 8 | Interlock over Manual | pump stopped by hand is forced on by the freeze group |
| 9 | A device in Off | class C alarm "device not in Auto"; back to Auto from the actual position |
| 10 | MQTT and FUXA | 24 topics at the broker, the view live |

On the virtual controller (the two faults):

| # | Test | Result |
|---|---|---|
| 11 | Hand-back: start at 0 degC (coil stage in control), then outdoor +18 degC | heating valve at 0 %, 30 s later the rotor stage in control (8.5 min after the change); the up-timer stays at 0 while the rotor is held |
| 12 | Mild weather, +17.5 degC, rotor stage in control | rotor speed steady at 22-24 %, supply air closes in from 0.3 K below the set value to inside the 0.1 K dead zone, no swing in 35 min |
| 13 | The same with `ROT_LIN` = FALSE and 30 s | swings: supply air 18.0 ... 19.4 degC, rotor 17 ... 42 %, period 16 min |
| 14 | Start with pre-heat at 0 degC, controller taking over from `PH_START` = 25 % | supply air peaks 22.3 degC at a set value near 19.5; with 75 % (the pre-heat load, as before) 25.5 degC. The two starts were 20 min apart on the same model, the first from a cold unit |
| 15 | Fire alarm, emergency stop, heat supply pressure, heat supply temperature (one after the other) | each: trip at once (step 0, fans and rotor stopping), its latch set, one class A alarm; Reset with the cause present does nothing; after the cause is gone Reset clears it and the unit restarts to step 6 |
| 16 | Pump feedback lost | pump fault after 15 s, trip, freeze group; restart after cause gone and Reset |
| 17 | Extract fan feedback lost | fan fault, sequence alarm (two class B), orderly stop from step 6; restart after Reset |
| 18 | Rotor drive fault | class B alarm, rotor module in fault, the unit keeps running and the heating coil takes the load; Reset only once the cause is gone |
| 19 | Filter dirty | class C alarm after 30 s, gone by itself with the cause |

## Two faults a test found

Both were in the first version of this example and went unnoticed in the tests above; the port of this unit to
another make of controller found them.

1. **The heating coil never handed back to the rotor.** Reproduced: unit started at 0 degC (coil stage in
   control after the pre-heat), outdoor temperature then set to +18 degC. Ten minutes later the heating
   valve had been at 0 % for a long time, the rotor was still held at 100 %, the supply air was 6 K above its set
   value and the coil stage was still the one in control: its 30 s hand-back timer ran out again and again, and
   each time the stage was set again in the next cycle (the "rotor at 100 %" timer stood at 700 s).
   After the fix (timer only while the rotor stage controls): the same test, the valve
   reaches 0 %, 30 s later the rotor stage is in control and brings the supply air down.
2. **The rotor stage swings in mild weather.** Reproduced at +17.5 degC outdoor with the speed as the stage
   output and an integral time of 30 s: supply air 18.0 ... 19.4 degC around a set value of 18.65, rotor speed
   17 ... 42 %, period 16 min, not dying out. With the share of the recovery as the stage output and 90 s: no
   swing, rotor speed 22 -> 24 % over 25 min, supply air closing in from 0.3 K below the set value to inside the
   dead zone (0.1 K), steady.

## Decisions, left out, simplified

- Night cooling, night heating and the cold weather low speed mode of the description are left out.
- No weekly calendar: one daily time window. The `RTC` system variable has no weekday, so the weekly pump
  exercise is left out too. The season in Auto needs the outdoor mean of a day: until the first midnight it reads
  heating season; the cooling tests use the season selector.
- A fan whose feedback is lost is stopped by its own module after 15 s; the step chain then stops the unit in
  order with a class B sequence alarm. (The description only alarms, after 15 minutes.)
- The chain waits for the dampers' end switches and for each fan's feedback instead of fixed start delays, and
  has a 10 s run-on before the dampers close (a trip still stops at once).
- Tuning for this model, not for a plant: fan PI 0.2 %/Pa and 20 s, rotor PI 4 %/K and 90 s, coil PIs 2 %/K and
  90 s (the model has cascaded lags and a 120 s valve stroke). Filter alarm delays 30 s instead of 300 s.
- Plant model: no sensor noise, heating coil effectiveness 0.35, damper stroke 30 s, no rotor icing (the frost
  limit is in the program but never triggered).
- **After the pre-heat the heating controller starts from `PH_START` (25 %)**, not from the pre-heat load of
  75 %: that load is far above what the running unit needs and the supply air overshot by 6 K for minutes
  (test 14; still about 3 K over the set value for a short time).

## Not tried

Valve and damper feedback faults, the supply and extract air fire temperature limits and the warm-water stage of
the cooling coil were not exercised. The rotor frost limit cannot trigger (no icing in the model).
