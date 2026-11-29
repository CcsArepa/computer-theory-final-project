"""Shared diagnostic types used by every compiler phase.

Every phase reports problems as ``Diagnostic`` objects so the driver can
print them uniformly as::

    <file>:<line>:<col>: <phase> error: <message> [hint: <hint>]
"""

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class Diagnostic:
    phase: str            # "lexical" | "syntax" | "semantic" | "runtime"
    message: str
    line: int
    col: int
    hint: Optional[str] = None

    def format(self, filename: str = "<input>") -> str:
        text = f"{filename}:{self.line}:{self.col}: {self.phase} error: {self.message}"
        if self.hint:
            text += f" [hint: {self.hint}]"
        return text

    def to_dict(self) -> dict:
        return {
            "phase": self.phase,
            "message": self.message,
            "line": self.line,
            "col": self.col,
            "hint": self.hint,
        }


class CompileError(Exception):
    """Raised by a phase when it cannot continue; carries all diagnostics."""

    def __init__(self, diagnostics: List[Diagnostic]):
        self.diagnostics = diagnostics
        super().__init__("; ".join(d.message for d in diagnostics))


@dataclass
class DiagnosticBag:
    items: List[Diagnostic] = field(default_factory=list)

    def add(self, phase: str, message: str, line: int, col: int, hint: str = None):
        self.items.append(Diagnostic(phase, message, line, col, hint))

    def __bool__(self) -> bool:
        return bool(self.items)
