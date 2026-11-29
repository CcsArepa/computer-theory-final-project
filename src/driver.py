"""Pipeline driver: source -> tokens -> AST -> annotated AST -> TAC.

This is the only module that knows the order of the phases.  Each phase
consumes the previous phase's output and either returns its own output or
raises ``CompileError`` (fail fast: later phases never see invalid input).
"""

import json
import os
from dataclasses import dataclass
from typing import List, Optional

from common.diagnostics import CompileError, Diagnostic
from ir.codegen import generate, to_text
from lexer.lexer import Token, tokenize
from parser.parser import parse
from parser import ast_nodes as A
from semantics.analyzer import SemanticResult, analyze


@dataclass
class CompileOutput:
    tokens: List[Token]
    ast: Optional[A.Program] = None
    semantic: Optional[SemanticResult] = None
    tac: Optional[str] = None


def compile_source(text: str) -> CompileOutput:
    out = CompileOutput(tokens=None)
    try:
        out.tokens = tokenize(text)              # lexical analysis
        out.ast = parse(out.tokens)              # syntactic analysis
        out.semantic = analyze(out.ast)          # semantic analysis (annotates AST)
        out.tac = to_text(generate(out.ast))     # code generation
    except CompileError as err:
        out.semantic = getattr(err, "result", None)  # symbol table + errors, if any
        err.partial = out                        # keep artifacts of earlier phases
        raise
    return out


def write_artifacts(out: CompileOutput, directory: str,
                    errors: Optional[List[Diagnostic]] = None):
    """Dump every intermediate stage (tokens.json, ast.json, semantic.json)."""
    os.makedirs(directory, exist_ok=True)

    def dump(name, data):
        with open(os.path.join(directory, name), "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)

    if out.tokens is not None:
        dump("tokens.json", [t.to_dict() for t in out.tokens])
    if out.ast is not None:
        dump("ast.json", out.ast.to_dict())
    if out.semantic is not None:
        dump("semantic.json", out.semantic.to_dict())
    elif errors:
        dump("semantic.json", {"status": "FAILED", "errors": [e.to_dict() for e in errors]})


__all__ = ["CompileError", "CompileOutput", "compile_source", "write_artifacts"]
