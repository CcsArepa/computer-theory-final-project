"""Lexical analyzer for Mini-Lang.

The scanner is a longest-match, regex-driven tokenizer. Rules are tried in
order at the current position; two-character operators are listed before
their one-character prefixes so ``<=`` never lexes as ``<`` ``=``.
Identifiers are matched first and then re-classified as keywords.

Output: a list of ``Token`` objects terminated by a single ``EOF`` token.
Every token records the 1-based line and column of its first character.
"""

import re
from dataclasses import dataclass
from typing import List

from common.diagnostics import CompileError, DiagnosticBag

KEYWORDS = {
    "int": "INT",
    "bool": "BOOL",
    "if": "IF",
    "else": "ELSE",
    "while": "WHILE",
    "print": "PRINT",
    "true": "TRUE",
    "false": "FALSE",
}

# Order matters: longer operators first, comments before '/'.
RULES = [
    ("WHITESPACE",    r"[ \t\r\n]+"),
    ("LINE_COMMENT",  r"//[^\n]*"),
    ("BLOCK_COMMENT", r"/\*(.|\n)*?\*/"),
    ("NUMBER",        r"[0-9]+"),
    ("IDENTIFIER",    r"[a-zA-Z_][a-zA-Z0-9_]*"),
    ("LESS_EQUAL",    r"<="),
    ("GREATER_EQUAL", r">="),
    ("EQUAL",         r"=="),
    ("NOT_EQUAL",     r"!="),
    ("AND",           r"&&"),
    ("OR",            r"\|\|"),
    ("LESS",          r"<"),
    ("GREATER",       r">"),
    ("ASSIGN",        r"="),
    ("NOT",           r"!"),
    ("PLUS",          r"\+"),
    ("MINUS",         r"-"),
    ("STAR",          r"\*"),
    ("SLASH",         r"/"),
    ("SEMICOLON",     r";"),
    ("COMMA",         r","),
    ("LPAREN",        r"\("),
    ("RPAREN",        r"\)"),
    ("LBRACE",        r"\{"),
    ("RBRACE",        r"\}"),
]

SKIPPED = {"WHITESPACE", "LINE_COMMENT", "BLOCK_COMMENT"}
_MASTER = re.compile("|".join(f"(?P<{name}>{pattern})" for name, pattern in RULES))


@dataclass
class Token:
    kind: str
    lexeme: str
    line: int
    col: int

    def to_dict(self) -> dict:
        return {"kind": self.kind, "lexeme": self.lexeme, "line": self.line, "col": self.col}


def tokenize(text: str) -> List[Token]:
    """Convert source text into tokens. Raises CompileError on bad input."""
    tokens: List[Token] = []
    errors = DiagnosticBag()
    pos, line, line_start = 0, 1, 0

    while pos < len(text):
        col = pos - line_start + 1
        if text.startswith("/*", pos) and text.find("*/", pos + 2) == -1:
            errors.add("lexical", "unterminated block comment", line, col,
                       "close the comment with */")
            break
        match = _MASTER.match(text, pos)
        if match is None:
            ch = text[pos]
            hint = "did you mean '&&'?" if ch == "&" else \
                   "did you mean '||'?" if ch == "|" else None
            errors.add("lexical", f"unexpected character '{ch}'", line, col, hint)
            pos += 1
            continue

        kind, lexeme = match.lastgroup, match.group()
        if kind == "IDENTIFIER":
            kind = KEYWORDS.get(lexeme, "IDENTIFIER")
        if kind not in SKIPPED:
            tokens.append(Token(kind, lexeme, line, col))

        # Advance line/column bookkeeping across newlines inside the lexeme.
        newlines = lexeme.count("\n")
        if newlines:
            line += newlines
            line_start = pos + lexeme.rfind("\n") + 1
        pos = match.end()

    if errors:
        raise CompileError(errors.items)
    col = pos - line_start + 1
    tokens.append(Token("EOF", "", line, col))
    return tokens
