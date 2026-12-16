# Example prompt: a housing company's yard on a PLCnext controller

The result is the yard and common areas of a Finnish housing company in one PLCnext project: 24 car heating outlets
from one outlet function block and a JSON list, an 18 kW feeder limit with rotation, two snow melting zones, eight
lighting groups on an astronomical clock and a lux sensor, a two-zone garage ventilated by CO and NO2, a booked sauna
and laundry with a drying room, and a site power budget with a shedding ladder and a price signal. Everything runs
against plant models in the same program on a model clock (date, time, a time-warp up to x600), so it needs no I/O.
Three operator pages (site plan, booking, sequences) and one outlet pop-up shared by all 24 places.

The build followed the full prompt below. The sources, the README and the test script cite it as "the full
prompt, <HEADING>" (OUTLET, SNOWZONE, LIGHTGROUP, GARAGE, SAUNA and LAUNDRY, SITE, PLANT MODEL, TESTS, PAGES,
STRETCH). The short prompt is what a user might type first; it leaves most numbers to the agent.

Tried with: `plcnext-engineer-skill` as published with this example, PLCnext Engineer 2026.6, a virtual PLCnext
Control 2000 (firmware 2026.6.1).

## Short prompt

```text
With the PLCnext skill, build the yard of a housing company on my controller: 24 car heating outlets from one
function block type and a JSON list (lead time from the outdoor temperature, departure per weekday, an 18 kW
feeder limit with rotation, monthly billing), snow melting for the garage ramp and the entrance, yard and stair
lighting on an astronomical clock with a lux sensor, garage ventilation by CO and NO2, a booked sauna and laundry,
and a site power budget with a shedding ladder and a price signal. No I/O: plant models and a model clock with a
time-warp. Prove one outlet first, then the rest, with scripted tests over REST. Pages: a site plan, one outlet
pop-up for all places, a booking calendar.
```

## Full prompt

```text
Build the yard and common areas of a Finnish housing company as one PLCnext Engineer project with the PLCnext
skill: Structured Text generated from data files, pages with the skill's page generator, tests over the
controller's REST interface. The site: one building with stairs A, B, C; 24 outdoor parking places with car
heating outlets in two rows (P01..P12, P13..P24); a garage under the yard (two zones, a ramp from the street); a
main entrance; a common sauna; a laundry with a drying room; four EV-ready points; one site power budget. No I/O:
every input comes from the PLANT MODEL in the same program and can be set over REST; one model clock (date,
time, summer time, a time-warp 1..600 by sub-stepping, settable) drives every timer. Repeated things are one
function block type each, instantiated from a JSON file; adding one = one entry and a regenerate. Step-wise
parts are step chains (SFC needs a licence: write them in ST and show the active step, its transition and its
time on a page). Numbers marked "rule of thumb" or "check" are for you to confirm.

STAGES, each verified before the next: S1 one OUTLET (TESTS 1-4), S2 24 outlets, group limit, billing (5-6), S3
snow, lighting, garage (7-11), S4 sauna and laundry (12-14), S5 budget and price (15-16), S6 the PAGES.

OUTLET (one parking place): outlets.json with place, apartment, departure per weekday "HH:MM" or null, contactor,
meter current / energy / none, cabin socket yes / no, row. Lead time from the outdoor temperature, an editable
curve (rule of thumb): none at or above +5 degC (back below +4), 0.5 h from +5 to 0, 0.5 -> 1 h from 0 to -5,
1 h to -10, 1 -> 2 h to -20, 2 h below. On at departure - lead, off at departure + 15 min. A one-off "leaving at
HH:MM" replaces that day's time once. Cabin socket (second contactor, 1.5 kW) only in the last 30 min and below
0 degC. Maximum on-time 3 h per session. Current meter: on and under 0.3 A for 60 s -> "no load" note (not
plugged, heater broken or breaker tripped cannot be told apart) and the place frees its share; over 12 A for 5 s
-> off, overload alarm, off until reset. Energy per place per month for billing, 12 months, roll-over at 00:00 on
the 1st: metered current x 230 V, the energy register, or on-time x 0.6 kW marked estimated.

Outlet feeder 18 kW, not 24 x 2 kW: closest departure first, the rest rotate in 10 min slices, at most 2 starts
per 10 s.

SNOWZONE x 2 (ramp 60 m2 18 kW contactor steps, entrance 20 m2 6 kW thyristor; about 300 W/m2, rule of thumb):
melt when the slab is below +3 degC and the moisture sensor says wet, off above +4, after-run 60 min after it went
dry (wet at -2 is black ice); off below -15 degC outdoor (back above -14); optional idle hold at -2 degC while
outdoor is -15..+3, off by default; a ground or moisture sensor fault -> run on the outdoor temperature and the
precipitation input (on below +2 while snowing), alarm. Energy and on-hours.

LIGHTGROUP x 8 from lights.json (Yard A, Yard B, Path, Facade, Garage entrance, Stair A, B, C): an astronomical
clock in the controller from the date, 60.17 N, 24.94 E, UTC+2 with summer time (declination
-23.44 cos(360/365 (N + 10)); equation of time 9.87 sin 2B - 7.53 cos B - 1.5 sin B, B = 360/365 (N - 81); noon =
12 + Z - lambda/15 - E/60; the half day arc at -0.833 deg, clamped for polar day and night; check: 21 December
sunrise 09:24, sunset 15:13 +-5 min). On at sunset + 15 min, off at sunrise - 15 min. Lux: dark below 20 lx for
120 s, light above 40 lx for 300 s, the darker of clock and lux wins; below 5 lx for 2 h while the sun is above
10 deg -> lux sensor fault, clock alone. Yard groups 30 % 23:00-05:00; stairs 100 % for 3 min on presence or a
push button, else 10 % at night, off by day. Burn hours; lamp fault below 70 % of the current learned over the
first 10 lit hours, for 60 s.

GARAGE x 2 zones (2500 m2 x 2.5 m, CO and NO2 sensor, an extract fan on a VFD): by the worst good sensor, rule of
thumb: stage 1 (50 %) at CO 30 ppm or NO2 0.5, stage 2 (100 %) at CO 50 / NO2 1.0, alarm at CO 75 / NO2 2.0 for
60 s; down a stage 20 % below the threshold, at least 10 min per stage; stage 1 for 20 min every hour 06-22; a
sensor fault (bad status or out of range) -> that zone stage 2 and an alarm. Entrance lamp flashing at a gas
alarm, steady on a fault.

SAUNA and LAUNDRY: a weekly booking table bookings.json that stays editable on the controller: sauna 1 h slots
Mon-Sat 17-22, laundry 3 h slots 07, 10, 13, 16, 19; an apartment or empty. Sauna 9 kW, 80 degC; start at the
slot - 50 min (a parameter), contiguous slots keep it on, off at the end of the last; 6 h safety maximum; a timed
start only with the door closed (open: no start, note); above 100 degC or a sensor fault -> off, latched, reset.
Laundry: two washers, a tumble dryer, a drying cabinet on enable contactors; a tag reader gives the apartment;
enabled only after the slot's apartment shows its tag in the slot; a running machine (> 0.5 A) may finish up to
60 min past the end. Drying room: fan run-on 30 min after each slot; fan and 2 kW heater while RH > 50 %, off
below 45 %, at most 4 h after the slot. Energy per booking per apartment from the sub-meters.

SITE: the main meter, P_max 120 kW; available for flexible loads = P_max - (P_site - flexible now). Shed from the
bottom: EV 16 -> 6 A, EV paused, drying heater, sauna, outlets, snow melting to 50 % (at most 30 min, never off
while melting); garage fans and lighting never; a shed step stays off at least 5 min, restore one step per 30 s.
The outlet feeder limit sits inside that. Four EV points, minimal: plugged, set current 16 / 6 / 0 A. A price 0
cheap / 1 normal / 2 expensive written from outside (the controller never fetches it), stale after 2 h -> normal:
expensive blocks the idle hold, delays the drying heater, sets EV to 6 A; cheap allows 16 A; outlets, melting
while wet, sauna and lighting ignore it.

PLANT MODEL, every input settable over REST:
- Weather: outdoor temperature, precipitation mm/h (rain or snow), cloud 0..1; lux from the sun's elevation h:
  (400 x 10^(h/2.7) below the horizon, else 400 + 120000 sin h) x (1 - 0.75 cloud).
- Slab: c dTs/dt = P/A - U (Ts - Tout) - melt, U 15 W/(m2 K), c 81 kJ/(m2 K); snow grows with the snowfall, at
  0 degC the surplus melts it (334 kJ/kg); the water film dries at 0.2 mm/h above +2 degC; wet = a layer > 0.
- Sauna: C dT/dt = P - UA (T - 20), UA 75 W/K, C 290 kJ/K; a door.
- Garage: dc/dt = G/V - (Q/V) c per zone, CO 5 g and NO2 0.2 g per car movement; movements per hour and a held
  ppm for tests.
- Loads: plugged per place, engine heater 0.55 kW, cabin heater 1.5 kW, I = P / 230 V, no-load and overload
  injection; lamp currents, washer and dryer current profiles.

TESTS, numbered, each with a stimulus, a pass condition and a time limit, results as files; judge times on time
stamps the program latches, not on polls; every test first shows its stimulus acted. One OUTLET (P01) first:
(1) departure 07:00 at +2, -7, -25 degC -> on at 06:30, 06:00, 05:00 (+-1 min), off 07:15; +6: no heating.
(2) one-off 05:40 -> on at the right lead, the weekday time not used that day. (3) forced on -> off after
3 h +-1 min. (4) no load -> note within 70 s, share freed; overload -> off within 6 s, alarm, off until reset.
(5) all 24 plugged, departure 07:00, -25 degC, 18 kW -> outlet power never over the limit longer than 10 s, at
most 2 starts per 10 s, every place heated >= 60 min before 07:00, rotation logged. (6) one simulated month ->
per place kWh within 2 % of the model's integral (estimated places: say what you judge them against); the
roll-over. (7) snow truth table per zone: cold+dry off; cold+wet (-5, 2 mm/h for 1 h) on, clear within 2 h of the
snow stopping, after-run 60 min, off; warm+wet (+5, rain) off; very cold (-18, snow) off. (8) ground sensor fault
-> fallback, alarm. (9) lighting: 30 days at the check position, on / off within 10 min of a reference sunset /
sunrise table plus the offsets; a dark noon in December -> yard on; lux stuck dark -> fault after 2 h, clock
alone; yard 30 % at night; stair hold 3 min; a lamp fault. (10) garage zone 1 CO 35 -> stage 1 within 60 s, zone 2
untouched; 55 -> stage 2; 80 -> alarm and lamp; back down with hysteresis and the minimum stage time. (11) NO2
sensor fault -> stage 2, alarm. (12) sauna slot 18:00 -> on 17:10, >= 75 degC at 18:00, off 19:00 (+-1 min).
(13) 105 degC -> off within 5 s, latched; door open at the start -> no start. (14) laundry: wrong tag no enable,
right tag enable, a running washer finishes past the end, off by +60 min; drying run-on and RH stop; energy per
booking within 2 %. (15) P_max lowered with everything demanding -> shed EV, drying, sauna, outlets in that
order, melting kept >= 50 %, restore in reverse. (16) expensive blocks the idle hold, EV 6 A, outlets unchanged;
stale -> normal.

PAGES (1280 x 800): a site plan (building with stairs A, B, C, sauna and laundry; two rows of 12 places, the ramp,
the entrance, light posts, the garage with its zones; a place lit warm while heating with its time to departure
and a plug mark; ramp and entrance coloured by melting state with snow marks only while it snows; lamps on /
dimmed / off; garage zones by air quality with a fan turning only while it runs; the entrance alarm lamp; a
weather card and a power budget bar with a segment per holder, shed ones marked); ONE outlet pop-up for all 24
places (departures per weekday editable, "none" where there is none, one-off request, cabin allowance, state,
current, energy this month and last, notes, alarms); a booking page (week calendars with the live slot, editable
cells, the sauna's heat-up trend, machines, drying room); a sequences page with every step chain. Cards, large
values, simple drawn symbols, nothing overlapping or cut off. Show two or three numbered styles of the site plan
side by side first.

STRETCH, after S6: EV charging scheduling, a learned sauna heat-up, a yard presence sensor, humidity-controlled
drying.
```

## What the builder added by hand

- The model clock in standard time with the wall clock (summer time) derived from it, a "clock was set" pulse,
  and stamps latched in the program for every edge a test judges.
- Whole units plus a remainder for every long sum (billing Wh, burn seconds, snow energy): a 32 bit REAL loses
  the small steps of a 1 s integration.
- An offline runner for the program's own Structured Text (`offline/stsim.py`), used to prove all 16 tests before
  the first build; it also caught names that differ only in case (a compile error on the controller).
- Where the full prompt could not be met as written, or a test needed a stated choice: README, "Deviations".
