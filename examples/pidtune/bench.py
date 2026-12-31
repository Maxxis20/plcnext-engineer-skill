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
        copy(old, new)
        self.p = new
        self.p.run()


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
        pxe = os.environ.get("PXE") or os.path.join(HERE, "../../scripts/pxe.sh")
        r = subprocess.run([pxe, "warmstart"], capture_output=True, text=True, timeout=400)
        if r.returncode:
            raise RuntimeError("warmstart: " + (r.stdout + r.stderr)[-300:])
        time.sleep(5)
        if self.inst == "M.":
            self.write(WARP=self.warp)


def bench(src="src", program="MAIN", inst="M"):
    """the model loops (default) or the bound district heating loops: bench("dh/src", "DH_EX2", "DH")"""
    return Rest(inst) if MODE == "rest" else Sim(src, program)
