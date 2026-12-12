# Example prompt: energy management with EV charging, peak limit, spot price and PV surplus

What a user with the public PLCnext Engineer skill installed would type to get this example. Tried with: the skill
as of 2026-12-12, PLCnext Engineer 2026.6, a Virtual PLCnext Control 2000 (x86, firmware 2026.6.1). The example
was built from the full prompt below ("the task" in the README, the tests and the result files); the prompt as
written here has not been re-run from scratch.

## Short

> Build energy management for an office building on PLCnext: a 3 x 250 A connection, a main meter and sub-meters,
> 60 kWp of PV and a car park of 12 chargers of 11 kW. Keep the main fuse safe per phase (dynamic load management
> with fair rotation), keep the clock-hour peak under 120 kW with a shedding ladder, charge cars in the cheapest
> hours from day-ahead spot prices that come from an MQTT bridge (the controller must not reach the internet),
> use the PV surplus, and meter everything. One charger type generated from a JSON file, a plant model with a
> time-warp, operator pages (power flow, car park with one shared charger pop-up, prices, peak), scripted tests.

## Full

> The site: 3 x 250 A, 400 V (about 173 kVA); main meter, sub-meters HVAC, lighting, kitchen, EV, lifts (main minus
> their sum is "unmetered"); 60 kWp PV; 12 chargers of 11 kW (3 x 16 A) in `chargers.json` (id, phase rotation
> L1L2L3 / L2L3L1 / L3L1L2, maximum and failsafe current, class 1 fleet .. 3 surplus or cheap only). Adding a
> charger is one entry plus a regenerate.
>
> - Charger type: states available, waiting, charging, paused, full, fault, comms lost (IEC 61851-1 pilot states);
>   offer 0 or 6..16 A in whole amperes; phases in use learnt from the currents; session energy.
> - Load management every second, per GRID phase: available = 225 A - (main - EV actual), import positive.
>   Distribution: (1) candidates = plugged, enabled, car requesting; (2) pause order: class 3 before 2 before 1,
>   then the most charged minutes in this scarcity episode, then latest arrival first or latest departure first (a
>   selector); (3) water-fill: per phase n[p] = candidates using p, share s = the lowest A[p] / n[p] over the phases
>   in use; (4) a charger whose own cap is below s gets its cap, leaves, A[p] reduced, back to (3); (5) if s >= 6 A
>   the rest get s, rounded down to whole amperes; (6) if s < 6 A pause the first in pause order, back to (3).
>   Rotation every 15 min, minimum run 5 min, minimum pause 2 min. Down at once, up only after 30 s of
>   headroom above 2 A, +2 A per 10 s, a restart at 6 A. Phase imbalance at most 20 A. Main meter lost (5 s without a
>   reading, bad status, out of range): 35 A per phase static, alarm, dynamic again after 30 s. Charger comms lost
>   (10 s): reserve its failsafe current. The fuse budget always wins over every other budget.
> - Peak limit on the clock hour: forecast = (energy so far + 1-min mean x time left) / period; shed a stage above
>   limit - 2 % for 60 s, restore the last one when the forecast with it stays under limit - 5 % for 120 s, nothing in
>   the last 2 min. Ladder: EV class 3 to 0; all EV to 6 A; hot water 2 x 9 kW (min off 5, max off 60 min); heating
>   3 x 15 kW one by one (min off 5, max off 30, min on 10 min); ventilation to 70 % (max off 30 min). Never shed:
>   lifts, emergency lighting, fire, server room, kitchen. Ladder exhausted: alarm.
> - Spot price: 48 hourly prices from a bridge over MQTT, or a built-in test profile (in `site.json`). Cost = spot +
>   margin + network fee + tax. Shiftable loads cheap / normal / expensive by rank in the next 24 h with hysteresis;
>   hot water 60 / 70 / 55 degC; prices missing at 18:00 or not valid: alarm, normal, EV at once.
> - EV scheduler: cars with departure and kWh get the cheapest hours before departure at 11 kW (3.7 kW single-phase)
>   against an hourly EV capacity (limit less the building forecast), in departure order; not feasible: "at risk",
>   charge at once.
> - PV surplus per charger (off / surplus only / blend 6 A + surplus): start at 4.1 kW for 5 min, stop below 3.5 kW
>   for 10 min.
> - Metering in whole Wh: roll-over of a register, refused implausible steps, a meter replacement entered on the
>   page; KPIs per hour / day / month, month's peak and the top three on different days, session log of 200.
> - Plant model (building profile, lifts, PV, cars with 2 s dead time and 3 s lag) and a time-warp up to x120.
> - Tests 1..16 with these pass limits, one result file per test:
>
> | Test | Situation | Pass |
> |---|---|---|
> | 1 | one car, 40 A free | waiting -> charging; offer 16 A within 90 s of the plug-in; one log line after the unplug; session kWh > 0.2 and within 1 % of the integrated current |
> | 2 | three cars, 40 A per phase | 13 A each within 60 s; planned and actual EV current per phase <= 40 A; main <= I_set |
> | 3 | building +30 A per phase, three cars at 13 A | main back at or below I_set + 1 A within 10 s; never above 250 A; at most 2 reversals of the total offer |
> | 4 | 15 A for three cars, 90 min | two at 7 A, one paused; each car charged 60 +- 15 min; no pause under 2 min; energies within 20 % of each other |
> | 5 | priority and strategy | class 1 never paused while class 2 charges; earliest-departure-first and first-come pause different cars |
> | 6 | single-phase cars on rotated chargers | each car's current on its own grid phase; main per phase <= I_set; imbalance <= 20 A; at a 10 A limit one car pauses, alarm |
> | 7 | main meter frozen / bad / out of range | static 35 A and alarm within 8 s of the freeze; dynamic after 30..32 s of good readings, offers up by the slow ramp only; bad status and out of range: static at once |
> | 8 | one charger's comms cut | lost within 13 s; its 6 A reserved on each phase; the others redistributed; main <= I_set + 1 A |
> | 9 | weekday, 12 cars, x60 | never above 250 A; no run above I_set + 1 A longer than 10 s; every feasible departure met: each car the scheduler planned meets its departure, a car it called at risk charges at once and is listed with what it got; at least one car planned |
> | 10 | cheapest hours by hand | 22 kWh: 11.0 kWh at 02:00 and 03:00; 30 kWh: + 8.0 kWh at 04:00, 71.4 c; logged 30.0 +- 0.1 kWh, cost within 0.5 % of the plan, departure met, only planned hours |
> | 11 | departure infeasible | at risk within one 1 s cycle; charging within 90 s |
> | 12 | peak limit 100 kW, +30 kW for 30 min | shed in ladder order, restored in reverse; minimum off / maximum off / minimum on kept; the hour's import <= 100.0 kWh |
> | 13 | interlocks | ladder exhausted: alarm, never-shed loads on; with the fuse tight the restored ladder does not lift the offer above the fuse budget |
> | 14 | PV surplus | session starts 300 +- 2 s after the surplus; cloud: once the surplus is below 3.5 kW current 0 at once, the session ends 598..610 s later; EV grid import <= 2 % of the EV energy; blend holds 6 A |
> | 15 | prices not valid / missing | alarm, normal, car at once within 5 s; plan back when valid; tomorrow missing: no alarm at 17:59, alarm at 18:00 |
> | 16 | counters | register roll-over: one counted, no alarm, booked = model within 0.5 %; a day: sub-meters + unmetered = consumption within 0.5 %; meter swap without replacement: nothing negative, alarm until the replacement is entered |
> - Pages: power flow with moving marks, car park with one shared charger pop-up, prices (48 bars, plan), peak
>   (forecast gauge, ladder tiles).

## What the builder added by hand

- The water-fill per phase (a single-phase car is held only by its own phase), the departure-met latch, the
  PV surplus taken from the signed net export, ventilation inside the building's base load.
- Test stamps and the monitor in the program (`FB_MON`, `T_*`, `CHxx_T*`), so the tests judge latched times.
- The page variables of the shared pop-up (`FSEL`, `P_*`) and the moving flow marks (`FB_FLOW`).
