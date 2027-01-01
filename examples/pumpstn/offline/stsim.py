#!/usr/bin/env python3
"""Offline runner for the example's own Structured Text (copied from examples/yard/offline; here also multi-line
comments in declarations, STRING[n], a pin named Run, SQRT of a negative number = NaN, >= and <= with a NaN TRUE as on PLCnext, a NaN through MIN / MAX / LIMIT, TO_DINT of a NaN = 0, REAL division by zero = infinity, declarations outside a section refused; REAL is 64-bit here, 32-bit there): translates src/<POU>/Variables.var + Code.st into Python
classes and runs them, so the blocks and the generated MAIN can be exercised without a controller.

Only the subset the example uses: BOOL, INT, DINT, REAL, LREAL, ARRAY[lo..hi] OF <type>, IF / ELSIF / ELSE, CASE (labels
and label lists), FOR, WHILE, function block calls with named arguments (VAR_IN_OUT copied in and back),
TO_INT / TO_DINT / TO_REAL / TO_LREAL, MIN, MAX, LIMIT, SEL, ABS, SIN, COS, ASIN, ACOS, EXP, LN, SQRT, MOD.
As on the controller: AND / OR do NOT short-circuit (both sides are evaluated), array indexes are bound-checked,
INT (16 bit) and DINT (32 bit) overflow raises. REAL is kept as a Python float (64 bit): the controller's 32 bit
REAL is coarser, which is why the sources keep long sums as whole units plus a remainder.
STSIM_F32=1 in the environment rounds every REAL operation and assignment, and a literal next to a REAL, to 32 bit, as
on the controller (3000.0 * 0.001 = 3.0000002; the literal since 2026-12-31) (slow
filters and integrals: ../../devlib/f32check.py, ../../dh-ex2/lagcheck.py); LREAL stays 64 bit, and REAL and LREAL
do not mix without TO_REAL / TO_LREAL (a compile error there too).

    from stsim import load
    prog = load("../src", "MAIN")          # the program instance
    prog.run()                             # one task cycle
    prog.v("P01_HEAT")                     # a variable by its ST name
"""
import math, os, re, struct

F32 = os.environ.get("STSIM_F32") == "1"   # REAL rounded to 32 bit after every operation and assignment, as on the controller
FLOATS = ("REAL", "LREAL", "ANYREAL")     # ANYREAL: a literal such as 1.0, takes the type of the other side


def _f(x):
    """a 64-bit float rounded to the nearest 32-bit REAL (beyond its range: +-infinity)"""
    try:
        return struct.unpack("f", struct.pack("f", x))[0]
    except OverflowError:
        return math.copysign(math.inf, x)


def ftype(t, t2, where=""):
    """result type of an operation on two operands; REAL and LREAL do not mix without TO_REAL / TO_LREAL"""
    s = (t, t2)
    if "LREAL" in s and "REAL" in s:
        raise TypeError("REAL and LREAL mixed without a conversion %s" % where)
    if "LREAL" in s:
        return "LREAL"
    if "REAL" in s:
        return "REAL"
    if "ANYREAL" in s:
        return "ANYREAL"
    return t if t in INTS else t2


def lit32(code, typ, other):
    """a literal (ANYREAL) next to a REAL is a REAL on the controller: rounded to 32 bit in F32 mode
    (3000.0 * 0.001 is 3.0000002 there; repaired 2026-12-31, the miss of commonbench-511fb2867067)"""
    return "_f(%s)" % code if (F32 and typ == "ANYREAL" and other == "REAL") else code


def r32(code, typ):
    """the code of a REAL result, rounded in F32 mode"""
    return "_f(%s)" % code if (F32 and typ == "REAL") else code

TOK = re.compile(r"""\s*(?:(\(\*.*?\*\))|((?:T|TIME)\#[0-9A-Za-z_.]+)|(\d+\.\d+(?:[eE][-+]?\d+)?|\d+[eE][-+]?\d+)|(\d+)|(:=|<=|>=|<>|\.\.|[-+*/()\[\],;:=<>.])|([A-Za-z_][A-Za-z0-9_]*)|(\{[^}]*\})|('(?:[^']|'')*'))""", re.S)
INTS = {"INT": (-32768, 32767), "DINT": (-2147483648, 2147483647)}


def tokens(text):
    out, pos = [], 0
    text = text.rstrip()
    while pos < len(text):
        m = TOK.match(text, pos)
        if not m or m.end() == pos:
            raise SyntaxError("cannot read at: %r" % text[pos:pos + 40])
        pos = m.end()
        com, tlit, real, num, op, name, prag, s = m.groups()
        if com or prag:
            continue
        if tlit:
            out.append(("int", str(time_ms(tlit))))
        elif real:
            out.append(("real", real))
        elif num:
            out.append(("int", num))
        elif op:
            out.append(("op", op))
        elif name:
            out.append(("name", name.upper()))
        elif s:
            out.append(("str", s))
    return out


def time_ms(lit):
    """T#1D2H3M4S5MS (also with _ and fractions) -> milliseconds, as a TIME literal of the controller (32-bit ms)"""
    body = lit.split("#", 1)[1].upper().replace("_", "")
    ms, unit = 0.0, {"D": 86400000.0, "H": 3600000.0, "M": 60000.0, "S": 1000.0, "MS": 1.0}
    for num, u in re.findall(r"(\d+(?:\.\d+)?)(MS|D|H|M|S)", body):
        ms += float(num) * unit[u]
    if not re.fullmatch(r"(?:\d+(?:\.\d+)?(?:MS|D|H|M|S))+", body):
        raise SyntaxError("TIME literal: %r" % lit)
    return int(ms)


NOW_MS = 0          # the real-time clock the standard timers see, ms; a test moves it (TON below)


class TON:
    """IEC on-delay timer on the clock NOW_MS (offline: stands still unless a test moves it)"""
    def __init__(s):
        s.in_, s.pt, s.q, s.et, s._t0, s._old = False, 0, False, 0, 0, False

    def _run_(s):
        if not s.in_:
            s.q, s.et = False, 0
        else:
            if not s._old:
                s._t0 = NOW_MS
            s.et = min(NOW_MS - s._t0, s.pt)
            s.q = s.et >= s.pt
        s._old = s.in_


class Arr:
    __slots__ = ("lo", "hi", "d", "name")

    def __init__(self, lo, hi, init, name):
        self.lo, self.hi, self.d, self.name = lo, hi, [init] * (hi - lo + 1), name

    def __getitem__(self, i):
        if not self.lo <= i <= self.hi:
            raise IndexError("%s[%d] out of %d..%d" % (self.name, i, self.lo, self.hi))
        return self.d[i - self.lo]

    def __setitem__(self, i, v):
        if not self.lo <= i <= self.hi:
            raise IndexError("%s[%d] out of %d..%d" % (self.name, i, self.lo, self.hi))
        self.d[i - self.lo] = v


def chk(v, t):
    lo, hi = INTS[t]
    if not lo <= v <= hi:
        raise OverflowError("%s overflow: %d" % (t, v))
    return v


def idiv(a, b):
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b >= 0) else -q


def imod(a, b):
    return a - idiv(a, b) * b


def _sqrt(x):
    """IEEE: the root of a negative number or of a NaN is a NaN (no exception, as on the controller's FPU)"""
    return math.sqrt(x) if x >= 0.0 else float("nan")


def rnd(x):
    """REAL to an integer: a NaN gives 0 as on the controller (proven: TO_DINT); +-infinity taken as 0 too (not
    proven there)"""
    if x != x or x in (math.inf, -math.inf):
        return 0
    return int(math.floor(x + 0.5)) if x >= 0 else -int(math.floor(-x + 0.5))


def _nan(*a):
    return any(isinstance(x, float) and x != x for x in a)


def _min(*a):
    """MIN with a NaN among the arguments is a NaN, as on the controller (Python's min would drop it)"""
    return float("nan") if _nan(*a) else min(a)


def _max(*a):
    return float("nan") if _nan(*a) else max(a)


def _rdiv(a, b):
    """REAL division: by zero gives +-infinity, 0/0 and NaN a NaN (IEEE), not an exception"""
    if b == 0.0:
        if a == 0.0 or a != a:
            return float("nan")
        return math.copysign(math.inf, a) * math.copysign(1.0, b)
    return a / b


def _exp(x):
    try:
        return math.exp(x)
    except OverflowError:
        return math.inf


def _ln(x):
    if x != x or x < 0.0:
        return float("nan")
    return -math.inf if x == 0.0 else math.log(x)


class Decl:
    def __init__(self, name, typ, init, section, arr=None):
        self.name, self.typ, self.init, self.section, self.arr = name, typ, init, section, arr


def parse_vars(text):
    """-> list of Decl; typ is BOOL / INT / DINT / REAL / WORD or a POU name; arr = (lo, hi) or None"""
    decls, section = [], None
    text = re.sub(r"\(\*.*?\*\)", "", text, flags=re.S)
    for raw in text.splitlines():
        line = re.sub(r"\(\*.*?\*\)", "", raw).strip()
        if not line:
            continue
        u = line.upper()
        if u.startswith("VAR") and ":" not in line:
            section = u.replace(" ", "_")
            continue
        if u.startswith("END_VAR"):
            section = None
            continue
        if section is None:
            raise SyntaxError("declaration outside a VAR section: %r" % raw)
        line = re.sub(r"\{[^}]*\}", "", line).strip().rstrip(";").strip()
        line = re.sub(r"STRING\s*\[\s*\d+\s*\]", "STRING", line, flags=re.I)
        m = re.match(r"(\w+)\s*:\s*(ARRAY\s*\[\s*(-?\d+)\s*\.\.\s*(-?\d+)\s*\]\s*OF\s+)?(\w+)\s*(?::=\s*(.+))?$", line, re.I)
        if not m:
            raise SyntaxError("declaration: %r" % raw)
        arr = (int(m.group(3)), int(m.group(4))) if m.group(2) else None
        decls.append(Decl(m.group(1).upper(), m.group(5).upper(), m.group(6), section, arr))
    return decls


FUNCS = {"TO_INT": "INT", "TO_DINT": "DINT", "TO_REAL": "REAL", "TO_LREAL": "LREAL", "ABS": None, "MIN": None, "MAX": None, "LIMIT": None,
         "SEL": None, "SIN": "REAL", "COS": "REAL", "ASIN": "REAL", "ACOS": "REAL", "EXP": "REAL", "LN": "REAL", "SQRT": "REAL"}


class Tr:
    """translates one POU body into Python source (a method body)"""

    def __init__(self, pou, types, pous):
        self.pou, self.types, self.pous = pou, types, pous        # types: VAR name -> Decl of this POU
        self.t, self.i, self.out, self.ind = [], 0, [], 2
        self.tmp = 0

    # -- token helpers
    def peek(self, k=0):
        return self.t[self.i + k] if self.i + k < len(self.t) else ("eof", "")

    def take(self, v=None):
        tk = self.peek()
        if v is not None and tk[1] != v:
            raise SyntaxError("%s: expected %s, got %s near %s" % (self.pou, v, tk[1], self.ctx()))
        self.i += 1
        return tk

    def ctx(self):
        return " ".join(x[1] for x in self.t[max(0, self.i - 8):self.i + 8])

    def emit(self, s):
        self.out.append("    " * self.ind + s)

    # -- expressions: returns (python code, type)
    def ref(self, name):
        dcl = self.types.get(name)
        if dcl is None:
            raise NameError("%s: unknown variable %s near %s" % (self.pou, name, self.ctx()))
        code, typ = "s.%s" % name.lower(), dcl.typ
        if dcl.arr and self.peek()[1] == "[":
            self.take("[")
            ix, _ = self.expr()
            self.take("]")
            code = "%s[%s]" % (code, ix)
        elif self.peek()[1] == "." and dcl.typ in self.pous:
            self.take(".")
            mem = self.take()[1]
            md = self.pous[dcl.typ].get(mem)
            if md is None:
                raise NameError("%s: %s has no %s" % (self.pou, dcl.typ, mem))
            code, typ = "%s.%s" % (code, md.name.lower()), md.typ
        return code, typ

    def atom(self):
        k, v = self.peek()
        if v == "(":
            self.take()
            c, t = self.expr()
            self.take(")")
            return "(%s)" % c, t
        if v == "-":
            self.take()
            c, t = self.atom()
            return "(-%s)" % c, t
        if v == "NOT":
            self.take()
            c, t = self.unary()
            return "(not %s)" % c, "BOOL"
        if k == "real":
            self.take()
            return v, "ANYREAL"
        if k == "int":
            self.take()
            return v, "ANYINT"
        if k == "str":
            self.take()
            return repr(v[1:-1]), "STRING"
        if v in ("TRUE", "FALSE"):
            self.take()
            return ("True" if v == "TRUE" else "False"), "BOOL"
        if k == "name" and "#" not in v and v in FUNCS and self.peek(1)[1] == "(":
            self.take()
            self.take("(")
            args = []
            while self.peek()[1] != ")":
                args.append(self.expr())
                if self.peek()[1] == ",":
                    self.take()
            self.take(")")
            return self.func(v, args)
        if k == "name":
            self.take()
            return self.ref(v)
        raise SyntaxError("%s: unexpected %r near %s" % (self.pou, v, self.ctx()))

    def func(self, f, args):
        cs = [a[0] for a in args]
        ts = [a[1] for a in args]
        def num():
            r = ts[0]
            for x in ts[1:]:
                r = ftype(r, x, "in %s near %s" % (f, self.ctx()))
            return r if r in FLOATS or r in INTS else next((t for t in ts if t in INTS), "ANYINT")
        if f in ("TO_INT", "TO_DINT"):
            if ts[0] in FLOATS:
                return "chk(rnd(%s), '%s')" % (cs[0], FUNCS[f]), FUNCS[f]
            return "chk(int(%s), '%s')" % (cs[0], FUNCS[f]), FUNCS[f]
        if f == "TO_REAL":
            return r32("float(%s)" % cs[0], "REAL"), "REAL"
        if f == "TO_LREAL":
            return "float(%s)" % cs[0], "LREAL"
        if f == "ABS":
            return "abs(%s)" % cs[0], ts[0]
        if f in ("MIN", "MAX"):
            rt = num()
            cs = [lit32(c, t, rt) for c, t in zip(cs, ts)]
            return "_%s(%s)" % (f.lower(), ", ".join(cs)), rt
        if f == "LIMIT":
            rt = num()
            cs = [lit32(c, t, rt) for c, t in zip(cs, ts)]
            return "_min(_max(%s, %s), %s)" % (cs[1], cs[0], cs[2]), rt
        if f == "SEL":
            return "(%s if %s else %s)" % (cs[2], cs[0], cs[1]), (ts[1] if ts[1] != "ANYINT" else ts[2])
        m = {"SIN": "math.sin", "COS": "math.cos", "ASIN": "math.asin", "ACOS": "math.acos", "EXP": "_exp",
             "LN": "_ln", "SQRT": "_sqrt"}[f]
        rt = "LREAL" if ts[0] == "LREAL" else "REAL"
        return r32("%s(%s)" % (m, cs[0]), rt), rt

    def unary(self):
        return self.atom()

    def term(self):
        c, t = self.unary()
        while self.peek()[1] in ("*", "/", "MOD"):
            op = self.take()[1]
            c2, t2 = self.unary()
            rt = ftype(t, t2, "near %s" % self.ctx())
            real = rt in FLOATS
            c, c2 = lit32(c, t, rt), lit32(c2, t2, rt)
            if op == "*":
                c = r32("(%s * %s)" % (c, c2), rt)
            elif op == "/":
                c = r32("_rdiv(%s, %s)" % (c, c2), rt) if real else "idiv(%s, %s)" % (c, c2)
            else:
                c = "imod(%s, %s)" % (c, c2)
            t = rt
        return c, t

    def arith(self):
        c, t = self.term()
        while self.peek()[1] in ("+", "-"):
            op = self.take()[1]
            c2, t2 = self.term()
            t0 = t
            t = ftype(t, t2, "near %s" % self.ctx())
            c, c2 = lit32(c, t0, t), lit32(c2, t2, t)
            c = r32("(%s %s %s)" % (c, op, c2), t)
        return c, t

    def cmp(self):
        c, t = self.arith()
        ops = {"=": "==", "<>": "!=", "<": "<", ">": ">", "<=": "<=", ">=": ">="}
        if self.peek()[1] in ops:
            op = self.take()[1]
            c2, t2 = self.arith()
            ct = "REAL" if ("REAL" in (t, t2) and "LREAL" not in (t, t2)) else None
            c, c2 = lit32(c, t, ct), lit32(c2, t2, ct)
            if op == ">=":                 # as PLCnext evaluates it: NOT (a < b), so a NaN gives TRUE (proven 2026-12-25)
                return "(not (%s < %s))" % (c, c2), "BOOL"
            if op == "<=":                 # NOT (a > b): a NaN gives TRUE; <, >, = give FALSE and <> TRUE
                return "(not (%s > %s))" % (c, c2), "BOOL"
            return "(%s %s %s)" % (c, ops[op], c2), "BOOL"
        return c, t

    def conj(self):
        c, t = self.cmp()
        while self.peek()[1] in ("AND", "&"):
            self.take()
            c2, _ = self.cmp()
            c, t = "(bool(%s) & bool(%s))" % (c, c2), "BOOL"          # no short-circuit, as on the controller
        return c, t

    def xor(self):
        c, t = self.conj()
        while self.peek()[1] == "XOR":
            self.take()
            c2, _ = self.conj()
            c, t = "(bool(%s) ^ bool(%s))" % (c, c2), "BOOL"
        return c, t

    def expr(self):
        c, t = self.xor()
        while self.peek()[1] == "OR":
            self.take()
            c2, _ = self.xor()
            c, t = "(bool(%s) | bool(%s))" % (c, c2), "BOOL"
        return c, t

    # -- statements
    def assign(self, target, ttype, code, etype):
        if ttype in INTS:
            if etype in FLOATS:
                raise TypeError("%s: %s into %s %s near %s" % (self.pou, etype, ttype, target, self.ctx()))
            code = "chk(%s, '%s')" % (code, ttype)
        elif ttype in ("REAL", "LREAL"):
            if {ttype, etype} == {"REAL", "LREAL"}:
                raise TypeError("%s: %s into %s %s without a conversion near %s" % (self.pou, etype, ttype, target,
                                                                                    self.ctx()))
            code = r32("float(%s)" % code, ttype)
        elif ttype == "BOOL":
            code = "bool(%s)" % code
        self.emit("%s = %s" % (target, code))

    def call(self, inst):
        dcl = self.types[inst]
        pou = self.pous[dcl.typ]
        self.take("(")
        back = []
        while self.peek()[1] != ")":
            pin = self.take()[1]
            self.take(":=")
            pd = pou.get(pin)
            if pd is None:
                raise NameError("%s: %s has no pin %s" % (self.pou, dcl.typ, pin))
            if pd.section == "VAR_IN_OUT":
                c, t = self.expr()
                self.emit("s.%s.%s = %s" % (inst.lower(), pd.name.lower(), c))
                back.append((c, pd.name))
            else:
                c, t = self.expr()
                self.assign("s.%s.%s" % (inst.lower(), pd.name.lower()), pd.typ, c, t)
            if self.peek()[1] == ",":
                self.take()
        self.take(")")
        self.emit("s.%s._run_()" % inst.lower())
        for c, pin in back:
            self.emit("%s = s.%s.%s" % (c, inst.lower(), pin.lower()))

    def stmts(self, ends):
        n = 0
        while self.peek()[1] not in ends and self.peek()[0] != "eof":
            self.stmt()
            n += 1
        if n == 0:
            self.emit("pass")

    def stmt(self):
        k, v = self.peek()
        if v == ";":
            self.take()
            return
        if v == "IF":
            self.take()
            c, _ = self.expr()
            self.take("THEN")
            self.emit("if %s:" % c)
            self.ind += 1
            self.stmts(("ELSIF", "ELSE", "END_IF"))
            self.ind -= 1
            while self.peek()[1] == "ELSIF":
                self.take()
                c, _ = self.expr()
                self.take("THEN")
                self.emit("elif %s:" % c)
                self.ind += 1
                self.stmts(("ELSIF", "ELSE", "END_IF"))
                self.ind -= 1
            if self.peek()[1] == "ELSE":
                self.take()
                self.emit("else:")
                self.ind += 1
                self.stmts(("END_IF",))
                self.ind -= 1
            self.take("END_IF")
            self.take(";")
            return
        if v == "CASE":
            self.take()
            c, _ = self.expr()
            self.take("OF")
            self.tmp += 1
            tv = "_c%d" % self.tmp
            self.emit("%s = %s" % (tv, c))
            first = True
            while self.peek()[1] not in ("ELSE", "END_CASE"):
                labels = []
                while True:
                    neg = False
                    if self.peek()[1] == "-":
                        self.take()
                        neg = True
                    lab = self.take()[1]
                    labels.append(("-" if neg else "") + lab)
                    if self.peek()[1] == ",":
                        self.take()
                        continue
                    break
                self.take(":")
                self.emit("%s %s in (%s,):" % ("if" if first else "elif", tv, ", ".join(labels)))
                first = False
                self.ind += 1
                # statements until the next label (a number followed by ':' or ',') or ELSE / END_CASE
                n = 0
                while not self.is_label() and self.peek()[1] not in ("ELSE", "END_CASE"):
                    self.stmt()
                    n += 1
                if n == 0:
                    self.emit("pass")
                self.ind -= 1
            if self.peek()[1] == "ELSE":
                self.take()
                self.emit("else:" if not first else "if True:")
                self.ind += 1
                self.stmts(("END_CASE",))
                self.ind -= 1
            self.take("END_CASE")
            self.take(";")
            return
        if v == "FOR":
            self.take()
            var = self.take()[1]
            self.take(":=")
            a, _ = self.expr()
            self.take("TO")
            b, _ = self.expr()
            step = "1"
            if self.peek()[1] == "BY":
                self.take()
                step, _ = self.expr()
            self.take("DO")
            self.tmp += 1
            e = "_e%d" % self.tmp
            self.emit("s.%s = %s; %s = %s" % (var.lower(), a, e, b))
            self.emit("while s.%s <= %s:" % (var.lower(), e))
            self.ind += 1
            self.stmts(("END_FOR",))
            self.emit("s.%s += %s" % (var.lower(), step))
            self.ind -= 1
            self.take("END_FOR")
            self.take(";")
            return
        if v == "WHILE":
            self.take()
            c, _ = self.expr()
            self.take("DO")
            self.emit("_w = 0")
            self.emit("while %s:" % c)
            self.ind += 1
            self.emit("_w += 1")
            self.emit("assert _w < 100000, 'WHILE runs away'")
            self.stmts(("END_WHILE",))
            self.ind -= 1
            self.take("END_WHILE")
            self.take(";")
            return
        if k == "name":
            dcl = self.types.get(v)
            if dcl is not None and dcl.typ in self.pous and self.peek(1)[1] == "(":
                self.take()
                self.call(v)
                self.take(";")
                return
            self.take()
            tgt, tt = self.ref(v)
            self.take(":=")
            c, t = self.expr()
            self.assign(tgt, tt, c, t)
            self.take(";")
            return
        raise SyntaxError("%s: statement at %r near %s" % (self.pou, v, self.ctx()))

    def is_label(self):
        k, v = self.peek()
        if k == "int" and self.peek(1)[1] in (":", ","):
            return True
        if v == "-" and self.peek(1)[0] == "int" and self.peek(2)[1] in (":", ","):
            return True
        return False

    def body(self, text):
        self.t = tokens(text)
        self.i = 0
        self.out = []
        self.ind = 2
        self.stmts(("eof",))
        return "\n".join(self.out)


def init_val(dcl):
    if dcl.init is None:
        return {"BOOL": "False", "REAL": "0.0", "LREAL": "0.0", "INT": "0", "DINT": "0", "WORD": "0", "STRING": "''", "TIME": "0"}.get(dcl.typ)
    v = dcl.init.strip().upper()
    if v in ("TRUE", "FALSE"):
        return "True" if v == "TRUE" else "False"
    if dcl.typ in ("REAL", "LREAL"):
        return "float(%s)" % v
    if dcl.typ == "STRING":
        return repr(dcl.init.strip().strip("'"))
    return v


def load(src, program="MAIN"):
    """translate every POU under src (order: types first) and return an instance of `program`"""
    names = sorted(d for d in os.listdir(src) if os.path.exists(os.path.join(src, d, "Variables.var")))
    decls = {n.upper(): parse_vars(open(os.path.join(src, n, "Variables.var")).read()) for n in names}
    pous = {n: {d.name: d for d in ds} for n, ds in decls.items()}
    pous["TON"] = {"IN": Decl("IN_", "BOOL", None, "VAR_INPUT"), "PT": Decl("PT", "TIME", None, "VAR_INPUT"),
                   "Q": Decl("Q", "BOOL", None, "VAR_OUTPUT"), "ET": Decl("ET", "TIME", None, "VAR_OUTPUT")}
    for n, ds in decls.items():                    # names are not case sensitive: a clash is a compile error there
        assert len(ds) == len(pous[n]), "%s: two variables differ only in case: %s" % (
            n, sorted({d.name for d in ds if sum(e.name == d.name for e in ds) > 1}))
    code = ["import math", "from stsim import Arr, chk, idiv, imod, rnd, _sqrt, _min, _max, _rdiv, _exp, _ln, _f, TON", ""]
    for n in names:
        N = n.upper()
        code.append("class %s:" % N)
        code.append("    def __init__(s):")
        for dcl in decls[N]:
            if dcl.typ in pous:
                code.append("        s.%s = %s()" % (dcl.name.lower(), dcl.typ))
            elif dcl.arr:
                code.append("        s.%s = Arr(%d, %d, %s, %r)" % (dcl.name.lower(), dcl.arr[0], dcl.arr[1], init_val(Decl("", dcl.typ, None, "")), dcl.name))
            else:
                code.append("        s.%s = %s" % (dcl.name.lower(), init_val(dcl)))
        code.append("        pass")
        code.append("    def _run_(s):")
        tr = Tr(N, pous[N], pous)
        code.append(tr.body(open(os.path.join(src, n, "Code.st")).read()))
        code.append("")
    py = "\n".join(code)
    import tempfile                              # the translation, for tracebacks: in the temp folder, not
    bp = os.path.join(tempfile.gettempdir(), "stsim_build_st.py")   # beside the sources (an untracked file there)
    open(bp, "w").write(py)
    ns = {"__name__": "build_st"}
    exec(compile(py, bp, "exec"), ns)
    p = ns[program.upper()]()
    p.run = p._run_
    p.v = lambda name: getattr(p, name.lower())
    p.set = lambda **kv: [setattr(p, k.lower(), val) for k, val in kv.items()]
    return p


if __name__ == "__main__":
    import sys
    here = os.path.dirname(os.path.abspath(__file__))
    p = load(os.path.join(here, "..", "src"))
    for _ in range(int(sys.argv[1]) if len(sys.argv) > 1 else 10):
        p.run()
    print("ok: model time", p.v("MT"), "s, Station 1 level", round(p.v("S1W_Lvl"), 3), "m")
