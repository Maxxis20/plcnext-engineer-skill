#!/usr/bin/env python3
"""The tests' view of the controller, the same verbs on two benches:

    PIDTUNE_BENCH=sim    (default) the sources in src/ run here by offline/stsim.py, one call = one task cycle
    PIDTUNE_BENCH=rest   the controller over the page REST interface (px.py), PXC_URL=https://<controller>

read(*names) -> {name: value}; write(**kv); run(model_s); until(cond, names, max_model_s) -> values;
restart() (sim: a new program instance that keeps the VAR RETAIN values; rest: pxe.sh warmstart).
Names are MAIN's variables without the instance prefix. Model time is CLK (s)."""
import os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
MODE = os.environ.get("PIDTUNE_BENCH", "sim")
TASK = 0.1


class Sim:
    name = "offline (offline/stsim.py, the program's own ST, one call = one 100 ms task cycle)"
    warp = 1

    def __init__(self, src="src", program="MAIN"):
        sys.path.insert(0, os.path.join(HERE, "offline"))
        import stsim
        self.stsim = stsim
        self.src, self.program = os.path.join(HERE, src), program
        self.p = stsim.load(self.src, program)
        self.p.run()

    def read(self, *names):
        return {n: self.p.v(n) for n in names}

    def write(self, **kv):
        for k, v in kv.items():
            cur = self.p.v(k)
            if isinstance(cur, bool):
                v = v in (True, 1, "true", "TRUE")
            elif isinstance(cur, float):
                v = float(v)
            else:
                v = int(v)
            setattr(self.p, k.lower(), v)

    def run(self, s):
        for _ in range(max(1, int(round(s / TASK)))):
            self.p.run()

    def until(self, cond, names, max_s):
        """run cycle by cycle until cond(values) is true or max_s model seconds passed; -> (ok, values)"""
        n = int(round(max_s / TASK))
        for _ in range(n):
            self.p.run()
            v = self.read(*names)
            if cond(v):
                return True, v
        return False, self.read(*names)

    def restart(self):
        """a warm start: a new instance, the VAR RETAIN values of every block copied over"""
        src = self.src
        retain = {}
        for pou in os.listdir(src):
            vf = os.path.join(src, pou, "Variables.var")
            if os.path.exists(vf):
                retain[pou.upper()] = [d.name.lower() for d in self.stsim.parse_vars(self.stsim.offline(open(vf).read()))
                                       if d.section == "VAR_RETAIN"]
        old, new = self.p, self.stsim.load(src, self.program)

        def copy(a, b):
            cls = type(a).__name__
            for n in retain.get(cls, []):
                setattr(b, n, getattr(a, n))
            for k, v in vars(a).items():
                if hasattr(v, "run") and not isinstance(v, type):
                    copy(v, getattr(b, k))
        w0 = old.warp if old.warp != 1 else 2            # the start must show: WARP (plain VAR, initial 1) back at 1
        old.warp = w0
        copy(old, new)
        self.p = new
        self.p.run()
        self.proof = {"WARP before": w0, "WARP after": self.p.warp}
        if self.p.warp != 1:
            raise RuntimeError("the restart did not happen: WARP %s after it (%s before)" % (self.p.warp, w0))
        self.p.warp = w0


class Rest:
    name = "controller (page REST interface)"

    def __init__(self, inst="M"):
        self.inst = inst + "."
        for v in ("PIDTUNE_CONTROLLER", "PIDTUNE_BUILD"):     # a record must say what it ran on (12 records once
            if not os.environ.get(v):                        # said "controller ?": the variable was not set)
                raise SystemExit("set %s (the controller: model and firmware; the build: its project name)" % v)
        self.name = "controller %s, build %s (page REST interface, %s)" % (
            os.environ.get("PIDTUNE_CONTROLLER", "?"), os.environ.get("PIDTUNE_BUILD", "?"),
            "PIDTUNE_WARP=%s" % os.environ.get("PIDTUNE_WARP", "10") if inst == "M" else "real time, no time-warp")
        sys.path.insert(0, HERE)
        import px
        self.px = px
        self.warp = int(os.environ.get("PIDTUNE_WARP", "10")) if inst == "M" else 1
        if inst == "M":
            self.write(WARP=self.warp)

    def read(self, *names):
        d = self.px.read(*[self.inst + n for n in names])
        low = {k.split(".", 1)[-1].lower(): v for k, v in d.items()}
        out = {}
        for n in names:
            v = low.get(n.lower())
            if isinstance(v, str):
                v = {"true": True, "false": False}.get(v.lower(), v)
            out[n] = v
        return out

    def write(self, **kv):
        items = list(kv.items())
        for i in range(0, len(items), 30):
            self.px.put({self.inst + k: v for k, v in items[i:i + 30]})

    def run(self, s):
        c0 = float(self.read("CLK")["CLK"])
        while float(self.read("CLK")["CLK"]) - c0 < s:
            time.sleep(0.3)

    def until(self, cond, names, max_s):
        c0 = float(self.read("CLK")["CLK"])
        while True:
            v = self.read("CLK", *names)
            if cond(v):
                return True, v
            if float(v["CLK"]) - c0 > max_s:
                return False, v
            time.sleep(0.3)

    def restart(self):
        """a warm start from Engineer's cockpit. The start must show on the controller: MAIN's WARP, a plain VAR (not
        retained) with the initial value 1, stands at the test's time-warp (at least 2) before and must be back at 1
        after; else the test ends in error under that name (the return code of the warm start alone proves nothing: a
        Stop that did not take leaves the program running). self.proof holds WARP and the model clock CLK before and
        after; the time-warp is written again after the check"""
        pxe = os.environ.get("PXE") or os.path.join(HERE, "../../scripts/pxe.sh")

        def mark():
            d = {k.split(".", 1)[-1].upper(): v for k, v in self.px.read("M.WARP", "M.CLK").items()}
            return {"WARP": d.get("WARP"), "CLK": d.get("CLK")}
        w0 = self.warp if self.warp != 1 else 2
        self.px.put({"M.WARP": w0})
        time.sleep(0.3)
        m0 = mark()
        r = subprocess.run([pxe, "warmstart"], capture_output=True, text=True, timeout=400)
        if r.returncode:
            raise RuntimeError("warmstart: " + (r.stdout + r.stderr)[-300:])
        m1 = None
        for _ in range(30):
            try:
                m1 = mark()
                break
            except Exception:                            # noqa: BLE001
                time.sleep(2)
        self.proof = {"WARP before": m0["WARP"], "WARP after": m1 and m1["WARP"], "CLK before": m0["CLK"],
                      "CLK after": m1 and m1["CLK"]}
        if not (m1 and int(float(m0["WARP"])) == w0 and int(float(m1["WARP"])) == 1):
            raise RuntimeError("the warm start did not happen: %s" % self.proof)
        time.sleep(5)
        self.px.put({"M.WARP": self.warp})


def bench(src="src", program="MAIN", inst="M"):
    """the model loops (default) or the bound district heating loops: bench("dh/src", "DH_EX2", "DH")"""
    return Rest(inst) if MODE == "rest" else Sim(src, program)
