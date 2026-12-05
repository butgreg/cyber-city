"""A small IEC 61131-3 Structured Text interpreter for the subset used in water/plc/.

Purpose: run the *same* .st file that OpenPLC runs, so the program can be
unit-tested in Python and the demo can run on a PC without OpenPLC.
It is not a full IEC compiler. OpenPLC (STruC++) remains the real target.

Supported:
  FUNCTION_BLOCK / PROGRAM / CONFIGURATION (one cyclic task)
  VAR, VAR_INPUT, VAR_OUTPUT, VAR CONSTANT, AT %IX/%QX/%IW/%QW/%MW locations
  BOOL, INT, DINT, WORD, REAL, TIME, ARRAY[a..b] OF <elementary>, TON, user FBs
  := assignments, IF/ELSIF/ELSE, FB calls with named inputs, empty statements
  operators: OR XOR AND & NOT = <> < > <= >= + - * / MOD
  functions: MIN MAX ABS SHL SHR and *_TO_* conversions between INT/DINT/REAL/WORD
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

# --------------------------------------------------------------------------- lexer
TOKEN_RE = re.compile(r"""
    (?P<ws>\s+|\(\*.*?\*\)|//[^\n]*) |
    (?P<time>T\#[0-9a-z_.]+) |
    (?P<hex>16\#[0-9A-Fa-f_]+) |
    (?P<real>\d+\.\d+(?:[eE][+-]?\d+)?) |
    (?P<int>\d+) |
    (?P<loc>%[IQM][XWD]?\d+(?:\.\d+)?) |
    (?P<id>[A-Za-z_][A-Za-z0-9_]*) |
    (?P<op>:=|<>|<=|>=|\.\.|[-+*/=<>():;,.\[\]&])
""", re.S | re.X | re.I)

KEYWORDS = {"AND", "OR", "XOR", "NOT", "MOD", "IF", "THEN", "ELSIF", "ELSE", "END_IF", "TRUE",
            "FALSE", "AT", "OF", "ARRAY"}


@dataclass
class Tok:
    kind: str
    val: str
    line: int


def tokenize(src: str) -> list[Tok]:
    toks, pos, line = [], 0, 1
    while pos < len(src):
        m = TOKEN_RE.match(src, pos)
        if not m:
            raise SyntaxError(f"line {line}: cannot read {src[pos:pos + 20]!r}")
        kind = m.lastgroup
        text = m.group()
        if kind != "ws":
            if kind == "id" and text.upper() in KEYWORDS:
                kind, text = "kw", text.upper()
            toks.append(Tok(kind, text, line))
        line += text.count("\n")
        pos = m.end()
    toks.append(Tok("eof", "", line))
    return toks


def parse_time(text: str) -> int:
    """T#1s, T#100ms, T#1m30s -> milliseconds."""
    total = 0.0
    for num, unit in re.findall(r"(\d+(?:\.\d+)?)(ms|s|m|h|d)", text[2:].lower().replace("_", "")):
        total += float(num) * {"ms": 1, "s": 1000, "m": 60000, "h": 3600000, "d": 86400000}[unit]
    return int(total)


# --------------------------------------------------------------------------- AST
@dataclass
class VarDecl:
    name: str
    type: object            # str, or ("ARRAY", lo, hi, elem)
    init: object = None     # expression or None
    loc: str | None = None
    kind: str = "VAR"


@dataclass
class POU:
    kind: str               # FUNCTION_BLOCK or PROGRAM
    name: str
    vars: list[VarDecl]
    body: list


@dataclass
class Program:
    pous: dict
    task_ms: int = 100
    main: str | None = None


# --------------------------------------------------------------------------- parser
class Parser:
    def __init__(self, src: str):
        self.t = tokenize(src)
        self.i = 0

    # helpers
    def peek(self, k=0) -> Tok:
        return self.t[self.i + k]

    def at(self, *vals) -> bool:
        return self.peek().val.upper() in vals

    def eat(self, val=None) -> Tok:
        tok = self.peek()
        if val is not None and tok.val.upper() != val:
            raise SyntaxError(f"line {tok.line}: expected {val}, found {tok.val!r}")
        self.i += 1
        return tok

    def ident(self) -> str:
        tok = self.eat()
        if tok.kind != "id":
            raise SyntaxError(f"line {tok.line}: expected a name, found {tok.val!r}")
        return tok.val

    # top level
    def parse(self) -> Program:
        prog = Program({})
        while self.peek().kind != "eof":
            word = self.peek().val.upper()
            if word in ("FUNCTION_BLOCK", "PROGRAM"):
                pou = self.pou(word)
                prog.pous[pou.name] = pou
            elif word == "CONFIGURATION":
                self.configuration(prog)
            else:
                raise SyntaxError(f"line {self.peek().line}: unexpected {self.peek().val!r}")
        if prog.main is None:
            progs = [p for p in prog.pous.values() if p.kind == "PROGRAM"]
            prog.main = progs[0].name
        return prog

    def configuration(self, prog: Program):
        self.eat("CONFIGURATION")
        while not self.at("END_CONFIGURATION"):
            tok = self.eat()
            if tok.val.upper() == "INTERVAL":
                self.eat(":=")
                prog.task_ms = parse_time(self.eat().val)
            elif tok.val.upper() == "PROGRAM":
                self.ident()
                while not self.at(":"):
                    self.eat()
                self.eat(":")
                prog.main = self.ident()
        self.eat("END_CONFIGURATION")

    def pou(self, kind: str) -> POU:
        self.eat(kind)
        name = self.ident()
        decls = []
        while self.at("VAR", "VAR_INPUT", "VAR_OUTPUT"):
            sect = self.eat().val.upper()
            if self.at("CONSTANT", "RETAIN"):
                self.eat()
            while not self.at("END_VAR"):
                decls.append(self.var_decl(sect))
            self.eat("END_VAR")
        body = self.statements({"END_" + kind})
        self.eat("END_" + kind)
        return POU(kind, name, decls, body)

    def var_decl(self, sect: str) -> VarDecl:
        name = self.ident()
        loc = None
        if self.at("AT"):
            self.eat()
            loc = self.eat().val.upper()
        self.eat(":")
        typ = self.type_spec()
        init = None
        if self.at(":="):
            self.eat()
            init = self.expr()
        self.eat(";")
        return VarDecl(name, typ, init, loc, sect)

    def type_spec(self):
        if self.at("ARRAY"):
            self.eat()
            self.eat("[")
            lo = self.signed_int()
            self.eat("..")
            hi = self.signed_int()
            self.eat("]")
            self.eat("OF")
            return ("ARRAY", lo, hi, self.ident().upper())
        return self.ident()

    def signed_int(self) -> int:
        neg = False
        if self.at("-"):
            self.eat()
            neg = True
        v = int(self.eat().val)
        return -v if neg else v

    # statements
    def statements(self, enders: set) -> list:
        out = []
        while not self.at(*enders):
            st = self.statement()
            if st is not None:
                out.append(st)
        return out

    def statement(self):
        if self.at(";"):
            self.eat()
            return None
        if self.at("IF"):
            return self.if_stmt()
        target = self.designator()
        if self.at("("):
            args = self.call_args()
            self.eat(";")
            return ("call", target, args)
        self.eat(":=")
        value = self.expr()
        self.eat(";")
        return ("assign", target, value)

    def if_stmt(self):
        branches = []
        self.eat("IF")
        cond = self.expr()
        self.eat("THEN")
        branches.append((cond, self.statements({"ELSIF", "ELSE", "END_IF"})))
        while self.at("ELSIF"):
            self.eat()
            cond = self.expr()
            self.eat("THEN")
            branches.append((cond, self.statements({"ELSIF", "ELSE", "END_IF"})))
        other = []
        if self.at("ELSE"):
            self.eat()
            other = self.statements({"END_IF"})
        self.eat("END_IF")
        self.eat(";")
        return ("if", branches, other)

    def call_args(self) -> list:
        self.eat("(")
        args = []
        while not self.at(")"):
            name = self.ident()
            self.eat(":=")
            args.append((name, self.expr()))
            if self.at(","):
                self.eat()
        self.eat(")")
        return args

    def designator(self):
        """name, name.member, name[expr]"""
        node = ("var", self.ident())
        while True:
            if self.at(".") and self.peek(1).kind == "id":
                self.eat()
                node = ("member", node, self.ident())
            elif self.at("["):
                self.eat()
                idx = self.expr()
                self.eat("]")
                node = ("index", node, idx)
            else:
                return node

    # expressions, lowest precedence first
    def expr(self):
        return self.binary(0)

    LEVELS = [("OR",), ("XOR",), ("AND", "&"), ("=", "<>"), ("<", ">", "<=", ">="), ("+", "-"),
              ("*", "/", "MOD")]

    def binary(self, level: int):
        if level == len(self.LEVELS):
            return self.unary()
        left = self.binary(level + 1)
        while self.at(*self.LEVELS[level]):
            op = self.eat().val.upper()
            right = self.binary(level + 1)
            left = ("bin", "AND" if op == "&" else op, left, right)
        return left

    def unary(self):
        if self.at("NOT"):
            self.eat()
            return ("not", self.unary())
        if self.at("-"):
            self.eat()
            return ("neg", self.unary())
        return self.primary()

    def primary(self):
        tok = self.peek()
        if tok.val == "(":
            self.eat()
            e = self.expr()
            self.eat(")")
            return e
        if tok.kind == "kw" and tok.val in ("TRUE", "FALSE"):
            self.eat()
            return ("const", tok.val == "TRUE")
        if tok.kind == "int":
            self.eat()
            return ("const", int(tok.val))
        if tok.kind == "real":
            self.eat()
            return ("const", float(tok.val))
        if tok.kind == "hex":
            self.eat()
            return ("const", int(tok.val[3:].replace("_", ""), 16))
        if tok.kind == "time":
            self.eat()
            return ("const", parse_time(tok.val))
        if tok.kind == "id":
            if self.peek(1).val == "(":
                name = self.eat().val.upper()
                self.eat("(")
                args = []
                while not self.at(")"):
                    args.append(self.expr())
                    if self.at(","):
                        self.eat()
                self.eat(")")
                return ("func", name, args)
            return self.designator()
        raise SyntaxError(f"line {tok.line}: unexpected {tok.val!r} in an expression")


# --------------------------------------------------------------------------- runtime
INT_TYPES = {"SINT": (8, True), "INT": (16, True), "DINT": (32, True), "LINT": (64, True),
             "USINT": (8, False), "UINT": (16, False), "UDINT": (32, False),
             "BYTE": (8, False), "WORD": (16, False), "DWORD": (32, False)}


def coerce(typ, value):
    if isinstance(typ, tuple):
        return value
    t = typ.upper()
    if t == "BOOL":
        return bool(value)
    if t in INT_TYPES:
        bits, signed = INT_TYPES[t]
        v = int(value) & ((1 << bits) - 1)
        if signed and v >= 1 << (bits - 1):
            v -= 1 << bits
        return v
    if t in ("REAL", "LREAL"):
        return float(value)
    if t == "TIME":
        return int(value)
    return value


def default_for(typ):
    if isinstance(typ, tuple):
        return None
    t = typ.upper()
    if t == "BOOL":
        return False
    if t in ("REAL", "LREAL"):
        return 0.0
    return 0


class Instance:
    """Variables of one PROGRAM or FUNCTION_BLOCK instance."""

    def __init__(self, interp: "Interpreter", pou: POU | None, builtin: str | None = None):
        self.pou = pou
        self.builtin = builtin
        self.types: dict[str, object] = {}
        self.vals: dict[str, object] = {}
        self.locs: dict[str, str] = {}
        if builtin == "TON":
            self.types = {"IN": "BOOL", "PT": "TIME", "Q": "BOOL", "ET": "TIME"}
            self.vals = {"IN": False, "PT": 0, "Q": False, "ET": 0, "_start": None}
            return
        for d in pou.vars:
            key = d.name.upper()
            self.types[key] = d.type
            if d.loc:
                self.locs[key] = d.loc
            self.vals[key] = interp.make_value(d.type)
        for d in pou.vars:
            if d.init is not None:
                self.vals[d.name.upper()] = coerce(d.type, interp.eval(d.init, self))


class Interpreter:
    def __init__(self, src: str, io=None):
        self.program = Parser(src).parse()
        self.pous = {k.upper(): v for k, v in self.program.pous.items()}
        self.now_ms = 0
        self.io = io            # object with get(loc) and set(loc, value)
        self.main = Instance(self, self.pous[self.program.main.upper()])

    @property
    def task_ms(self) -> int:
        return self.program.task_ms

    def make_value(self, typ):
        if isinstance(typ, tuple):
            _, lo, hi, elem = typ
            return {"lo": lo, "elem": elem, "data": [default_for(elem) for _ in range(hi - lo + 1)]}
        t = typ.upper()
        if t == "TON":
            return Instance(self, None, "TON")
        if t in self.pous:
            return Instance(self, self.pous[t])
        return default_for(t)

    # ---- one scan
    def scan(self, dt_ms: int | None = None):
        self.now_ms += self.task_ms if dt_ms is None else dt_ms
        inst = self.main
        if self.io:
            for name, loc in inst.locs.items():
                if loc[1] == "I" or loc[1] == "M":
                    inst.vals[name] = coerce(inst.types[name], self.io.get(loc))
        self.run(inst.pou.body, inst)
        if self.io:
            for name, loc in inst.locs.items():
                if loc[1] in ("Q", "M"):
                    self.io.set(loc, inst.vals[name])

    def var(self, name: str):
        return self.main.vals[name.upper()]

    def set_var(self, name: str, value):
        self.main.vals[name.upper()] = coerce(self.main.types[name.upper()], value)

    # ---- statements
    def run(self, stmts, inst: Instance):
        for st in stmts:
            kind = st[0]
            if kind == "assign":
                self.store(st[1], self.eval(st[2], inst), inst)
            elif kind == "if":
                for cond, body in st[1]:
                    if self.eval(cond, inst):
                        self.run(body, inst)
                        break
                else:
                    self.run(st[2], inst)
            elif kind == "call":
                fb = self.lookup(st[1], inst)
                for name, e in st[2]:
                    fb.vals[name.upper()] = coerce(fb.types[name.upper()], self.eval(e, inst))
                self.call_fb(fb)

    def call_fb(self, fb: Instance):
        if fb.builtin == "TON":
            v = fb.vals
            if not v["IN"]:
                v["_start"], v["Q"], v["ET"] = None, False, 0
            else:
                if v["_start"] is None:
                    v["_start"] = self.now_ms
                v["ET"] = min(self.now_ms - v["_start"], v["PT"])
                v["Q"] = self.now_ms - v["_start"] >= v["PT"]
            return
        self.run(fb.pou.body, fb)

    def lookup(self, node, inst: Instance):
        kind = node[0]
        if kind == "var":
            key = node[1].upper()
            if key not in inst.vals:
                raise NameError(f"unknown variable {node[1]} in {inst.pou.name if inst.pou else 'TON'}")
            return inst.vals[key]
        if kind == "member":
            obj = self.lookup(node[1], inst)
            return obj.vals[node[2].upper()]
        if kind == "index":
            arr = self.lookup(node[1], inst)
            return arr["data"][int(self.eval(node[2], inst)) - arr["lo"]]
        raise TypeError(node)

    def store(self, node, value, inst: Instance):
        kind = node[0]
        if kind == "var":
            key = node[1].upper()
            if key not in inst.vals:
                raise NameError(f"unknown variable {node[1]}")
            inst.vals[key] = coerce(inst.types[key], value)
        elif kind == "index":
            arr = self.lookup(node[1], inst)
            arr["data"][int(self.eval(node[2], inst)) - arr["lo"]] = coerce(arr["elem"], value)
        elif kind == "member":
            obj = self.lookup(node[1], inst)
            obj.vals[node[2].upper()] = coerce(obj.types[node[2].upper()], value)

    # ---- expressions
    def eval(self, e, inst: Instance):
        kind = e[0]
        if kind == "const":
            return e[1]
        if kind in ("var", "member", "index"):
            return self.lookup(e, inst)
        if kind == "not":
            v = self.eval(e[1], inst)
            return (not v) if isinstance(v, bool) else (~v & 0xFFFF)
        if kind == "neg":
            return -self.eval(e[1], inst)
        if kind == "func":
            return self.func(e[1], [self.eval(a, inst) for a in e[2]])
        op, a, b = e[1], self.eval(e[2], inst), self.eval(e[3], inst)
        if op in ("AND", "OR", "XOR"):
            if isinstance(a, bool) and isinstance(b, bool):
                return {"AND": a and b, "OR": a or b, "XOR": a != b}[op]
            a, b = int(a), int(b)
            return {"AND": a & b, "OR": a | b, "XOR": a ^ b}[op]
        if op == "=":
            return a == b
        if op == "<>":
            return a != b
        if op == "<":
            return a < b
        if op == ">":
            return a > b
        if op == "<=":
            return a <= b
        if op == ">=":
            return a >= b
        if op == "+":
            return a + b
        if op == "-":
            return a - b
        if op == "*":
            return a * b
        if op == "/":
            if isinstance(a, int) and isinstance(b, int) and not isinstance(a, bool):
                return int(a / b) if b else 0
            return a / b if b else 0.0
        if op == "MOD":
            return int(math.fmod(a, b)) if b else 0
        raise ValueError(op)

    @staticmethod
    def func(name: str, args: list):
        if name == "MIN":
            return min(args)
        if name == "MAX":
            return max(args)
        if name == "ABS":
            return abs(args[0])
        if name == "SHL":
            return (int(args[0]) << int(args[1])) & 0xFFFF
        if name == "SHR":
            return (int(args[0]) & 0xFFFF) >> int(args[1])
        m = re.fullmatch(r"([A-Z]+)_TO_([A-Z]+)", name)
        if m:
            src, dst = m.groups()
            v = args[0]
            if dst in ("REAL", "LREAL"):
                return float(v)
            if dst == "BOOL":
                return bool(v)
            if src in ("REAL", "LREAL"):
                v = round(v)
            return coerce(dst, v)
        raise NameError(f"function {name} is not supported by st_interp")
