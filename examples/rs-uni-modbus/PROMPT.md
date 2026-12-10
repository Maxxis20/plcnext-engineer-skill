# Example prompt: a Modbus RTU probe

What a user with the public PLCnext Engineer skill installed would type to get this example: a probe for bringing
an unknown Modbus RTU device to life through the serial module, with a page where address, function and start
register are chosen with buttons, the registers shown raw and as floats in both word orders, and counters for
good, missing, damaged and refused answers.

Tried with: `plcnext-engineer-skill` as of 2026-12-10, PLCnext Engineer 2026.6, an AXC F 2152 with an AXL F RS
UNI 1H. The example was built interactively over several sessions, with a real device on the line; the prompt as
written has not been re-run from scratch.

## Short

```text
I have a Modbus RTU device on the RS-485 module of my PLCnext controller and I am not sure its register list is
right. Build me a probe page on the controller where I choose the slave address, the function and the start
register, and see the raw registers, the floats in both word orders, and how many answers were good or bad.
```

## Full

```text
Build a Modbus RTU probe on my PLCnext controller with the PLCnext Engineer skill. AXC F 2152 with an AXL F RS
UNI 1H in Modbus/RTU mode, the line's baud rate and parity set in the module (tell me where).

- The program sends one request at a time through the module's process data, about once a second: read six
  registers from the chosen device address, function 3 (holding) or 4 (input), start address.
- A page served by the controller: buttons for address, function and start address; the six registers raw;
  each pair as a REAL both high word first and low word first.
- Counters: good answers, no answer (timeout), damaged answers (CRC or length), exceptions with the last
  exception code. A lamp for "answers".

Prove it against the device: a register whose value I know shows right, a wrong address counts timeouts, an
unsupported register gives an exception with its code.
```

## What the builder added by hand or found out that the prompt alone would not produce

- The README of this example is short: the probe was a tool on the way to `../modbus-rtu-room-sensor`. What the
  counters mean and how to read them is in the skill's Modbus RTU reference, not in this folder.
- The base project with the serial module set to Modbus/RTU, the baud rate and the parity was made once by hand
  in Engineer and stripped into a base for the generator.
- What the probe found on the room sensor (address offset by one, word orders differing per value, registers that
  only repeat others) is in the room sensor example; a probe is how you find those out on your own device.

## What you need

- An AXC F 2152 (firmware 2026.0 or newer) with an AXL F RS UNI 1H, a Modbus RTU device and its register list,
  RS-485 wiring and termination.
- PLCnext Engineer on a Windows machine the agent can drive. Python 3 on the machine the agent runs on.
