"""TAC interpreter (the runtime of the Mini-Lang toolchain).

Reads the *textual* .tac format, so the file on disk is the only contract
between the compiler and the runner.  Execution model:

  1. load:  parse every line into an instruction tuple, record label -> pc
  2. run:   fetch / decode / execute with a program counter; jumps set pc
  3. stop:  pc runs off the end of the program

Memory is a single dict (name -> value) holding variables and temporaries.
Integers are Python ints; division truncates toward zero (C semantics).
A step limit guards against non-terminating programs.
"""

import re
from typing import Callable, Dict, List, Optional, Tuple

DEFAULT_STEP_LIMIT = 1_000_000

_IDENT = r"[A-Za-z_][A-Za-z0-9_]*"
_OPERAND = rf"(?:{_IDENT}|-?[0-9]+)"
_RELOP = r"(?:<=|>=|==|!=|<|>)"
_BINOP = r"(?:<=|>=|==|!=|<|>|\+|-|\*|/)"

PATTERNS = [
    ("decl",    re.compile(rf"^(int|bool)\s+({_IDENT})$")),
    ("label",   re.compile(rf"^({_IDENT}):$")),
    ("goto",    re.compile(rf"^goto\s+({_IDENT})$")),
    ("condrel", re.compile(rf"^(if|ifFalse)\s+({_OPERAND})\s*({_RELOP})\s*({_OPERAND})\s+goto\s+({_IDENT})$")),
    ("cond",    re.compile(rf"^(if|ifFalse)\s+({_OPERAND})\s+goto\s+({_IDENT})$")),
    ("print",   re.compile(rf"^print\s+({_OPERAND})$")),
    ("binop",   re.compile(rf"^({_IDENT})\s*:=\s*({_OPERAND})\s*({_BINOP})\s*({_OPERAND})$")),
    ("unop",    re.compile(rf"^({_IDENT})\s*:=\s*([!-])\s*({_IDENT}|[0-9]+)$")),
    ("copy",    re.compile(rf"^({_IDENT})\s*:=\s*({_OPERAND})$")),
]


class TacRuntimeError(Exception):
    def __init__(self, message: str, line: int):
        super().__init__(f"line {line}: runtime error: {message}")
        self.line = line


Instruction = Tuple[str, tuple, int]   # (kind, groups, source line)


def load_tac(text: str) -> Tuple[List[Instruction], Dict[str, int]]:
    program: List[Instruction] = []
    labels: Dict[str, int] = {}
    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        # Allow "L1: x := 1" (label and instruction on one line).
        m = re.match(rf"^({_IDENT}):\s+(.+)$", line)
        if m and not line.startswith(("if", "goto")):
            labels[m.group(1)] = len(program)
            line = m.group(2)
        for kind, pattern in PATTERNS:
            match = pattern.match(line)
            if match:
                if kind == "label":
                    if match.group(1) in labels:
                        raise TacRuntimeError(f"duplicate label {match.group(1)}", lineno)
                    labels[match.group(1)] = len(program)
                else:
                    program.append((kind, match.groups(), lineno))
                break
        else:
            raise TacRuntimeError(f"malformed instruction '{line}'", lineno)
    for kind, groups, lineno in program:
        target = {"goto": 0, "condrel": 4, "cond": 2}.get(kind)
        if target is not None and groups[target] not in labels:
            raise TacRuntimeError(f"undefined label {groups[target]}", lineno)
    return program, labels


def _div(a: int, b: int, line: int) -> int:
    if b == 0:
        raise TacRuntimeError("division by zero", line)
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b >= 0) else -q


ARITH: Dict[str, Callable] = {
    "+": lambda a, b, l: a + b,
    "-": lambda a, b, l: a - b,
    "*": lambda a, b, l: a * b,
    "/": _div,
    "<": lambda a, b, l: a < b,
    "<=": lambda a, b, l: a <= b,
    ">": lambda a, b, l: a > b,
    ">=": lambda a, b, l: a >= b,
    "==": lambda a, b, l: a == b,
    "!=": lambda a, b, l: a != b,
}


def format_value(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    return str(v)


def run_tac(text: str, step_limit: int = DEFAULT_STEP_LIMIT,
            out: Optional[Callable[[str], None]] = None) -> List[str]:
    """Execute TAC text. Returns the printed lines (also sent to ``out``)."""
    program, labels = load_tac(text)
    memory: Dict[str, object] = {}
    printed: List[str] = []

    def value(operand: str, line: int):
        if operand == "true":
            return True
        if operand == "false":
            return False
        if re.fullmatch(r"-?[0-9]+", operand):
            return int(operand)
        if operand not in memory:
            raise TacRuntimeError(f"read of undefined name '{operand}'", line)
        return memory[operand]

    pc, steps = 0, 0
    while pc < len(program):
        steps += 1
        if steps > step_limit:
            raise TacRuntimeError(f"step limit {step_limit} exceeded (infinite loop?)",
                                  program[pc][2])
        kind, g, line = program[pc]
        pc += 1
        if kind == "decl":
            memory[g[1]] = 0 if g[0] == "int" else False
        elif kind == "copy":
            memory[g[0]] = value(g[1], line)
        elif kind == "binop":
            memory[g[0]] = ARITH[g[2]](value(g[1], line), value(g[3], line), line)
        elif kind == "unop":
            v = value(g[2], line)
            memory[g[0]] = (not v) if g[1] == "!" else -v
        elif kind == "goto":
            pc = labels[g[0]]
        elif kind == "condrel":
            holds = ARITH[g[2]](value(g[1], line), value(g[3], line), line)
            if holds == (g[0] == "if"):
                pc = labels[g[4]]
        elif kind == "cond":
            if bool(value(g[1], line)) == (g[0] == "if"):
                pc = labels[g[2]]
        elif kind == "print":
            text_out = format_value(value(g[0], line))
            printed.append(text_out)
            if out:
                out(text_out)
    return printed
