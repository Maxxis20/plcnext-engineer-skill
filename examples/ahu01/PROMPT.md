# Example prompt: an air handling unit with device modules, step sequences and a plant model

What a user with the public PLCnext Engineer skill installed would type to get this example: a complete air
handling unit on one controller (supply and extract fan on duct pressure, rotary heat recovery, heating coil with
pump, cooling coil, two dampers), device control modules, a start / stop step chain, a protection chain in ladder,
25 alarms, a plant model that closes every loop, five operator pages and the values over MQTT.

Tried with: `plcnext-engineer-skill` as of 2026-12-10, PLCnext Engineer 2026.6, an AXC F 2152 and a Virtual
PLCnext Control 2000. The example was built interactively over several sessions, from a written description of
operation; the prompt as written has not been re-run from scratch.

## Short

```text
Build a generic air handling unit on my PLCnext controller: supply and extract fans on duct pressure, a rotary
heat recovery wheel, a heating coil with a pump, a cooling coil and two dampers. Device modules with Off / Manual /
Auto, a start / stop step chain, freeze protection and latched critical alarms. No I/O: put a plant model in the
controller so it runs on its own. Operator pages with the unit drawn live, then test start, stop, winter, summer,
a fan fault and freeze, and give me the numbers.
```

## Full

```text
Build an air handling unit AHU01 on my PLCnext controller with the PLCnext Engineer skill. Structured Text,
100 ms task, no I/O: a plant model in the controller closes every loop.

Devices, each a function block with Off / Manual / Auto, an interlock that wins over every mode, feedback
supervision with a fault latched until Reset, run hours and starts, bumpless Auto -> Manual: supply and extract
fan, rotor, heating pump (motor module), heating and cooling valve (modulating module), two dampers (open / closed
with end switches).

Unit mode Off / Manual run / Auto; Auto from a daily time window on the controller's clock (local time from a
time zone offset) plus a 1 h extended run button. A critical alarm stops the unit in every mode.

Start / stop as a step chain, each step walking its requirements in order, with a settle time and a supervision
time, the alarm held until Reset: dampers open (both end switches), extract fan running and above 10 Pa, supply
fan the same, both pressures within 20 % of set value (supply 80 Pa, extract 60 Pa), pre-heat when the outdoor
temperature is 9 degC or less (pump running, valve loaded, rotor 100 %, until the supply air is at set value
-2 K), run, fans off, 10 s run-on, dampers shut. A requirement not met in time: alarm and an orderly stop.

Supply air temperature: set value compensated by the extract air. One PI per stage. Heating side: rotor, then
the cooling coil on warm water (option), then the heating coil. Cooling side: rotor as cooling recovery when the
outdoor air is warmer than the extract air, then the cooling coil. A stage is released after the one below has
been at 100 % for 30 s and handed back after 0 % for 30 s; 0.5 K neutral zone. A controller not in control tracks
its actual output, so every take-over is bumpless. Coil return water at least 10 degC at all times.

Protection chain as a ladder sheet: freeze (return water or supply air at 6 degC, or a broken sensor), fire
alarm, emergency stop, pump fault, heat supply pressure and temperature, supply and extract fire temperature
(50 degC). Each cause sets its own latch, Reset works only once the cause is gone. Any latch trips the unit;
freeze or pump latch gives the freeze group (heating valve 100 %, pump on).

Alarms with a class (A latches, B device faults and deviations, C filters and a device not in Auto) and a state
per alarm: normal, active, active acknowledged, gone not acknowledged.

Plant model: fans with a ramp, pressures from speed and dampers, rotor recovery curve, heating coil with pump and
valve, coil return water, cooling coil, a room with a slow lag, extract air. Test inputs: outdoor temperature,
room load, a fast-forward factor for the slow lags, and fault injections for every feedback.

Pages: Overview with the unit drawn and live values, set values in boxes and the stage in control; a click on a
device opens its panel. Sequences (the step chain with every requirement and its state), Devices (mode, command,
feedback, hours, starts), Alarms, Test. Which panel is open is one variable, so every browser shows the same.

Publish the main values over the controller's MQTT client so a dashboard can show them.

Tests by writing and reading over REST, pass / fail with numbers: start in Auto at 0 degC with pre-heat (time
per step, duct pressures reached), stop, settled at -5 degC, summer at +28 degC, supply fan feedback lost, freeze
trip with Reset while the cause is present, valve to Manual and back without a bump, interlock over Manual, a
device in Off, then hand-back from the heating coil to the rotor when it gets warm, and mild weather at +17 degC
with no swing for 30 minutes. Write a README with what was proven and what was not tested.
```

## What the builder added by hand or found out that the prompt alone would not produce

- The numbers came from a long written description of operation (the AHU01 of the EBO skill), not from a chat
  prompt; with the short prompt alone the agent picks its own set values, delays and alarm list.
- Two faults found only later, by porting the same unit to another controller make: the "stage below at 100 %"
  timer kept counting while a higher stage held it, so the heating coil never handed back to the rotor; and the
  rotor stage swung in mild weather until its output became a share of the recovery instead of a speed. The full
  prompt asks for the two tests that show them; it does not tell the agent the fix.
- After the pre-heat the heating controller starts from 25 %, not from the 75 % pre-heat load: the supply air
  overshot by 6 K before that change.
- The chain waits for end switches and feedback instead of fixed delays, a lost fan feedback stops the unit
  after 15 s (the description only alarms after 15 min): builder decisions.
- Tuning for the model (fan PI 0.2 %/Pa 20 s, rotor 4 %/K 90 s, coils 2 %/K 90 s), filter delays shortened.
- Left out: night cooling and heating, the low speed mode, a weekly calendar and the weekly pump exercise (the
  clock has no weekday). Valve and damper feedback faults, the fire temperature limits and the warm-water stage
  were not exercised; the rotor frost limit cannot trigger in the model.
- The MQTT view needs a broker and a small flattening script on the dashboard side (the path of `../dh-ex2`).

## What you need

- PLCnext Engineer on a Windows machine the agent can drive, set up as the skill's README describes.
- An AXC F 2152 or the Virtual PLCnext Control (no I/O modules needed). Licences are yours to decide.
- Python 3 on the machine the agent runs on. For the MQTT part: a broker and a dashboard (FUXA in the example).
