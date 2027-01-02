#!/usr/bin/env python3
"""The README's test table, from the result files tests.py wrote (results/T<n>.json) and nothing else:
    python3 results_table.py [folder]      (default results/; results/2.1.0 for the runs on DevLib 2.1.0)
One row per test of the task, T1..T19 in order: build (COMPAIR_BUILD of the run), result (PASS / FAIL / not run),
checks passed / total, the WARP factors the test used, model time (MT at the end - MT at the start) and wall time
(the file's wall_s; older files: end - start), the names of the failed checks. The notes of every result file
follow the table as a list."""
import json, os, sys, textwrap, time

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(HERE, "results")
TESTS = ["T%d" % n for n in range(1, 20)]
WIDTH = 115


def load(name):
    p = os.path.join(RES, name + ".json")
    if not os.path.exists(p):
        return None
    with open(p) as f:
        return json.load(f)


def dur(s):
    if s is None:
        return ""
    s = float(s)
    if s < 600:
        return "%.0f s" % s
    if s < 2 * 86400:
        return "%.1f h" % (s / 3600.0) if s >= 3600 else "%.0f min" % (s / 60.0)
    return "%.1f d" % (s / 86400.0)


def wall(d):
    if d.get("wall_s") is not None:
        return d["wall_s"]
    try:
        fmt = "%Y-%m-%dT%H:%M:%S"
        return time.mktime(time.strptime(d["end"], fmt)) - time.mktime(time.strptime(d["start"], fmt))
    except (KeyError, ValueError, TypeError):
        return None


def cell(t):
    return str(t).replace("|", "/").replace("\n", " ")


def main():
    out = ["| Test | Build | Result | Checks | WARP | Model time | Wall time | Failed checks |",
           "|---|---|---|---|---|---|---|---|"]
    notes, n_run, n_pass = [], 0, 0
    for name in TESTS:
        d = load(name)
        if d is None:
            out.append("| %s | | not run | | | | | |" % name)
            continue
        n_run += 1
        checks = d.get("checks", [])
        ok = [c for c in checks if c.get("ok")]
        bad = [c["name"] for c in checks if not c.get("ok")]
        if d.get("pass"):
            n_pass += 1
        out.append("| %s | `%s` | %s | %d / %d | %s | %s | %s | %s |" % (
            name, cell(d.get("build") or "(not named)"), "**PASS**" if d.get("pass") else "**FAIL**",
            len(ok), len(checks), ", ".join(str(w) for w in d.get("warp", [])), dur(d.get("model_s")),
            dur(wall(d)), cell("; ".join(bad))))
        for n in d.get("notes", []):
            notes.append(textwrap.fill("- %s: %s" % (name, " ".join(str(n).split())), WIDTH, subsequent_indent="  ",
                                       break_long_words=False, break_on_hyphens=False))
    head = "Written by `results_table.py` from `%s/T*.json`: %d of %d tests have a result file, %d pass." % (
        os.path.relpath(RES, HERE), n_run, len(TESTS), n_pass)
    print("\n".join([head, ""] + out + ["", "Notes the tests wrote:", ""] + (notes or ["- (none)"])))


if __name__ == "__main__":
    main()
