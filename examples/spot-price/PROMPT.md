# Example prompt: electricity spot price in a controller program

What a user with the public PLCnext Engineer skill installed would type to get this example: a small bridge on
another machine fetches day-ahead electricity prices and publishes them over MQTT; the controller subscribes, runs
a simulated storage tank heater in the cheapest hours and shows the prices on a page where the operator picks the
bidding area, hourly or 15 minute prices, and c/kWh or EUR/MWh.

Tried with: `plcnext-engineer-skill` as of 2026-12-10, PLCnext Engineer 2026.6, an AXC F 2152, a Mosquitto
broker. The example was built interactively over several sessions (a Modbus TCP version first, kept in
`modbus/`); the prompt as written has not been re-run from scratch.

## Short

```text
Run a storage tank heater on my PLCnext controller by the electricity spot price: heat in the cheapest hours,
never above a price limit, always when the price is negative. The controller has no internet, so put a small
bridge on another machine that fetches the Nordic day-ahead prices and hands them over by MQTT. Show the prices
as bars on a page, and let me pick the area, hourly or 15 minute prices and the unit.
```

## Full

```text
Build a spot price controlled load on my PLCnext controller with the PLCnext Engineer skill.

Bridge (Python, standard library only, on a machine that reaches the internet): fetch day-ahead prices for the
Nordic and Baltic bidding areas from a free public price API, once at start and after tomorrow's prices are
published in the afternoon, retrying until they are there. Publish to an MQTT broker, retained, every 10 s, per
area: hourly and 15 minute prices as one flat JSON each (p0 = the running slot, then the upcoming ones), a valid
flag and a beat counter. Optional VAT and margin per area for one "with VAT and margin" value. A fake source with
a price file and a settable clock for tests. Write down every topic in a contract file.

Controller: subscribe from the program (the firmware's MQTT client only publishes). Broker at <broker address>,
plain TCP, no login. Read a message over several cycles and take it over in one step when complete. Price usable
= connected, a complete message, valid, the beat moved within 60 s; otherwise the heater runs on its thermostat
alone and an alarm comes after 10 s.

Control: mode "cheapest consecutive hours" (1..12 h, default 5; with 15 minute prices any quarter can start the
block), frozen once chosen and planned again only when it has run, its length changed, more prices arrived before
it started, the clock jumped, or on a button; mode "cheapest N hours of the day" by rank. Never above a price
limit, always at or below a low limit with a boost set value (negative prices); tank below its minimum heats
whatever the price. The load is a simulated tank.

Page: price now, upcoming prices as bars (36 hours or 96 quarters), the planned block, the settings, area, hourly
or 15 minute, c/kWh or EUR/MWh (display only, inside everything in c/kWh).

Tests with the fake source: plan with tomorrow known and missing, plan kept across the hour, inside the block,
negative price, price above the limit, 15 minute prices, area change to a served and an unserved area, source
dead, bridge stopped, broker stopped. Screenshots of the page in each case.
```

## What the builder added by hand or found out that the prompt alone would not produce

- The first version used the firmware's Modbus TCP client (no protocol code, but hourly prices only, 24 hours,
  area fixed in the project, 32 registers per server). The MQTT version followed and brought 15 minute prices
  and the area on the page; its receive blocks came from `../mqtt-subscribe`.
- Freezing the chosen block: a search repeated over a moving window can push the start ahead for ever. The full
  prompt asks for it; a short prompt will not.
- ST and page details found on the way: an initial value goes before the flags; one variable per line in the
  declarations (a second one on the same line is dropped silently); a page button's step for a REAL must be a
  whole number; a BOOL over REST takes `true` / `false` in small letters.
- The price source's terms (free, one request a minute per address, check before commercial use) and its
  fallback for one area are in the bridge's README.
- Not tested: a whole day in real time (the tests moved the bridge's clock), the clock change in spring and
  autumn, a broker with login or TLS.

## What you need

- An AXC F 2152 (firmware 2026.0 or newer), an MQTT broker reachable from it on plain TCP without login
  (Mosquitto in the example), and a machine with internet access for the bridge (Python 3.9 or newer).
- PLCnext Engineer on a Windows machine the agent can drive. Python 3 on the machine the agent runs on.
