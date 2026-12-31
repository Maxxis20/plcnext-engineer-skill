# DH-ex2 on PLCnext: district heating substation

Example prompt for this result with the public skill: [PROMPT.md](PROMPT.md).

Same example as the Ouman (`ouflex-ba-tool-skill/examples/dh-ex2`) and Schneider
(`ebo-workstation-skill/examples/dh-ex2`) versions: domestic hot water and heating, one control valve and one
pump each, after example connection 2 of Finnish Energy publication K1/2013. Target: AXC F 2152, firmware 2026.0.

`DESCRIPTION.md` is the description of operation as written for the Ouman version, unchanged. Differences here:
pump faults as in the Schneider version (P1 fault alarms only; P2 fault alarms and closes TV2), and no fixed I/O
or Modbus map yet.

**Known fault in this version: a temperature that is no number (NaN) is taken as good, and the outdoor value stays
NaN for good.** The range checks are written as `(TE2B < -45.0) OR (TE2B > 50.0)` (TE2A and TE1 alike); on PLCnext
every comparison with a NaN is FALSE for `<` and `>`, so a NaN is no fault and goes into the filter and the
controllers. Offline (the program with its plant model, outdoor -5 degC; found by reading for this check): ONE call
with the outdoor reading NaN made the filtered outdoor value NaN for good, the heating set value 58 degC (the curve's
end: `<=` with a NaN is TRUE on PLCnext) and TV2 46.8 % instead of 23.6 %. The right form of a range check: the value
is good only when it is inside, `NOT ((TE2B > -45.0) AND (TE2B < 50.0))` is the fault (strict compares are FALSE for
a NaN, so a NaN is outside). Two more of the same kind (found by another build of this example, measured here
offline): **the outdoor filter (900 s) starts from ONE sample**: a first reading 30 K wrong left the heating set value
10.6 K off after 15 min; **one call of a pump P2 trip empties the heating integral**: TV2 22 points off, more than 1
point for 141 s. Repairs in a later version: the range checks as above, the filter from the mean of all values since
the start until its time is over, the trip acting on the valve only after 1 s.

**Known fault in this version: a temperature out of range for one sample switches its controller off.**
`FB_TC1_DHW` and `FB_TC2_HEAT` take the controller's enable away while TE1 or TE2A is outside -20..120 C, and
`FB_PI` without enable sets its integral and output to 0. Offline, the program with its plant model beside the same
program without the wrong sample (steady state: TE1 57.5 C, TV1 39 %; TE2A 44.8 C, TV2 23.6 %; lab runs, no record shipped): TE1 at 150 C for
one call of 0.1 s took TV1 36 points off, more than 1 point off for 62 s, the hot water up to 10 K apart (2 s:
59 s, 11.4 K; 10 s: 35 K); TE2A for one call took TV2 22 points off, 141 s, the heating flow 4.5 K apart (2 s:
139 s; 10 s: 131 s, 5.6 K). The repair, in a later version: a sensor out of range is replaced by its last good value
at once and the controller goes on; the fault and the safe state come after a delay, and a controller let go
again after a fault waits for three good values and begins from the middle one of them (the device library's start;
here, by reading: `FB_PI` begins from an integral of 0, so a wrong value in the first call costs one call of P part,
not an integral; the switching-off above is the fault).

| File | What |
|---|---|
| `dhtest.py` | on the controller over REST: the rows of "Checked and not checked" (normal state, trips, outdoor step) |
| `lagcheck.py` | offline: the filter in 32 bit at 1 ms and 100 ms (see "Checked and not checked") |
| `src/FB_LAG1`, `FB_DELAY`, `FB_PI` | first-order filter (memory in LREAL), on-delay in seconds, PI controller (gain = 100 / proportional band, anti wind-up, dead band) |
| `src/FB_OUTDOOR`, `FB_TC1_DHW`, `FB_TC2_HEAT` | the three control modules of the description |
| `src/FB_DH_PLANT` | plant model (same formulas as the Schneider `DH-ex2-SIM`) |
| `src/DH_EX2` | the program: set values, measurements, plant model while `SIM` = TRUE, common alarm |
| `program.json` | POU list, task `Cyclic100` (100 ms) with instance `DH`, connection target |

Build the project file and load it:

```bash
P=../../scripts/pxe.sh
$P build . && $P open DH_EX2.plcnx2 && $P write   # -> DH_EX2.plcnx2, 0 errors, written and running
$P read DH.TE1 DH.TV1 && $P hmi page.png
```

## Operator page

`hmi.py` describes the page; `pxproj.py` writes it into the project as eHMI page `Home` (start page). Pump and control
valve are drawn by `pxhmi.py`: centred on their pipes, pump green when running and red when stopped or tripped,
valve coloured by its position. Served by the controller at
`https://192.168.1.10/ehmi/hmiapp.html`. `program.json` switches the HMI login off and the REST interface on
(`hmi_server`): fine on the bench, not for a plant.

![Normal operation](hmi-normal.png)
![P2 tripped: pump red, alarm, TV2 closed, TE2A falling](hmi-pump-fault.png)

The same task in three languages (a later run: the agent wrote the controller in Structured Text, function block
diagram and ladder, each with its own plant, and ran the trip, tapping and outdoor tests on all three; the settled
values agreed within 0.01). Only the Structured Text version is in this folder.

![Structured Text, function block diagram and ladder side by side](hmi-three-languages.png)

## Checked and not checked

Checked on 2026-11-22: Engineer 2026.6, real AXC F 2152 with firmware 2025.6.0, no I/O modules, `SIM` = TRUE.

- The generated project opens with 0 errors and 0 warnings and is written to the controller; RUN.
- Normal state, outdoor -5 degC, tapping 6 l/min: TE1 57.5 at set value 58.0 with TV1 39 %; TE2A 44.75 at curve
  set value 45.25 with TV2 23 %; both pumps on, no alarm. Both loops rest at the edge of the 0.5 degC dead band.
- Operator page in a browser shows live values; its buttons write to the controller.
- P2 trip from the page: P2 stops, P2 fault and common alarm on, TV2 goes to 0 %, TE2A falls. Reset: recovers.
- P1 trip: P1 stops, P1 fault and common alarm on, TV1 keeps controlling (39 %, TE1 57.5).
- Outdoor step -5 to -15 degC: measured value follows at once, filtered value moves slowly (900 s filter), heating
  set value starts to rise.

Checked on 2026-12-26, offline only (`lagcheck.py`, the block alone in the pump station's ST runner with every REAL
operation rounded to 32 bit): `FB_LAG1` keeps its memory in an LREAL. In a REAL the step `(X - Y) * TS / TAU`
falls below half a unit of the last place of `Y` before `Y` reaches `X`: with `TOUT_FILT_T` 900 s the filter stopped
0.0043 K short at the **100 ms** cycle of this program (25 -> 15.5 degC over 5 h), 0.043 K at 10 ms, 0.86 K at 1 ms.
L1 (1 ms, 16.3 -> 15.5 degC: moves 0.052 K in 60 s) and L2 (100 ms, within 0.001 K after 5 h) fail on the REAL
block. The integral of `FB_PI` and the sum of `FB_DELAY` are LREAL as well: in a REAL, the integral at `TI` 3600 s
(`PB` 40, near 60 %) stands still for errors below 0.028 K at 100 ms, 0.28 K at 10 ms, 2.8 K at 1 ms (L3: 1 ms,
0.5 K, rises 0.021 % in 60 s; the REAL one not at all), and the 3600 s delay `SUM_DLY` ends at 3598.9 s at 100 ms,
3671.5 s at 1 ms (L4: 3600.000 s). Built and run on the controller in `DH_EX2_072901` (below); L1..L4 ran
offline only.

Checked again on 2026-12-27 after the `FB_PI` repair below, with `dhtest.py`, on a virtual PLCnext (VPLC2000X86 2026.0,
the same sources on that base: build `DH_EX2_072901`, sources `6f18e31f1841` as the controller reports them in
`DH.SRCID`; since then the sources changed in comments only, now `844d29aa4636`), `SIM` = TRUE: normal state TE1 57.50 at 58.0 with TV1 39.0 %, TE2A 44.75 at 45.25 with
TV2 24.4 %, both pumps on, no alarm; P2 trip: P2 status fault, common alarm, TV2 0 %, TE2A 44.7 -> 28.8 in 30 s;
cleared: P2 runs, no alarm, TE2A back within 1 K of its set value; P1 trip: fault and alarm, TV1 keeps controlling
(39.0 %, TE1 57.50); cleared: no alarm; outdoor -5 -> -15: TE2B at once, TE2B_F -5.0 -> -5.6 in 60 s, HEAT_SP rises.
Results: `results/P12/dhtest.json`. Not run again on the AXC F 2152.

Repaired on 2026-12-26: `FB_PI` set its integral to "limit - P" whenever the output reached 0 or 100 %.
One bad sample of the measurement took that into the integral: from 40 % at an error of 0, one sample 60 K off left
the output at 100 % (or 0 %) where the plain law gives 40, until TI had worked it back. Now conditional integration:
the integral stands still while the output is at the limit the P part pushes towards, only the output is limited.
`../devlib/picheck.py` runs the block side by side with the plain law (written apart, in Python): into control from
40 % at an error of +45, -45 and 0 K, then one sample 60 K off either way: the old block was up to 24.9 .. 75.2 % (lab run, no record shipped)
off, the new one agrees to 0.00 in every call.

Not checked: sensor faults, temperature limit alarms, summer stop, the end state after a long outdoor step.
`TS` (0.1 s) must match the task interval by hand; since 2026-12-26 it is neither a page nor an OPC UA variable (before
it was both: a client could freeze or speed up every filter, delay and integral). Writes inside a call: no block
has an in-out, no value is checked in place and read again, MAIN hands every value over by copy (VAR_INPUT). Three-point curve holds its end values outside
-20...+20 degC outdoor (a choice; the description leaves it open). The last label fixes in `hmi.py` are built but
not yet written to the controller.

## Over MQTT, into FUXA

Sixteen of the program's variables are also flagged `{ OutputPort, PROFICLOUD }` (`src/DH_EX2/Variables.var`). With
the controller's MQTT client pointed at a broker (`scripts/plc-mqtt.sh 192.168.1.251 plcnext/dh axcf2152-dh`) they
go out once a second; `fuxa_view.py` makes a FUXA view of them and `pxe.sh fuxa DH-ex2.fuxa.json` shows it.
Read only: the firmware client cannot subscribe.

![The same values in FUXA, over MQTT](fuxa-mqtt.png)
