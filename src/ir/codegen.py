"""AST -> TAC code generator (syntax-directed translation).

Pre-condition: the AST has passed semantic analysis, so every expression
has ``.type`` and every name has ``.storage``.  Codegen never reports
user errors; a missing annotation is an internal bug (AssertionError).

Key schemes
  * gen_expr(e)  -> operand string; emits code that leaves e's value there.
  * jump_if(e, L, when) -> emits *jumping code*: control goes to L iff the
    value of e equals ``when``; otherwise it falls through.  && and || are
    translated here with short-circuit evaluation, so the right operand
    is never evaluated when the left already decides the result.
"""

from typing import List

from parser import ast_nodes as A
from .tac import Instr

RELOPS = {"<", "<=", ">", ">=", "==", "!="}


class CodeGen:
    def __init__(self):
        self.code: List[Instr] = []
        self.temp_count = 0
        self.label_count = 0

    # --------------------------------------------------------- helpers
    def new_temp(self) -> str:
        self.temp_count += 1
        return f"t{self.temp_count}"

    def new_label(self) -> str:
        self.label_count += 1
        return f"L{self.label_count}"

    def emit(self, **kw):
        self.code.append(Instr(**kw))

    # ------------------------------------------------------ statements
    def program(self, prog: A.Program):
        for s in prog.stmts:
            self.stmt(s)

    def stmt(self, s: A.Stmt):
        if isinstance(s, A.VarDecl):
            assert s.storage, "codegen requires semantic annotations"
            self.emit(op="decl", dest=s.storage, operator=s.var_type)
        elif isinstance(s, A.Assign):
            self.emit(op="copy", dest=s.target.storage, a=self.gen_expr(s.value))
        elif isinstance(s, A.Print):
            self.emit(op="print", a=self.gen_expr(s.value))
        elif isinstance(s, A.Block):
            for inner in s.stmts:
                self.stmt(inner)
        elif isinstance(s, A.If):
            self.if_stmt(s)
        elif isinstance(s, A.While):
            self.while_stmt(s)

    def if_stmt(self, s: A.If):
        if s.else_branch is None:
            end = self.new_label()
            self.jump_if(s.cond, end, when=False)   # skip 'then' if cond is false
            self.stmt(s.then_branch)
            self.emit(op="label", label=end)
            return
        then_label, end = self.new_label(), self.new_label()
        self.jump_if(s.cond, then_label, when=True)
        self.stmt(s.else_branch)                    # fall-through = else part
        self.emit(op="goto", label=end)
        self.emit(op="label", label=then_label)
        self.stmt(s.then_branch)
        self.emit(op="label", label=end)

    def while_stmt(self, s: A.While):
        start, end = self.new_label(), self.new_label()
        self.emit(op="label", label=start)
        self.jump_if(s.cond, end, when=False)       # exit test at the top
        self.stmt(s.body)
        self.emit(op="goto", label=start)
        self.emit(op="label", label=end)

    # ----------------------------------------------------- expressions
    def gen_expr(self, e: A.Expr) -> str:
        if isinstance(e, A.IntLiteral):
            return str(e.value)
        if isinstance(e, A.BoolLiteral):
            return "true" if e.value else "false"
        if isinstance(e, A.Name):
            assert e.storage, "codegen requires semantic annotations"
            return e.storage
        if isinstance(e, A.Unary):
            operand = self.gen_expr(e.operand)
            t = self.new_temp()
            self.emit(op="unop", dest=t, operator=e.op, a=operand)
            return t
        if isinstance(e, A.Binary):
            if e.op in ("&&", "||"):
                return self.materialize_bool(e)
            left = self.gen_expr(e.left)
            right = self.gen_expr(e.right)
            t = self.new_temp()
            self.emit(op="binop", dest=t, a=left, operator=e.op, b=right)
            return t
        raise AssertionError(f"unknown expression {e!r}")

    def materialize_bool(self, e: A.Expr) -> str:
        """Value of a short-circuit expression: t := true/false via jumps."""
        t, false_label, end = self.new_temp(), self.new_label(), self.new_label()
        self.jump_if(e, false_label, when=False)
        self.emit(op="copy", dest=t, a="true")
        self.emit(op="goto", label=end)
        self.emit(op="label", label=false_label)
        self.emit(op="copy", dest=t, a="false")
        self.emit(op="label", label=end)
        return t

    def jump_if(self, e: A.Expr, target: str, when: bool):
        kind = "if" if when else "iffalse"
        if isinstance(e, A.BoolLiteral):
            if e.value == when:
                self.emit(op="goto", label=target)
            return
        if isinstance(e, A.Unary) and e.op == "!":
            self.jump_if(e.operand, target, not when)
            return
        if isinstance(e, A.Binary) and e.op == "&&":
            if not when:                       # false if either side is false
                self.jump_if(e.left, target, False)
                self.jump_if(e.right, target, False)
            else:                              # true only if both are true
                skip = self.new_label()
                self.jump_if(e.left, skip, False)
                self.jump_if(e.right, target, True)
                self.emit(op="label", label=skip)
            return
        if isinstance(e, A.Binary) and e.op == "||":
            if when:                           # true if either side is true
                self.jump_if(e.left, target, True)
                self.jump_if(e.right, target, True)
            else:                              # false only if both are false
                skip = self.new_label()
                self.jump_if(e.left, skip, True)
                self.jump_if(e.right, target, False)
                self.emit(op="label", label=skip)
            return
        if isinstance(e, A.Binary) and e.op in RELOPS:
            left, right = self.gen_expr(e.left), self.gen_expr(e.right)
            self.emit(op=kind, a=left, operator=e.op, b=right, label=target)
            return
        value = self.gen_expr(e)                # bool variable or other value
        self.emit(op=kind, a=value, label=target)


def generate(program: A.Program) -> List[Instr]:
    gen = CodeGen()
    gen.program(program)
    return gen.code


def to_text(code: List[Instr]) -> str:
    return "\n".join(str(i) for i in code) + "\n"
