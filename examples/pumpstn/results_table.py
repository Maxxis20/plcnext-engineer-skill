#!/usr/bin/env python3
"""The README's test table and status line, from the result files and nothing else:
    python3 results_table.py            print both
    python3 results_table.py --write    put them into README.md between the markers
                                        <!-- status:start --> ... <!-- status:end --> and
                                        <!-- results:start --> ... <!-- results:end -->
One row per test of the task, in the task's order (P1..P3, S1..S11, N1..N3, then the fault tests F1..F15 of faults.py): stimulus and pass condition (short,
from the table below), the verdict of results/<test>.json as tests.py wrote it (PASS / FAIL / not run), the failed
checks with what they measured, the build the run named (PUMPSTN_BUILD), the model time it covered. The notes of
every result file follow the table as a list. A test without a file is "not run"."""
import json, os, re, sys, textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")
WIDTH = 115                                           # README prose lines (table rows are not wrapped)

# test: (stimulus, pass condition), short, after the task's table
TESTS = [
    ("P1", "one pump, dry-weather inflow", "starts at 1.20 +- 0.02 m, stops at 0.60 +- 0.02 m, speed never below n_min"),
    ("P2", "rag r = 1.0 sticky", "3 anti-ragging cycles in 30 min, then fault 'blocked', next pump runs within 30 s"),
    ("P3", "thermal trip x3, then seal leak", "trip: stop at once, auto reset 15 min, lockout at the 3rd in 24 h; "
                                              "seal leak: warning only"),
    ("S1", "inflow 38 l/s steady", "duty at 1.20, assist at 1.50 (10 s stagger), never three pumps"),
    ("S2", "12 + 6 + 6 cycles", "duty 1-2-3-1..; in hours mode the lowest-hours pump starts; faulted pump skipped"),
    ("S3", "start limit 1/h per pump", "4th station start in the hour withheld until the level is at 2.10 m"),
    ("S4", "transmitter 3.0 mA; later frozen at 1.0 m", "fault in 10 s / by the high float; 2 h within 0.30..2.40 m"),
    ("S5", "storm", "storm mode; overflow logged: start / end within 60 s, volume within 20 % of the model"),
    ("S6", "4 h dry weather across midnight", "inflow estimate within 10 % or 0.5 l/s; daily totals at midnight"),
    ("S7", "rag r = 0.4 on Pump02 after its baseline", "capacity warning within 10 of its starts, no anti-ragging"),
    ("S8", "mains failure at 1.0 m, back after 20 min", "pumps stop; max 1 on the generator after 60 s; staggered "
                                                        "restart"),
    ("S9", "03:00", "pump-down to 0.35 +- 0.03 m or stop on current, within 180 s"),
    ("S10", "7 days (at x600)", "VSD flush every 6 h of low-speed running; kWh/m3 0.08..0.14"),
    ("S11", "high float on, transmitter at 1.0 m", "float backup starts a pump, contradiction alarm"),
    ("N1", "Station 1's link cut 30 min", "same start / stop levels; stale + alarm within 180 s; fresh within 60 s"),
    ("N2", "Station 2 forced to 2.20 m", "Station 1 holds (start 1.80 m) within 60 s; normal past its own 2.10 m"),
    ("N3", "storm at 02:00 on Station 1, one day", "Stations 2 and 3 never overflow; each station balances within 5 %"),
    # faults other builds of the same task held (faults.py; README, "Fifteen faults found in another build")
    ("F1", "five dry days of the chain", "no capacity warning or alarm; single readings within 15 % of q_nom"),
    ("F2", "storm, inflow = pumped flow at 2.2 m, 2 h", "no 'frozen'; a frozen transmitter on a falling well still found"),
    ("F3", "VSD pump beside the fixed pump", ">= 99 % 10 s after both run; no dry-run stop"),
    ("F4", "Man in the reverse run of a cleaning", "stops in 10 s; the next start by hand is forwards"),
    ("F5", "high float hangs 1 h", "<= 10 starts per pump; high float alarm"),
    ("F6", "meter reads 0 for 4 h at 17 l/s", "no cleaning, none blocked; meter alarm; gone 30 min after"),
    ("F7", "supply at the pumps lost, mains signal on", "alarm; back: first start after >= 55 s, then >= 25 s apart"),
    ("F8", "generator for 1 pump, two started in Man; two in one call", "one pump runs"),
    ("F9", "low float wire broken at 1.0 m", "priority-1 alarm within 10 s"),
    ("F10", "pump in Man / hold beside the fixed pump", "no dry-run stop of the VSD pump"),
    ("F11", "speed feedback hangs in a cleaning", "cleaning given up, fault, another pump runs"),
    ("F12", "NaN in five signals (Pump01 running) and six set values", "no NaN in any page value; Pump01 runs on; set values keep their number; 1 h later all numbers"),
    ("F13", "a pump rests, another set to Auto", "the other one starts within 15 s"),
    ("F14", "two pump-downs one after the other", "both end at the snore level"),
    ("F15", "warm start during an overflow", "clock goes on; event kept and logged once with its true start"),
    ("F16", "meter stuck at 0, inflow 30 l/s (near one pump)", "not trusted within 120 s, meter alarm, no cleaning"),
    ("F17", "main almost shut, then half shut; meter healthy", "no meter alarm; a meter at 0 still found"),
    ("F18", "steady overflow, then a pump trips", "no 'transmitter frozen' in 1 h"),
    ("F19", "link and transmitter alarms acknowledged, warm start", "same rows, time and acknowledgement at every poll"),
    ("F20", "dead transmitter and an almost shut main; held level far above the true one, a pump by hand", "transmitter alarm, no meter alarm, meter trusted at every poll"),
    ("F21", "NaN, +-inf, 3E38 into each of 100 parameters; one retained, warm start", "each keeps its number in the same call; no page value no number"),
]


def load(name):
    p = os.path.join(RES, name + ".json")
    if not os.path.exists(p):
        return None
    with open(p) as f:
        return json.load(f)


def short(v, n=60):
    s = json.dumps(v) if not isinstance(v, str) else v
    s = " ".join(s.split())
    return s if len(s) <= n else s[:n - 3] + "..."


def model_time(s):
    if s is None:
        return ""
    s = float(s)
    if s < 600:
        return "%.0f s" % s
    if s < 2 * 86400:
        return "%.1f h" % (s / 3600.0)
    return "%.1f d" % (s / 86400.0)


def cell(t):
    return str(t).replace("|", "/").replace("\n", " ")


def rows():
    out, notes, count = [], [], {"run": 0, "pass": 0, "fail": 0, "builds": []}
    for name, stim, cond in TESTS:
        d = load(name)
        if d is None:
            out.append("| %s | %s | %s | not run | | |" % (name, cell(stim), cell(cond)))
            continue
        count["run"] += 1
        b = d.get("build") or "(not named)"
        if b not in count["builds"]:
            count["builds"].append(b)
        if d.get("pass"):
            count["pass"] += 1
            res = "**PASS**"
        else:
            count["fail"] += 1
            bad = ["%s (expected %s, got %s)" % (c["name"], short(c["expected"], 70), short(c["got"]))
                   for c in d.get("checks", []) if not c.get("ok")]
            res = "**FAIL**: " + "; ".join(bad) if bad else "**FAIL** (no checks)"
        out.append("| %s | %s | %s | %s | `%s` | %s |" % (name, cell(stim), cell(cond), cell(res), b,
                                                            model_time(d.get("model_s"))))
        for n in d.get("notes", []):
            notes.append(textwrap.fill("- %s: %s" % (name, " ".join(str(n).split())), WIDTH,
                                       subsequent_indent="  ", break_long_words=False, break_on_hyphens=False))
    return out, notes, count


def table():
    r, notes, c = rows()
    head = [textwrap.fill("Written by `results_table.py` from `results/*.json` (%d of %d tests have a result file, %d pass, %d fail). "
            "Model time = what the test covered on the model clock." % (c["run"], len(TESTS), c["pass"], c["fail"]),
                          WIDTH), "",
            "| Test | Stimulus | Pass condition | Result | Build | Model time |", "|---|---|---|---|---|---|"]
    tail = ["", "Notes the tests wrote:", ""] + (notes or ["- (none)"])
    return "\n".join(head + r + tail)


def status():
    r, notes, c = rows()
    if c["run"] == 0:
        return "No test has a result file yet."
    passed = [n for n, _, _ in TESTS if (load(n) or {}).get("pass")]
    failed = [n for n, _, _ in TESTS if load(n) is not None and not load(n).get("pass")]
    missing = [n for n, _, _ in TESTS if load(n) is None]
    s = "**%d of %d tests run, %d pass** (%s)" % (c["run"], len(TESTS), c["pass"], ", ".join(passed) or "none")
    if failed:
        s += "; **fail: %s**" % ", ".join(failed)
    if missing:
        s += "; not run yet: %s" % ", ".join(missing)
    s += ". Builds named by the result files: %s." % ", ".join("`%s`" % b for b in c["builds"])
    return textwrap.fill(s, WIDTH, break_long_words=False, break_on_hyphens=False)


def put(text, tag, body):
    s, k = re.subn(r"(<!-- %s:start -->\n).*?(<!-- %s:end -->)" % (tag, tag),
                   lambda m: m.group(1) + body + "\n" + m.group(2), text, flags=re.S)
    if k != 1:
        raise SystemExit("README.md: markers <!-- %s:start --> ... <!-- %s:end --> not found once" % (tag, tag))
    return s


if __name__ == "__main__":
    if "--write" in sys.argv:
        p = os.path.join(HERE, "README.md")
        with open(p) as f:
            s = f.read()
        s = put(put(s, "status", status()), "results", table())
        with open(p, "w") as f:
            f.write(s)
        print("README.md: status and %d rows written" % len(TESTS))
    else:
        print(status())
        print()
        print(table())
