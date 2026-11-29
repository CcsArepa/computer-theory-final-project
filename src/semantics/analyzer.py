"""Semantic analyzer: scoped symbol table + static type checking.

Checks performed (all errors are collected, not just the first):
  S1  identifiers must be declared before use
  S2  no duplicate declaration in the same scope (shadowing in an inner
      block is allowed)
  S3  assignment: type(value) == type(variable)
  S4  operators: arithmetic int x int -> int; relational int x int -> bool;
      == / != operands of the same type -> bool; && || ! on bool; unary - int
  S5  if / while conditions must be bool

Side effects on the AST (the contract consumed by codegen):
  * every Expr gets ``.type``
  * every VarDecl/Name gets ``.storage``: a program-unique variable name.
    Shadowed variables are renamed ``x_1``, ``x_2`` ... so the flat TAC
    namespace never confuses two different declarations.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from common.diagnostics import CompileError, Diagnostic, DiagnosticBag
from parser import ast_nodes as A

ARITH = {"+", "-", "*", "/"}
RELATIONAL = {"<", "<=", ">", ">="}
EQUALITY = {"==", "!="}
LOGICAL = {"&&", "||"}


@dataclass
class Symbol:
    name: str
    type: str
    storage: str
    line: int
    col: int
    scope_depth: int

    def to_dict(self):
        return self.__dict__.copy()


@dataclass
class SemanticResult:
    program: A.Program
    symbols: List[Symbol]
    diagnostics: List[Diagnostic] = field(default_factory=list)

    def summary(self) -> dict:
        prefixes = {"undeclared": "Undeclared variables", "duplicate": "Duplicate declarations",
                    "type": "Type errors", "invalid condition": "Invalid conditions"}
        counts = {label: 0 for label in prefixes.values()}
        for d in self.diagnostics:
            for prefix, label in prefixes.items():
                if d.message.startswith(prefix):
                    counts[label] += 1
        return counts

    def to_dict(self) -> dict:
        return {
            "status": "PASSED" if not self.diagnostics else "FAILED",
            "summary": self.summary(),
            "symbols": [s.to_dict() for s in self.symbols],
            "errors": [d.to_dict() for d in self.diagnostics],
        }


class Analyzer:
    def __init__(self):
        self.scopes: List[Dict[str, Symbol]] = [{}]
        self.all_symbols: List[Symbol] = []
        self.storage_count: Dict[str, int] = {}
        self.errors = DiagnosticBag()

    # ---------------------------------------------------------- scopes
    def lookup(self, ident: str) -> Optional[Symbol]:
        for scope in reversed(self.scopes):
            if ident in scope:
                return scope[ident]
        return None

    def declare(self, decl: A.VarDecl):
        scope = self.scopes[-1]
        if decl.ident in scope:
            prev = scope[decl.ident]
            self.errors.add("semantic", f"duplicate declaration of '{decl.ident}'",
                            decl.line, decl.col,
                            f"already declared at line {prev.line} in this scope")
            decl.storage = prev.storage
            return
        n = self.storage_count.get(decl.ident, 0)
        self.storage_count[decl.ident] = n + 1
        storage = decl.ident if n == 0 else f"{decl.ident}_{n}"
        sym = Symbol(decl.ident, decl.var_type, storage, decl.line, decl.col,
                     len(self.scopes) - 1)
        scope[decl.ident] = sym
        self.all_symbols.append(sym)
        decl.storage = storage

    # ------------------------------------------------------ statements
    def visit_program(self, prog: A.Program):
        for s in prog.stmts:
            self.stmt(s)

    def stmt(self, s: A.Stmt):
        if isinstance(s, A.VarDecl):
            self.declare(s)
        elif isinstance(s, A.Assign):
            sym = self.resolve(s.target)
            value_type = self.expr(s.value)
            if sym and value_type and sym.type != value_type:
                self.errors.add("semantic",
                                f"type mismatch: cannot assign {value_type} to "
                                f"'{sym.name}' of type {sym.type}",
                                s.value.line, s.value.col,
                                f"'{sym.name}' was declared {sym.type} at line {sym.line}")
        elif isinstance(s, A.If):
            self.condition(s.cond, "if")
            self.block(s.then_branch)
            if s.else_branch:
                self.block(s.else_branch)
        elif isinstance(s, A.While):
            self.condition(s.cond, "while")
            self.block(s.body)
        elif isinstance(s, A.Print):
            self.expr(s.value)
        elif isinstance(s, A.Block):
            self.block(s)

    def block(self, b: A.Block):
        self.scopes.append({})
        for s in b.stmts:
            self.stmt(s)
        self.scopes.pop()

    def condition(self, cond: A.Expr, keyword: str):
        t = self.expr(cond)
        if t and t != "bool":
            self.errors.add("semantic",
                            f"invalid condition: {keyword} condition must be bool, found {t}",
                            cond.line, cond.col,
                            "use a comparison such as x != 0")

    def resolve(self, name: A.Name) -> Optional[Symbol]:
        sym = self.lookup(name.ident)
        if sym is None:
            self.errors.add("semantic", f"undeclared identifier '{name.ident}'",
                            name.line, name.col,
                            f"declare it first, e.g. 'int {name.ident};'")
            return None
        name.storage = sym.storage
        name.type = sym.type
        return sym

    # ----------------------------------------------------- expressions
    def expr(self, e: A.Expr) -> Optional[str]:
        """Returns the type of ``e`` (or None if it already has an error)."""
        if isinstance(e, A.IntLiteral):
            e.type = "int"
        elif isinstance(e, A.BoolLiteral):
            e.type = "bool"
        elif isinstance(e, A.Name):
            sym = self.resolve(e)
            e.type = sym.type if sym else None
        elif isinstance(e, A.Unary):
            t = self.expr(e.operand)
            want = "int" if e.op == "-" else "bool"
            if t and t != want:
                self.type_error(e, f"type error: operator '{e.op}' expects {want}, found {t}")
                e.type = None
            else:
                e.type = want if t else None
        elif isinstance(e, A.Binary):
            lt, rt = self.expr(e.left), self.expr(e.right)
            e.type = self.binary_type(e, lt, rt)
        return e.type

    def binary_type(self, e: A.Binary, lt, rt) -> Optional[str]:
        if lt is None or rt is None:
            return None
        if e.op in ARITH or e.op in RELATIONAL:
            if lt == rt == "int":
                return "int" if e.op in ARITH else "bool"
            self.type_error(e, f"type error: operator '{e.op}' expects int operands, "
                               f"found {lt} and {rt}")
            return None
        if e.op in EQUALITY:
            if lt == rt:
                return "bool"
            self.type_error(e, f"type error: cannot compare {lt} with {rt} using '{e.op}'")
            return None
        if e.op in LOGICAL:
            if lt == rt == "bool":
                return "bool"
            self.type_error(e, f"type error: operator '{e.op}' expects bool operands, "
                               f"found {lt} and {rt}")
            return None
        return None

    def type_error(self, e: A.Expr, msg: str):
        # Operator errors point at the operator, not at the left operand.
        line = getattr(e, "op_line", 0) or e.line
        col = getattr(e, "op_col", 0) or e.col
        self.errors.add("semantic", msg, line, col)


def analyze(program: A.Program) -> SemanticResult:
    """Annotates ``program`` in place. Raises CompileError if any check fails."""
    an = Analyzer()
    an.visit_program(program)
    result = SemanticResult(program, an.all_symbols, list(an.errors.items))
    if an.errors:
        err = CompileError(an.errors.items)
        err.result = result
        raise err
    return result
