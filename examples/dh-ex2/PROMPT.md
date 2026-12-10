# Example prompt: a district heating substation (heating and domestic hot water)

What a user with the public PLCnext Engineer skill installed would type to get this example: a district heating
substation after a published example connection (domestic hot water and heating, one control valve and one pump
each), from a description of operation, with a plant model, an operator page and the values over MQTT.

Tried with: `plcnext-engineer-skill` as of 2026-12-10, PLCnext Engineer 2026.6, an AXC F 2152. The example was
built interactively over several sessions, from the description of operation in `DESCRIPTION.md`; the prompt as
written has not been re-run from scratch.

## Short

```text
Here is a description of operation for a small district heating substation (DESCRIPTION.md): domestic hot water
and heating, one valve and one pump each. Build it on my PLCnext controller with a plant model so it runs
without I/O, and an operator page with the pipes, pumps and valves live. Test normal operation, a pump trip and
an outdoor temperature step.
```

## Full

```text
Build the district heating substation of DESCRIPTION.md on my PLCnext controller with the PLCnext Engineer
skill. Structured Text, 100 ms task. No I/O yet: a plant model runs while SIM is on.

- One function block per control module of the description: outdoor temperature (range check, fallback value,
  slow filter of 900 s), domestic hot water TC1, heating TC2 with the heating curve; plus a first-order filter,
  an on-delay and a PI controller (gain from a proportional band, anti wind-up, dead band) as small blocks.
- TC1: hot water TE1 at 58 degC with TV1, pump P1. TC2: heating supply TE2A on a three-point heating curve over
  the filtered outdoor temperature with TV2, pump P2. Valve closes on a sensor fault.
- Pump faults: P1 fault only alarms, P2 fault alarms and closes TV2. One common alarm.
- Plant model: heat exchangers, valve and pump effect, tapping flow (l/min) and outdoor temperature as test
  inputs.
- An operator page served by the controller: the hot water and heating circuits with pumps and valves drawn on
  their pipes, pump green running / red stopped or tripped, valve coloured by position, set values and
  measured values, trip and reset buttons for the tests.
- Publish the main values over the controller's MQTT client so I can show them in FUXA too.

Tests: normal state at -5 degC outdoor with 6 l/min tapping (both loops at set value, no alarm), P2 trip from the
page (alarm, TV2 closes, supply falls, reset recovers), P1 trip, outdoor step -5 to -15 degC. Tell me what was
checked and what was not.
```

## What the builder added by hand or found out that the prompt alone would not produce

- The description of operation was written beforehand for another controller make; the example follows it, with
  the pump fault handling of a second port of the same example.
- Choices the description leaves open: the curve holds its end values outside -20..+20 degC outdoor; the PI
  sample time must match the task interval by hand.
- A later run wrote the same controller three times, in Structured Text, function block diagram and ladder, each
  with its own plant, and compared the settled values; only the Structured Text version is kept. Ask for it if
  you want the comparison.
- The MQTT client of the firmware only publishes; the dashboard side needed a small script to flatten the message
  into one topic per value.
- Not checked: sensor faults, temperature limit alarms, summer stop, the end state after a long outdoor step. No
  fixed I/O or Modbus map yet.

## What you need

- PLCnext Engineer on a Windows machine the agent can drive, and an AXC F 2152 (no I/O modules needed) or the
  virtual controller.
- The description of operation (`DESCRIPTION.md` here). Python 3 on the machine the agent runs on.
- For the MQTT part: a broker and FUXA.
