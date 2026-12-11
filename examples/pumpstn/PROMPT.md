# Example prompt: wastewater pumping stations, three pumps each, three stations in a chain

What a user with the public PLCnext Engineer skill installed would type to get this example. Tried with: the skill
as of 2026-12-11, PLCnext Engineer 2026.6, a Virtual PLCnext Control 2000 (x86, firmware 2026.6.1). The example
was built from a written task in one session, on top of the device library of `examples/devlib`; the prompt as
written here has not been re-run from scratch.

## Short

> Build a sewage pumping station for PLCnext: a wet well with three submersible pumps, two on variable speed
> drives and one fixed speed, duty / assist on the level with alternation, anti-ragging, thermal and dry-run
> protection, a float backup and an overflow log. Make the station one type and put three of them in a chain
> (each pumps into the next one's well), generated from a JSON file, with a plant model and a time-warp so I can
> test days in minutes. Pages: a network overview, a station picture, one pump faceplate for all pumps. Use my
> device library blocks for the drives, the level transmitter and the level controller.

## Full

> Three wastewater pumping stations in a chain: Station 1 pumps into Station 2's wet well, 2 into 3, 3 to the
> treatment plant. Every number per station in `stations.json` (well area, inflow, rising main, pump curve,
> generator size); adding a station must be one entry plus a regenerate. Reuse the device library
> (`LibMotorVsd`, `LibMotor`, `LibAnalog`, `LibPid`, `LibTotal`) unchanged.
>
> - Pump unit, one type for all nine pumps: modes Off / Man / Auto, thermal trip with an auto reset after 15 min
>   and a lockout at the third trip in 24 h, seal leak as a warning, dry-run stop on low current or the low float
>   with a retry after 10 min and a fault at the third, at most 10 starts per hour, 120 s minimum run, 180 s
>   minimum rest (but start anyway when the well is at the high-level alarm). Anti-ragging: a blockage is low flow
>   at full speed with high current; stop, rest 15 s, reverse 10 s at 30 %, 60 s at 100 %; three cycles in 30
>   min, then "blocked". Run hours, starts, m3, kWh, and the capacity measured at every single-pump start against
>   a baseline of the first ten, warning at 15 %, alarm at 25 % below.
> - Station: levels from the floor: stop 0.60, duty 1.20, assist 1.50 (once the duty has run 60 s at full
>   speed), second assist 1.80, high alarm 2.10, high float 2.30, weir 2.70. VSDs run 100 % for 60 s after a
>   start, then a PI on the level (0.90 m) down to a minimum speed computed from the self-cleansing velocity in
>   the main (0.7 m/s) plus 2 %. Flush at 100 % after 6 h of slow running, a daily pump-down at 03:00 to the snore
>   level. Duty rotates on every start, or to the pump with the fewest hours.
> - Level transmitter 4..20 mA with fault detection (signal, frozen, against the floats); on a fault a float
>   backup that never reads the transmitter runs the pumps. Storm mode, an overflow log with start, end, duration
>   and volume from the weir formula, mains failure with a staggered restart on the generator, inflow and
>   specific energy, daily totals at midnight. Alarms in three priorities, each with an operator action.
> - Telemetry from each station to an overview (send on change plus a heartbeat, stale after 180 s); a station
>   holds back while the next one is in high-level alarm, until its own high level.
> - Plant model per station (affinity laws, system curve, weir, inflow by the hour, storm, fault injection) and
>   a time-warp that speeds up the model and every timer together.
> - Pages: network overview with three station tiles, a station picture (well in section, floats, pumps coloured
>   by state, flow marks only where there is flow), one pump faceplate shared by all pumps, KPI, trends, alarm
>   list. Show me three styles of the station picture side by side first.
> - Tests as a script, one result file per test with pass / fail: one pump cycling, a rag, thermal trips,
>   duty / assist at high inflow, alternation, the start limit, transmitter faults, storm with overflow,
>   inflow estimate, capacity loss, mains failure, the pump-down, a week of running, the float backup, and for the
>   chain a link loss, the downstream hold and a storm through all three stations.

## What the builder added by hand that the prompt alone did not produce

- **Step chains in ST** (anti-ragging, supply restore, pump-down) with step, step time and the transition waited
  for: SFC needs its own licence in this tool. The skill says so; the prompt does not.
- **The time-warp by sub-stepping**: a `FOR` loop around every block call, `TS` = model seconds per call (1 s at
  x600), one model clock, no block reading a clock. The prompt asks for "a time-warp"; the cut came from the
  design.
- **The dry-run check against the expected current at the present speed** (baseline x speed^3), a correction of
  the task's "50 % of baseline": at the minimum speed a healthy pump draws about 56 % of its full-speed current.
- **n_min with the margin** (84 % for Station 1, not the task's "about 82 %"), computed in the block from the main
  and the pump curve.
- **Decisions where the task was silent**: storm ends below the assist start; a fourth transmitter check (low
  float against the transmitter); the frozen check paused while the weir holds the level (found by the storm
  test); a pump-down request lapses after an hour; the lead does not move on a pump-down; any VSD start puts the
  shared speed back to 100 % for 60 s; pumped volume split by nominal capacity; priorities of storm and dry-run
  fault.
- **Telemetry as a block inside the one controller** with a link switch (one virtual controller on the bench),
  instead of MQTT between controllers.
- **Event outputs** (level and pump at the last duty / assist start, level at the last stop, end of the last
  pump-down, overflow log, counters) so tests at x600 read what happened instead of catching it by polling.
- **The binding scheme** (`S<s>_`, `S<s>P<p>_`, `S<s>W_` ... for every pin, wired inputs assigned every call),
  the alarm list as arrays by alarm number, the shared faceplate through copies of the selected pump and its
  weakness (one selection per controller), and an offline page preview to check the pages before a build.
