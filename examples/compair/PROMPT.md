# Example prompt: compressed air station, three compressors under one master, dryers, leak and energy monitoring

What a user with the public PLCnext Engineer skill installed would type to get this example. Tried with: the skill
as of 2026-12-11, PLCnext Engineer 2026.6, a Virtual PLCnext Control 2000 (x86, firmware 2026.6.1). The example
was built from the full prompt below (the README, the tests and the result files call it "the task"), on top of
the device library of `examples/devlib`; the prompt as written here has not been re-run from scratch.

## Short

> Build a compressed air station for PLCnext: three screw compressors (two fixed speed load / unload, one variable
> speed) under one master control that holds the station pressure in one narrow band, the variable speed machine
> trimming and the combination chosen from the demand. Add duty / standby dryers, filters, three halls with zone
> valves, leak measurement outside production, a hall-by-hall leak test and energy figures. Make the compressor
> one type, generated from a JSON file, with a plant model and a time-warp so I can test days in minutes. Pages:
> a station overview, a pressure band graphic, leak and energy pages, one compressor faceplate for all machines.
> Use my device library blocks for the dryers, valves, measurements and the pressure controller.

## Full

> A compressed air station: C1..C3 -> wet receiver 3 m3 -> dryers D1 / D2 (duty / standby, 400 l/s each, a filter
> before and after) -> dry receiver 5 m3 -> flow meter FT01 -> station pressure PT01 -> main 4 m3 with far-end
> pressure PT02 -> zone valves into Hall A (2.0 m3), B (1.5 m3), C (paint, 1.0 m3, needs dry air), each with a
> pressure transmitter after its valve. Pressures gauge in kPa, flows free air delivery in l/s. Machines in
> `compressors.json` (adding one is one entry plus a regenerate; `compressors-4.json` adds C4, C1's twin), station
> numbers in `station.json`, halls in `halls.json`. Reuse the device library (`LibMotor`, `LibValve`, `LibAnalog`,
> `LibPid`, `LibTotal`) unchanged.
>
> - Compressor, one type for all: C1 fixed, 85 l/s, 33 kW loaded, 9 kW unloaded; C2 fixed, 165 l/s, 60 / 17 kW; C3
>   variable speed 25..100 % = 32.5..130 l/s, 15.5..50 kW, stops instead of unloading. Star-delta 10 s, minimum
>   loaded and unloaded 20 s, minimum run 5 min, minimum stop 2 min, at most 6 starts an hour (C3: 10), run-on 4
>   min unloaded, 15 min while the start budget is nearly spent. Fault latched until an operator reset; outlet
>   temperature warning 100, alarm 105 degC; service countdown; hours, starts, kWh and unloaded kWh; alarms for
>   a refused start and more than 40 load cycles an hour. Modes auto / local / out of service.
> - Master: one common band at PT01, 650 kPa +-20. A PI on PT01 drives C3's speed (Kp 1.5 %/kPa, Ti 20 s), C1 / C2
>   are base load. Demand = loaded delivery + 1.3 x C3's speed, filtered 10 s; choose the combination with the
>   lowest fixed base that holds it, generate the selection table from the data, and warn when a step between
>   bases is larger than the trim span (control gap). Up after 20 s above the row's top less 5 l/s, down after
>   120 s below the next lower row's top less about 10; for these machines: up at 125 / 210 / 290, down at 120 /
>   203 / 285 l/s. Make-before-break, anticipation on the pressure slope (15 s
>   ahead), C3 stop / start at low demand, rotation of equal machines by loaded hours (gap 50 h, at most once a
>   day), substitution of a machine that drops out at once.
> - Set-back to 580 kPa outside Mon-Fri 06:00-22:00 or a production input, ramped 2 kPa/min, up 40 min before the
>   shift; in production a remote set value that walks so PT02 stays >= 600 kPa (limits 620..690). Power return:
>   wait 10 s, one start every 15 s, C3 first. Alarms for low and high pressure, all compressors unavailable, a
>   production interlock output (PT01 < 550 for 5 s in production), PT02 bad; three priorities, each with an
>   operator action.
> - Dryers: target dew point +3 degC; above +7 for 10 min or a duty fault -> start the standby, run both 5 min,
>   then swap; alarm above +10 for 5 min. Hall C closes its zone valve on a dew point alarm when enabled, reopened
>   by the operator only. A manual dryer bypass with confirmation, only while no dryer is available. Filter dp
>   warning 35, alarm 60 kPa with a yearly cost note; drain alarms.
> - Leaks and energy: leak rate outside production when FT01 is steady, normalised to 650 kPa, weekly values for a
>   year with an alarm on a rise over the 4-week median. A hall leak test on Saturday 10:00, one hall at a time,
>   from the pressure decay behind the closed zone valve, aborted on production. Specific power now and per day
>   (target 7.0 kW per m3/min), unloaded waste, cost at 0.15 EUR/kWh, heat recovery estimate.
> - Plant model: compressor packages, the two air volumes, main pipe drop, treatment drop with filter fouling, dryer
>   dew point, a weekday demand profile split over the halls with noise and blow-gun pulses, leaks that scale with
>   absolute pressure, fault injection, and a time-warp for the model and every timer together. Beside it a
>   second plant under a plain pressure-band cascade, on the same demand, for the energy comparison.
>   Optional: the unloaded power falling over the blow-down, weekly dryer rotation, a drain pulse watch.
> - Pages: station overview (drawn compressors, flow marks only from loaded machines, dew point, kW, l/s, specific
>   power), pressure band graphic with the switching points and a demand / supply chart for today, dryer and
>   filter page, leak page, energy card against the cascade, alarm list, one compressor faceplate for all machines.
> - Tests as a script, one result file per test with pass / fail: one compressor's start / load / run-on, minimum
>   times, the start limit, a fault, the speed ramp; then for the station a demand ramp, steps at each table
>   boundary, each combination held, cycling near a boundary, a machine fault, rotation with four machines,
>   set-back and remote set value, all faulted and a power failure, a dryer fault, hall isolation and bypass,
>   filter cost, a week of leak measurement, the hall leak test, and one day against the cascade. Pass limits: a
>   ramp 50 -> 350 -> 50 l/s over 60 min in the band >= 98 % of the time and never below 615 kPa; steps of +-80
>   l/s at each boundary at most 35 kPa off and back in the band within 60 s; demand 100 <-> 140 l/s every 90 s
>   for an hour: C1 at most 6 starts, idling rather than stopping; 20 min each at 20 / 80 / 170 / 250 / 340 l/s
>   gives C3 alone, C3 alone, C1 + C3, C2 + C3, all three; set-back reaches 580 at 2 kPa/min and 650 +-5 at
>   06:00, PT02 bad -> 650; C2 fault at 200 l/s: C1 at once, never below
>   600 kPa, in the band within 90 s; all faulted: alarm at once, interlock within 5 s of PT01 < 550; a 60 s power
>   failure: C3 first, starts >= 15 s apart, in the band within 3 min; duty dryer fault at 250 l/s: standby
>   started within 5 s, dew point peak <= +10 degC and <= +5 within 15 min; drift on the duty: changeover after
>   10 min; filter dp 40 kPa: warning, cost within 2 % of the formula; a week of leaks within +-10 % of the
>   model's 35 l/s, +10 l/s in Hall B raises the alarm the week after; hall test A 12, B 18, C 5 l/s within +-15 %
>   or +-2 l/s, aborted on production with the valve open within 5 s; one production day: the master's specific
>   power at least 3 % below the cascade's.

## What the builder added by hand that the prompt alone did not produce

- **Step chains in ST** (compressor, dryer changeover, power return, hall leak test) with step, step time and the
  transition waited for: SFC needs its own licence in this tool. The skill says so; the prompt does not.
- **The time-warp by sub-stepping**: a `FOR` loop around every block call, at most 0.5 s of model time per call,
  one model clock, no block reading a clock.
- **The storage term in the demand** (minus the receivers' volume x pressure slope): without it the demand read
  too high while the receivers refilled and one machine too many was added. The leak rate subtracts it too.
- **Down points clamped to each row's own range** (200 and 284 l/s instead of about 203 and 285), an up only with
  C3 near full speed, no decision in the first 60 s after a change, timers that count down instead of resetting:
  a full day showed C1 and C2 swapping every 10..20 min on the evening demand.
- **Decisions where the prompt is silent**: a refused start stays pending and starts by itself when the hour
  frees a start; the minimum stop still holds after a power failure; the demand filter is held over an outage;
  the dryer's mains loss is an interlock, not a fault; the station dew point is the mean over the open paths.
- **Event outputs** (run-on, interlock, changeover, abort times, band statistics) so tests at a high warp read
  what happened instead of catching it by polling.
- **The binding scheme** (`C<id>_`, `C<id>W_`, `M_`, ... for every pin, wired inputs assigned every call), the
  alarm list as the program's own, the shared faceplate through copies of the selected machine and its weakness
  (one selection per controller), and an offline page preview to check the pages before a build.
