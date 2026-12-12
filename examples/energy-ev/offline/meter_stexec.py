"""Runs a block's Structured Text offline: a small translator of the ST subset these blocks use (assignments, IF /
ELSIF / ELSE, FOR, arrays, TO_REAL / TO_DINT / TO_INT, MIN / MAX, AND / OR / NOT) into Python. It reads the block's
own src/<FB>/Variables.var and Code.st, so the checks run the code that is built, not a copy of it.

Not a compiler: DINT is a Python int with truncating division (as IEC), REAL a Python float (64 bit, the
controller has 32), no overflow, names are taken as written (the tool is case blind; these sources are consistent).
TO_DINT rounds to nearest here, the opposite of a truncating tool, so the explicit floors in the code are exercised.
"""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "src")


class DInt(int):
    """IEC integer: '/' truncates towards 0, arithmetic stays DInt."""

    def _w(self, v):
        return DInt(v) if isinstance(v, int) else v

    def __add__(self, o): return self._w(int(self) + o) if isinstance(o, int) else int(self) + o
    def __radd__(self, o): return self.__add__(o)
    def __sub__(self, o): return self._w(int(self) - o) if isinstance(o, int) else int(self) - o
    def __rsub__(self, o): return self._w(o - int(self)) if isinstance(o, int) else o - int(self)
    def __mul__(self, o): return self._w(int(self) * o) if isinstance(o, int) else int(self) * o
    def __rmul__(self, o): return self.__mul__(o)
    def __neg__(self): return DInt(-int(self))

    def __truediv__(self, o):
        if isinstance(o, int):
            q = abs(int(self)) // abs(int(o))
            return DInt(q if (self >= 0) == (o >= 0) else -q)
        return int(self) / o

    def __rtruediv__(self, o):
        if isinstance(o, int):
            return DInt(o).__truediv__(self)
        return o / int(self)

    def __mod__(self, o):
        return DInt(int(self) - int(self.__truediv__(o)) * int(o))


def TO_REAL(x): return float(x)
def TO_DINT(x): return DInt(int(round(x)))
def TO_INT(x): return DInt(int(round(x)))
def MIN(a, b): return a if a < b else b
def MAX(a, b): return a if a > b else b


DEFAULT = {"BOOL": False, "INT": DInt(0), "DINT": DInt(0), "REAL": 0.0}


def parse_vars(text):
    text = re.sub(r"\(\*.*?\*\)", "", text, flags=re.S)
    out = {}
    sect = None
    for line in text.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.startswith("VAR"):
            sect = s
            continue
        if s == "END_VAR":
            continue
        m = re.match(r"(\w+)\s*:\s*(ARRAY\[(\d+)\.\.(\d+)\] OF )?(\w+)(\[\d+\])?\s*(:=\s*([^;{]+))?", s)
        if not m:
            raise ValueError("cannot read: " + s)
        name, arr, lo, hi, typ, _, _, init = m.groups()
        if arr:
            n = int(hi) + 1
            val = [DEFAULT[typ]] * n
        else:
            if init is None:
                val = DEFAULT[typ]
            else:
                init = init.strip()
                val = {"TRUE": True, "FALSE": False}.get(init)
                if val is None:
                    val = float(init) if typ == "REAL" else DInt(int(init))
        out[name] = (sect, typ, val)
    return out


def translate(code):
    code = re.sub(r"\(\*.*?\*\)", "", code, flags=re.S)
    py = []
    ind = 0
    for line in code.splitlines():
        s = line.strip()
        if not s:
            continue
        if s.endswith(";"):
            s = s[:-1].strip()

        def ex(e):
            e = e.replace(":=", "\x00")
            e = e.replace("<>", "!=")
            e = re.sub(r"(?<![<>!=])=(?!=)", "==", e)
            e = e.replace("\x00", "=")
            e = re.sub(r"\bAND\b", "and", e)
            e = re.sub(r"\bOR\b", "or", e)
            e = re.sub(r"\bNOT\b", "not", e)
            e = re.sub(r"\bTRUE\b", "True", e)
            e = re.sub(r"\bFALSE\b", "False", e)
            # integer literals become DInt, real literals stay float
            e = re.sub(r"(?<![\w.])(\d+)(?![\d.\w])", r"DInt(\1)", e)
            return e

        m = re.match(r"IF (.*) THEN (.*); END_IF$", s)
        if m:
            py.append("    " * ind + "if %s:" % ex(m.group(1)))
            py.append("    " * (ind + 1) + ex(m.group(2)))
            continue
        m = re.match(r"(ELS)?IF (.*) THEN$", s)
        if m:
            if m.group(1):
                ind -= 1
                py.append("    " * ind + "elif %s:" % ex(m.group(2)))
            else:
                py.append("    " * ind + "if %s:" % ex(m.group(2)))
            ind += 1
            continue
        if s == "ELSE":
            py.append("    " * (ind - 1) + "else:")
            continue
        if s in ("END_IF", "END_FOR"):
            py.append("    " * ind + "pass")
            ind -= 1
            continue
        m = re.match(r"FOR (\w+) := (.*) TO (.*) DO$", s)
        if m:
            v = m.group(1)
            py.append("    " * ind + "for %s in [DInt(_k) for _k in range(int(%s), int(%s) + 1)]:"
                      % (v, ex(m.group(2)), ex(m.group(3))))
            ind += 1
            continue
        if ":=" not in s:
            raise ValueError("cannot translate: " + s)
        py.append("    " * ind + ex(s))
    assert ind == 0, "unbalanced blocks"
    return "\n".join(py)


class Block:
    """One instance: b(**inputs) runs one call; attributes read any variable."""

    def __init__(self, name):
        d = os.path.join(SRC, name)
        self.decl = parse_vars(open(os.path.join(d, "Variables.var")).read())
        self.py = translate(open(os.path.join(d, "Code.st")).read())
        self.code = compile(self.py, name, "exec")
        self.ns = {"DInt": DInt, "TO_REAL": TO_REAL, "TO_DINT": TO_DINT, "TO_INT": TO_INT,
                   "MIN": MIN, "MAX": MAX}
        for k, (sect, typ, val) in self.decl.items():
            self.ns[k] = list(val) if isinstance(val, list) else val

    def __call__(self, **kw):
        for k, v in kw.items():
            if k not in self.decl:
                raise KeyError(k)
            sect, typ, _ = self.decl[k]
            if isinstance(v, list):
                self.ns[k] = v          # VAR_IN_OUT array: shared
            elif typ in ("INT", "DINT"):
                self.ns[k] = DInt(v)
            elif typ == "REAL":
                self.ns[k] = float(v)
            else:
                self.ns[k] = bool(v)
        exec(self.code, self.ns)
        return self

    def __getattr__(self, k):
        ns = self.__dict__.get("ns")
        if ns is not None and k in ns:
            return ns[k]
        raise AttributeError(k)


if __name__ == "__main__":
    import sys
    print(translate(open(os.path.join(SRC, sys.argv[1], "Code.st")).read()))
