# Device library 1.0 for PLCnext: MOTOR / VALVE / ANALOG / PID with faceplates

Four function block types for process devices with one shared faceplate per type, a small demo plant that uses
them, and the tests that prove them. Built from a written specification (pin tables, state logic, tests, page
styles) and refined in several passes; "the brief" below is that specification (its content is the full prompt in
`PROMPT.md`). Example prompt:
[PROMPT.md](PROMPT.md).

## Status

2026-12-10, on a Virtual PLCnext Control 2000 (x86, firmware 2026.6.1), PLCnext Engineer 2026.6: stages 1 to 4 of
the brief are built and tested; its stretch stage is not (Deviations 9).

**Build `DEVLIB_200915`: every test passes in one run** (`results/run-all-3.log`; the table under "Tests" is
written from the result files of that run). After a download the devices come up with no trip and no fault. What failed on the way is under "History". One test was added after that run
and ran alone, on `DEVLIB_212748` (same control code): `STS`, the status bits per type and the first-out of a trip
while the motor is stopped; its row in the table names that build.

![Overview, style 1, with the P01 faceplate](img/overview-style1.png)
![Overview, style 2](img/overview-style2.png)
![Both styles side by side](img/styles-side-by-side.png)

## What is built

| Part | Where |
|---|---|
| `LibMotor`, `LibValve`, `LibAnalog`, `LibPid` (function blocks, ST, hand written) | `src/Lib*/` |
| Plant model of the demo: tank T01, P01, XV01, FCV01, LT01, LSHH01, test hooks | `src/FB_TANK/` |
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

`Status` bits, a bit a type does not use is 0:

| Bit | Motor | Valve | Analog | PID |
|---|---|---|---|---|
| 0 | `RunFb` (or the simulated feedback) | `Opened` | | |
| 1 | `Fault` or `Tripped` | `Fault` | `Bad` | `PvBad` |
| 2 | an interlock holds it | an interlock holds it | | `Forced` |
| 3 | Man | Man | | Man |
| 4 | Local | | | |
| 5 | `Sim` | `Sim` | `Sim` | `Sim` |
| 6 | unacknowledged | unacknowledged | unacknowledged | unacknowledged |
| 7 | `MaintDue` | | | |
| 8 | `StartInh` | travelling: neither limit made | `Supp` | tracking |
| 9 | | | | Cas |
| 10 | `ParLim` | `ParLim` | `ParLim` | `ParLim` |

**`ParLim`**: a parameter the block cannot work with is limited to a safe value and shown, never silently.
Motor: `MaxStarts` above 32 (acts as 32) or below 0 (acts as 0 = no limit), `FbTime` or `FbLoss` below one cycle
(one cycle). Valve: `TravTime` below one cycle (one cycle). Analog: limits out of order (`LimLL` <= `LimL` <=
`LimH` <= `LimHH`; each limit still acts on its own number), `RawHi` = `RawLo` (the value is `EuLo`). PID: `PvHi`
<= `PvLo` (span 100), `SpLo` > `SpHi` (the PV span), `OutLo` > `OutHi` (0..100).

**Acknowledge and reset**: `OpAck` clears `Unack` and nothing else. `OpReset` / `ResetIn` acknowledge too; on the
motor and the valve they also clear what has no cause left; on analog and PID they only acknowledge. On the page
one acknowledgement does both: the faceplate's Ack and "Ack all" clear the device's `Unack` and its rows in the
alarm list.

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
- **Timers** count from the cycle after the condition's edge: an on-delay is never early (test `TIM` counts the
  cycles inside the controller).
- **Order of execution** (`gen.py`): the plant model first, then measurements, valves, motors, controllers. The
  plant model's healthy signals are there in the very first cycle; called last, it left P01 tripped after every
  download (found on the page, see History).

## Restart

Kept over a stop and warm start of the program (`VAR RETAIN`):

- inside the blocks: `LibMotor` `Tripped`, `Fault`, `FaultCode`, `FirstOut` (retained copies, put back in the
  first cycle), the start history, `Starts`, `StartsSvc`, the run seconds; `LibValve` `Fault`, `FaultCode`,
  `FirstOut`;
- in the caller: the operator's mode and what an operator sets. These are the caller's variables (in-out pins and
  parameter inputs), so the caller must declare them retained. `gen.py` does it (`RETAINED`): motor `OpMode`,
  `FbTime`, `FbLoss`, `MaxStarts`, `StartWin`, `MaintHrs`, `MaintStarts`; valve `OpMode`, `TravTime`; analog the
  limits, `Hyst`, the delays, `FiltT`, `Supp`; PID `OpMode`, `OpSp`, `OpOut`, `Kp`, `Ti`, `Td`, `DevLim`, `SpRate`.

Everything else starts fresh: timers, edges, run requests, the PID's integrator. What that means for the caller: a
valve comes up at its fail position; a motor in Man or Local comes up stopped; **a motor in Auto whose `AutoCmd`
is on starts in the first cycle** (the mode is retained and Auto follows its request: hold the request back in the
calling program if a start after a restart must be released by somebody). A trip or fault latched before the
restart still needs its reset. The ages in the start history do not count the time the program stood still (the
limit errs to the safe side). Test `RST` does a Stop and warm start through Engineer's cockpit (`pxe.sh warmstart`)
and checks one device of each type.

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

Every pin of every device is a program variable `<TAG>_<Pin>` (`{ EHMI }`), so the page and REST reach it; a
bound input is overwritten from its binding every cycle, an unbound one is free.

**Adding a device** = one entry in `devices.json`, `python3 gen.py`, build / open / write. `P02` is that proof:
one entry, and it is in the program, in the alarm list, on both overviews and in the shared faceplate with its
own values (test `P02`, picture below).

**How a later task imports it**: copy `src/LibMotor`, `src/LibValve`, `src/LibAnalog`, `src/LibPid` into its
program directory, list them first in `program.json` `pous`, and either call the blocks itself or reuse `gen.py`
(its `TYPES`, `ALARMS`, `EDIT`, `RETAINED`, binding syntax) and `hmi.py` (`pump`, `bowtie`, `bubble`, `markers`,
the four faceplates) with its own data file. Not a vendor library file (`.pcwlx`): the tool's library format was
not looked at; the source folders are the library. A caller of the bare blocks must do three things itself:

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
END_VAR
```

This is the form `gen.py` writes into `src/MAIN/Variables.var` (there with `{ EHMI }`), and the restart test runs
through exactly those variables.

## Alarms

Not the controller's alarm system (none proven with this skill: see Deviations). The program keeps a list:
`AL<n>` active, `AU<n>` not acknowledged (set by a new alarm, cleared by Ack all or the device's faceplate Ack),
sorted high -> medium -> low into the six rows of the alarm strip (`SL<s>D/K/P/U/A`). Priorities: high = trips,
faults, HH / LL, bad; medium = H / L, deviation; low = maintenance. Numbering: AL1..5 LT01 (HH, LL, Bad, H, L),
AL6..9 XV01 (fault 1..4), AL10..15 P01 (trip, fault 1..4, maintenance), AL16..21 P02, AL22 LIC01 deviation,
AL23..38 the test instances.

## Faceplate and pages

- **Shared faceplate**: drawn once per page per type; it shows the selected device (`M.FSEL`, type `M.FSELT`) via
  copies `Q<letter>_<Pin>`; a value the operator changes there is written back. Commands go through `M.FCMD`
  (1 start, 2 stop, 3 reset, 4 ack, 5 service done, 6 open, 7 close, 10 + mode). **Weakness: `FSEL` is one
  variable of the controller, so every browser shows the same device and one operator's click moves the other's
  faceplate.**
- Tabs: motor Operation / Interlocks / Alarms / Maint.; valve Operation / Interlocks / Alarms; analog Operation /
  Limits / Trend; PID Operation / Tuning / Trend (10 min, PV / SP / OUT). Interlock rows carry the device's own
  texts from `ilk_text`, the first-out row is marked. The motor's operation tab says "start inhibited, N s left".
- Overview: tank with level fill and limit ticks, P01 / P02 (circle with triangle), XV01 and FCV01 (bow-ties with
  solenoid / diaphragm actuator), LT01, LSHH01, LIC01 (bubbles, LIC01 in a square = shared display, PV / SP / OUT
  box), flow marks only while there is flow, plant run, SupplyOk, alarm strip, device list, test hooks. Markers `M L
  C T I S MNT` as letter boxes at fixed places by each symbol.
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
of the earlier build).

## Tests (`tests.py`)

`python3 tests.py all` runs every test in one piece; `stage1` .. `stage3`, `more`, `later` or test names run a
part. Every test sets its own stage on the free test instances (TM1, TV1, TA1, TP1) or the demo plant, restores
what it changed and reads the restore back; one result file per test with every sample it took. Delays that must
hold to a cycle are counted inside the controller by a stopwatch in `MAIN` (`SW_SEL`, `SW_ARM`, `SW_N`,
`SW_DONE`): a poll over REST cannot see one cycle. `RST` needs Engineer connected to this project (it presses
Stop and Start in the cockpit).

<!-- results -->
47 result files, 47 pass. Written by `results_table.py` from `results/*.json`; values in brackets are what the check measured.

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
| D1 | empty, plant run: level 50 +-2 % within 15 min, never above 60 % | pass | never above 60 % [57.6]; 50 +-2 % at 15 min [49.9] | DEVLIB_200915 12-10 21:01 |
| D2 | LIC01 Man 0 %: H, then HH stops P01, FirstOut 5; LIC01 Auto: P01 runs again below 89 % | pass | H before HH; HH stops P01, FirstOut 5 [5]; P01 runs again below 89 % [88.9] | DEVLIB_200915 12-10 21:03 |
| D3 | LSHH01: P01 tripped until reset | pass | tripped, FirstOut 1 [Tripped True, RunCmd False, FirstOut 1]; stays tripped until reset; reset clears the trip [Tripped False, StartInh False, StartWait 0]; runs after reset (within 3 s, plus the start limit's wait of 0 s) | DEVLIB_200915 12-10 21:04 |
| D4 | LT01 wire break: P01 off, LIC01 0 % | pass | P01 off; LIC01 0 % | DEVLIB_200915 12-10 21:04 |
| P02 | the spare pump from one devices.json entry: there, Off, simulated, its faceplate copies follow | pass | P02 exists, Off, Sim | DEVLIB_200915 12-10 21:04 |
| RST | restart (Stop and warm start from Engineer's cockpit): a latched trip with its first-out, the start history, the counters, the operator's mode and a changed parameter are still there; the motor does not run; the trip still needs its reset. Needs Engineer connected to this project (as after pxe.sh write). | pass | before: tripped, first-out 1, start inhibited, Man, FbTime 7 [Tripped True, FirstOut 1, StartInh True, StartWait 891, Starts 503, RunHrs 1.2e+04, OpMode 1, FbTime 7, MaxStarts 1, RunCmd False, Sim True, Fault True, FaultCode 4, OpMode 1, TravTime 9, LimH 77, DlyHL 3, OpMode 2, OpSp 61, Kp 1.5, DevLim 22]; Stop and warm start from the cockpit [CPU load (core 2): 1]; the program did restart (a plain test input is back at its initial value: Sim 0) [Tripped True, FirstOut 1, StartInh True, StartWait 859, Starts 503, RunHrs 1.2e+04, OpMode 1, FbTime 7, MaxStarts 1, RunCmd False, Sim False, Fault True, FaultCode 4, OpMode 1, TravTime 9, LimH 77, DlyHL 3, OpMode 2, OpSp 61, Kp 1.5, DevLim 22]; after: still tripped, first-out 1; after: start history kept (still inhibited, wait not longer than before) [859]; after: counters kept; after: operator mode Man and the changed parameters kept (FbTime 7, MaxStarts 1); after: the motor does not run; valve: fault and its code still latched, Man and the travel time 9 s kept [True, 4, 1, 9]; analog: limit H 77 and its delay 3 s kept; PID: Auto, set value 61, gain 1.5, deviation limit 22 kept [2, 61, 1.5, 22]; reset: trip gone, no start in Man | DEVLIB_200915 12-10 21:05 |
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
- A real controller, real I/O, a real drive: everything ran on the virtual controller with the plant model.
- The stretch stage (Deviations 9).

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
9. The brief's stretch stage (a variable speed motor, a valve with position feedback, a totaliser) is not part of
   this example.
10. **Trends** are the platform's chart object, 10 minutes, PV / SP / output as blue / dark / orange lines (one
    recording session per device). What it cannot do: its clock labels are 12 hour (AM / PM), its legend prints the
    recorded variables' names (kept short for that: `M.LIC01pv`, `M.LIC01sp`, `M.LIC01out`), and it brings a
    scroll bar.

## Compile notes

PLCnext Engineer 2026.6: 0 errors; warnings, all the same: "The identifier 'Bad' is ambiguous between the variable
'LibAnalog:Bad' and the enumeration value 'UA_StatusCodeEnum#Bad'. The value of the variable is used." `Bad` is
the brief's pin name and the variable is what is meant, so it stays. Proven by this project: `VAR_IN_OUT` of
`BOOL`, `INT`, `REAL` written inside the block; `VAR RETAIN` in a block and in a program; `ARRAY[1..32] OF REAL`
in a block, indexed by a variable; `STRING[8]` input with an initial value; `EXP`, `SQRT`, `TO_DINT`, `TO_REAL`;
about 740 `{ EHMI }` variables and 3400 lines of generated ST in one program; about 1400 page objects per overview
and 1900 on the side-by-side page; `visible` on buttons hiding them and stopping their clicks; the 100 ms task
holding its cycle.

## Files

`devices.json`, `gen.py`, `hmi.py`, `src/` (hand written `LibMotor`, `LibValve`, `LibAnalog`, `LibPid`, `FB_TANK`;
generated `MAIN`), `program.json` (generated), `tests.py`, `results_table.py`, `px.py`, `loopcheck.py`, `results/`
(one JSON per test of the last run, that run's log, the kept failing results), `img/`, `PROMPT.md`.

Build and run: `export PLC_HOST=<controller> PLC_SECRET=<name of the password variable> PXC_URL=https://<controller>`,
then `python3 gen.py`, `../../scripts/pxe.sh build .`, `pxe.sh open DEVLIB.plcnx2`, `pxe.sh write`,
`python3 tests.py all`, `python3 results_table.py --write`. The controller's address is in `devices.json`
(`controller`): `192.168.1.10` there is the controller's factory default, to be replaced by your own; `PLC_HOST`,
when set, takes its place.
