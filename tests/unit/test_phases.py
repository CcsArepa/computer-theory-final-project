"""Unit tests for each compiler phase in isolation.

Run:  python -m unittest discover -s tests/unit -v
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "src"))

from common.diagnostics import CompileError            # noqa: E402
from driver import compile_source                       # noqa: E402
from ir.codegen import generate, to_text                # noqa: E402
from lexer.lexer import tokenize                        # noqa: E402
from parser import ast_nodes as A                       # noqa: E402
from parser.parser import parse                         # noqa: E402
from runtime.interpreter import TacRuntimeError, run_tac  # noqa: E402
from semantics.analyzer import analyze                  # noqa: E402


def kinds(src):
    return [t.kind for t in tokenize(src)]


def run_src(src):
    return run_tac(compile_source(src).tac)


class LexerTests(unittest.TestCase):
    def test_slide_example_tokens(self):
        self.assertEqual(kinds("x = 1;"),
                         ["IDENTIFIER", "ASSIGN", "NUMBER", "SEMICOLON", "EOF"])

    def test_keywords_vs_identifiers(self):
        self.assertEqual(kinds("int integer while while_ true"),
                         ["INT", "IDENTIFIER", "WHILE", "IDENTIFIER", "TRUE", "EOF"])

    def test_longest_match_operators(self):
        self.assertEqual(kinds("<= < >= > == = != ! && ||"),
                         ["LESS_EQUAL", "LESS", "GREATER_EQUAL", "GREATER", "EQUAL",
                          "ASSIGN", "NOT_EQUAL", "NOT", "AND", "OR", "EOF"])

    def test_comments_and_positions(self):
        toks = tokenize("// c\n/* a\n b */ x")
        self.assertEqual((toks[0].kind, toks[0].line, toks[0].col), ("IDENTIFIER", 3, 7))

    def test_bad_character_reports_line_col(self):
        with self.assertRaises(CompileError) as cm:
            tokenize("int a;\n a = 1 # 2;")
        d = cm.exception.diagnostics[0]
        self.assertEqual((d.phase, d.line, d.col), ("lexical", 2, 8))

    def test_unterminated_comment(self):
        with self.assertRaises(CompileError) as cm:
            tokenize("x /* never closed")
        self.assertIn("unterminated", cm.exception.diagnostics[0].message)


class ParserTests(unittest.TestCase):
    def expr(self, text):
        prog = parse(tokenize(f"x = {text};"))
        return prog.stmts[0].value

    def test_precedence_mul_over_add(self):
        e = self.expr("1 + 2 * 3")
        self.assertEqual(e.op, "+")
        self.assertEqual(e.right.op, "*")

    def test_left_associativity(self):
        e = self.expr("10 - 4 - 3")
        self.assertEqual(e.op, "-")
        self.assertIsInstance(e.left, A.Binary)          # (10 - 4) - 3
        self.assertEqual(e.right.value, 3)

    def test_logical_precedence(self):
        e = self.expr("a || b && !c")
        self.assertEqual(e.op, "||")
        self.assertEqual(e.right.op, "&&")
        self.assertIsInstance(e.right.right, A.Unary)

    def test_multi_declaration(self):
        prog = parse(tokenize("int a, b, c;"))
        self.assertEqual([s.ident for s in prog.stmts], ["a", "b", "c"])

    def test_missing_brace(self):
        with self.assertRaises(CompileError) as cm:
            parse(tokenize("while (true) { x = 1;"))
        self.assertIn("never closed", cm.exception.diagnostics[0].hint)


class SemanticTests(unittest.TestCase):
    def check(self, src):
        return analyze(parse(tokenize(src)))

    def errors(self, src):
        with self.assertRaises(CompileError) as cm:
            self.check(src)
        return [d.message for d in cm.exception.diagnostics]

    def test_annotates_types_and_storage(self):
        res = self.check("int x; bool b; x = 1; b = x < 2;")
        assign = res.program.stmts[3]
        self.assertEqual(assign.value.type, "bool")
        self.assertEqual(assign.target.storage, "b")

    def test_shadowing_gets_unique_storage(self):
        res = self.check("int x; { int x; x = 2; } x = 1;")
        self.assertEqual([s.storage for s in res.symbols], ["x", "x_1"])

    def test_inner_variable_not_visible_outside(self):
        self.assertIn("undeclared identifier 'y'", self.errors("{ int y; } y = 1;")[0])

    def test_equality_requires_same_types(self):
        self.assertIn("cannot compare", self.errors("bool b; b = 1 == true;")[0])

    def test_unary_operators(self):
        msgs = self.errors("int x; bool b; x = !x; b = -b;")
        self.assertEqual(len(msgs), 2)

    def test_if_condition_must_be_bool(self):
        self.assertIn("if condition must be bool", self.errors("if (1) { }")[0])


class CodegenTests(unittest.TestCase):
    def tac(self, src):
        prog = parse(tokenize(src))
        analyze(prog)
        return to_text(generate(prog)).splitlines()

    def test_readme_assignment_example(self):
        self.assertEqual(self.tac("int a; int x; x = a + 3;")[-2:], ["t1 := a + 3", "x := t1"])

    def test_readme_conditional_example(self):
        code = self.tac("int x; int y; int z; if (x < y) { z = 1; } else { z = 0; }")
        self.assertEqual(code[3:], ["if x < y goto L1", "z := 0", "goto L2",
                                    "L1:", "z := 1", "L2:"])

    def test_while_shape(self):
        code = self.tac("int i; while (i < 3) { i = i + 1; }")
        self.assertEqual(code[1:3], ["L1:", "ifFalse i < 3 goto L2"])
        self.assertEqual(code[-2:], ["goto L1", "L2:"])

    def test_constant_condition_folds_jump(self):
        self.assertEqual(self.tac("while (false) { print(1); }"),
                         ["L1:", "goto L2", "print 1", "goto L1", "L2:"])


class InterpreterTests(unittest.TestCase):
    def test_truncating_division(self):
        self.assertEqual(run_tac("t := -7 / 2\nprint t\nt := 7 / -2\nprint t\n"), ["-3", "-3"])

    def test_division_by_zero(self):
        with self.assertRaises(TacRuntimeError):
            run_tac("t := 1 / 0\n")

    def test_step_limit(self):
        with self.assertRaises(TacRuntimeError):
            run_tac("L1:\ngoto L1\n", step_limit=100)

    def test_label_on_same_line(self):
        self.assertEqual(run_tac("goto L1\nprint 1\nL1: print 2\n"), ["2"])

    def test_undefined_label_rejected(self):
        with self.assertRaises(TacRuntimeError):
            run_tac("goto L9\n")

    def test_end_to_end_course_example(self):
        src = ("int x; int sum; bool ok; x = 1; sum = 0;"
               "while (x <= 3) { sum = sum + x; x = x + 1; }"
               "ok = sum == 6; if (ok) { print(sum); } else { print(0); }")
        self.assertEqual(run_src(src), ["6"])

    def test_block_variable_reinitialised_each_iteration(self):
        src = "int i; while (i < 2) { int k; k = k + 5; print(k); i = i + 1; }"
        self.assertEqual(run_src(src), ["5", "5"])


if __name__ == "__main__":
    unittest.main()
