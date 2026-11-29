"""Recursive-descent (LL(1)) parser for Mini-Lang.

Grammar (EBNF).  One function per non-terminal; precedence climbs from
``or`` (lowest) to ``unary`` (highest); all binary operators are
left-associative.

    program     -> stmt* EOF
    stmt        -> decl | assign | if | while | print | block
    decl        -> ("int" | "bool") IDENT ("," IDENT)* ";"
    assign      -> IDENT "=" expr ";"
    if          -> "if" "(" expr ")" block ("else" (block | if))?
    while       -> "while" "(" expr ")" block
    print       -> "print" "(" expr ")" ";"
    block       -> "{" stmt* "}"
    expr        -> or
    or          -> and ("||" and)*
    and         -> equality ("&&" equality)*
    equality    -> relational (("==" | "!=") relational)*
    relational  -> additive (("<" | "<=" | ">" | ">=") additive)*
    additive    -> term (("+" | "-") term)*
    term        -> unary (("*" | "/") unary)*
    unary       -> ("!" | "-") unary | primary
    primary     -> NUMBER | "true" | "false" | IDENT | "(" expr ")"

Error policy: the first unexpected token raises a CompileError with
line/column and a hint (panic mode; no recovery).
"""

from typing import List

from common.diagnostics import CompileError, Diagnostic
from lexer.lexer import Token
from . import ast_nodes as A

DESCRIBE = {
    "SEMICOLON": "';'", "LPAREN": "'('", "RPAREN": "')'", "LBRACE": "'{'",
    "RBRACE": "'}'", "ASSIGN": "'='", "IDENTIFIER": "identifier", "EOF": "end of file",
}

BINARY_LEVELS = [
    {"OR": "||"},
    {"AND": "&&"},
    {"EQUAL": "==", "NOT_EQUAL": "!="},
    {"LESS": "<", "LESS_EQUAL": "<=", "GREATER": ">", "GREATER_EQUAL": ">="},
    {"PLUS": "+", "MINUS": "-"},
    {"STAR": "*", "SLASH": "/"},
]


class Parser:
    def __init__(self, tokens: List[Token]):
        self.tokens = tokens
        self.pos = 0

    # ------------------------------------------------------------ helpers
    @property
    def current(self) -> Token:
        return self.tokens[self.pos]

    def check(self, kind: str) -> bool:
        return self.current.kind == kind

    def advance(self) -> Token:
        tok = self.current
        if tok.kind != "EOF":
            self.pos += 1
        return tok

    def expect(self, kind: str, hint: str = None) -> Token:
        if self.check(kind):
            return self.advance()
        if kind == "SEMICOLON" and self.pos > 0:
            # A missing ';' is best reported right after the previous token.
            prev = self.tokens[self.pos - 1]
            raise CompileError([Diagnostic(
                "syntax", f"expected ';' after '{prev.lexeme}' but found "
                          f"{self._describe(self.current)}",
                prev.line, prev.col + len(prev.lexeme), hint)])
        self.error(f"expected {DESCRIBE.get(kind, kind)}", hint)

    @staticmethod
    def _describe(tok: Token) -> str:
        return "end of file" if tok.kind == "EOF" else f"'{tok.lexeme}'"

    def error(self, what: str, hint: str = None):
        tok = self.current
        found = "end of file" if tok.kind == "EOF" else f"'{tok.lexeme}'"
        raise CompileError([Diagnostic("syntax", f"{what} but found {found}",
                                       tok.line, tok.col, hint)])

    # ---------------------------------------------------------- statements
    def parse_program(self) -> A.Program:
        start = self.current
        stmts = []
        while not self.check("EOF"):
            stmts.append(self.statement())
        return A.Program(start.line, start.col, stmts)

    def statement(self) -> A.Stmt:
        kind = self.current.kind
        if kind in ("INT", "BOOL"):
            return self.declaration()
        if kind == "IDENTIFIER":
            return self.assignment()
        if kind == "IF":
            return self.if_statement()
        if kind == "WHILE":
            return self.while_statement()
        if kind == "PRINT":
            return self.print_statement()
        if kind == "LBRACE":
            return self.block()
        self.error("expected a statement",
                   "statements start with a type, identifier, if, while, print or '{'")

    def declaration(self):
        type_tok = self.advance()
        var_type = type_tok.lexeme
        decls = []
        while True:
            name = self.expect("IDENTIFIER", f"write a variable name after '{var_type}'")
            decls.append(A.VarDecl(name.line, name.col, var_type, name.lexeme))
            if not self.check("COMMA"):
                break
            self.advance()
        self.expect("SEMICOLON", "declarations end with ';'")
        if len(decls) == 1:
            return decls[0]
        # `int a, b;` is sugar for two declarations in the *current* scope.
        # Returned as a flat list marker; the caller splices it.
        return _DeclGroup(type_tok.line, type_tok.col, decls)

    def assignment(self) -> A.Assign:
        name = self.advance()
        self.expect("ASSIGN", "did you forget '=' in the assignment?")
        value = self.expression()
        self.expect("SEMICOLON", "statements end with ';'")
        return A.Assign(name.line, name.col, A.Name(name.line, name.col, name.lexeme), value)

    def if_statement(self) -> A.If:
        kw = self.advance()
        self.expect("LPAREN", "conditions are written as if (cond)")
        cond = self.expression()
        self.expect("RPAREN", "close the condition with ')'")
        then_branch = self.block()
        else_branch = None
        if self.check("ELSE"):
            else_kw = self.advance()
            if self.check("IF"):          # else-if chain -> nested block
                nested = self.if_statement()
                else_branch = A.Block(else_kw.line, else_kw.col, [nested])
            else:
                else_branch = self.block()
        return A.If(kw.line, kw.col, cond, then_branch, else_branch)

    def while_statement(self) -> A.While:
        kw = self.advance()
        self.expect("LPAREN", "loops are written as while (cond)")
        cond = self.expression()
        self.expect("RPAREN", "close the condition with ')'")
        return A.While(kw.line, kw.col, cond, self.block())

    def print_statement(self) -> A.Print:
        kw = self.advance()
        self.expect("LPAREN", "use print(expr);")
        value = self.expression()
        self.expect("RPAREN", "close print( with ')'")
        self.expect("SEMICOLON", "statements end with ';'")
        return A.Print(kw.line, kw.col, value)

    def block(self) -> A.Block:
        lb = self.expect("LBRACE", "bodies of if/while must be enclosed in { }")
        stmts = []
        while not self.check("RBRACE"):
            if self.check("EOF"):
                self.error("expected '}'", f"block opened at line {lb.line} is never closed")
            stmts.append(self.statement())
        self.advance()
        return A.Block(lb.line, lb.col, _flatten(stmts))

    # --------------------------------------------------------- expressions
    def expression(self, level: int = 0) -> A.Expr:
        if level == len(BINARY_LEVELS):
            return self.unary()
        ops = BINARY_LEVELS[level]
        left = self.expression(level + 1)
        while self.current.kind in ops:
            op_tok = self.advance()
            right = self.expression(level + 1)
            left = A.Binary(left.line, left.col, ops[op_tok.kind], left, right,
                            op_line=op_tok.line, op_col=op_tok.col)
        return left

    def unary(self) -> A.Expr:
        if self.check("NOT") or self.check("MINUS"):
            op = self.advance()
            return A.Unary(op.line, op.col, op.lexeme, self.unary())
        return self.primary()

    def primary(self) -> A.Expr:
        tok = self.current
        if tok.kind == "NUMBER":
            self.advance()
            return A.IntLiteral(tok.line, tok.col, int(tok.lexeme))
        if tok.kind in ("TRUE", "FALSE"):
            self.advance()
            return A.BoolLiteral(tok.line, tok.col, tok.kind == "TRUE")
        if tok.kind == "IDENTIFIER":
            self.advance()
            return A.Name(tok.line, tok.col, tok.lexeme)
        if tok.kind == "LPAREN":
            self.advance()
            inner = self.expression()
            self.expect("RPAREN", "unbalanced parentheses")
            return inner
        self.error("expected an expression",
                   "expressions are numbers, true/false, identifiers or (expr)")


class _DeclGroup(A.Stmt):
    """Internal helper: several declarations produced by one statement."""

    def __init__(self, line, col, decls):
        super().__init__(line, col)
        self.decls = decls


def _flatten(stmts):
    out = []
    for s in stmts:
        out.extend(s.decls if isinstance(s, _DeclGroup) else [s])
    return out


def parse(tokens: List[Token]) -> A.Program:
    program = Parser(tokens).parse_program()
    program.stmts = _flatten(program.stmts)
    return program
