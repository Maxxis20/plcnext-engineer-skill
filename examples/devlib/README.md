# Device library 1.0 for PLCnext: MOTOR / VALVE / ANALOG / PID, VSD MOTOR / POSITIONING VALVE / TOTALISER, with faceplates

Seven function block types for process devices with one shared faceplate per type, a small demo plant that uses
them (15 devices: 8 of the plant, 7 free test instances), and the tests that prove them. Built from a written
specification (pin tables, state logic, tests, page styles) and refined in several passes; "the brief" below is
that specification (its content is the full prompt in `PROMPT.md`). Example prompt:
[PROMPT.md](PROMPT.md).

## Status

On a Virtual PLCnext Control 2000 (x86, firmware 2026.6.1), PLCnext Engineer 2026.6: stages 1 to 4 of the brief
are built and tested (2026-12-10). Stage 5, the brief's stretch stage (a motor on a variable speed drive, a valve
with position feedback, a totaliser: `LibMotorVsd`, `LibValvePos`, `LibTotal`), is built on top and tested
(2026-12-11). All results are in the table under "Tests".

**Build `DEVLIB_200915`: every test of stages 1 to 4 passes in one run** (`results/run-all-3.log`). After a
download the devices come up with no trip and no fault. What failed on the way is under "History". One test was
added after that run and ran alone, on `DEVLIB_212748` (same control code): `STS`, the status bits per type and the
first-out of a trip while the motor is stopped; its row in the table names that build.

**Build `DEVLIB_233404` (stage 5): all 21 stage 5 tests pass** (S1..S7, Z1..Z6, Q1..Q6, D5, RST5; see "Stage 5
tests"). Of the tests of stages 1 to 4 only the demo plant tests D1..D4 were run again on this build (the control valve
now sits in the level loop): all four pass. The others were not rerun: the four older blocks are unchanged, but
the generated program and the pages around them are new. Their rows keep the build they ran on.

![Overview, style 1, with the P01 faceplate](img/overview-style1.png)
![Overview, style 2](img/overview-style2.png)
![Both styles side by side](img/styles-side-by-side.png)

## What is built

| Part | Where |
|---|---|
| `LibMotor`, `LibValve`, `LibAnalog`, `LibPid` (function blocks, ST, hand written) | `src/Lib*/` |
| Stage 5: `LibMotorVsd`, `LibValvePos`, `LibTotal` (function blocks, ST, hand written) | `src/Lib*/` |
| Plant model of the demo: tank T01, the field side of P01, XV01, FCV01 (its actuator), LT01, LSHH01, test hooks | `src/FB_TANK/` |
| One instance per device, from the data file | `devices.json` -> `gen.py` -> `src/MAIN/`, `program.json` |
| Pages: Overview (style 1), Overview2 (style 2), Styles (both side by side) | `hmi.py` |
| Test script, one result file per test; the result table of this file | `tests.py` -> `results/<test>.json`; `results_table.py`; `px.py` (REST) |
| Offline loop check (Python, not the controller) | `loopcheck.py` |

Project `DEVLIB`, base `VPLC2000X86-2026.0` (virtual controller), one task `Cyclic100` (100 ms) with program
instance `M` of `MAIN`, one DataLogger session per trended device (`Trend_<tag>`, 1 s), page server login off
(a bench setting).

## Pin tables as built

Names as in the brief. What differs or is added:

- Operator pins (`Op...`) are `VAR_IN_OUT`: the block clears its pulses (`OpStart`, `OpReset`, ...) and writes
  back what the brief asks it to (`OpOut` on entering Man, `OpSp` on leaving Cas, the run state on Auto -> Man).
- Added pins (additions, never renames): motor `RunCmd`, `StartWait`, `IlkAct`, `CntSet` + `SetHrs`, `SetHrsSvc`,
  `SetStarts`, `SetStartSvc`; valve `Sim`, `Mode`, `OpenCmd`, `Travel`, `IlkAct`; analog `PvMeas`; PID `Sim`,
  `Err`, `Trk`, `PvUsed`, `AlmDev`. Every type: `OpAck`, `OpReset`, `Unack`, `Status`, `ParLim`, and `TS`.
- Types: modes are `INT`; `FailPos`, `Dir` are `BOOL` (FALSE = fail closed / TRUE = direct); `BadAct`,
  `SubstMode` `INT`; counters `DINT`; `Status` `INT` (a sum of powers of two).

`LibMotor`: in `AutoCmd RunFb OvlOk LocRem(1) LocStart LocStop(1) ResetIn SafIlk1..4(1) PrcIlk1..4(1)
Perm1..4(1) Sim FbTime(5) FbLoss(1) MaxStarts(6) StartWin(3600) MaintHrs(4000) MaintStarts(10000) Set* TS`;
in-out `OpMode OpStart OpStop OpSvcDone OpReset OpAck CntSet`; out `Out Running RunCmd Fault FaultCode Tripped
FirstOut StartInh StartWait ParLim Mode IlkAct RunHrs RunHrsSvc Starts StartsSvc MaintDue Unack Status`.
`OvlOk` has no healthy default: not wired = fault 4.

`LibValve`: in `AutoCmd ZSO ZSC Ilk1..4(1) ResetIn Sim FailPos(0) TravTime(15) TS`; in-out `OpMode(2) OpOpen
OpClose OpReset OpAck`; out `Out Opened Closed Fault FaultCode FirstOut Mode OpenCmd Travel IlkAct ParLim Unack
Status`.

`LibAnalog`: in `Raw Supp SimVal Sim RawLo(4) RawHi(20) EuLo(0) EuHi(100) Unit('%') BadLo(3.6) BadHi(21)
BadDly(0.5) FiltT(2) LimHH(90) LimH(80) LimL(20) LimLL(10) Hyst(1) DlyHL(5) DlyHHLL(2) SubstMode(0) SubstVal(0)
TS`; in-out `OpReset OpAck`; out `Pv PvMeas Bad HH H L LL AlmHH AlmH AlmL AlmLL AlmBad ParLim Unack Status`.

`LibPid`: in `Pv PvBad SpExt TrkOn TrkVal Sim Kp(2) Ti(120) Td(0) Dir(1) PvLo(0) PvHi(100) SpLo(10) SpHi(90)
SpRate(10) OutLo(0) OutHi(100) BadAct(1) SafeOut(0) DevLim(10) DevDly(60) TS`; in-out `OpMode(1) OpSp OpOut
OpReset OpAck`; out `Out Sp Mode Forced AtLim Err Trk PvUsed AlmDev ParLim Unack Status`. `Mode` is 1 Man, 2 Auto,
3 Cas only; tracking and forced are bits.

The stage 5 types follow the same rules (operator pins in-out, `OpAck`, `OpReset`, `ResetIn`, `Unack`, `Status`,
`ParLim`, `TS` on each). Kind: in = `VAR_INPUT`, in-out = `VAR_IN_OUT`, out = `VAR_OUTPUT`.

`LibMotorVsd`: every pin of `LibMotor` with the same name, default and meaning (so one can replace the other in a
call; `OvlOk` is the motor protection, a thermistor relay or the drive's own, and has no healthy default either),
plus the speed:

| Pin | Kind | Default | Meaning |
|---|---|---|---|
| `AutoSpd` | in | 100 | speed set value in Auto, %; not wired = full speed |
| `SpdFb` | in | 0 | speed feedback of the drive, % |
| `DrvOk` | in | TRUE | drive healthy; FALSE = fault 5 at once, latched |
| `DrvReady` | in | TRUE | drive ready to run; FALSE refuses a start in every mode, never stops, no fault |
| `SpdMin`, `SpdMax` | in | 20, 100 | lowest and highest speed while running, % |
| `RampUp`, `RampDn` | in | 10, 10 | ramps of `SpdRef`, %/s (0 -> 100 % in 10 s); 0 = no ramp (a step); `RampDn` also ramps a ramp stop |
| `RampStop` | in | FALSE | TRUE: a normal stop ramps `SpdRef` down to 0 before the run command drops; FALSE: both drop at once (the drive stops by its own ramp) |
| `SpdDevLim`, `SpdDevTime` | in | 10, 10 | \|`SpdRef` - `Spd`\| above `SpdDevLim` % for `SpdDevTime` s = fault 6; `SpdDevLim` 0 = no supervision |
| `AtSpdBand` | in | 2 | band of `AtSpeed`, % |
| `OpSpd` | in-out | 0 (acts as `SpdMin`) | operator speed in Man and Local, %; limited to `SpdMin`..`SpdMax` and written back; in Auto it follows the Auto set value |
| `SpdSp` | out | | speed set value in force: `AutoSpd` (Auto) or `OpSpd`, limited to `SpdMin`..`SpdMax` |
| `SpdRef` | out | | speed reference to the drive, ramped; 0 while the run command is off |
| `Spd` | out | | the speed the block works with: `SpdFb`, in Sim last cycle's `SpdRef` |
| `AtSpeed` | out | | running, ramp done, `Spd` within `AtSpdBand` of `SpdRef` |
| `Stopping` | out | | a ramp stop is running (`SpdRef` going down, the run command still on) |
| `FaultCode` | out | | as `LibMotor` (1..4), plus 5 drive fault, 6 speed deviation |

`LibValvePos` (a control valve with a positioner: position command out, position feedback in):

| Pin | Kind | Default | Meaning |
|---|---|---|---|
| `AutoPos` | in | 0 | position set value in Auto, % (0 closed, 100 open) |
| `PosFb` | in | 0 | position feedback, %; below -5 or above 105 = out of range |
| `Ilk1`..`Ilk4` | in | TRUE | interlocks to the fail position, no latch |
| `ResetIn` | in | FALSE | reset from the field or a program, rising edge |
| `Sim` | in | FALSE | simulate the feedback; `Out` held at the fail position |
| `FailPos` | in | 0 | position of an interlock or a fault, % (0 fail closed, 100 fail open) |
| `PosRate` | in | 0 | rate limit of `PosRef` in Man and Auto, %/s; 0 = none; the fail position is taken at once |
| `DevLim`, `DevTime` | in | 10, 15 | \|`PosRef` - `Pos`\| above `DevLim` % for `DevTime` s = fault 1; `DevLim` 0 = no supervision |
| `SimLag` | in | 2 | time constant of the simulated feedback, s |
| `OpenLim`, `CloseLim` | in | 95, 5 | `Opened` at a feedback at or above `OpenLim`, `Closed` at or below `CloseLim`, % |
| `TS` | in | 0.1 | cycle time, s |
| `OpMode` | in-out | 0 (acts as 2) | 1 Man, 2 Auto; a value out of range is written back as 2 |
| `OpPos` | in-out | 0 | operator position in Man, %; limited to 0..100 and written back; follows `PosRef` outside Man; set to the fail position by an interlock or a fault |
| `OpReset`, `OpAck` | in-out | FALSE | pulses, the block clears them |
| `PosRef` | out | | position reference: what the block asks for |
| `Out` | out | | position command to the positioner: `PosRef`, in Sim held at `FailPos` |
| `Pos` | out | | the feedback the block works with: `PosFb`, in Sim the simulated one |
| `PosDev` | out | | `PosRef` - `Pos`, % |
| `Opened`, `Closed`, `Travel` | out | | from the feedback (in range) by `OpenLim` / `CloseLim`; `Travel` = neither |
| `Fault`, `FaultCode` | out | | latched; 1 position deviation, 2 feedback out of range |
| `Track` | out | | the valve does not follow `AutoPos` (interlock, fault or Man): for the `TrkOn` of the controller in front |
| `FirstOut` | out | | first interlock that sent the valve to its fail position, 1..4 |
| `Mode`, `IlkAct`, `ParLim`, `Unack`, `Status` | out | | 1 Man, 2 Auto; an interlock holds the fail position now; as the other types |

`LibTotal` (a totaliser of a flow):

| Pin | Kind | Default | Meaning |
|---|---|---|---|
| `Flow` | in | 0 | flow, units per `TimeBase` |
| `FlowBad` | in | FALSE | quality of the flow; while bad nothing is added (`BadMode` 0) or `SubstVal` is (1) |
| `Run` | in | TRUE | FALSE holds the totals (a batch gate, a closed valve) |
| `ResetIn` | in | FALSE | reset from a program, rising edge, as `OpReset` |
| `Sim`, `SimFlow` | in | FALSE, 0 | in Sim `SimFlow` is counted instead of `Flow`, `FlowBad` is ignored |
| `Unit` | in | 'l' | `STRING[8]`, for display; `gen.py` passes the device's `unit` from `devices.json` |
| `TimeBase` | in | 1 | s per time unit of `Flow`: 1 per second, 60 per minute, 3600 per hour |
| `Cutoff` | in | 0 | a flow below this adds nothing (creep of a stopped meter); a flow of 0 or below never counts |
| `BadMode`, `SubstVal` | in | 0, 0 | on a bad input: 0 add nothing, 1 add `SubstVal` (units per `TimeBase`) |
| `Preset` | in | 0 | above 0: `Done` while `TotalDay` is at or above it (a batch quantity); 0 = none |
| `RollOver` | in | 1000000 | whole units: `Total` starts again at 0 here and `Rolls` counts it |
| `PulseQty` | in | 10 | units per pulse of `Pulse`; 0 = no pulses |
| `TS` | in | 0.1 | cycle time, s |
| `OpReset`, `OpAck` | in-out | FALSE | pulses; reset: `TotalDay` -> `TotalPrev`, `TotalDay` 0, `Total` stays |
| `Total`, `TotalUnits` | out | | grand total, never reset (`REAL`, about 7 digits); its whole units exact (`DINT`) |
| `TotalDay`, `TotalPrev` | out | | resettable total (day, batch); its value at the last reset |
| `Rolls` | out | | roll-overs of `Total` |
| `FlowAct` | out | | the flow counted now (0 while held, bad or below `Cutoff`) |
| `Pulse`, `Pulses` | out | | one cycle TRUE per `PulseQty` units; pulses given |
| `Done`, `Adding`, `Subst` | out | | preset reached; something was added this cycle; the substitute flow is in use |
| `ParLim`, `Unack`, `Status` | out | | as the other types; `Unack` = a new bad input |

`Status` bits, a bit a type does not use is 0:

| Bit | Motor, VSD motor | Valve | Analog | PID | Positioning valve | Totaliser |
|---|---|---|---|---|---|---|
| 0 | `RunFb` (or the simulated feedback) | `Opened` | | | `Pos` above 1 % | adding |
| 1 | `Fault` or `Tripped` | `Fault` | `Bad` | `PvBad` | `Fault` | `FlowBad` (not in Sim) |
| 2 | an interlock holds it | an interlock holds it | | `Forced` | an interlock holds it | held by the bad input (`BadMode` 0) |
| 3 | Man | Man | | Man | Man | |
| 4 | Local | | | | | |
| 5 | `Sim` | `Sim` | `Sim` | `Sim` | `Sim` | `Sim` |
| 6 | unacknowledged | unacknowledged | unacknowledged | unacknowledged | unacknowledged | unacknowledged |
| 7 | `MaintDue` | | | | | |
| 8 | `StartInh` | travelling: neither limit made | `Supp` | tracking | travelling: \|`Pos` - `PosRef`\| above 1 % | not counting: `Run` FALSE, or the flow 0 or below `Cutoff` (not while held by the bad input) |
| 9 | | | | Cas | | |
| 10 | `ParLim` | `ParLim` | `ParLim` | `ParLim` | `ParLim` | `ParLim` |

`FaultCode`: motor 1 no feedback after start, 2 feedback after stop, 3 feedback lost, 4 overload; VSD motor the
same plus 5 drive fault (`DrvOk` 0), 6 speed deviation; valve 1 did not open, 2 did not close, 3 both limit
switches, 4 left its end position; positioning valve 1 position deviation, 2 feedback out of range. Analog, PID
and totaliser have no fault code.

**`ParLim`**: a parameter the block cannot work with is limited to a safe value and shown, never silently.
Motor: `MaxStarts` above 32 (acts as 32) or below 0 (acts as 0 = no limit), `FbTime` or `FbLoss` below one cycle
(one cycle). Valve: `TravTime` below one cycle (one cycle). Analog: limits out of order (`LimLL` <= `LimL` <=
`LimH` <= `LimHH`; each limit still acts on its own number), `RawHi` = `RawLo` (the value is `EuLo`). PID: `PvHi`
<= `PvLo` (span 100), `SpLo` > `SpHi` (the PV span), `OutLo` > `OutHi` (0..100). VSD motor: as the motor, and
`SpdDevTime` below one cycle (one cycle), `SpdMax` or `SpdMin` outside 0..100 (the nearer end), `SpdMax` below
`SpdMin` (both act as `SpdMin`: the minimum protects the pump), `RampUp` or `RampDn` below 0 (0 = no ramp),
`SpdDevLim` below 0 (0 = no supervision), `AtSpdBand` below 0 (0). Positioning valve: `FailPos` outside 0..100
(the nearer end), `DevTime` below one cycle (one cycle), `DevLim` below 0 (0 = no supervision), `CloseLim` at or
above `OpenLim` (both act as 5 / 95), `PosRate` or `SimLag` below 0 (0). Totaliser: `TimeBase` below 0.001 s
(1 s), `RollOver` below 1 (1000000) or above 2000000000 (2000000000), `Cutoff` below 0 (0), `BadMode` not 0 or 1
(0: add nothing), `PulseQty` below 0 (0: no pulses), more than 50 pulses owed (50; `PulseQty` too small for the
flow, the rest is dropped).

**Acknowledge and reset**: `OpAck` clears `Unack` and nothing else. `OpReset` / `ResetIn` acknowledge too; on the
motor, the VSD motor and both valves they also clear what has no cause left; on analog and PID they only
acknowledge; on the totaliser they move `TotalDay` to `TotalPrev` and start it from 0. On the page one
acknowledgement does both: the faceplate's Ack and "Ack all" clear the device's `Unack` and its rows in the alarm
list.

**Cycle time `TS`**: an input of every block; the program gives it the interval of its task (`gen.py` writes it
from `program.json`, 0.1 s). It is not a page variable and cannot be written from outside. It is not measured: a
caller in another task must pass that task's interval, or every delay is off by the ratio (see Deviations).

## State logic (as written; see the comments in each `Code.st`)

- **Motor**: priority safety / Tripped / Fault -> Local -> Man -> Auto -> Off. Supervision runs on last cycle's
  command before the priority chain, so a fault stops the motor in the same cycle. Reset clears what has no cause
  left (code 4 stays while the overload relay is open, code 2 while the feedback is there), never starts in Man or
  Local (their run requests are dropped by the trip / fault), in Auto the motor follows `AutoCmd`. `LocStart` and
  `ResetIn` act on their rising edge: a held start never starts again after a stop, a trip, a reset or on entering
  Local. First-out: the lowest unhealthy condition when the command drops or a trip comes, also while the motor
  is stopped; process interlocks do not count in Local. Start limit: ages of the last 32 starts
  (`ARRAY[1..32] OF REAL`), inhibited while the `MaxStarts`-th newest is younger than `StartWin` (type default 6;
  the demo pump P01 has 20: a plant test starts it more often than a plant would). A start is recorded on the
  rising command (an unsuccessful start heats the motor too). Run time is counted in whole seconds (DINT) so
  4000 h keep 1 s resolution. Auto or Local -> Man keeps the run state; Remote -> Local keeps it too (the brief
  does not say: an assumption).
- **Valve**: interlock or Fault -> fail position, else Man, else Auto. Travel supervision until the commanded end
  is first reached, then "left end position" (2 s), both limits (1 s). Man waits for the operator after an
  interlock (its command is set to the fail position).
- **Analog**: quality debounced both ways; the filter is exact first order (`1 - EXP(-TS / FiltT)` per cycle,
  63.2 % after `FiltT`), starts from the first good value and takes only in-band values, so a bad signal never
  pulls the value (before the first good value `Pv` is 0); limits with on-delay, no off-delay, hysteresis; while
  bad, limits hold and delays stop.
- **PID**: D on the PV with the sign of e, so `Out = Kp e + I + zD` equals the brief's `Kp e + I - D`. Bumpless
  entry into control on the first cycle in Auto / Cas (also after tracking and after a healed PV): `I = Out -
  Kp e - D`. `OpOut` follows the output whenever Man does not set it, so entering Man and the end of tracking in
  Man are bumpless. Anti-windup by conditional integration at both limits. Sim: the PV is a 30 s first-order
  loop-back of the output with the sign that keeps the loop stable.
- **VSD motor**: the motor's logic unchanged (priority, modes, interlocks with first-out, permissives, start limit,
  counters, reset on edges), plus the speed. Set value: Auto `AutoSpd`, Man and Local `OpSpd`, both limited to
  `SpdMin`..`SpdMax`; in Auto `OpSpd` takes the limited Auto set value every cycle, so Auto -> Man keeps the speed.
  While the run command is on, `SpdRef` ramps to the set value at `RampUp` / `RampDn`, from 0 at every start; off,
  it is 0. A start is refused (the request dropped, as by the start limit) while `DrvReady` is FALSE, in every
  mode. Stops: a trip, a fault or a process interlock (Man, Auto) drops the run command and `SpdRef` at once; a
  normal stop (`OpStop`, `AutoCmd` off, `LocStop`, mode Off) does the same with `RampStop` FALSE, and with
  `RampStop` TRUE ramps `SpdRef` down at `RampDn` with the run command still on (`Stopping`) and drops it at 0. A
  run request during a ramp stop turns the ramp round (no new start). Faults: 5 `DrvOk` FALSE, at once; 6 the
  speed more than `SpdDevLim` from `SpdRef` for `SpdDevTime` while the run command is on, ramps included (last
  cycle's values). A
  reset keeps code 4 while `OvlOk` is 0, code 2 while the feedback is there, code 5 while `DrvOk` is 0; codes 1, 3
  and 6 it clears. Sim: run feedback = command after 1 s, `Spd` = last cycle's `SpdRef`, motor protection and drive
  healthy and ready, `Out` held 0, counters frozen.
- **Positioning valve**: interlock or Fault -> `FailPos` at once (`PosRef` and `OpPos`), else Man (`OpPos`), else
  Auto (`AutoPos`), both limited to 0..100 and rate limited by `PosRate`. Interlocks do not latch: Auto follows
  again, Man waits for the operator. Outside Man `OpPos` follows `PosRef` (Auto -> Man without a jump). Faults
  latch: 1 the feedback more than `DevLim` from `PosRef` for `DevTime` (not supervised while the feedback is out of
  range); 2 the feedback below -5 % or above 105 % (a broken or shorted transmitter) for 1 s. A reset keeps code 2
  while the feedback is out of range and code 1 until the valve is within `DevLim` (at least 0.5 %) of its fail
  position. First-out as the valve: set when an interlock sends the valve to its fail position, cleared by the
  next command away from it or by a reset with all interlocks healthy. Sim: `Pos` is a first-order lag of `SimLag`
  on last cycle's `PosRef` (step `TS / (SimLag + TS)` per cycle), starting from the feedback; `Out` stays at
  `FailPos`, so the real valve does not move.
- **Totaliser**: per cycle `Flow` x `TS` / `TimeBase` is added while `Run`; nothing below `Cutoff`, nothing for a
  flow of 0 or below. While `FlowBad` (not in Sim): nothing (`BadMode` 0, held) or `SubstVal` (`BadMode` 1,
  `Subst`). `Total` never resets; at `RollOver` whole units it starts again at 0 and `Rolls` counts it (in whole
turns: a `RollOver` set below the total counts every turn it holds, once, and keeps the rest). A reset
  moves `TotalDay` to `TotalPrev` and starts it from 0. `Done` while `Preset` > 0 and `TotalDay` >= `Preset` (it
  stops nothing). `Pulse` is one cycle TRUE, one FALSE per `PulseQty` units (at 100 ms at most 5 pulses/s; up to 50
  owed, beyond that `ParLim` and the rest dropped). Each total is a `DINT` of whole units plus a `REAL` remainder
  below one unit: a single `REAL` has about 7 digits, at 100000 its step is 0.0078, so the 0.04 l of a 0.4 l/s flow
  per 100 ms cycle would be off by 10 % and smaller amounts lost; the remainder takes every addition and carries
  whole units into the `DINT` each cycle. `Unack`: a new bad input (the total is uncertain from there). No fault,
  no mode.
- **Timers** count from the cycle after the condition's edge: an on-delay is never early (test `TIM` counts the
  cycles inside the controller).
- **Order of execution** (`gen.py`, `TYPES`): the plant model first, then measurements and totalisers, valves and
  positioning valves, motors and VSD motors, controllers. The plant model's healthy signals are there in the very
  first cycle; called last, it left P01 tripped after every download (found on the page, see History). So FCV01 is
  called before LIC01 and takes LIC01's output of the last cycle; the plant model takes FCV01's `Out` of the last
  cycle.

## Restart

Kept over a stop and warm start of the program (`VAR RETAIN`):

- inside the blocks: `LibMotor` `Tripped`, `Fault`, `FaultCode`, `FirstOut` (retained copies, put back in the
  first cycle), the start history, `Starts`, `StartsSvc`, the run seconds; `LibValve` `Fault`, `FaultCode`,
  `FirstOut`; `LibMotorVsd` the same as `LibMotor`; `LibValvePos` `Fault`, `FaultCode`, `FirstOut`; `LibTotal`
  both totals (whole units and remainder), `TotalPrev`, `Rolls`, the pulse remainder, the owed pulses, `Pulses`;
- in the caller: the operator's mode and what an operator sets. These are the caller's variables (in-out pins and
  parameter inputs), so the caller must declare them retained. `gen.py` does it (`RETAINED`; a bound input is
  not retained, it comes from its binding): motor `OpMode`, `FbTime`, `FbLoss`, `MaxStarts`, `StartWin`,
  `MaintHrs`, `MaintStarts`; valve `OpMode`, `TravTime`; analog the limits, `Hyst`, the delays, `FiltT`, `Supp`;
  PID `OpMode`, `OpSp`, `OpOut`, `Kp`, `Ti`, `Td`, `DevLim`, `SpRate`; VSD motor the motor's list plus `OpSpd`,
  `SpdMin`, `SpdMax`, `RampUp`, `RampDn`, `RampStop`, `SpdDevLim`, `SpdDevTime`, `AtSpdBand`; positioning valve
  `OpMode`, `OpPos`, `DevLim`, `DevTime`, `OpenLim`, `CloseLim`, `PosRate`, `SimLag`; totaliser `Run`,
  `TimeBase`, `Cutoff`, `BadMode`, `SubstVal`, `Preset`, `PulseQty`.

Everything else starts fresh: timers, edges, run requests, the PID's integrator, the VSD motor's ramp (`SpdRef`
0). `Unack` is not retained in any type: a trip or fault still latched after the restart (or a totaliser's input
still bad) is unacknowledged again. What that means for the caller: a valve comes up at its fail position; a
positioning valve starts from `FailPos` and moves (at `PosRate`) to what its mode asks, in Man the retained
`OpPos`; a motor or VSD motor in Man or Local comes up stopped; **a motor or VSD motor in Auto whose `AutoCmd` is
on starts in the first cycle** (the mode is retained and Auto follows its request: hold the request back in the
calling program if a start after a restart must be released by somebody); the totals go on from where they were.
A trip or fault latched before the restart still needs its reset. The ages in the start history do not count the
time the program stood still (the limit errs to the safe side). Test `RST` does a Stop and warm start through
Engineer's cockpit (`pxe.sh warmstart`) and checks one device of each of the four first types; `RST5` does the
same for the three stage 5 types.

## Demo plant and data file

`devices.json`: one entry per device `{"tag", "type", "desc", "bind", "par", "ilk_text"}` plus `"plant"` for the
model (tag `T01`, type `FB_TANK`). A binding is an ST expression over `TAG.Pin`, the plant's pins (`T01.RunFb`)
and the globals `RUN`, `SupplyOk`; `not / and / or` allowed. The wiring of the brief:

| Device | Bindings |
|---|---|
| `P01` | `AutoCmd` RUN, `RunFb` / `OvlOk` from T01, `SafIlk1` T01.LshhOk, `PrcIlk1` not LT01.HH, `PrcIlk2` not LT01.Bad, `Perm1` SupplyOk; `MaxStarts` 20 |
| `XV01` | `AutoCmd` RUN, `ZSO` / `ZSC` from T01, `Ilk1` not LT01.LL (fail closed) |
| `LT01` | `Raw` T01.LtMa (4 + 8 h mA) |
| `LIC01` | `Pv` LT01.Pv, `PvBad` LT01.Bad, `TrkOn` not XV01.Opened, `TrkVal` 0.0; Sp 50 %, direct, Kp 2, Ti 120 s |
| `P02` | none: spare, Off, `Sim` 1 |
| `TM1`, `TV1`, `TA1`, `TP1` | none: free test instances for the single-device tests |
| `FCV01` | `AutoPos` LIC01.Out, `PosFb` T01.FcvPos; fail closed (`FailPos` 0), Auto. The plant model's `FcvCmd` is FCV01.Out, its actuator moves at 10 %/s |
| `FQ01` | `Flow` T01.Qout (l/s, `TimeBase` 1 s: the totals in l); `Cutoff` 0.05, a pulse per 10 l |
| `P03` | none: spare on a drive, Off, `OvlOk` 1, `OpSpd` 100 |
| `TS1`, `TZ1`, `TQ1` | none: free test instances of the stage 5 types |

LIC01 still tracks on XV01 (`TrkOn` not XV01.Opened); `FCV01.Track` is not wired to it, so with FCV01 in Man
LIC01 goes on integrating (put LIC01 in Man too, or wire `TrkOn` to `FCV01.Track` in a later task).

Every pin of every device is a program variable `<TAG>_<Pin>` (`{ EHMI }`), so the page and REST reach it; a
bound input is overwritten from its binding every cycle, an unbound one is free.

**Adding a device** = one entry in `devices.json`, `python3 gen.py`, build / open / write. `P02` is that proof:
one entry, and it is in the program, in the alarm list, on both overviews and in the shared faceplate with its
own values (test `P02`, picture below). The stage 5 devices came in the same way: an entry each, the type's
`TYPES`, `ALARMS` and `EDIT` lines in `gen.py`, a faceplate in `hmi.py`.

**How a later task imports it**: copy `src/LibMotor`, `src/LibValve`, `src/LibAnalog`, `src/LibPid` (and
`src/LibMotorVsd`, `src/LibValvePos`, `src/LibTotal` if used) into its program directory, list them first in
`program.json` `pous`, and either call the blocks itself or reuse `gen.py` (its `TYPES`, `ALARMS`, `EDIT`,
`RETAINED`, binding syntax) and `hmi.py` (`pump`, `bowtie`, `bubble`, `markers`, the seven faceplates) with its
own data file. Not a vendor library file (`.pcwlx`): the tool's library format was not looked at; the source
folders are the library. A caller of the bare blocks must do three things itself:

1. pass `TS` = the interval of the task the block is called in, s;
2. wire `OvlOk` (no healthy default) and call the plant's / field's signals before the blocks that latch on them;
3. declare the operator's variables retained, each connected to its in-out pin or parameter input:

```
VAR RETAIN
    P01_OpMode : INT;                      (* motor: mode and what an operator sets *)
    P01_FbTime : REAL := 5.0;   P01_FbLoss : REAL := 1.0;
    P01_MaxStarts : INT := 6;   P01_StartWin : REAL := 3600.0;
    P01_MaintHrs : REAL := 4000.0;   P01_MaintStarts : DINT := 10000;
    XV01_OpMode : INT := 2;   XV01_TravTime : REAL := 15.0;        (* valve *)
    LT01_LimHH : REAL := 90.0;   LT01_LimH : REAL := 80.0;   LT01_LimL : REAL := 20.0;   LT01_LimLL : REAL := 10.0;
    LT01_Hyst : REAL := 1.0;   LT01_DlyHL : REAL := 5.0;   LT01_DlyHHLL : REAL := 2.0;   LT01_FiltT : REAL := 2.0;
    LT01_Supp : BOOL;                                                   (* analog *)
    LIC01_OpMode : INT := 1;   LIC01_OpSp : REAL;   LIC01_OpOut : REAL;  (* PID *)
    LIC01_Kp : REAL := 2.0;   LIC01_Ti : REAL := 120.0;   LIC01_Td : REAL;   LIC01_DevLim : REAL := 10.0;
    LIC01_SpRate : REAL := 10.0;
    P03_OpMode : INT;   P03_OpSpd : REAL := 100.0;                 (* VSD motor: the motor's values ... *)
    P03_FbTime : REAL := 5.0;   P03_FbLoss : REAL := 1.0;
    P03_MaxStarts : INT := 6;   P03_StartWin : REAL := 3600.0;
    P03_MaintHrs : REAL := 4000.0;   P03_MaintStarts : DINT := 10000;
    P03_SpdMin : REAL := 20.0;   P03_SpdMax : REAL := 100.0;          (* ... and the speed's *)
    P03_RampUp : REAL := 10.0;   P03_RampDn : REAL := 10.0;   P03_RampStop : BOOL;
    P03_SpdDevLim : REAL := 10.0;   P03_SpdDevTime : REAL := 10.0;   P03_AtSpdBand : REAL := 2.0;
    FCV01_OpMode : INT := 2;   FCV01_OpPos : REAL;                  (* positioning valve *)
    FCV01_DevLim : REAL := 10.0;   FCV01_DevTime : REAL := 15.0;   FCV01_PosRate : REAL;
    FCV01_SimLag : REAL := 2.0;   FCV01_OpenLim : REAL := 95.0;   FCV01_CloseLim : REAL := 5.0;
    FQ01_Run : BOOL := TRUE;   FQ01_TimeBase : REAL := 1.0;   FQ01_Cutoff : REAL := 0.05;   (* totaliser *)
    FQ01_BadMode : INT;   FQ01_SubstVal : REAL;   FQ01_Preset : REAL;   FQ01_PulseQty : REAL := 10.0;
END_VAR
```

This is the form `gen.py` writes into `src/MAIN/Variables.var` (there with `{ EHMI }`), and the restart test runs
through exactly those variables.

## Alarms

Not the controller's alarm system (none proven with this skill: see Deviations). The program keeps a list:
`AL<n>` active, `AU<n>` not acknowledged (set by a new alarm, cleared by Ack all or the device's faceplate Ack),
sorted high -> medium -> low into the six rows of the alarm strip (`SL<s>D/K/P/U/A`). Priorities: high = trips,
faults, HH / LL, bad; medium = H / L, deviation, a totaliser's bad input; low = maintenance. Numbering: AL1..5 LT01
(HH, LL, Bad, H, L), AL6..9 XV01 (fault 1..4), AL10..15 P01 (trip, fault 1..4, maintenance), AL16..21 P02, AL22
LIC01 deviation, AL23..38 the test instances. Stage 5: AL39..40 FCV01 (fault 1 position deviation, 2 feedback out
of range), AL41 FQ01 (flow input bad, not in Sim), AL42..49 P03 (trip, fault 1..4, fault 5 drive fault, fault 6
speed deviation, maintenance), AL50..57 TS1, AL58..59 TZ1, AL60 TQ1. The numbers follow the order of
`devices.json` (`gen.py`, `alarms()`), so devices added at its end leave the earlier numbers as they were. The VSD
motor shares the motor's alarm texts and adds two.

## Faceplate and pages

- **Shared faceplate**: drawn once per page per type; it shows the selected device (`M.FSEL`, type `M.FSELT`) via
  copies `Q<letter>_<Pin>`; a value the operator changes there is written back. Commands go through `M.FCMD`
  (1 start, 2 stop, 3 reset, 4 ack, 5 service done, 6 open, 7 close, 10 + mode). **Weakness: `FSEL` is one
  variable of the controller, so every browser shows the same device and one operator's click moves the other's
  faceplate.**
- Tabs: motor Operation / Interlocks / Alarms / Maint.; valve Operation / Interlocks / Alarms; analog Operation /
  Limits / Trend; PID Operation / Tuning / Trend (10 min, PV / SP / OUT). Interlock rows carry the device's own
  texts from `ilk_text`, the first-out row is marked. The motor's operation tab says "start inhibited, N s left".
- Stage 5 faceplates (`hmi.py` `fp_vsd`, `fp_valvepos`, `fp_total`; type numbers 5, 6, 7 in `M.FSELT`):
  - VSD motor, tabs Operation / Interlocks / Alarms / Maint.: the motor's faceplate plus the speed. Operation: mode
    Off / Man / Auto (Local as a banner), Start / Stop (Man only), the start limit's wait, speed reference,
    feedback and set value as numbers over bars, a speed setter for Man and Local (covered in Auto: "from the
    program"), lamps for Auto request, run command, drive run (`Out`), running feedback, at speed, ramp stop,
    drive ready, drive healthy, motor protection, remote, interlocked; trip and fault with the code in words
    (1..6), Reset, Ack, Sim. Alarms: the alarm rows, the feedback times and the speed parameters (minimum,
    maximum, both ramps, deviation limit and time, at-speed band, stop Coast / Ramp). Header: TRIPPED, FAULT,
    Stopping, Running, Starting or Stopped.
  - Positioning valve, tabs Operation / Interlocks / Alarms: mode Man / Auto, position reference, feedback and
    Auto set value as numbers over bars, a position setter (Man only), fail position, deviation, the output to the
    positioner ("Sim: held at fail pos."), lamps open, closed, between the end positions, interlocked, not
    following Auto (`Track`), fault with the code in words, Reset, Ack, Sim. Alarms: the alarm rows, deviation
    limit and time, rate limit, simulated lag, the end position limits. Header: the position, or FAULT.
  - Totaliser, tabs Operation / Settings: the day / batch total large with its unit, grand total, previous total,
    roll-overs, flow counted, preset; lamps adding, preset reached, input bad, substitute in use, simulated, held;
    Run / Hold, "Reset day total", Ack. Settings: time base, cut-off (buttons 0 / 0.05 / 0.1 / 0.5 / 1: a page
    button steps whole numbers only), preset, units per pulse, what a bad input adds, substitute flow, Sim and the
    simulated flow, roll-over point, pulses given, the alarm row. Header: the day total, or BAD INPUT.
  - Markers: VSD motor as the motor (`M L I S MNT`), positioning valve `M I S`, totaliser `S`. "a parameter is
    out of range and was limited (ParLim)" shows on each.
- Overview: tank with level fill and limit ticks, P01 / P02 (circle with triangle), XV01 and FCV01 (bow-ties with
  solenoid / diaphragm actuator), LT01, LSHH01, LIC01 (bubbles, LIC01 in a square = shared display, PV / SP / OUT
  box), flow marks only while there is flow, plant run, SupplyOk, alarm strip, device list, test hooks. Markers `M L
  C T I S MNT` as letter boxes at fixed places by each symbol. Stage 5 on the mimic: FCV01 is a device now (alarm
  ring, markers, a click opens its faceplate; the bow-tie filled from 1 % position, the position in % below it);
  P03 on a third pump branch under P02 with its speed reference in % beside it; FQ01's day total in l beside
  Qout (a click opens its faceplate). The device list's rows shrink with the number of devices (at most 48 px; the
  description line only while a row has 44 px or more, up to 10 devices; 31 px without it for the 15 of now).
- Styles: page `Overview` style 1 (high performance: grey; colour only for alarms by priority and blue for
  simulated; the device list's dots and the state lamps "interlocked", "tracking", "start inhibited", "output at a
  limit" are grey too), `Overview2` style 2 (traditional), `Styles` both pictures and both motor faceplates side by
  side. Unacknowledged alarms flash (`M.BLINK`, 1 Hz).

Pictures, all taken on build `DEVLIB_212748` (the tested build `DEVLIB_200915` plus three page corrections found on
its pictures: a cut line of text, the colour of the "maintenance due" lamp, the valve's tag clear of its alarm
ring; `hmi.py` only, the control code is the same). One more page correction after that, build `DEVLIB_214357`: the
header's "Run" and "OK" were green on the style 1 page, now grey there; the style 1 pictures (the overview at the top, the
markers, the trip) are from a build with that header, and `M1` and `STS` were rerun on it (their rows name it):

![P01 in Local with maintenance due and a limited parameter, LIC01 in cascade: markers L, MNT, C; style 1](img/markers-style1.png)
![The same state, style 2](img/markers-style2.png)
![P01 tripped, style 1](img/trip-style1.png)
![P01 tripped, style 2](img/trip-style2.png)
![LIC01 trend: PV, SP, output](img/faceplate-trend.png)
![P02, limits, tuning (earlier build)](img/faceplates-p02-limits-tuning.png)
![Start inhibit live on the operation tab, the wait on the maintenance tab (earlier build)](img/faceplates-start-inhibit.png)
![XV01: alarms, interlocks with first-out (earlier build)](img/faceplate-valve-alarms-interlocks.png)

Seen on the page besides: the flashing of an unacknowledged alarm (seven frames of a tripped P01: the red ring in
five, absent in two; earlier build). **Not on any picture**: the travelling half fill of a valve (the model's valve
travels in a few seconds; a stuck stem keeps its limit switch made, so the valve shows its old end position until
the travel fault) and the marker T on a symbol together with a picture's other markers (T is on the LIC01 pictures
of the earlier build). The pictures above are from before stage 5.

Stage 5 (build `DEVLIB_233404`, plant running, style 1):

- `img/stage5-overview-fcv01.png`: the overview with the 15-row device list; the control valve FCV01 between the
  level controller and the tank outlet, its faceplate open in Auto (position reference, feedback, Auto set value
  all at the controller's output), the totaliser FQ01 under the mimic.
- `img/stage5-faceplate-vsd.png`: the test VSD motor TS1 in Man and Sim, running at 60 %: speed reference,
  feedback and set value with bars, the speed buttons, the drive's signals.
- `img/stage5-faceplate-totaliser.png`: FQ01 counting the tank outflow: day / batch total, grand total, previous
  total, roll-overs, the flow counted now, Hold / Run and the reset.
- `img/stage5-faceplate-valvepos-fault.png`: the test positioning valve TZ1 after a position deviation (Man 50 %
  with the feedback left at 0): FAULT, "1 · position deviation", reference and output back at the fail position,
  the alarm in the list and in the banner.

Not on a picture: the Settings tab of the totaliser, the Interlocks / Alarms / Maint. tabs of the new types, P03.

## Tests (`tests.py`)

`python3 tests.py all` runs every test in one piece; `stage1` .. `stage3`, `stage5`, `more`, `later` or test
names run a part. Every test sets its own stage on the free test instances (TM1, TV1, TA1, TP1; stage 5: TS1, TZ1,
TQ1) or the demo plant, restores what it changed and reads the restore back; one result file per test with every
sample it took. Delays that must hold to a cycle are counted inside the controller by a stopwatch in `MAIN`
(`SW_SEL`, `SW_ARM`, `SW_N`, `SW_DONE`): a poll over REST cannot see one cycle. `RST` and `RST5` need Engineer
connected to this project (they press Stop and Start in the cockpit through the driver `pxe.sh`; the environment
variable `PXE` gives its path when the tests run from another folder, default `../../scripts/pxe.sh` next to this
folder).

### Stage 5 tests

`python3 tests.py stage5` runs the 20 tests below that do not restart the program; `RST5` restarts it and runs
alone: `python3 tests.py RST5`. The single-device tests use the free instances `TS1` (VSD motor), `TZ1`
(positioning valve) and `TQ1` (totaliser); where a test needs a running drive or a moving valve it writes the
feedback itself (`SpdFb`, `RunFb`, `PosFb`), or it uses the block's own Sim. Shortened times (`SpdDevTime`,
`DevTime`) are restored at the end.

- **S1..S7, VSD motor**: the Auto ramps up and down at `RampUp` / `RampDn` and `AtSpeed`; a stop with `RampStop`
  0 (run command and `SpdRef` drop at once) and with `RampStop` 1 (`Stopping`, ramp to 0, then off; a safety trip
  in the ramp drops it at once); the speed limits, written back to `OpSpd`, ramps 0 = a step, `SpdMax` below
  `SpdMin`, `ParLim`; drive fault 5 (`DrvOk` 0) and its reset rule, `DrvReady` 0 refusing a start; speed
  deviation fault 6 and `SpdDevLim` 0 = no supervision; Sim; the behaviour kept from `LibMotor` (trip with
  first-out, permissive, Local start on the button's edge).
- **Z1..Z6, positioning valve**: Auto follows `AutoPos` (limited to 0..100), Man keeps the position and limits
  `OpPos`; `PosRate` and an interlock in the middle of a ramp (fail position at once, Man waits there); fault 1
  position deviation, the reset refused away from the fail position; interlocks with first-out and `Track`; fault
  2 feedback out of range; Sim (the lag of `SimLag`, `Out` held at `FailPos`) and `ParLim`.
- **Q1..Q6, totaliser**: the sums against flow x time (5 %), `OpReset` moving `TotalDay` to `TotalPrev`; `Cutoff`,
  a negative flow, `Run` 0; a bad input (held, `BadMode` 1 substitute, Sim ignoring it, `Unack`); `TimeBase` 60,
  `Preset` / `Done`, `ResetIn` on its edge; roll-over, pulses, `ParLim`; small additions at a count past 2 200 000
  units, where a single `REAL` would lose every one of them.
- **D5, demo plant**: FCV01 in Auto follows LIC01 (`PosRef` = LIC01's output, `Pos` = the plant's valve
  position), FQ01 counts the tank's outflow (the integral of `Qout` within 10 %), P03 stays Off.
- **RST5, restart**: a latched drive fault 5 on TS1 with `OpSpd` and `SpdMin` changed, a latched fault 1 on TZ1
  in Man, the totals, pulses and a changed `Cutoff` on TQ1: all still there after a Stop and warm start, and the
  faults still need their reset.

All 21 ran on build `DEVLIB_233404` on 2026-12-11 and pass. The rows of stages 1 to 4 are from the builds they
name; of those only D1..D4 were run again on the stage 5 build.

<!-- results -->
68 result files, 68 pass. Written by `results_table.py` from `results/*.json`; values in brackets are what the check measured.

| Test | What | Result | Checks | Build, time |
|---|---|---|---|---|
| M1 | Man start with the feedback blocked: code 1 at 5 s; then run and lose the feedback: code 3 at 1 s; reset: off | pass | code 1 [1]; at 5 s +-0.5 [5.1]; code 3 [3]; at 1 s +-0.2 [1]; reset: stays off | DEVLIB_214357 12-10 21:51 |
| M2 | Auto; PrcIlk2 0, 0.5 s later SafIlk1 0: off in one cycle, FirstOut 6; healed: no start before reset | pass | off in the cycle the interlock is seen, or the next (cycles counted in the controller) [0]; FirstOut 6 [6]; healed: no start before reset; reset in Auto restarts | DEVLIB_200915 12-10 20:20 |
| M3 | Auto -> Man stop -> Local start -> PrcIlk1 0 (Local runs on) -> SafIlk1 0 (stops) | pass | Auto -> Man keeps running; Local start runs; Local runs on PrcIlk1 0; SafIlk1 stops | DEVLIB_200915 12-10 20:20 |
| M4 | StartWin 120 s, 7 starts in 60 s: the 7th refused (StartInh); accepted once the 1st start is 120 s old | pass | no start limit at the beginning; start 1 accepted; start 2 accepted; start 3 accepted; start 4 accepted; start 5 accepted; start 6 accepted; 7th refused; StartInh; accepted once the 1st start is 120 s old [120] | DEVLIB_200915 12-10 20:24 |
| M5 | since-service hours 3999.95, run 4 min: MaintDue; OpSvcDone resets since-service only | pass | MaintDue within 4 min [4e+03]; since-service reset; totals kept | DEVLIB_200915 12-10 20:27 |
| M6 | fault 2: stopped with the feedback still there for FbTime; reset refused while it is there | pass | code 2 [2]; at 5 s +-0.5 after the stop [5.1]; reset refused while the feedback is still there; reset accepted once it is gone, motor stays off [Fault False, RunCmd False] | DEVLIB_200915 12-10 20:28 |
| M7 | fault 4: overload relay opens while running: off at once; reset refused while it is open; no restart in Man | pass | fault 4, run command off [RunCmd False, Fault True, FaultCode 4]; reset refused while the relay is open; reset accepted, no restart in Man | DEVLIB_200915 12-10 20:28 |
| M8 | a missing permissive blocks a start (Man) and does not start by itself when it comes back | pass | no start without the permissive; permissive back: still off (the refused start is not remembered); a new start runs; a permissive lost while running does not stop | DEVLIB_200915 12-10 20:28 |
| M9 | Local: the start button acts on its rising edge (held: no restart after a trip reset, after LocStop, on entering Local); LocStop stops; the start limit holds a local start too | pass | entering Local with the start held: no start; pressed: runs; trip reset with the start still held: trip gone, no start; pressed again: runs; LocStop stops; LocStop let go with the start still held: no start; third local start inside the window: refused, StartInh | DEVLIB_200915 12-10 20:28 |
| M10 | ResetIn acts on its rising edge: resets a healed trip once; held, it does not reset the next one | pass | healed, still tripped; ResetIn: trip cleared; ResetIn still held: the next trip stays | DEVLIB_200915 12-10 20:28 |
| M11 | MaxStarts above the history size (20) is limited and shown: ParLim and Status bit 10; 0 = no limit | pass | MaxStarts 33: ParLim, Status bit 10; MaxStarts 32: not limited [ParLim False, Status 256]; MaxStarts -1: ParLim (acts as 0); FbTime 0 (below one cycle): ParLim; FbLoss 0.05 s (below one cycle): ParLim; all back in range: not limited; MaxStarts 0: three starts in a row, never inhibited | DEVLIB_200915 12-10 20:28 |
| M12 | the start limit with 20 starts (the demo pump's setting) and a full history of 32: the 21st / the 33rd refused | pass | MaxStarts 20: 20 starts accepted; the 21st refused, StartInh; MaxStarts 32: 12 more accepted (32 in the window); the 33rd refused, StartInh, not ParLim; MaxStarts 0: no limit, starts again | DEVLIB_200915 12-10 20:30 |
| M13 | Local -> Man keeps the run state (running stays running, stopped stays stopped) | pass | running in Local -> Man: runs on without a gap; stopped in Local -> Man: stays stopped | DEVLIB_200915 12-10 20:31 |
| V1 | Auto open, ZSO stuck at 0: FaultCode 1 at 15 s +-1, output to the fail position | pass | code 1; at 15 s +-1 [15.2]; fail position | DEVLIB_200915 12-10 20:31 |
| V2 | Man open, Ilk2 0, then 1: fail position in one cycle, FirstOut 2; stays until OpOpen | pass | fail position in the cycle the interlock is seen, or the next (cycles counted in the controller) [0]; solenoid de-energised; FirstOut 2; stays at the fail position; OpOpen opens | DEVLIB_200915 12-10 20:31 |
| V3 | both limit switches: fault 3 after 1 s | pass | code 3; after 1 s [1.2] | DEVLIB_200915 12-10 20:31 |
| V4 | FailPos 1 (fail open): closed = energised; an interlock de-energises: the valve goes open | pass | commanded closed: solenoid energised, at the closed end [Out True, OpenCmd False, Closed True]; interlock: de-energised, commanded open, IlkAct [Out False, OpenCmd True, IlkAct True]; interlock healed: back to closed (energised), no fault [Fault False, Out True] | DEVLIB_200915 12-10 20:31 |
| V5 | fault 2: commanded closed, ZSO stays: not closed after TravTime (3 s for the test) | pass | open, no fault; code 2 [2]; at 3 s +-0.3 [3.1] | DEVLIB_200915 12-10 20:31 |
| V6 | fault 4: at rest closed, the closed limit is lost without a command: fault after 2 s; and TravTime 0 is limited | pass | code 4 [4]; at 2 s (2.0 .. 2.4 over REST) [2.2]; reset: fault gone, and acknowledged by the reset [Fault False, Unack False]; TravTime 0: ParLim, Status bit 10 [ParLim True, Status 1024]; TravTime 15: not limited | DEVLIB_200915 12-10 20:31 |
| A1 | 4 / 12 / 20 mA -> 0 / 50 / 100 +-0.1; step 4 -> 20 mA: 63 % after 2 s +-0.2 | pass | 4 mA -> 0 [0.00131]; 12 mA -> 50 [50]; 20 mA -> 100 [100]; 63 % after 2 s +-0.2 [2] | DEVLIB_200915 12-10 20:33 |
| A2 | FiltT 0; 81 for 4 s, 79.5, 81 for 6 s, 79.5, 78.9: no H at 4 s, H at 5 s, held, clear at 78.9 | pass | no H at 4 s; H at 5 s [5.1]; held at 79.5; clear at 78.9 | DEVLIB_200915 12-10 20:33 |
| A3 | 91 for 1.5 s: no HH; then Supp 1 and 91 for 3 s: HH 1 without AlmHH | pass | no HH after 1.5 s; HH 1; no AlmHH | DEVLIB_200915 12-10 20:33 |
| A4 | 3.0 mA (wire break): Bad after 0.5 s +-0.2, Pv held, AlmBad, no limit alarm | pass | Bad after 0.5 s +-0.2 [0.7]; Pv held [50.1]; AlmBad; no limit alarm | DEVLIB_200915 12-10 20:33 |
| A5 | SubstMode 1: while bad the value is SubstVal, marked forced (Status bit 2); back to the measurement after | pass | bad: Pv = SubstVal 33, Status bit 1 [Pv 33, Status 66, Bad True]; good again: Pv = the measurement [Bad False, Pv 50] | DEVLIB_200915 12-10 20:33 |
| A6 | limited parameters are shown: limits out of order, RawHi = RawLo; OpReset during a wire break keeps the last good value | pass | limits in order: not limited; LimH above LimHH: ParLim, Status bit 10; LimLL above LimL: ParLim; RawHi = RawLo: ParLim, value = EuLo [ParLim True, Status 1024, Pv 0]; back in range: not limited; OpReset during the wire break: Pv still the last good value 50, bad, acknowledged [Pv 50, Bad True, Unack False] | DEVLIB_200915 12-10 20:33 |
| P1 | demo loop Auto, LT01 wire break, healed: Out = SafeOut in 1 s; resumes, step < 0.5 % | pass | in control before the break [5.6]; Out = SafeOut in 1 s [0.6]; resumes without a step [0.104] | DEVLIB_200915 12-10 20:34 |
| P2 | Man 40 % with Pv 10 off Sp -> Auto; Auto -> Man: output step < 0.5 % at both | pass | Man -> Auto step < 0.5 [0.0167]; Auto -> Man step < 0.5 [0.0167] | DEVLIB_200915 12-10 20:34 |
| P3 | Out at OutHi 300 s by a fixed error, then reversed: leaves OutHi within 5 s; I frozen at the limit | pass | at OutHi for 300 s; leaves OutHi within 5 s (I frozen: without it I would have grown by 150 %) [0.2] | DEVLIB_200915 12-10 20:39 |
| P4 | OpSp 50 -> 70: Sp at 70 after 120 s +-6, Out without a jump | pass | Sp at 70 after 120 s +-6 [120]; Out without a jump [0.37] | DEVLIB_200915 12-10 20:41 |
| P5 | reverse action (Dir 0): e = Sp - Pv; a PV below the set value drives the output up, above drives it down | pass | Pv 40, Sp 50, reverse: Err +10, output above 50 [Out 51.3, Err 10]; Pv 60: Err -10, output falling [Out 11.1, Err -10, Out 9.82, Err -10] | DEVLIB_200915 12-10 20:42 |
| P6 | Out at OutLo 120 s by a fixed error, then reversed: leaves OutLo within 5 s | pass | at OutLo for 120 s; leaves OutLo within 5 s [0.2] | DEVLIB_200915 12-10 20:44 |
| P7 | deviation alarm: error 30 % against DevLim 10 %: not before DevDly (5 s for the test), there after; gone inside the limit | pass | no deviation alarm 4 s after; alarm at 5 s (5.0 .. 5.4 over REST) [5.2]; gone inside the limit | DEVLIB_200915 12-10 20:44 |
| P8 | BadAct 0: a bad PV in Auto holds the output (not SafeOut), marked forced; back without a step | pass | output held at 40.0, Forced; good again: on from the held output, step < 0.5 | DEVLIB_200915 12-10 20:44 |
| P9 | limited parameters are shown: PvHi = PvLo, SpLo > SpHi, OutLo > OutHi | pass | in range: not limited; PvHi = PvLo: ParLim, Status bit 10; SpLo above SpHi: ParLim; OutLo above OutHi: ParLim; back in range: not limited | DEVLIB_200915 12-10 20:44 |
| P10 | Ti 0: no integral action: a PV step of 5 % moves the output by Kp x 5 = 10 % and it stays there | pass | step +5 % PV: output +10 % [10]; and no drift in 10 s (no I) [0] | DEVLIB_200915 12-10 20:44 |
| P11 | Td 10 s (Ti 0): a PV step gives a kick beyond the P step that dies away | pass | peak above the P step of 10 % (seen +60.0 %) [60]; settles at the P step: +10 % (seen +10.0 %) [10] | DEVLIB_200915 12-10 20:45 |
| PC | cascade: Sp follows SpExt (ramped); leaving Cas copies Sp to OpSp | pass | Sp follows SpExt; Auto -> Cas and the ramp: output moves, without a jump (largest step 0.47 % between samples, 59.8 -> 16.6 %); Cas -> Auto: output without a jump; leaving Cas: OpSp = Sp | DEVLIB_200915 12-10 20:45 |
| PT | tracking: output = TrkVal; back to Auto without a jump | pass | Out = TrkVal; back without a jump [0.00833] | DEVLIB_200915 12-10 20:45 |
| SIM | Sim per type: motor feedback after 1 s with Output held 0; valve limits after 5 s; analog = SimVal; PID loop-back | pass | motor: Running after 1 s [1.1]; motor: Output held 0; valve: Opened after 5 s [5.1]; analog: Pv = SimVal; PID: loop-back PV moves [27.5] | DEVLIB_200915 12-10 20:45 |
| TIM | on-delays edge to edge in cycles (controller-side stopwatch): limit H 5 s, motor feedback 5 s, valve travel 15 s | pass | TA1 limit H delay: 5 s = 50 cycles, measured in the controller; never early, at most 2 cycles late [50]; TM1 feedback supervision: 5 s = 50 cycles, measured in the controller; never early, at most 2 cycles late [51]; TV1 travel supervision: 15 s = 150 cycles, measured in the controller; never early, at most 2 cycles late [151] | DEVLIB_200915 12-10 20:46 |
| STS | Status bits per type as the Status table in the README lists them, read against the outputs in a few states; first-out of a safety trip while the motor is stopped | pass | motor stopped, SafIlk2 opens: Tripped, FirstOut 2 [Tripped True, FirstOut 2, RunCmd False, Status 70]; motor tripped in Off: bits 1 (fault / trip), 2 (interlock holds it), 6 (unacknowledged); not 0, 3, 4, 5 [70]; motor running in Man, simulated: bits 0 (feedback), 3 (Man), 5 (Sim); not 1, 2, 4, 6 [41]; motor in Local: bit 4, not 3 [49]; valve commanded open, neither limit made: bit 8 (travelling), not 0 [256]; valve open at its limit: bit 0, not 8, not 3 (Auto) [1]; valve interlocked: bit 2 [5]; analog suppressed and simulated: bits 5 and 8; 0, 1, 2 clear [288]; PID in Man: bit 3, Mode 1; bit 0 clear [Status 8, Mode 1]; PID in Cas: bit 9, not 3, Mode 3 [Status 512, Mode 3]; PID tracking in Cas: bit 8, Mode still 3 [Status 768, Mode 3]; PID with a bad PV in Cas: bits 1 and 2 (forced), Mode still 3 [Status 518, Mode 3] | DEVLIB_214357 12-10 21:51 |
| S1 | VSD Auto (feedbacks written by the test, SpdDevLim 0): SpdRef ramps to AutoSpd 60 at RampUp 20 %/s (about 3 s), then up to 80 and down to 40; AtSpeed with the feedback at the set value; AutoCmd off: run command, Out and SpdRef 0 at once (RampStop 0) | pass | Auto start: run command and Out, SpdSp 60 [RunCmd True, Out True, SpdRef 2, SpdSp 60, Spd 0, AtSpeed False, Running True, Stopping False, Fault False, FaultCode 0, Status 1]; SpdRef 0 -> 60 at 20 %/s: about 3 s (1.5 .. 4.5) [2.9]; never above the set value; feedback 60: AtSpeed, Running; Status bit 0, not 3 (Auto), not 5 (Sim); OpSpd follows 60 [RunCmd True, Out True, SpdRef 60, SpdSp 60, Spd 60, AtSpeed True, Running True, Stopping False, Fault False, FaultCode 0, Status 1, OpSpd 60]; AutoSpd 80: up at 20 %/s, about 1 s (0.5 .. 2.5) [1.1]; AutoSpd 40: down at 20 %/s, about 2 s (1.0 .. 3.5) [2]; AutoCmd off: run command, Out and SpdRef 0 in the same sample, at once (within 1 s), no Stopping [RunCmd False, Out False, SpdRef 0, SpdSp 40, Spd 40, AtSpeed False, Running True, Stopping False, Fault False, FaultCode 0, Status 1] | DEVLIB_233404 12-11 03:24 |
| S2 | VSD ramp stop (RampStop 1, Man, RampDn 20 %/s, feedback written by the test): OpStop: Stopping, SpdRef ramps 60 -> 0 with the run command and Out on (about 3 s), then off; a safety trip during the ramp drops everything at once, FirstOut 1 | pass | Man start: SpdRef at 60; during the ramp: Stopping, run command and Out on [35]; SpdRef only falls and is 0 when the run command drops [RunCmd False, Out False, SpdRef 0, SpdSp 60, Spd 0, AtSpeed False, Running True, Stopping False, Fault False, FaultCode 0, Status 9]; ramp stop 60 -> 0 at 20 %/s: about 3 s (1.5 .. 5.0) [3.1]; started again; safety trip during the ramp stop: run command, Out and SpdRef 0 at once (within 1 s), Tripped, FirstOut 1 [RunCmd True, Out True, SpdRef 48, SpdSp 60, Spd 0, AtSpeed False, Running True, Stopping True, Fault False, FaultCode 0, Status 9, RunCmd False, Out False, SpdRef 0, SpdSp 60, Spd 0, AtSpeed False, Running True, Stopping False, Fault False, FaultCode 0, Status 79, Tripped True, FirstOut 1] | DEVLIB_233404 12-11 03:24 |
| S3 | VSD limits (Sim, Man, RampUp / RampDn 0 = a step, no ParLim): OpSpd 90 with SpdMax 70 written back as 70, SpdRef 70 at once; OpSpd 10 -> SpdMin 30; Auto 55 -> Man runs on at 55 (OpSpd follows); SpdMax 25 below SpdMin 30: runs at 30, ParLim, Status bit 10; RampUp -1: ParLim | pass | OpSpd 90: written back as SpdMax 70; ramps 0 are valid (no ParLim) [OpSpd 70, ParLim False]; RampUp 0: SpdRef 70 at once (within 0.5 s of the run command; a 10 %/s ramp takes 7 s) [0]; OpSpd 10: written back as SpdMin 30, SpdRef 30 at once (RampDn 0, within 1 s) [RunCmd True, Out False, SpdRef 30, SpdSp 30, Spd 70, AtSpeed False, Running False, Stopping False, Fault False, FaultCode 0, Status 40, OpSpd 30]; Auto: SpdRef = AutoSpd 55, OpSpd follows 55 [RunCmd True, Out False, SpdRef 55, SpdSp 55, Spd 30, AtSpeed False, Running False, Stopping False, Fault False, FaultCode 0, Status 32, OpSpd 55]; Auto -> Man: runs on at 55, OpSpd 55 [RunCmd True, Out False, SpdRef 55, SpdSp 55, Spd 55, AtSpeed True, Running True, Stopping False, Fault False, FaultCode 0, Status 41, OpSpd 55, Mode 1]; SpdMax 25 below SpdMin 30: runs at SpdMin 30 (OpSpd too), ParLim, Status bit 10 [SpdRef 30, OpSpd 30, ParLim True, Status 1065, RunCmd True]; SpdMax 70 again: not limited; RampUp -1: ParLim, Status bit 10 | DEVLIB_233404 12-11 03:24 |
| S4 | VSD drive (feedback written by the test, SpdDevLim 0): DrvOk 0 while running: fault 5 at once, Out and SpdRef 0, Status bits 1 and 6; reset refused while DrvOk is 0; healed and reset: no restart in Man, a new start runs; DrvReady 0 refuses a start, no fault | pass | DrvOk 0: fault 5; run command, Out and SpdRef 0 in the same sample; at once (within 1 s) [RunCmd False, Out False, SpdRef 0, SpdSp 50, Spd 0, AtSpeed False, Running True, Stopping False, Fault True, FaultCode 5, Status 75]; Status bits 1 (fault) and 6 (unacknowledged) [74]; reset refused while DrvOk is 0 [Fault True, FaultCode 5]; healed, reset: fault gone, no restart in Man; a new start runs [RunCmd True, Out True, SpdRef 5, SpdSp 50, Spd 0, AtSpeed False, Running True, Stopping False, Fault False, FaultCode 0, Status 9]; DrvReady 0: start refused, no fault | DEVLIB_233404 12-11 03:24 |
| S5 | VSD speed deviation (feedback written by the test, SpdDevTime 2 s for the test): SpdFb held at 30 against SpdRef 50: fault 6 after about 2 s, off at once; SpdDevLim 0: no supervision (4 s with the feedback at 0) | pass | running at 50 with the feedback at 50: no fault [RunCmd True, Out True, SpdRef 50, SpdSp 50, Spd 50, AtSpeed True, Running True, Stopping False, Fault False, FaultCode 0, Status 9]; fault 6 [6]; after about 2 s (1.0 .. 3.5) [2.2]; run command, Out and SpdRef 0 [RunCmd False, Out False, SpdRef 0, SpdSp 50, Spd 30, AtSpeed False, Running True, Stopping False, Fault True, FaultCode 6, Status 75]; reset clears it; SpdDevLim 0: 4 s at SpdRef 50 with the feedback at 0: no fault, still running [RunCmd True, Out True, SpdRef 50, SpdSp 50, Spd 0, AtSpeed False, Running True, Stopping False, Fault False, FaultCode 0, Status 9] | DEVLIB_233404 12-11 03:24 |
| S6 | VSD in Sim (Man, DrvOk 0, no feedback written): running feedback about 1 s after the run command, Out stays 0, Spd follows SpdRef, no fault although DrvOk is 0, Status bits 0 and 5 | pass | simulated running feedback about 1 s after the run command (0.5 .. 2.0) [1]; Out stays 0 (the real drive is not commanded) [44]; Spd follows SpdRef (a cycle behind on the ramp: within 6 %), Spd 60 at the end [RunCmd True, Out False, SpdRef 60, SpdSp 60, Spd 60, AtSpeed True, Running True, Stopping False, Fault False, FaultCode 0, Status 41]; no fault with DrvOk 0; Status bits 0 and 5 [41] | DEVLIB_233404 12-11 03:25 |
| S7 | VSD keeps LibMotor's behaviour (Sim): a safety trip latches with FirstOut 1 and needs a reset; a missing permissive refuses a Man start; Local starts on the LocStart edge, LocStop stops | pass | SafIlk1 0: Tripped, run command off, FirstOut 1 [RunCmd False, Out False, SpdRef 0, SpdSp 50, Spd 50, AtSpeed False, Running True, Stopping False, Fault False, FaultCode 0, Status 111, Tripped True, FirstOut 1]; healed: still tripped; reset: trip and first-out gone, no restart in Man [Tripped False, RunCmd False, FirstOut 0]; Perm1 0: Man start refused; Local: LocStart pressed: runs, Mode 3 [RunCmd True, Out False, SpdRef 5, SpdSp 50, Spd 0, AtSpeed False, Running False, Stopping False, Fault False, FaultCode 0, Status 48, Mode 3]; LocStop stops; LocStop let go: stays off (no new LocStart edge) | DEVLIB_233404 12-11 03:25 |
| Z1 | positioning valve, feedback written by the test: Auto follows AutoPos (PosRef = Out = 60, Track 0, Status bit 0, not 3, not 8); AutoPos 130 / -20 limited to 100 / 0; Man keeps the position (OpPos = PosRef 35, Track 1, bit 3); OpPos 150 / -5 written back as 100 / 0 | pass | Auto: PosRef and Out = AutoPos 60, Pos 60, Track 0; Status bit 0, not 3, not 8 [PosRef 60, Out 60, Pos 60, Track False, Fault False, FaultCode 0, Status 1, OpPos 60, Mode 2]; AutoPos 130: PosRef 100 [PosRef 100, Out 100, Pos 100, Track False, Fault False, FaultCode 0, Status 1, OpPos 100, Mode 2]; AutoPos -20: PosRef 0; Status bit 0 clear (Pos 0) [PosRef 0, Out 0, Pos 0, Track False, Fault False, FaultCode 0, Status 0, OpPos 0, Mode 2]; Auto -> Man: PosRef stays 35, OpPos 35, Track 1, Status bit 3 [PosRef 35, Out 35, Pos 35, Track True, Fault False, FaultCode 0, Status 9, OpPos 35, Mode 1]; Man, OpPos 150: written back as 100, PosRef 100 [PosRef 100, Out 100, Pos 100, Track True, Fault False, FaultCode 0, Status 9, OpPos 100, Mode 1]; Man, OpPos -5: written back as 0, PosRef 0 [PosRef 0, Out 0, Pos 0, Track True, Fault False, FaultCode 0, Status 8, OpPos 0, Mode 1]; no fault on the way | DEVLIB_233404 12-11 03:25 |
| Z2 | positioning valve, Man, PosRate 10 %/s (DevLim 0: the feedback is not written here): OpPos 0 -> 30 ramps PosRef (about 3 s), Out with it; an interlock in the middle of the next ramp: FailPos 0 at once, OpPos 0; healed: waits there | pass | PosRef 0 -> 30 at 10 %/s: about 3 s (1.5 .. 4.5) [3.1]; on the way: Out = PosRef [31]; Ilk1 0 in the ramp (at 40 %): PosRef and Out at FailPos 0 at once (within 1 s; the rate would take 4 s), OpPos 0, Track [PosRef 40, Out 40, Pos 0, Track True, Fault False, FaultCode 0, Status 264, PosRef 0, Out 0, Pos 0, Track True, Fault False, FaultCode 0, Status 12, OpPos 0]; healed in Man: waits at FailPos (PosRef and OpPos 0) | DEVLIB_233404 12-11 03:25 |
| Z3 | positioning valve, Auto, DevTime 3 s for the test: feedback stuck at 30 with PosRef 50: fault 1 after about 3 s, PosRef and Out to FailPos 0, Unack, Track; reset refused while the feedback is away from FailPos; feedback at 0 + reset: cleared, Auto back at 50 | pass | feedback at PosRef 50: no fault; fault 1 [1]; after about 3 s (1.5 .. 4.5) [3.1]; PosRef and Out at FailPos 0, Unack, Track [PosRef 0, Out 0, Pos 30, Track True, Fault True, FaultCode 1, Status 323, Unack True]; reset refused with the feedback at 30 (FailPos 0, DevLim 10) [Fault True, FaultCode 1]; feedback at 0, reset: fault gone, acknowledged, Auto back at 50, Track 0 [PosRef 50, Out 50, Pos 0, Track False, Fault False, FaultCode 0, Status 256, Unack False] | DEVLIB_233404 12-11 03:25 |
| Z4 | positioning valve interlocks (feedback written by the test): Auto at 70, Ilk2 0: PosRef and Out at FailPos 0 in the sample IlkAct shows, FirstOut 2, Status bit 2, Track; healed: Auto follows AutoPos again; Man at 40, Ilk1 0 then 1: FirstOut 1, waits at FailPos (OpPos 0) | pass | Ilk2 0: PosRef and Out 0 in the same sample, FirstOut 2, Status bit 2, Track, no fault [PosRef 0, Out 0, Pos 70, Track True, Fault False, FaultCode 0, Status 261, IlkAct True, FirstOut 2]; healed: Auto back at 70, Track 0, IlkAct 0 [PosRef 70, Out 70, Pos 0, Track False, Fault False, FaultCode 0, Status 256, IlkAct False]; Man, Ilk1 0: FailPos 0, OpPos 0, FirstOut 1 [PosRef 0, Out 0, Pos 40, Track True, Fault False, FaultCode 0, Status 269, FirstOut 1, OpPos 0]; healed in Man: waits at FailPos (PosRef and OpPos 0), no fault | DEVLIB_233404 12-11 03:25 |
| Z5 | positioning valve feedback out of range: PosFb 110: fault 2 after about 1 s (0.5 .. 2.5), Status bit 1; reset refused while out of range; feedback 0 again: reset clears it | pass | fault 2, Status bit 1 [PosRef 0, Out 0, Pos 110, Track True, Fault True, FaultCode 2, Status 323]; after about 1 s (0.5 .. 2.5) [1.2]; reset refused while out of range; in range again: reset accepted | DEVLIB_233404 12-11 03:25 |
| Z6 | positioning valve in Sim (SimLag 2 s, Auto): AutoPos 0 -> 50: Pos lags PosRef (63 % = 31.6 after about 2 s, above 45 after about 6 s), Status bits 5 and 8 while it moves, Out held at FailPos 0, no fault; ParLim (Status bit 10): FailPos 150 (Out in Sim at 100), CloseLim 96 above OpenLim 95 | pass | Pos at 63 % of the step (31.6) after about SimLag 2 s (1.0 .. 3.5) [2.2]; above 45 (90 %) about 6 s after the step [47.5]; while it moves: Pos below PosRef 50, Status bits 5 and 8 [81]; Out held at FailPos 0, no fault; FailPos 150: ParLim, Status bit 10; ... acts as 100 (Out in Sim is the fail position) [Out 100]; CloseLim 96 at or above OpenLim 95: ParLim; back in range: not limited | DEVLIB_233404 12-11 03:25 |
| Q1 | totaliser: Flow 2.5 per s for about 20 s: Total and TotalDay both grow by 2.5 x dt (5 %), FlowAct 2.5, Adding, Status bit 0, not 8; OpReset: TotalDay 0, TotalPrev = TotalDay before, Total unchanged | pass | Total grows by 2.5 x dt within 5 % [50.2, 20.1]; TotalDay grows by 2.5 x dt within 5 % [50.2, 20.1]; FlowAct 2.5, Adding, Status bit 0, not 8 [FlowAct 2.5, Adding True, Status 1]; OpReset: TotalDay 0, TotalPrev = TotalDay before, OpReset cleared [Total 51, TotalDay 51, Total 51, TotalDay 0, TotalPrev 51, OpReset False]; ... Total unchanged (the grand total is never reset) [51, 51] | DEVLIB_233404 12-11 03:26 |
| Q2 | totaliser Cutoff 1: Flow 0.5 counts nothing (FlowAct 0, Status bit 8, not 0), Flow 2 counts 2 x dt (5 %); Flow -5 never counts; Run 0 holds (bit 8, not Adding) | pass | Flow 0.5 below Cutoff 1: nothing added, FlowAct 0, Status bit 8, not 0 [0, 0, FlowAct 0, Adding False, Status 256]; Flow 2 above it: 2 x dt within 5 %, FlowAct 2, bit 8 clear [8.2, 4.1, FlowAct 2, Adding True, Status 1]; Flow -5: never counted (nothing added, nothing taken off), FlowAct 0 [0, 0, FlowAct 0, Adding False, Status 256]; Run 0 with Flow 2: held, not Adding, Status bit 8, not 0 [0, 0, FlowAct 0, Adding False, Status 256] | DEVLIB_233404 12-11 03:26 |
| Q3 | totaliser bad input: FlowBad holds (nothing added, Unack, Status bits 1, 2, 6, not 8); OpAck clears bit 6 only; BadMode 1 counts SubstVal 4 (Subst, bit 2 off); Sim counts SimFlow 3 with FlowBad still 1 (bit 5, bits 1 and 2 off); a new bad input while Run is 0 is unacknowledged too | pass | bad, BadMode 0: nothing added, FlowAct 0 [0, 0, Status 70, Unack True, Subst False, FlowAct 0]; Unack, not Subst; Status bits 1, 2, 6 set, 8 clear [Status 70, Unack True, Subst False, FlowAct 0]; OpAck: Unack and bit 6 gone, bits 1 and 2 stay [Status 6, Unack False]; BadMode 1: SubstVal 4 x dt within 5 %, Subst, FlowAct 4, bit 1 set, bit 2 clear [16.4, 4.1, Status 3, Subst True, FlowAct 4]; Sim with FlowBad still 1: SimFlow 3 x dt within 5 %, FlowAct 3, Status bit 5, bits 1 and 2 clear [12.3, 4.1, Status 33, FlowAct 3, Unack False]; Run 0, FlowBad 1 again: unacknowledged (bit 6), bit 1 [Unack True, Status 70] | DEVLIB_233404 12-11 03:26 |
| Q4 | totaliser TimeBase 60 (flow per minute): Flow 120 adds 2 x dt (5 %); Preset 10: Done once TotalDay reaches 10, not before; ResetIn rising edge: TotalDay 0, TotalPrev = it, Done off; ResetIn held: resets once | pass | TimeBase 60, Flow 120 per minute: 2 x dt within 5 % [8, 4]; Done with TotalDay at 10 or more (about 2 s at Flow 5) [Done True, TotalDay 10]; not Done before 10; ResetIn rising: TotalDay 0, TotalPrev = TotalDay before, Done off [TotalDay 10, TotalDay 0, TotalPrev 10, Done False]; ResetIn held: no second reset (TotalDay grows, about 7.5) [TotalDay 7.5] | DEVLIB_233404 12-11 03:27 |
| Q5 | totaliser roll-over: RollOver set 3 units above the grand total, Flow 2: Rolls up by one, Total starts again below 3, TotalUnits its whole units; PulseQty 2, Flow 4 for 5 s: Pulses grows by TotalDay added / 2 (+-1.5); ParLim (Status bit 10): TimeBase 0, RollOver 0, BadMode 5, Cutoff -1 | pass | Rolls up by one [Total 1e-06, TotalUnits 0, Rolls 1]; Total started again below 3, TotalUnits = its whole units [Total 1e-06, TotalUnits 0, Rolls 1]; Pulses grow by TotalDay added / PulseQty 2 (10.0), +-1.5 [10, 10]; in range: not limited; TimeBase 0.0: ParLim, Status bit 10; RollOver 0: ParLim, Status bit 10; BadMode 5: ParLim, Status bit 10; Cutoff -1.0: ParLim, Status bit 10; all back in range: not limited | DEVLIB_233404 12-11 03:27 |
| Q6 | totaliser, small additions at a large count: TotalDay brought past 2 200 000 units (Flow 1 000 000 per s, PulseQty 0), then Flow 0.3 per s (0.03 per cycle: a single REAL there has a step of 0.25 and would lose every addition) adds 0.3 x dt over 20 s (5 %, +-0.5 for reading a REAL of that size); OpReset at the end. Total rolls over on the way (RollOver 1 000 000) | pass | TotalDay past 2 200 000 [2.2e+06]; Flow 0.3 at TotalDay 2200000: 0.3 x dt within 5 %, +-0.5 [6, 20] | DEVLIB_233404 12-11 03:27 |
| D1 | empty, plant run: level 50 +-2 % within 15 min, never above 60 % | pass | never above 60 % [57.6]; 50 +-2 % at 15 min [49.9] | DEVLIB_233404 12-11 03:45 |
| D2 | LIC01 Man 0 %: H, then HH stops P01, FirstOut 5; LIC01 Auto: P01 runs again below 89 % | pass | H before HH; HH stops P01, FirstOut 5 [5]; P01 runs again below 89 % [88.9] | DEVLIB_233404 12-11 03:48 |
| D3 | LSHH01: P01 tripped until reset | pass | tripped, FirstOut 1 [Tripped True, RunCmd False, FirstOut 1]; stays tripped until reset; reset clears the trip [Tripped False, StartInh False, StartWait 0]; runs after reset (within 3 s, plus the start limit's wait of 0 s) | DEVLIB_233404 12-11 03:48 |
| D4 | LT01 wire break: P01 off, LIC01 0 % | pass | P01 off; LIC01 0 % | DEVLIB_233404 12-11 03:49 |
| D5 | demo plant with the stage 5 devices (level 50 %, plant running, 20 s): FCV01 in Auto follows LIC01 (PosRef = LIC01_Out, Out = PosRef, Pos = T01_FcvPos, no fault, Track 0); FQ01 counts T01_Qout (FlowAct = Qout, TotalDay grows by the integral of Qout within 10 %); P03 stays Off | pass | FCV01: Auto, no fault, Track 0 throughout; FCV01_PosRef = LIC01_Out (within 2 %: they may be a cycle apart), Out = PosRef [0.0797]; FCV01_Pos = T01_FcvPos (within 2 %) [0]; FQ01_FlowAct = T01_Qout (0 below Cutoff 0.05; within 0.02 + 2 %) [0]; outflow there (integral above 5 l) [23.1]; FQ01_TotalDay gain = the integral of Qout within 10 % [23.2, 23.1]; P03 stays Off: Mode 0, no run command, not running, Out 0, no fault | DEVLIB_233404 12-11 03:28 |
| P02 | the spare pump from one devices.json entry: there, Off, simulated, its faceplate copies follow | pass | P02 exists, Off, Sim | DEVLIB_200915 12-10 21:04 |
| RST | restart (Stop and warm start from Engineer's cockpit): a latched trip with its first-out, the start history, the counters, the operator's mode and a changed parameter are still there; the motor does not run; the trip still needs its reset. Needs Engineer connected to this project (as after pxe.sh write). | pass | before: tripped, first-out 1, start inhibited, Man, FbTime 7 [Tripped True, FirstOut 1, StartInh True, StartWait 891, Starts 503, RunHrs 1.2e+04, OpMode 1, FbTime 7, MaxStarts 1, RunCmd False, Sim True, Fault True, FaultCode 4, OpMode 1, TravTime 9, LimH 77, DlyHL 3, OpMode 2, OpSp 61, Kp 1.5, DevLim 22]; Stop and warm start from the cockpit [CPU load (core 2): 1]; the program did restart (a plain test input is back at its initial value: Sim 0) [Tripped True, FirstOut 1, StartInh True, StartWait 859, Starts 503, RunHrs 1.2e+04, OpMode 1, FbTime 7, MaxStarts 1, RunCmd False, Sim False, Fault True, FaultCode 4, OpMode 1, TravTime 9, LimH 77, DlyHL 3, OpMode 2, OpSp 61, Kp 1.5, DevLim 22]; after: still tripped, first-out 1; after: start history kept (still inhibited, wait not longer than before) [859]; after: counters kept; after: operator mode Man and the changed parameters kept (FbTime 7, MaxStarts 1); after: the motor does not run; valve: fault and its code still latched, Man and the travel time 9 s kept [True, 4, 1, 9]; analog: limit H 77 and its delay 3 s kept; PID: Auto, set value 61, gain 1.5, deviation limit 22 kept [2, 61, 1.5, 22]; reset: trip gone, no start in Man | DEVLIB_200915 12-10 21:05 |
| RST5 | restart of the stage 5 blocks (Stop and warm start from Engineer's cockpit, as RST): TS1 fault 5 latched (DrvOk 0, then 1 again, no reset), OpSpd 33 and SpdMin 25; TZ1 fault 1 latched in Man; TQ1 totals (Total, TotalDay, TotalPrev, Pulses) and Cutoff 0.7: all still there after the restart, the faults still need their reset. Needs Engineer connected to this project (as after pxe.sh write). | pass | before: TS1 fault 5 with DrvOk healthy again, TZ1 fault 1 in Man, TQ1 totals and pulses above 0 [Fault True, FaultCode 5, OpSpd 33, SpdMin 25, OpMode 0, RunCmd False, DrvOk True, Fault True, FaultCode 1, OpMode 1, PosRef 0, Total 2e+05, TotalDay 10.5, TotalPrev 10, Pulses 42, Rolls 3, Cutoff 0.7, PulseQty 2, SimFlow 1.5]; Stop and warm start from the cockpit [CPU load (core 2): 1]; the program did restart (a plain test input is back at its initial value: TQ1_SimFlow 0) [Fault True, FaultCode 5, OpSpd 33, SpdMin 25, OpMode 0, RunCmd False, DrvOk True, Fault True, FaultCode 1, OpMode 1, PosRef 0, Total 2e+05, TotalDay 10.5, TotalPrev 10, Pulses 42, Rolls 3, Cutoff 0.7, PulseQty 2, SimFlow 0]; TS1: fault 5 still latched, OpSpd 33 and SpdMin 25 kept, Off, not running [Fault True, FaultCode 5, OpSpd 33, SpdMin 25, OpMode 0, RunCmd False, DrvOk True, Fault True, FaultCode 1, OpMode 1, PosRef 0, Total 2e+05, TotalDay 10.5, TotalPrev 10, Pulses 42, Rolls 3, Cutoff 0.7, PulseQty 2, SimFlow 0]; TZ1: fault 1 still latched, Man kept, at FailPos 0 [Fault True, FaultCode 5, OpSpd 33, SpdMin 25, OpMode 0, RunCmd False, DrvOk True, Fault True, FaultCode 1, OpMode 1, PosRef 0, Total 2e+05, TotalDay 10.5, TotalPrev 10, Pulses 42, Rolls 3, Cutoff 0.7, PulseQty 2, SimFlow 0]; TQ1: Total, TotalDay, TotalPrev, Pulses, Rolls as before; Cutoff 0.7 and PulseQty 2 kept [Fault True, FaultCode 5, OpSpd 33, SpdMin 25, OpMode 0, RunCmd False, DrvOk True, Fault True, FaultCode 1, OpMode 1, PosRef 0, Total 2e+05, TotalDay 10.5, TotalPrev 10, Pulses 42, Rolls 3, Cutoff 0.7, PulseQty 2, SimFlow 0]; reset: both faults gone (DrvOk healthy, TZ1 at its fail position), TS1 does not start [Fault False, Fault False, RunCmd False] | DEVLIB_233404 12-11 03:29 |
<!-- /results -->

## History: failures, findings and changed checks

In the order they happened; each earlier result was on an earlier build.

1. First runs: stage 1 (M1..M5) and stage 2 (V, A, P, SIM) passed at the first run.
2. **D3 failed** at its first run on "runs after reset": the reset had cleared the trip, the starts-per-hour limit
   then held P01 (`StartWait` 1933 s, read out in a rerun alone, in no result file any more) after the starts of
   D1 and D2. The check now reads the trip and the start limit separately and allows the limit's wait (a changed
   check); the demo pump got `MaxStarts` 20; first failing result kept (`results/D3-run1-fail.json`).
3. **On-delays were one cycle early**, 13 timers (found by reading the code:
   the timers counted first and compared after). The tests' tolerances had been too wide to see it. Fixed;
   test `TIM` added. `TIM` never ran on the early build: "early before" is from reading the code.
4. One build did not compile (declarations after `END_VAR`, a generator mistake).
5. **P01 stood tripped after every download** (safety trip and overload latched): found by looking at the page,
   not by a test (every test resets first). The plant model was called after the devices. Fixed: called first.
6. Page faults found by looking and fixed: the faceplate header drew every device's markers at once; the test
   hooks card ran over the page's edge; a tag under the alarm ring; cut texts; "-0.0" at level zero; text over the
   disabled values of the PID faceplate; the trend drew the other devices' curves in white over the one shown (one
   recording session per device now).
7. **M7 and M9 failed** at their first run on their own stages (M7 tested the overload on a simulated motor,
   whose relay is healthy by design; M9 wrote "start held" and "switch to Local" within one cycle, which is a press
   at the switch-over and rightly starts). Stages corrected, both pass; failing results kept
   (`results/M7-run1-fail.json`, `M9-run1-fail.json`).
8. Retention: `VAR RETAIN` found to work (a test project first, then the library); `Out` found to compile as a
   pin name and renamed back from `Output`.
9. Later additions: `ParLim` on every type, the start history of 32, `OvlOk` without a default, the status bits
   per type, what a reset does, a cycle time that cannot be written, style
   1 without colour in the normal state, M2 and V2 counted in the controller, M4's limit at 20 and 32 (M12), more
   tests, this file rewritten with its result table from the files. On that build `M12` failed its
   first run on its stage (starts of the tests before were still in the window; the count was not recorded):
   it now waits for the window first, and passes; failing result kept (`results/M12-run1-fail.json`). The cascade
   test had passed with the output at its lower limit, where it cannot jump: now staged in mid range.
10. Stage 5 (build `DEVLIB_233404`). Before its tests, from reading the code: `LibTotal`'s roll-over subtracted
    `RollOver` once per cycle, so a `RollOver` set below the total could over-count `Rolls`; it now takes whole
    turns at once (`zK := zrWhole / zRoll`). And `ParLim` now shows when more than 50
    pulses are owed. Then 20 of the 21 tests passed at their first run. `RST5` stopped at its first run with
    `FileNotFoundError`: `tests.py` looked for the driver at `../../scripts/pxe.sh` relative to this folder, while
    the run was made from a copy in another folder. The environment variable `PXE` now gives the path (the default
    is unchanged); `RST5` passed on the rerun. No check was changed.

## Not tested, not proven

- A power cycle or a restart of the runtime (no SSH to the virtual controller); what a Write and Start does to
  retained values (after every download seen here the devices came up on their initial values).
- "A feedback already 1 in the first cycle is not a start": in the code (the first cycle takes the feedback as its
  old value); a test cannot hold an input over a restart, the test inputs go back to their initial values.
- The analog block's first cycle with a bad signal (the filter waits for the first good value): in the code, same
  reason.
- Retention of the analog and PID blocks themselves: they have nothing retained inside; their operator values are
  the caller's (tested through `MAIN` in `RST`).
- A block called in a task of another interval with the wrong `TS`.
- Two browsers on the page at once (the shared selection); the page on a small screen.
- `Td` together with `Ti` in a closed loop; tuning other than the brief's on the demo loop.
- Stage 5, small things seen in the code and judged minor (not changed, not tested): a positioning valve's
  `FirstOut` clears in the cycle the interlock heals in Auto, when `AutoPos` is not the fail position (the same as
  `LibValve`); a `LibValvePos` fault 1 can be reset with the feedback slightly out of range near `FailPos` (fault
  2 then follows after 1 s); a `LibMotorVsd` fault 5 can be reset in Sim with `DrvOk` still 0 (Sim takes the drive
  as healthy; the fault comes back when Sim is left).
- Stage 5 on a real drive: the drive's own ramps must be faster than `RampUp` / `RampDn`, or the speed
  supervision (fault 6) sees the drive's lag; only proven with the feedback written by the tests and in Sim.
- The stage 5 faceplates: no test reads their copies (`Q<letter>_<Pin>`) or their commands.
- A real controller, real I/O, a real drive or positioner: everything ran on the virtual controller with the plant
  model and the blocks' own simulation.
- `LibTotal`: `TotalDay` starts again from 0 at 2000000000 units without a count and without `ParLim` (the grand
  total has `Rolls` for this). Not reached in a test.

## Deviations from the brief

1. **Cycle time is passed, not measured**: `TS` comes from the task's interval through the generated program; a
   block cannot read its task's interval or a clock of enough resolution here. Not writable from a page or REST.
2. **Shared faceplate** is one drawing bound to copies of the selected device, not bound relative to an instance
   (the page binds only to program variables). One selection per controller, not per viewer.
3. **Restart**: proven over Stop and warm start only (section "Restart" and "Not tested").
4. **Alarm system**: the program's own list and strip, not the platform's alarm server (IEC 62682 / ISA-18.2
   handling reduced to priorities, ack, suppression; no shelving, no time stamps, no history).
5. **Operator values' retention is the caller's** (in-out pins): the declaration to copy is in the import section.
6. Analog and PID faceplates have no interlocks / maintenance tab (they have no interlocks or counters).
7. (none)
8. No SFC: nothing in this task is a sequence.
9. The brief's stretch stage (a variable speed motor, a valve with position feedback, a totaliser) is built as
   stage 5, with pins added beyond the TIA Portal build of the same library (next section).
10. **Trends** are the platform's chart object, 10 minutes, PV / SP / output as blue / dark / orange lines (one
    recording session per device). What it cannot do: its clock labels are 12 hour (AM / PM), its legend prints the
    recorded variables' names (kept short for that: `M.LIC01pv`, `M.LIC01sp`, `M.LIC01out`), and it brings a
    scroll bar.

### Differences to the TIA Portal build of the same library

The same library exists for TIA Portal (S7-1500, SCL) in the `tia-portal-skill` repository, `examples/devlib`;
pin names and `Status` bits are the same where the platform allows, the differences are listed below. For the
three stage 5 types every pin of the TIA build is here under the same name, except TIA's `AckIn` / `AckCtl`
(its HMI alarm acknowledgement; here the program's alarm list does that).

What is the same (so a caller or a faceplate can move from one to the other):

- `LibMotorVsd`: every pin of the motor, plus `AutoSpd` (default 100), `OpSpd`, `SpdMin` / `SpdMax` (20 / 100),
  `RampUp` / `RampDn` (10 %/s, 0 = a step), `SpdFb`, `DrvOk` (1 = healthy, default TRUE: unwired, the block runs
  like `LibMotor` at full speed), outputs `SpdSp`, `SpdRef`, `Spd`. `DrvOk` 0 is fault 5 at once; `SpdMax` below
  `SpdMin` makes both act as `SpdMin`; with `RampStop` at its default (FALSE) a stop drops the run command and
  `SpdRef` together;
  `Status` bits and fault codes 1 to 5 the same; Sim: running feedback 1 s after the command, `Out` held 0.
- `LibValvePos`: `AutoPos`, `PosFb`, `Ilk1`..`Ilk4`, `OpMode`, `OpPos`, `FailPos`, `PosRate`, `DevLim` /
  `DevTime` (10 % / 15 s), `SimLag` (2 s); outputs `PosRef`, `Out`, `Pos`, `Track`, `FirstOut`, `Mode`. Interlock
  or fault to `FailPos` at once, no latch on interlocks, Man waits at the fail position; fault 1 position deviation,
  its reset only once the valve is at its fail position; Sim: a lag on `PosRef`, `Out` held at `FailPos`; `Status`
  bits the same (0 `Pos` above 1 %, 8 more than 1 % from `PosRef`).
- `LibTotal`: `Flow`, `FlowBad`, `Run`, `Cutoff`, `PulseQty` (10), `Sim`, `SimFlow`, `Unit`; outputs `Total`
  (never reset), `TotalDay` (reset by `OpReset`), `FlowAct`, `Pulse` (one cycle per `PulseQty` units, at least one
  cycle off between), `Pulses`. A negative flow or one below `Cutoff` never counts; a bad flow holds; `Status`
  bits the same.

What differs:

- All three: operator pins are in-outs here and retained by the caller (`gen.py` `RETAINED`), inputs with
  retained copies inside the block in TIA. `Unack` is not retained here (as on the four older types); TIA keeps the
  unacknowledged state over a restart. The cycle time is the `TS` input here; TIA measures it (`RUNTIME`).
- `LibMotorVsd`:
  - extra inputs `DrvReady` (default TRUE; FALSE refuses a start, no fault), `RampStop` (default FALSE = as TIA:
    run command and reference drop at once), `SpdDevLim` / `SpdDevTime` with fault 6 speed deviation (TIA does not
    supervise the speed; `SpdDevLim` 0 switches it off here), `AtSpdBand`; extra outputs `RunCmd`, `AtSpeed`,
    `Stopping`, `IlkAct`. In TIA `DrvOk` 0 ("not ready or tripped") is fault 5; here not ready is `DrvReady`.
  - `OpSpd` is limited to `SpdMin`..`SpdMax`, written back, and follows the Auto set value continuously in Auto;
    TIA copies the set value into `OpSpd` when Man or Local is entered while running. Its default is 0 here (acts
    as `SpdMin`; the demo sets 100), 100 in TIA.
  - Reset per fault code: 4 is kept while `OvlOk` is 0, 2 while the feedback is there, 5 while `DrvOk` is 0, the
    others are cleared; TIA clears a fault only with the overload relay and the drive healthy and no feedback.
  - `SpdMax` above 100 and `SpdMin` below 0 are limited with `ParLim` here; TIA limits only `SpdMax` below
    `SpdMin`.
  - Sim: `Spd` is last cycle's `SpdRef` here; TIA gives `SpdRef` while the simulated feedback is on, else 0.
- `LibValvePos`:
  - extra fault 2 (feedback out of range, below -5 % or above 105 % for 1 s); extra outputs `Opened`, `Closed`,
    `Travel` (by `OpenLim` / `CloseLim`), `PosDev`, `IlkAct`; extra input `ResetIn`.
  - `DevLim` 0 = no supervision here; TIA takes at least 0.5 (and shows `ParLim` below it).
  - `OpPos` follows `PosRef` outside Man continuously here; TIA copies it on entering Man.
  - After a restart `PosRef` starts from `FailPos` here, from the measured position in TIA.
  - `OpMode` out of range is written back as 2 here; TIA treats it as Auto without writing it.
  - `FailPos` is retained in TIA; here it is a value from `devices.json`, not set on the faceplate, not retained.
  - Sim lag: one step of `TS / (SimLag + TS)` per cycle here, `1 - EXP(-dt / SimLag)` in TIA.
  - `DevTime` below one cycle acts as one cycle (`ParLim`) here; TIA flags only a negative `DevTime`. `CloseLim`
    at or above `OpenLim` is a `ParLim` here (TIA has neither pin).
  - First-out clears with the next request away from the fail position here; in TIA once `PosRef` is more than
    0.5 % from it.
- `LibTotal`:
  - extra `TimeBase` (TIA: units per second), `BadMode` / `SubstVal` (TIA holds while bad), `Preset` / `Done`,
    `RollOver` / `Rolls`, `TotalUnits` (whole units, exact `DINT`), `TotalPrev`, `ResetIn`, `Adding`, `Subst`.
  - The sums are a `DINT` of whole units plus a `REAL` remainder here, `LREAL` inside the block in TIA (its
    outputs `REAL`): a `REAL` sum alone (about 7 digits) adds 0.04 l to 100000 l with a step of 0.0078, 10 % off,
    and loses smaller amounts.
  - Owed pulses: at most 50 here, the rest dropped (`ParLim`); TIA keeps owing them (`ParLim` above 50).
  - Retained: TIA keeps `Cutoff` and `PulseQty` inside the block; here the caller keeps `Run`, `TimeBase`,
    `Cutoff`, `BadMode`, `SubstVal`, `Preset`, `PulseQty`.
  - A bad input already there in the first cycle is a new alarm here, not in TIA.

## Compile notes

PLCnext Engineer 2026.6: 0 errors; warnings, all the same: "The identifier 'Bad' is ambiguous between the variable
'LibAnalog:Bad' and the enumeration value 'UA_StatusCodeEnum#Bad'. The value of the variable is used." `Bad` is
the brief's pin name and the variable is what is meant, so it stays. Proven by this project: `VAR_IN_OUT` of
`BOOL`, `INT`, `REAL` written inside the block; `VAR RETAIN` in a block and in a program; `ARRAY[1..32] OF REAL`
in a block, indexed by a variable; `STRING[8]` input with an initial value; `EXP`, `SQRT`, `TO_DINT`, `TO_REAL`;
`visible` on buttons hiding them and stopping their clicks; the 100 ms task holding its cycle.

Stage 5 (build `DEVLIB_233404`) compiled with 0 errors and added to what is proven: a `DINT` input with an
initial value (`RollOver : DINT := 1000000`), a `DINT` literal of 2000000000 and comparisons with it, `DINT`
division (`zrWhole / zRoll`), `TO_DINT` of a `REAL` made the floor by a correction (`IF TO_REAL(zK) > zrFrac THEN
zK := zK - 1`, right whichever way the tool rounds), `TO_INT`; the pin names `Flow`, `Run`, `Done`, `Preset`,
`Total`, `Subst`, `Stopping`, `AtSpeed`, `OpenLim`, `CloseLim` (the block's `Run` beside the program's global `RUN`
is no clash: the program's copy is `FQ01_Run`). Sizes now: about 1200 `{ EHMI }` variables and 5500 lines of
generated ST in one program (before stage 5: 740 and 3400); about 2200 page objects per overview and 3200 on the
side-by-side page (before: 1400 and 1900).

## Files

`devices.json`, `gen.py`, `hmi.py`, `src/` (hand written `LibMotor`, `LibValve`, `LibAnalog`, `LibPid`, stage 5
`LibMotorVsd`, `LibValvePos`, `LibTotal`, the plant model `FB_TANK`; each a `Code.st` and a `Variables.var`;
generated `MAIN`), `program.json` (generated), `tests.py`, `results_table.py`, `px.py`, `loopcheck.py`, `results/`
(one JSON per test of the last run of each test, the log of the full run of stages 1 to 4, the kept failing
results), `img/`, `PROMPT.md`.

Build and run: `export PLC_HOST=<controller> PLC_SECRET=<name of the password variable> PXC_URL=https://<controller>`,
then `python3 gen.py`, `../../scripts/pxe.sh build .`, `pxe.sh open DEVLIB.plcnx2`, `pxe.sh write`,
`python3 tests.py all` (or `stage5`, then `RST5`), `python3 results_table.py --write`. Set `DEVLIB_BUILD=<build
name>` for the tests so the table names the build; set `PXE=<path of pxe.sh>` when the tests run from another
folder. The controller's address is in `devices.json`
(`controller`): `192.168.1.10` there is the controller's factory default, to be replaced by your own; `PLC_HOST`,
when set, takes its place.
