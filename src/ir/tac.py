"""Three-Address Code (TAC) instruction set.

Textual form (one instruction per line, ``#`` starts a comment):

    int x | bool b              declare variable, initialised to 0 / false
    x := a                      copy
    x := a op b                 op in  + - * / < <= > >= == !=
    x := op a                   op in  - !
    goto L                      unconditional jump
    if a relop b goto L         conditional jump when the relation holds
    ifFalse a relop b goto L    conditional jump when the relation fails
    if a goto L                 jump when bool a is true
    ifFalse a goto L            jump when bool a is false
    L:                          label definition
    print a                     write value of a followed by a newline

Operands: variable names, temporaries (t1, t2, ...), integer literals,
``true``/``false``.  At most three addresses appear per instruction.
"""

from dataclasses import dataclass
from typing import Optional


@dataclass
class Instr:
    op: str                    # decl | copy | binop | unop | goto | if | iffalse | label | print
    dest: Optional[str] = None
    a: Optional[str] = None
    operator: Optional[str] = None
    b: Optional[str] = None
    label: Optional[str] = None

    def __str__(self) -> str:
        if self.op == "decl":
            return f"{self.operator} {self.dest}"
        if self.op == "copy":
            return f"{self.dest} := {self.a}"
        if self.op == "binop":
            return f"{self.dest} := {self.a} {self.operator} {self.b}"
        if self.op == "unop":
            return f"{self.dest} := {self.operator}{self.a}"
        if self.op == "goto":
            return f"goto {self.label}"
        if self.op in ("if", "iffalse"):
            kw = "if" if self.op == "if" else "ifFalse"
            cond = self.a if self.operator is None else f"{self.a} {self.operator} {self.b}"
            return f"{kw} {cond} goto {self.label}"
        if self.op == "label":
            return f"{self.label}:"
        if self.op == "print":
            return f"print {self.a}"
        raise ValueError(f"unknown TAC op {self.op}")
