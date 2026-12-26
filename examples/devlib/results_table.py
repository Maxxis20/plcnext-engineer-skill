#!/usr/bin/env python3
"""The README's result table, from the result files and nothing else:
    python3 results_table.py            print the table
    python3 results_table.py --write    put it into README.md between the markers <!-- results --> ... <!-- /results -->
One row per results/<test>.json as tests.py wrote it: verdict, every check with the value it measured, the build the
run named (DEVLIB_BUILD) and the time. A test without a file has no row."""
import json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def short(v):
    if v is None:
        return ""
    if isinstance(v, float):
        return "%.3g" % v
    if isinstance(v, dict):
        return ", ".join("%s %s" % (k.split("_", 1)[-1], short(x)) for k, x in v.items() if k != "t")
    if isinstance(v, (list, tuple)):
        return "" if len(v) > 6 else ", ".join(short(x) for x in v)
    return str(v)


def rows():
    import tests
    out = []
    names = [fn.__name__ for fn in tests.ORDER]
    names[names.index("A4N") + 1:names.index("A4N") + 1] = ["A4D"]      # memtest.py (OPC UA into block memory)
    for name in names:
        p = os.path.join(HERE, "results", name + ".json")
        if not os.path.exists(p):
            continue
        d = json.load(open(p))
        checks = []
        for c in d["checks"]:
            if c["check"] == "restored and read back":
                continue
            val = short(c.get("value"))
            checks.append("%s%s%s" % ("" if c["ok"] else "**FAILED:** ", c["check"], " [%s]" % val if val else ""))
        what = " ".join((d.get("what") or "").split())
        out.append("| %s | %s | %s | %s | %s %s |" % (d["test"], what.replace("|", "/"), d["verdict"].upper() if d["verdict"] != "pass" else "pass",
                                                  "; ".join(checks).replace("|", "/"), d.get("build") or "(not named)", d["when"][5:16]))
    return out


def table():
    r = rows()
    n = sum(1 for x in r if "| pass |" in x)
    head = ["%d result files, %d pass. Written by `results_table.py` from `results/*.json`; values in brackets are what the check measured." % (len(r), n), "",
            "| Test | What | Result | Checks | Build, time |", "|---|---|---|---|---|"]
    return "\n".join(head + r)


if __name__ == "__main__":
    t = table()
    if "--write" in sys.argv:
        p = os.path.join(HERE, "README.md")
        s = open(p).read()
        s2, k = re.subn(r"(<!-- results -->\n)(?:.*?\n)?(<!-- /results -->)", lambda m: m.group(1) + t + "\n" + m.group(2), s, flags=re.S)
        if k != 1:
            raise SystemExit("README.md: markers <!-- results --> ... <!-- /results --> not found once")
        open(p, "w").write(s2)
        print("README.md: %d rows written" % len(rows()))
    else:
        print(t)
