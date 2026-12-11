# Wastewater pumping stations on PLCnext: three pumps per station, three stations in a chain

A sewage pumping station with three submersible pumps (two on variable speed drives, one fixed speed on a soft
starter), built once as a station type and instantiated three times from a data file: Station 1 pumps into
Station 2's wet well, Station 2 into Station 3, Station 3 to the treatment plant. Each station has its own plant
model (wet well, pumps on their curves, rising main, weir), so everything runs on a virtual controller without
I/O, with a time-warp up to x600 for tests of days. Pump unit, station control, float backup, telemetry to an
overview, operator pages with one shared pump faceplate, scripted tests with result files. Built from a written
task ("the brief" below: a wastewater pumping station); its content in a user's words is in
[PROMPT.md](PROMPT.md).

## Status

On a Virtual PLCnext Control 2000 (x86, firmware 2026.6.1), PLCnext Engineer 2026.6, 2026-12-11. The first build
compiled with 0 errors. The time-warp holds its pace at x600: 18060 model seconds in 30 s of wall time.

- Build `PUMPSTN_044311`: P1, P2, P3, S1, S3, S4 pass; S2 and S5 failed (see "History").
- Build `PUMPSTN_050258`: the frozen-transmitter check now pauses while the overflow sensor is on (the S5
  failure), plus two smaller fixes (the pump-down's start on the clock edge, the thermal-trip alarm). S2 and S5
  pass on it, and so do the tests first run on it. The tests that passed on `PUMPSTN_044311` were not rerun;
  their rows keep that build.
- Build `PUMPSTN_054721`: the same program with the finished pages. All pages were walked through on it in the
  browser and the pictures below taken from it, at x10 and x60 with a pump trip and a seal leak injected for the
  alarm pictures. It then ran on at x60 without injections (see "Soak" under "History").

- Build `PUMPSTN_085652`: the telemetry's alarm word also carries the station's highest active alarm priority,
  and the Network tiles show it (before, a tile said "No alarm" while a pump fault of priority 2 was active:
  only the eight station bits were sent). Looked at on the page with a pump trip and a seal leak injected
  (`img/network-alarm.png`), and back to "No active alarm" after they cleared. No test was rerun on it.

Current state of the result files (filled in by `results_table.py`):

<!-- status:start -->
**17 of 17 tests run, 17 pass** (P1, P2, P3, S1, S2, S3, S4, S5, S6, S7, S8, S9, S10, S11, N1, N2, N3). Builds
named by the result files: `PUMPSTN_044311`, `PUMPSTN_050258`.
<!-- status:end -->

![Network overview: three stations along the main to the treatment plant](img/network.png)
![Station 1: wet well in section, cards, step chains](img/station1.png)
![Faceplate of Station 1 Pump01 (variable speed), running](img/faceplate-pump01.png)
![The same faceplate with the pump waiting for the auto reset of a thermal trip](img/faceplate-fault.png)
![Alarm list with priorities and operator actions](img/alarms.png)
![KPI page: volumes, energy, inflow, run hours, overflow log, capacity](img/kpi.png)
![Trends: level and flow per station; the dense part at the right is x60](img/trends.png)
![The three styles of the station picture side by side](img/styles.png)

More in `img/`: `station2.png`, `faceplate-pump03.png` (the fixed-speed pump), `network-alarm.png`.

## What is built

| Part | Where |
|---|---|
| Pump unit `FB_PUMP` (protection, start limits, anti-ragging step chain, counters, capacity statistics) around the library drive | `src/FB_PUMP/` |
| Station control `FB_STATION` (duty / assist, speed, alternation, transmitter supervision, storm, hold, supply and pump-down step chains, calculations, overflow log, station alarms) | `src/FB_STATION/` |
| Float backup `FB_FLOATBK` (sees the two floats and nothing else) | `src/FB_FLOATBK/` |
| Telemetry link of one station to the overview `FB_TLM` (send on change + heartbeat, age, stale) | `src/FB_TLM/` |
| Plant model `FB_WELL` (well, inflow, storm, pumps and main, weir, field signals, fault injection) and its Python mirror | `src/FB_WELL/`, `model.py` |
| Library blocks, copied unchanged from `examples/devlib`: `LibMotorVsd`, `LibMotor`, `LibAnalog`, `LibPid`, `LibTotal` | `src/Lib*/` |
| The stations and every number of the brief | `stations.json` |
| One instance set per station, the wiring, time base, alarm list, shared faceplate | `gen.py` -> `src/MAIN/`, `program.json` |
| Pages: Network, Station1..3, KPI, Trends, Alarms, Styles | `hmi.py`; offline preview `hmi_preview.py` |
| Test script (one test per call, one result file per test) and the table below | `tests.py` -> `results/<test>.json`, `results_table.py`, `px.py` (REST) |

Project `PUMPSTN`, base `VPLC2000X86-2026.0` (virtual controller), one task `Cyclic100` (100 ms) with program
instance `M` of `MAIN`, one DataLogger session per station (`Trend_S<s>`, 5 s), page server login off (a bench
setting). Sizes: 27 block instances (9 per station), 2151 page variables (`{ EHMI }`), about 3700 lines of
generated ST in `MAIN`, about 800 objects on each station page.

## The unit types

### PUMP = `FB_PUMP` around the library drive

One type for both kinds of pump (input `Vsd`): a VSD pump calls `LibMotorVsd`, the fixed pump `LibMotor`; only the
selected block is called. The drive block keeps what it already does well (modes Off / Man / Auto, run command,
feedback supervision, start limit in a sliding window, run hours, starts, reset rules); `FB_PUMP` adds everything
the brief asks per pump:

- **Protection.** Thermal trip (motor protection input FALSE) = the drive's fault 4, stop at once; auto reset 900 s
  after the input is healthy again (a reset pulse into the drive); the 3rd trip inside 24 h = thermal lockout,
  fault code 10, operator reset. Seal leak: warning only, the pump stays available. Dry run: see below. A
  thermal trip waiting for its auto reset is not `Fault` (it needs no operator) but makes the pump unavailable.
- **Dry run** (correction to the brief): the current below 50 % of the **expected current at the present speed**
  (baseline current x (speed / 100)^3) for 10 s at a speed of at least n_min, or the low float down while a run is
  requested: stop, retry after 600 s, the 3rd in a row = fault 11. The brief compares with the baseline current;
  at n_min a healthy pump draws only about 56 % of its full-speed current, so a fixed baseline would trip healthy
  pumps. A completed minimum run clears the count.
- **Start limits**: 10 starts per rolling hour (inside the drive block), minimum run 120 s (the unit holds the run
  even if the station drops its request, except at the low float, a fault, or the end of a pump-down), minimum
  rest 180 s. `Force` from the station (level at the high-level alarm, or the float backup) lets a start-limited
  or resting pump start: the well beats the motor.
- **Anti-ragging** (an ST step chain, section "Step chains"): detection = flow share below 50 % of the baseline
  for 30 s at speed >= 95 % with the current at least 80 % of the baseline current. The 4th detection with 3
  cycles inside 30 min = fault "blocked" (code 12, lockout, operator reset); the station takes the next pump.
- **Counters**: run hours and starts (drive), starts today and in the last hour, pumped m3 and kWh (two `LibTotal`,
  total and today; the fixed pump's power is computed as sqrt(3) x 400 V x I x 0.85, the VSD's comes from the
  drive), anti-ragging cycles (30 min and total), thermal trips in 24 h, waits (rest, thermal reset, dry-run
  retry, next start).
- **Capacity**: each measurement from the station goes into a ring of 10; baseline = median of the first 10
  (and the median of the currents at the same moments becomes the baseline current); 10-start mean 15 % below
  the baseline = warning, 25 % = alarm. Until the baseline exists, the nominal values of `stations.json` stand in.
- Outputs for the station and the page: `Avail` (Auto, no fault, lockout or wait: the station may count on it),
  `Ready` (available and may start now, or running), `StartLim`, `Busy` (anti-ragging), `State` (0 stopped,
  1 running, 2 fault, 3 off / manual, 4 cleaning, 5 waiting), `FaultCode`, `SeqStep` / `SeqTime` / `SeqCond`.
- Retained (`VAR RETAIN` in the block): latches, counters, the histories of trips, cycles and starts, the capacity
  ring and baselines. The outputs are rebuilt from them every call.

### STATION = `FB_STATION` + float backup + level transmitter + level controller

A station is four blocks per station in `MAIN`, plus its three pumps, its plant model and its telemetry link:

- `LibAnalog` as the level transmitter LT: 4..20 mA = 0..4 m, bad below 3.6 mA or above 21 mA (NAMUR NE 43),
  2 s filter, its HH limit at 2.10 m with a 30 s on-delay = the high-level alarm.
- `FB_FLOATBK`, the float backup, which sees the high and the low float and nothing else.
- `FB_STATION`, the control (next section).
- `LibPid` as the level controller LIC: PV span 0..4 m, so the brief's Kp of 200 %/m is 8 (% output per % of
  span), Ti 600 s, set value 0.90 m (operator limits 0.60..1.20 m), output limited to n_min..100 %, tracking
  whenever it is not in charge of the speed.

Library blocks and what they do here (all from `examples/devlib`, copied byte for byte, not changed):

| Block | Used for | Settings that matter here |
|---|---|---|
| `LibMotorVsd` | drive of Pump01 / Pump02, inside `FB_PUMP` | `SpdMin` 25 (the reverse run needs 30 %), ramps 20 %/s, `RampStop` FALSE, speed supervision 10 % (off in reverse), `FbLoss` 3 s, start limit from `FB_PUMP` |
| `LibMotor` | drive of Pump03 (soft starter), inside `FB_PUMP` | `FbLoss` 3 s, start limit from `FB_PUMP` |
| `LibAnalog` | level transmitter | see above |
| `LibPid` | level controller | see above |
| `LibTotal` | pumped m3 and kWh per pump (in `FB_PUMP`); station m3, kWh and inflow m3 (in `FB_STATION`) | `TimeBase` 1000 (l/s -> m3) or 3600 (kW -> kWh); the midnight pulse moves "today" to "previous" |

Interlocks into the drive block: process interlock 1 = no dry-run stop and the low float up, 2 = supply, 3 = not
blocked; permissives: supply, minimum rest over (or forced), no forward start while still turning in reverse.

## Control

In the brief's order; every number comes from `stations.json` (operator set values marked as retained are under
"Binding scheme"). Where the brief was silent or was corrected, the decision is marked **Decision**.

**Duty / assist.** Pumps wanted from the level: one at 1.20 m, two at 1.50 m once the duty pump has run 60 s at
100 % speed, three at 1.80 m; all back to none at 0.60 m. Starts at least 10 s apart, stops 5 s apart (the newest
pump first). A VSD pump runs 100 % for the first 60 s after a start, then the level controller sets the speed
(set value 0.90 m, never below n_min); all running VSD pumps share one speed. **Decision**: any VSD start (also
an assist) puts the shared speed back to 100 % for 60 s. A pump that stops being available loses its request and
another one is taken after the 10 s stagger. The fixed pump runs at 100 %.

**Minimum speed.** Computed in the block from the data, shown on the station page: Q_min = 0.7 m/s x pi D^2 / 4,
then the speed at which one pump gives Q_min at the stop level,
n = sqrt(((z_out - 0.60) + (k + a) x Q_min^2) / H0), plus 2 %. Station 1: Q_min 22.0 l/s, 82.0 % + 2 =
**84.0 %** (the brief's "about 82 %" is the value without the margin it asks for). Station 2: 82.8 %, Station 3:
79.1 %.

**Flush.** The hours with a VSD pump running below 90 % are accumulated (retained); from 6 h on, the next VSD start
holds 100 % for 180 s, then the count starts again. A run that stops before the 180 s keeps the flush due.

**Pump-down** (step chain). Daily at 03:00 (`PdHour`, retained) or by the operator's button: one pump at 100 %
until the level is at the snore level 0.35 m, or its current is below 70 % of the expected current for 5 s, or
180 s have passed; the minimum run does not hold it. Not in storm, hold, float backup, a transmitter fault,
without mains, or with the low float down. **Decisions**: a request that cannot start within an hour lapses
(inflow rises in the morning); from a stopped station the lead pump runs and the duty does not move on; a station
that is already pumping at 03:00 keeps its duty pump and takes it down to the snore level; an aborted pump-down is
not counted.

**Alternation.** At every duty start the duty moves to the next pump that is `Ready` (default), or, with
`AltMode` 1 (operator, retained), to the `Ready` pump with the fewest run hours. Faulted, locked-out, Off / Man,
waiting and start-limited pumps are skipped; assists are the next `Ready` pumps after the duty. At the
high-level alarm level (2.10 m) or in float backup a start-limited or resting pump counts as ready (`Force`). The
lead is retained; the first start after a download takes Pump01.

**Transmitter fault and float backup.** Four checks, the fault code is shown:
1 signal (bad for 10 s; clears by itself 60 s after the signal is good),
2 frozen (the level changes less than 5 mm in 600 s while a pump runs at full speed; **paused while the overflow
sensor is on**: the weir holds the level still with every pump at full speed, found in S5),
3 contradiction with the high float (high float lifted while the transmitter reads below 2.0 m, 2 s against
splash),
4 contradiction with the low float (**Decision**, not in the brief: low float down while the transmitter reads
above the stop level, 2 s; a transmitter frozen high would otherwise keep the pumps cycling on the low float and
the high float would never come). Codes 2 to 4 latch until the operator resets.
While the transmitter is faulty the level logic wants no pump; storm, hold, pump-down, the inflow estimate and the
capacity measurement are off. The **float backup** `FB_FLOATBK` engages on the high float (2.30 m): one pump at
100 %, a second if the high float is still lifted 120 s later, all stop when the low float drops (the low float
wins over a stuck high float). It runs whatever the transmitter says, also with a healthy transmitter. Its pump
count goes through the station's pump choice and the pump units (so rotation, availability and `Force` apply):
see "Deviations". The low float (0.30 m) stops every pump at once in every mode, also in Man.

**Storm.** Level above 1.80 m, every available pump running, level still rising (slope of the 120 s regression
above 0) for 5 min -> storm mode: all pumps 100 %, alarm. **Decision**: it ends when the level is back below the
assist start 1.50 m (the brief gives no end) or the transmitter fails. A storm ends a downstream hold.

**Overflow.** Sensor on for 10 s = an event (alarm), off for 60 s = its end. Start and end logged are the sensor's
own first rise and last fall; the volume is the integral of 1.84 x 1.0 m x (L - 2.70)^1.5 m3/s from the level
over the whole event. With the transmitter in fault during the event the volume is not valid: logged as 0 with a
flag, duration only. The last three events (day, start, end, duration, m3, flag) and the count are retained.

**Mains failure** (step chain). Mains lost: every request off at once (the pumps have no power). On the generator
(ready 60 s later in the model) or on mains back: 60 s of stable supply, then the first pump at once and one more
every 30 s up to `gen_max_pumps` on the generator (Station 1: 1, Stations 2 and 3: 2) or three on mains. Mains back
while on the generator: the transfer stops the pumps (2 s without supply in the model), then the same 60 s and
staggered restart. The PLC on its UPS is not modelled: the controller simply keeps running.

**Calculations.**
- Level slope: least squares over 60 samples 2 s apart (120 s), once per sample.
- Inflow estimate = meter (mean over the same 120 s) + A x dL/dt; with every pump off the meter reads 0 and this
  is A x dL/dt. Daily inflow m3 from it.
- Pumped volume per pump: the meter while it runs alone; with several running the meter is split by nominal
  capacity x speed (**Decision**: by the nominal `q_nom`, not by the measured baseline).
- Capacity (volumetric method): at a start with no other pump running, all pumps off for the 120 s before it and
  the transmitter healthy, the level is regressed from 15 s to 60 s after the start at 100 % speed; flow = -A x
  slope + the inflow estimate frozen at the start. A second start, a speed below 99 % or a transmitter fault
  spoils it. So capacity is only measured in cycles with a pause of 120 s; at a high inflow there are none.
- Station m3, kWh, inflow m3 today and yesterday (`LibTotal`, frozen at midnight), specific energy kWh/m3 today
  and yesterday; per pump hours, starts (total, hour, today), m3 and kWh.

**Alarms.** Each alarm carries its delay inside the block that raises it; the list in `MAIN` (`gen.py`, `KINDS`)
gives priority, text and operator action. 35 alarms per station, 105 in all.

| Alarm | Prio | Delay | Operator action (text on the page) |
|---|---|---|---|
| Overflow to the receiving water | 1 | 10 s | call out; report start, end and volume |
| High level (2.10 m) | 1 | 30 s | check pumps and inflow on site |
| High float lifted (float backup pumping) | 1 | 0 | check transmitter and pumps on site |
| No pump available | 1 | 5 s | call out the pump service |
| Mains failure, no generator after 5 min | 1 | 300 s | call out; bring a mobile generator |
| Pump fault (drive fault or thermal trip) | 2 | 0 | read the fault code; a thermal trip resets itself after 15 min |
| Pump blocked (3 cleaning cycles failed) | 2 | 0 | lift and clean the pump, then reset |
| Pump thermal lockout (3 trips in 24 h) | 2 | 0 | check motor and cooling, then reset |
| Pump dry-run fault (3rd time) | 2 | 0 | check floats and level, then reset |
| Level transmitter fault (float backup) | 2 | 10 s (code 1) | check or replace the transmitter, then reset |
| Mains failure | 2 | 10 s | check supply; generator takes over |
| Communication loss to the overview | 2 | 180 s | check the telemetry link |
| Storm mode: all pumps at full speed | 2 | 0 | watch level and overflow |
| Pump capacity 25 % below baseline | 2 | 0 | plan lifting the pump: wear or partial blockage |
| Pump capacity 15 % below baseline | 3 | 0 | watch the trend |
| Holding back: downstream station full | 3 | 0 | none: ends by itself |
| Pump seal leak | 3 | 0 | plan a seal service |
| Pump dry-run stop | 3 | 0 | none: retries after 10 min |
| Too many starts: pumps at their start limit | 3 | 60 s | check set values and inflow |

**Decisions**: storm mode is priority 2 (the brief names the alarm, not its priority); the dry-run fault (3rd
time) is a pump fault at priority 2, a single dry-run stop priority 3; the mains failure alarm stays at
priority 2 beside the priority 1 "no generator after 5 min". A new alarm is unacknowledged and gets the model
time; the page lists eight rows sorted by priority, then by number; acknowledge per row or all.

## Step chains

The brief wants the step-wise parts as real sequences; SFC needs its own licence in this tool, so they are ST step
chains (one INT for the step, a time in the step, the transition each step waits for as a number the page shows
as text), the pattern of the skill's `reference/sequence-st.md`. Each chain is shown on the pages with its steps
as chips, the active one marked, the step time and the condition it waits for.

Anti-ragging, `FB_PUMP` (`SeqStep`, `SeqTime`, `SeqCond`):

| Step | Does | Waits for (-> next) |
|---|---|---|
| 0 idle | normal running | blockage: flow < 50 % of baseline 30 s at speed >= 95 %, current >= 80 % (-> 1; the 4th with 3 cycles in 30 min -> blocked) |
| 1 stop | run command off | drive stopped: no run feedback, speed <= 5 % (-> 2) |
| 2 rest | stopped | 15 s (VSD -> 3, fixed pump -> 4) |
| 3 reverse | reverse at 30 % | 10 s (-> 5) |
| 5 stop | stopped after reverse | drive stopped (-> 4) |
| 4 flush | forward 100 % | 60 s (-> 0, normal running) |

Any step -> 0: not Auto, request off, no supply, a fault, a dry-run stop, a lockout. While the chain runs the
station counts the pump as running and the drive's start limit and the minimum rest do not hold it. The model
clears 0.25 of the rag per completed reverse run of at least 8 s, unless the rag is injected sticky.

Supply, `FB_STATION` (`PwrStep`, `PwrTime`, `PwrCond`):

| Step | Pumps allowed | Waits for (-> next) |
|---|---|---|
| 0 normal | 3 | mains lost (-> 1) |
| 1 no supply | 0 | mains back or generator ready (-> 2) |
| 2 stabilising | 0 | supply stable 60 s (-> 3); supply lost (-> 1); mains back while on the generator (stays, time anew) |
| 3 release | 1, +1 every 30 s | all allowed released (-> 0 on mains, -> 4 on the generator) |
| 4 generator | `gen_max_pumps` | mains back: the transfer stops the pumps (-> 2); generator lost (-> 1) |

Pump-down, `FB_STATION` (`PdStep`, `PdTime`, `PdCond`):

| Step | Does | Waits for (-> next) |
|---|---|---|
| 0 idle | | 03:00 or operator, station free, a pump ready (-> 1) |
| 1 start | one pump wanted at 100 % | pump at full speed (-> 2); 30 s or abort (-> 3) |
| 2 pumping down | | snore level, current < 70 % for 5 s, 180 s, or abort (-> 3; how it ended in `PdEnd`) |
| 3 stop | request off | pump stopped, 10 s at most (-> 0) |

Not a chain but shown the same way: the VSD speed phase `Phase` (0 no VSD pump, 1 full speed after a start,
2 level control, 3 flush, 4 forced 100 % in storm / backup / pump-down, 5 held at n_min).

## Plant model and time-warp

`FB_WELL`, one per station, numbers from `stations.json`; `model.py` is the same model in Python, step by step
(`python3 model.py` prints each station's duty points, n_min and the weir check).

- Volume: dV/dt = Q_in + Q_storm + Q_upstream - sum Q_pump - Q_ovf, L = V / A (explicit Euler, never below 0).
  Q_in = base x the brief's hourly factor, interpolated between the full hours. Storm: +45 l/s, 20 min up, 60 min
  hold, 60 min down. Q_upstream = the true flow out of the station(s) whose `downstream` is this one.
- Pumps on the affinity laws, H = H0 n^2 (1 - 0.5 r) - a Q^2; system H = (z_out - L) + k Q_total^2; the common
  head by bisection (24 fixed steps); a pump whose shut-off head is below it gives 0 (check valve); stopped or
  reversed: 0; below the snore level each flow x (L - 0.20) / 0.15. Speed follows the reference with a 1 s lag.
- Power 9.81 Q H / 1000 / 0.62 + 1.0 n^3 + 10 r n^2 kW, current from it at 400 V, cos phi 0.85. Meter = sum + 1 %
  noise (Park-Miller in ST); pressure at the gauge 3.5 m above the floor.
- Weir: Francis, limited so one step cannot take the level below the crest (no oscillation at TS 1 s).
- Field signals: running feedback, motor protection, drive healthy, seal leak, speed, current, power per pump;
  floats, overflow sensor, mains, generator ready, supply.
- Injections (free inputs, written by the tests): `Rag1..3` with `RagSticky1..3`, `LtFreeze`, `LtLow` (3.0 mA),
  `Trip1..3`, `Seal1..3`, `MainsFail` (generator ready 60 s later), `Storm`, `InflowFix` (own inflow fixed),
  `LvlForce` (level held), `VReset` (truth totals `VIn`, `VPump`, `VOvf` to 0). Link loss is `S<s>_LINK` in `MAIN`.

| Station | One pump at 100 %, 0.90 m | Two pumps | Three pumps | Rest pressure | n_min |
|---|---|---|---|---|---|
| Station 1 | 34.7 l/s, 22.8 m, 13.5 kW, 22.9 A | 42.2 l/s | 44.2 l/s | 103 kPa | 84.0 % |
| Station 2 | 55.4 l/s, 15.9 m, 14.9 kW, 25.3 A | 69.1 l/s | 73.0 l/s | 64 kPa | 82.8 % |
| Station 3 | 58.3 l/s, 14.6 m, 14.4 kW, 24.5 A | 70.4 l/s | 73.7 l/s | 44 kPa | 79.1 % |

**Time-warp: one time base for the model and every timer.** No block reads a clock; every block that times
anything has an input `TS` (model seconds per call) and counts with it. `MAIN` runs a `FOR` loop around all block
calls of all stations: `WARP` 1..600 (page buttons x1 / x10 / x60, tests up to 600), `NSUB = (WARP + 9) / 10` calls
per 100 ms task cycle, `TS = DTS = 0.1 x WARP / NSUB`: at most 1 s of model time per call at any warp (x600: 60
calls of 1.0 s; x15: 2 calls of 0.75 s). The model clock (`CLK` s of the day, `CLKS`,
`DAYNO`, `MT` s since the start, a one-call `DayPulse` at midnight, `CLK_SET` to set it) counts inside the same
loop. Only the page's blink and flow animation run on wall time, and so does the trend chart's time axis.

## Binding scheme

`gen.py` writes `MAIN`: per station nine instances, and every pin of every instance becomes a program variable
flagged `{ EHMI }`, so the pages and the REST tests reach them by name:

| Prefix | Instance | Example |
|---|---|---|
| `S<s>_` | station control `FB_STATION` | `S1_State`, `S1_NMin`, `S1_LStart1` |
| `S<s>P<p>_` | pump unit p | `S1P2_FaultCode`, `S1P3_RunHrs` |
| `S<s>W_` | plant model | `S1W_Lvl`, `S1W_Rag1`, `S2W_LvlForce` |
| `S<s>LT_` | level transmitter `LibAnalog` | `S1LT_Pv`, `S1LT_AlmHH` |
| `S<s>B_` | float backup | `S1B_Act`, `S1B_Cnt` |
| `S<s>LIC_` | level controller `LibPid` | `S1LIC_OpSp`, `S1LIC_Out` |
| `S<s>T_` | telemetry link (what the overview received) | `S1T_R1`, `S1T_Age`, `S1T_Stale` |

- **Wired inputs** (`gen.py`, `BIND`) are assigned from their source before every call, e.g. `S1P1_Req :=
  S1_Req1;`, `S1W_Cmd1 := S1P1_Out;`, `S2W_QUp := S1W_QOut;`; the wiring is written into the declaration as a
  comment. A test or a page cannot change a wired input: it is overwritten every call.
- **Free inputs** are plain variables with their value from `stations.json` as initial value: set values the
  page may change, parameters, and the model's injections.
- **Retained** (`VAR RETAIN` in `MAIN`, the ones an operator changes): per station `LStop`, `LStart1..3`, `LHigh`,
  `LSnore`, `PdHour`, `AltMode`; per level controller `OpMode`, `OpSp`, `OpOut`, `Kp`, `Ti`; per pump `OpMode`,
  `OpSpd`, `MaxStarts`. Inside the blocks: their own latches, counters, histories, the lead pump, the flush hours,
  the overflow log.
- Page-only variables: `FSEL` / `FCMD` and the copies `QP_*` (faceplate), `SL<row>*` (alarm list rows), `WARP`,
  the clock, `BLINK`, `ANIM`. The alarm list is a set of arrays by alarm number (`ALc` condition, `ALa` active,
  `ALu` unacknowledged, `ALt` time, `ALs` / `ALp` / `ALk` / `ALpr` station, pump, kind, priority, filled once in
  the first cycle) and one loop over them.

## stations.json, adding a station, adding a pump

`levels` holds every level, delay, limit and tuning value of the brief, the same for every well; `stations` holds
per station: `id`, `name`, `area`, `base` (l/s), `z_out`, `main_d`, `k`, `h0`, `a`, `gen_max_pumps`,
`downstream` (id, 0 = treatment plant), `pumps` (tag, vsd) and `q_nom` / `i_nom` (one pump at 100 % at 0.90 m,
computed by `python3 model.py --write-nominal`, never by hand).

**Adding a station** = one entry in `stations.json` (point the upstream station's `downstream` at it), `python3
model.py --write-nominal`, `python3 gen.py`, build, open, write. The control, the pump unit and the model are the
same blocks; `gen.py` adds the instances, wiring, alarms, telemetry and the station's faceplate slot; `hmi.py`
draws a station page for every entry. **The Network and KPI pages are laid out for three stations** (three tiles
and the treatment plant in four columns, three KPI columns): a fourth station needs those two layouts widened.

**Adding a pump** (a fourth pump per station) is not a data change: the station type has three pumps. Its pins
are per pump (`Req1..3`, `Avail1..3`, ...), its internal arrays are `[1..3]`, the model has three pumps, `gen.py`
wires `p = 1..3` and the faceplate numbering is `(station - 1) x 3 + pump`. A fourth pump needs `FB_STATION`,
`FB_WELL`, `gen.py` and `hmi.py` extended. `FB_PUMP` itself needs no change.

## Telemetry and the downstream hold

One controller runs all three stations here (one virtual controller on the bench), so the telemetry is a block,
not a network: `FB_TLM` per station holds both ends of the link. A message carries eight values (level, flow,
pressure, state, pumps running + 10 x pumps in fault, an alarm word with the highest active alarm priority above
its eight bits, m3 today, kWh today), like one retained MQTT
message per station. It goes out on a change beyond a deadband (0.02 m, 1 l/s, 5 kPa, any state or alarm change,
1 m3, 1 kWh; at most one per second), every 60 s as a heartbeat, and at once when the link comes back. While the
link (`S<s>_LINK`, the test's switch) is down nothing arrives: the overview keeps the last values, the age grows,
stale and the communication alarm after 180 s. **Local first**: nothing the link carries feeds the station's own
control; the Network page draws only what the overview received.

**Downstream hold**: a station reads bit 0 of the alarm word its downstream station sent (that station's
high-level alarm, after its 30 s delay) and its age. While it is set and younger than 300 s: duty start at
1.80 m, one pump only, a VSD pump at n_min (a fixed pump can only run at 100 %). The station's own 2.10 m ends the
hold until its well is down at the stop level (own safe limit wins); data older than 300 s ends it (with its own
link down the station's view of the downstream ages too). A storm or a transmitter fault ends it as well.

## Pages

`hmi.py` writes nine pages; the same top bar on each: page buttons, model day and clock, time-warp with
x1 / x10 / x60, alarm lamp with the count of unacknowledged alarms.

- **Network** (start page): three station tiles along the main to the treatment plant, each from the overview's
  received data only: level bar, state, pumps running and faulted, flow, pressure, m3 and kWh today, an alarm lamp
  and line with the highest active alarm priority the station sent (call-out / priority 2 / notice / none), a
  hold symbol, "no data" with the data's age when stale; flow marks on each main segment only while flow
  arrives; a button opens the station. The treatment plant tile shows the inflow from the last station and the
  network's alarm counts.
- **Station1..3**: the wet well in section (water as a fill, start / stop / alarm levels as marks with live
  values, the floats on their cables, tilted when lifted, weir and inlet sewer), three pumps as circle-with-
  triangle symbols coloured by state, flow marks up the riser of a running pump only, check valves, the rising
  main with flow and pressure, mains and generator lamps, banners for storm, float backup, hold and no supply;
  on the right the station cards (state, pumps running and allowed, lead pump, inflow, n_min, level controller,
  supply and pump-down chains, pump-down button, reset, acknowledge). Clicking a pump opens the faceplate in
  the right column.
- **Pump faceplate**: one drawing for all nine pumps, bound to the copies `QP_*` of the selected pump: station and
  pump, VSD or fixed, state symbol and text, fault in words, warning chips (seal leak, dry-run stop, start limit,
  thermal lockout, blocked, capacity -25 %), mode buttons Off / Man / Auto, manual speed, Start / Stop / Reset /
  Acknowledge, speed, current, power, run hours, starts (hour of the limit / today / total), current in % of the
  expected, pumped today, capacity against baseline as a bar with the 15 / 25 % marks, mean / baseline / last /
  count, the last ten measurements as bars, the anti-ragging counter and chain, and the waits (rest, thermal
  reset, dry-run retry, next start). Commands go through `FCMD` (1 start, 2 stop, 3 reset, 4 ack, 5 capacity
  baseline reset in Off, 10..12 mode), the manual speed and the start limit are written back.
  **Weakness: `FSEL` is one variable of the controller, so every browser shows the same pump and one operator's
  click moves the other's faceplate.**
- **KPI**: per station m3, kWh, kWh/m3 and inflow today and yesterday, inflow now, run hours and starts per pump,
  capacity per pump (measured, mean of 10, baseline, % of baseline), the overflow log (newest three: day, start,
  end, duration, m3, or "no: LT fault").
- **Trends**: level and flow per station from the DataLogger (5 s, 80 min). The chart's time axis is wall time:
  at x60 its 80 minutes hold 80 model hours.
- **Alarms**: eight rows sorted by priority: priority, model time, station, pump, text, operator action, active /
  cleared, acknowledged or not, an Ack button per row, "Acknowledge all".
- **Styles**: Station 1's picture in the three looks side by side, live: **1** light cards with a schematic
  section, **2** dark high-contrast process look, **3** glass on deep blue with large values. `STYLE` in `hmi.py`
  picks the look of every other page (1 at present).

Page expressions hold only names, comparisons and subtractions: a text that depends on a number is one text
object per value with `visible=`. `hmi_preview.py` renders the generated page XML offline with made-up values and
reports clipped texts, overlaps and objects off the page, before anything goes to the controller.

## How to run

```sh
export PLC_HOST=192.168.1.10 PXC_URL=https://192.168.1.10   # your controller; 192.168.1.10 is the factory default
python3 model.py --write-nominal      # only after changing pump or main data in stations.json
python3 gen.py                        # MAIN and program.json from stations.json
pxe.sh build .                        # the skill's scripts/pxe.sh: project PUMPSTN.plcnx2 with pages
pxe.sh open PUMPSTN.plcnx2
pxe.sh write
python3 tests.py list                 # the tests and what they do
PUMPSTN_BUILD=<build name> python3 tests.py P1      # one test (or several in order: tests.py S1 S2)
python3 results_table.py --write      # the table below and the status line from results/*.json
```

`gen.py` writes `PLC_HOST` into `program.json` (or the factory default when it is not set, or `controller.ip` in
`stations.json`): set it before generating, and regenerate without it before the folder is shared. There is no
"run everything" mode on purpose: each test takes minutes to an hour of wall time and drives the model; run one,
read its result. Each test brings Station 1 into the state it needs and cleans up after itself (injections off,
parameters back, Auto, faults reset, alarms acknowledged, x1).

## Tests

Times are model time. Long waits run at a high time-warp, moments to be caught at a low one; the blocks' event
outputs (`EvStart1..3` level and `EvPump1..3` pump at the last duty / assist starts, `EvStop`, `NStart`, `PdLvl`,
`PdEnd`, the overflow log, `CapN`, `RagTot`, `NFlush`) record the moment inside the controller, so a poll over REST
at x600 does not have to catch it. A delay check passes within the larger of 20 % and two polling intervals.

<!-- results:start -->
Written by `results_table.py` from `results/*.json` (17 of 17 tests have a result file, 17 pass, 0 fail). Model
time = what the test covered on the model clock.

| Test | Stimulus | Pass condition | Result | Build | Model time |
|---|---|---|---|---|---|
| P1 | one pump, dry-weather inflow | starts at 1.20 +- 0.02 m, stops at 0.60 +- 0.02 m, speed never below n_min | **PASS** | `PUMPSTN_044311` | 1.1 h |
| P2 | rag r = 1.0 sticky | 3 anti-ragging cycles in 30 min, then fault 'blocked', next pump runs within 30 s | **PASS** | `PUMPSTN_044311` | 591 s |
| P3 | thermal trip x3, then seal leak | trip: stop at once, auto reset 15 min, lockout at the 3rd in 24 h; seal leak: warning only | **PASS** | `PUMPSTN_044311` | 1.1 h |
| S1 | inflow 38 l/s steady | duty at 1.20, assist at 1.50 (10 s stagger), never three pumps | **PASS** | `PUMPSTN_044311` | 0.8 h |
| S2 | 12 + 6 + 6 cycles | duty 1-2-3-1..; in hours mode the lowest-hours pump starts; faulted pump skipped | **PASS** | `PUMPSTN_050258` | 4.1 h |
| S3 | start limit 1/h per pump | 4th station start in the hour withheld until the level is at 2.10 m | **PASS** | `PUMPSTN_044311` | 1.8 h |
| S4 | transmitter 3.0 mA; later frozen at 1.0 m | fault in 10 s / by the high float; 2 h within 0.30..2.40 m | **PASS** | `PUMPSTN_044311` | 4.3 h |
| S5 | storm | storm mode; overflow logged: start / end within 60 s, volume within 20 % of the model | **PASS** | `PUMPSTN_050258` | 2.3 h |
| S6 | 4 h dry weather across midnight | inflow estimate within 10 % or 0.5 l/s; daily totals at midnight | **PASS** | `PUMPSTN_050258` | 4.0 h |
| S7 | rag r = 0.4 on Pump02 after its baseline | capacity warning within 10 of its starts, no anti-ragging | **PASS** | `PUMPSTN_050258` | 4.1 h |
| S8 | mains failure at 1.0 m, back after 20 min | pumps stop; max 1 on the generator after 60 s; staggered restart | **PASS** | `PUMPSTN_050258` | 0.6 h |
| S9 | 03:00 | pump-down to 0.35 +- 0.03 m or stop on current, within 180 s | **PASS** | `PUMPSTN_050258` | 587 s |
| S10 | 7 days (at x600) | VSD flush every 6 h of low-speed running; kWh/m3 0.08..0.14 | **PASS** | `PUMPSTN_050258` | 7.0 d |
| S11 | high float on, transmitter at 1.0 m | float backup starts a pump, contradiction alarm | **PASS** | `PUMPSTN_050258` | 335 s |
| N1 | Station 1's link cut 30 min | same start / stop levels; stale + alarm within 180 s; fresh within 60 s | **PASS** | `PUMPSTN_050258` | 0.5 h |
| N2 | Station 2 forced to 2.20 m | Station 1 holds (start 1.80 m) within 60 s; normal past its own 2.10 m | **PASS** | `PUMPSTN_050258` | 0.2 h |
| N3 | storm at 02:00 on Station 1, one day | Stations 2 and 3 never overflow; each station balances within 5 % | **PASS** | `PUMPSTN_050258` | 24.0 h |

Notes the tests wrote:

- P1: the task says n_min 'about 82 %': that is the speed for Q_min (82.0 %) without the + 2 % margin; the build
  shows 84.0 % (with the margin)
- P2: model: Pump01 clean at 1.30 m 35.2 l/s; with r = 1.0 about 12.5 l/s (< 50 % of baseline 34.7 l/s), current
  stays above 80 % (rag torque)
- P3: alarm list (8 rows, sorted by priority): 'seal' of station 1 pump 1 shown; rows [(1, 0, 4, 1, False, True),
  (1, 1, 8, 2, False, True), (1, 0, 19, 3, False, True), (1, 1, 17, 3, True, True)]
- S2: C uses a held thermal trip as the fault: FaultCode 4 (auto reset pending, not available); the trip counts in
  Pump02's 24 h history (cleanup resets a lockout)
- S5: dry-weather inflow held at 15 l/s (a daytime value): storm + 15 = 60 l/s against about 44 l/s of three pumps,
  so the overflow comes whatever the time of day
- S6: clock set to 22:00 (CLK_SET 79200; PdHour of all stations parked for 0.6 s wall meanwhile)
- S6: the inflow estimate is a 120 s regression: compared with the model's inflow averaged over the same 120 s;
  samples within 130 s of a pump start or stop are not steady and not counted
- S7: baseline: 10 capacity measurements took 10 starts of Pump02
- S7: the capacity ring was cleared at the start (OpCapRst in Off): a ring left with rag values from an earlier run
  would make the warning trivial
- S8: design: the station waits PwrStab 60 s of stable supply after the generator is ready (60 s after the
  failure), so the first generator pump runs about 120 s after the failure
- S9: clock set to 02:58 (CLK_SET 10680; PdHour of all stations parked for 0.6 s wall meanwhile)
- S10: a flush (180 s at 100 %) lasts 0.3 s of wall time at WARP 600: it is counted (NFlush) and its trigger
  checked (FlushAcc), the 180 s are not timed here
- S11: alarm list (8 rows, sorted by priority): 'lt' of station 1 pump 0 shown; rows [(1, 0, 3, 1, False, True),
  (1, 0, 10, 2, True, True)]
- N1: alarm list (8 rows, sorted by priority): 'com' of station 1 pump 0 shown; rows [(1, 0, 12, 2, True, True),
  (1, 2, 15, 3, True, False)]
- N3: clock set to 02:00 (CLK_SET 7200; PdHour of all stations parked for 0.6 s wall meanwhile)
- N3: station 1 did not overflow in this run (VOvf 0.12 m3, 1 events logged): the night inflow plus the storm
  stayed near the three pumps' capacity
- N3: the station's inflow estimate is meter + A dL/dt: it cannot see what leaves over the weir, so the logged
  overflow is added before comparing with the model's inflow
<!-- results:end -->

### History

- `PUMPSTN_044311`, S5: storm mode and the overflow event were right (start and end within 2 s of the model's
  truth), but the volume was logged as not valid: with all pumps at full speed the weir held the level still for
  more than 10 min, the frozen-transmitter check fired, and an overflow during a transmitter fault is logged as
  duration only. Fixed in `PUMPSTN_050258`: the frozen check pauses while the overflow sensor is on.
- `PUMPSTN_044311`, S2 part C (Pump02 held in a thermal trip must be skipped): the duty went 3, 1, 3, 1, 3, 1, so
  Pump02 never took a start; the check failed on one sample at the very start of part C where Pump02 was still
  running. Read from the samples: it was the duty pump just started by part B's last cycle, and the trip
  injected for part C stopped it: the test's hand-over between its parts, not the control skipping wrongly. On
  `PUMPSTN_050258` S2 passed whole (part C: duty 1, 3, 1, 3, 1, 3, Pump02 never running).

- Soak on `PUMPSTN_054721` (2026-12-11, x60, no injections, watched over REST, not a scripted test): about 20
  model hours through the afternoon, midnight and the 03:00 pump-down. No transmitter fault, no overflow, and no
  alarm at all in the last 14 hours (after the picture injections were acknowledged). The pump-downs of Stations
  1 and 2 ended at the snore level (0.35 m), Station 3's on its 180 s at 0.52 m, with inflow arriving from
  upstream. A latched "transmitter frozen" fault left on Station 3 from the picture taking before had to be reset
  by hand first: a latched code 2 keeps the station on its floats until someone resets it, as designed.

## Deviations from the brief

1. **No SFC**: the step-wise parts (anti-ragging cycle, supply restore, pump-down) are ST step chains, because SFC
   needs its own licence in this tool. Steps, transitions and step time are shown on the pages as the brief asks.
2. **Telemetry inside one controller**: a block per station (send on change + 60 s heartbeat, a link switch, age
   and stale at the overview), not MQTT between three controllers; the bench has one virtual controller.
3. **Dry-run detection** compares with the expected current at the present speed (baseline x speed^3), not with
   the baseline: a correction (a healthy pump at n_min draws about 56 % of its full-speed current).
4. **n_min is 84 %** for Station 1 (82 % + the brief's own 2 % margin); the brief's "about 82 %" leaves the
   margin out.
5. **Time-warp up to x600** (the brief: x1..x60), one time base for model and timers, no shortened test timers.
   S10 (7 days) runs at x600, not x60: 7 days at x60 would take 2.8 h of wall time.
6. **Float backup**: its own block that never reads the transmitter, but its pump count goes through the
   station's pump choice and the pump units in the same controller, not a relay circuit outside the PLC. A PLC
   that stops stops the backup too.
7. **Pump alarms have no 2 s delay**: fault, blocked, lockout and dry-run fault raise at once. The transmitter
   fault alarm has its 10 s on the signal check; the frozen and contradiction checks have their own detection
   times (600 s, 2 s) and raise at once after them.
8. **Pumped volume split** between running pumps by nominal capacity x speed, not by the measured baseline.
9. **Trends**: level and flow per station over 80 minutes of wall time; no capacity trend over 30 days (the
   faceplate shows the last ten measurements, the KPI page the mean and the baseline).
10. **Alarm system**: the program's own list (eight rows, priorities, acknowledge, model time of the start), not
    the platform's alarm server: no history, no shelving.
11. **Shared faceplate**: one selection per controller, not per viewer.
12. **Stretch (tariff-aware pumping)**: not built.

## Not tested, not proven

- **Time-warp between the multiples of 10**: the step stays at or below 1 s (x15 read back from the controller:
  2 calls of 0.75 s), but no test ran there: the page buttons and the tests use 1, 5, 10, 20, 60, 120, 600.
- Retention over a stop / warm start or a power cycle: declared (`VAR RETAIN`), not tested in this project (the
  library blocks' retention is proven in `examples/devlib`). A Write and Start puts every other variable back to
  its initial value; the model starts each well at 0.80 m.
- Generator lost while pumps run on it, mains returning during the 60 s stabilisation on the generator, a second
  mains failure during the restart: in the chain, not tested.
- A pump-down that starts while the station is already pumping; the pump-down request lapsing after an hour.
- Transmitter check code 4 (low float against the transmitter); the overflow log with a transmitter fault (the
  flag) other than in the failed S5 run.
- Two browsers on the faceplate at once; the pages on a small screen.
- **Capacity measurement in Stations 2 and 3** scatters. The likely cause (not traced): the inflow is frozen at
  the pump's start, but the station upstream starts and stops its pumps during the 45 s of the measurement. Seen on the KPI page after half a day: Station
  1's three pumps measure 34.9 to 35.2 l/s (nominal 34.7), Station 2's baselines 57.9 to 61.6 (nominal 55.4) with
  one pump's mean at 94 % of its baseline, Station 3's first measurements 52 to 72 (nominal 58.3). A capacity
  warning in a downstream station may therefore come from the upstream station, not from the pump. The capacity test (S7)
  ran on Station 1 only.
- The task cycle at x600 beyond the 30 s measurement (18060 model s); the CPU load of a real controller.
- Real I/O, real drives, a real float circuit, real telemetry: everything ran on the virtual controller with the
  plant model.

## Files

`stations.json`, `gen.py`, `hmi.py`, `hmi_preview.py`, `model.py`, `src/` (hand written `FB_PUMP`, `FB_STATION`,
`FB_FLOATBK`, `FB_TLM`, `FB_WELL`; library `LibMotor`, `LibMotorVsd`, `LibAnalog`, `LibPid`, `LibTotal` copied
from `examples/devlib`; generated `MAIN`; each a `Code.st` and a `Variables.var`), `program.json` (generated),
`tests.py`, `px.py`, `results_table.py`, `results/` (one JSON per test: build, model time, warps, checks, notes,
samples, snapshots of the station at the start and the end), `img/`, `PROMPT.md`. `program.json` holds the
factory default address.
