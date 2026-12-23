# Example prompt: PID auto-tuner per control loop, with a tuning pop-up

What a user with the public PLCnext Engineer skill installed would type to get this example. Tried with:
`plcnext-engineer-skill` as of 2026-12-23, PLCnext Engineer 2026.6, a Virtual PLCnext Control 2000 (x86, firmware
2026.6.1). The example was built from a written task with two rounds of remarks; the prompt as written has not
been re-run from scratch.

## Short

> Build a relay auto-tuner for my PID loops on PLCnext, as a separate block I can copy and bind to each loop: it
> never changes the PID's code, drives the output only through its tracking pins, and only proposes Kp / Ti / Td;
> the operator applies or undoes. Prove it on two simulated first-order-plus-dead-time loops, then bind it to the
> two loops of my district heating example without changing that example's blocks. Add an info button beside each
> controller on the page that opens one shared tuning pop-up with the values, the test and its trend.

## Full

> Write a PID auto-tuner, relay method (Astrom and Hagglund), plain IEC ST, maths and step chain in one block with
> no platform calls (so it ports to SCL), the binding to the PID in another. Normalised: error in % of span,
> output in %. Steps 0 Idle, 1 Check, 2 Settle, 3 Relay, 4 Result, 9 Aborted with a reason code.
>
> - Relay amplitude d 10 %, cut to fit the output limits, refused below 2 %; hysteresis 0.5 % or 3 x the measured
>   noise; 30 s steady within 2 % before the first step; discard the first cycle, then 3 periods and amplitudes
>   within 10 %; a result only with a >= 2 h; Ku = 4d / (pi sqrt(a^2 - h^2)), Tu = period; at most 10 cycles,
>   30 min, PV guard +- 10 % of span.
> - Rules: calm PI Ku/3.2, 2.2 Tu (default); fast PI 0.45 Ku, Tu/1.2; PID Ku/2.2, 2.2 Tu, Tu/6.3; clamp
>   Kp 0.1..20, Ti 5..3600 s and say so.
> - Abort on operator, PV bad, PV guard, time-out, mode change, held, not repeatable, not steady, output limit,
>   a < 2 h. Hand the output back at Out0 except where the operator or the PID's bad-value action owns it.
> - Apply keeps the old values, Undo puts them back (one level). Result, proposal, old values, rule and the time
>   of the last result survive a restart. Two loops of the same plant group never tune at the same time.
>
> Test plants: A K 1, tau 60 s, L 10 s; B K 2, tau 20 s, L 5 s; plus A reverse acting. Present tuning 2.0 / 120 s.
> Injectable noise, PV bad, load step, stuck valve, gain x 5 and x 8. A test script over REST with pass / fail per
> test and result files naming the bench; run the program's own ST offline first. Then bind copies to the heating
> and hot water loops of the district heating example: if its plant has no dead time, record that honestly and add
> a sensor delay in the loop (3 s / 10 s) for the proposals.
>
> Page: plant page with a card per loop, an "i" button beside each controller and a TUNE marker while it tunes; one
> shared pop-up, values and tuner on the left (PV, set value, output, mode, Kp / Ti / Td, Start with one question,
> Abort, steps, progress, Ku / Tu / a, rule, present and proposed side by side, Apply, Undo), the trend of the test
> on the right over the full height. A log of start, result, abort, apply, undo with the controller's time.
