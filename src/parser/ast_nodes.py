"""AST node definitions (the contract between parser, semantics and codegen).

Invariants:
* Every node carries the ``line``/``col`` of the token that starts it.
* The parser fills only syntactic fields.  The semantic analyzer fills
  ``Expr.type`` ("int" | "bool") and ``VarDecl.storage`` / ``Name.storage``
  (the unique TAC name of the variable).  Codegen requires both.
"""

from dataclasses import dataclass, field, fields
from typing import List, Optional


@dataclass
class Node:
    line: int
    col: int

    def to_dict(self) -> dict:
        out = {"node": type(self).__name__}
        for f in fields(self):
            value = getattr(self, f.name)
            if isinstance(value, Node):
                value = value.to_dict()
            elif isinstance(value, list):
                value = [v.to_dict() if isinstance(v, Node) else v for v in value]
            out[f.name] = value
        return out


# ---------------------------------------------------------------- expressions
@dataclass
class Expr(Node):
    pass


@dataclass
class IntLiteral(Expr):
    value: int
    type: Optional[str] = None


@dataclass
class BoolLiteral(Expr):
    value: bool
    type: Optional[str] = None


@dataclass
class Name(Expr):
    ident: str
    type: Optional[str] = None
    storage: Optional[str] = None


@dataclass
class Unary(Expr):
    op: str            # "-" | "!"
    operand: Expr
    type: Optional[str] = None


@dataclass
class Binary(Expr):
    op: str            # + - * / < <= > >= == != && ||
    left: Expr
    right: Expr
    type: Optional[str] = None
    op_line: int = 0   # position of the operator itself (line/col = start of
    op_col: int = 0    # the whole expression, i.e. of its left operand)


# ----------------------------------------------------------------- statements
@dataclass
class Stmt(Node):
    pass


@dataclass
class VarDecl(Stmt):
    var_type: str      # "int" | "bool"
    ident: str
    storage: Optional[str] = None


@dataclass
class Assign(Stmt):
    target: Name
    value: Expr


@dataclass
class If(Stmt):
    cond: Expr
    then_branch: "Block"
    else_branch: Optional["Block"] = None


@dataclass
class While(Stmt):
    cond: Expr
    body: "Block"


@dataclass
class Print(Stmt):
    value: Expr


@dataclass
class Block(Stmt):
    stmts: List[Stmt] = field(default_factory=list)


@dataclass
class Program(Node):
    stmts: List[Stmt] = field(default_factory=list)
