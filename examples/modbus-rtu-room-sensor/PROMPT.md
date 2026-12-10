# Example prompt: a Modbus RTU room sensor with an operator page shaped like the sensor

What a user with the public PLCnext Engineer skill installed would type to get this example: a Modbus RTU room
sensor (temperature, humidity, CO2, VOC, set values, fan speed) read and written through the serial module,
in Structured Text, with an operator page drawn like the sensor's own display, in a light and a dark look.

Tried with: `plcnext-engineer-skill` as of 2026-12-10, PLCnext Engineer 2026.6, an AXC F 2152 with an AXL F RS
UNI 1H and a real room sensor. The example was built interactively over several sessions, with the sensor on the
desk; the prompt as written has not been re-run from scratch.

## Short

```text
I have a Modbus RTU room sensor on the RS-485 module of my PLCnext controller (address 1, 19200 baud, no parity).
Read its temperature, humidity and CO2 once a second, let me change its temperature set value and fan speed from
a web page on the controller, and make the page look like the sensor. Here is its register list.
```

## Full

```text
Read and write a Modbus RTU room sensor from my PLCnext controller with the PLCnext Engineer skill. Controller
AXC F 2152 with an AXL F RS UNI 1H in Modbus/RTU mode, sensor at address 1, 19200 baud, no parity. Register list
attached (input registers: temperature, humidity, CO2 as floats, VOC; holding registers: temperature and humidity
set values, fan speed, CO2 limits; coils: occupancy and others).

- One request at a time through the module, in Structured Text: poll all values in turn, about once a second.
  A pending write goes first: temperature set value (FC 16), fan speed (FC 16), occupancy (FC 05).
- A value changed on the sensor's own screen comes in with the next poll; a value changed on the page is sent
  once; the last change wins.
- Float conversion both ways as small function blocks. Count good answers, timeouts and errors; a lamp for the
  link.
- Calculate the dew point from temperature and humidity (Magnus) if the sensor does not give it.
- Operator page served by the controller, shaped like the sensor's display: temperature large, humidity, CO2
  with its yellow and red limits, VOC, dew point, set value with + / - buttons in 0.5 degC, fan speed Off / Low /
  Med / High / Auto, occupancy. A light and a dark look switched from the page.

Prove it: all values read without errors for a while, a set value and a fan speed written from the page and
read back from the sensor, a value changed on the sensor seen on the page.
```

## What the builder added by hand or found out that the prompt alone would not produce

- The sensor's register list did not match the device. Found on the desk, not from the documents: wire address =
  printed number - 1; floats low word first; fan speed a whole number, high word first, 1..5; the printed dew
  point registers only repeat humidity and CO2, so the dew point is calculated. Expect your own sensor to need
  the same kind of probing; `../rs-uni-modbus` is the probe made for it.
- The occupancy coil takes a write without complaint but reads back off: not understood, left as it is.
- The page cannot colour a text by a variable, so every text exists once per look and is shown by a variable;
  buttons step whole numbers (set value x 10), the program does the rest. Both are page limits the skill knows.
- The base project with the serial module set to Modbus/RTU, the baud rate and the parity was made once by hand
  in Engineer and stripped into a base for the generator.

## What you need

- An AXC F 2152 (firmware 2026.0 or newer) with an AXL F RS UNI 1H serial module, and a Modbus RTU room sensor
  with its register list; RS-485 wiring and termination.
- PLCnext Engineer on a Windows machine the agent can drive, set up as the skill's README describes.
- Python 3 on the machine the agent runs on.
