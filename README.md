# Mini-Lang Compiler — From Source to Execution

A complete compiler for **Mini-Lang**, a small imperative language with `int`
and `bool` variables, assignments, arithmetic, relational and logical
expressions, `if`/`else`, `while` and `print`. It compiles to
**Three-Address Code (TAC)**, and a TAC interpreter runs the result.
It is written in pure Python 3 and has no third-party dependencies.

```
program.src → lexer → parser → semantic analyzer → TAC codegen → program.tac → TAC interpreter → output
```

Final project for *Computer Theory* (Theory of Computation), UDLAP, Fall 2026.

* Language specification: [`docs/language-spec.md`](docs/language-spec.md)
* Pipeline diagram: [`docs/design-diagram.svg`](docs/design-diagram.svg)
* Tests: [`tests/programs`](tests/programs) (end-to-end) and [`tests/unit`](tests/unit)

---

## 1. Quick start

Requires Python ≥ 3.10. There is nothing to install.

```bash
# compile a program to TAC (optionally dump every stage as JSON)
python scripts/compile.py examples/course_example/program.src -o out.tac --artifacts build/

# run the TAC
python scripts/run.py out.tac            # prints 6

# full test suite: 16 end-to-end programs + 28 unit tests
python scripts/run_tests.py
python -m unittest discover -s tests/unit -v
```

POSIX shell wrappers are also provided: `scripts/compile.sh`, `scripts/run.sh`.

| Command | Exit code |
|---|---|
| `compile.py` | 0 ok · 1 compile error (diagnostics on stderr) · 2 I/O error |
| `run.py` | 0 ok · 2 I/O error · 3 runtime error (division by zero, step limit) |
| `run_tests.py` | 0 iff every test passes (used by CI) |

## 2. Project layout

```
src/
  common/diagnostics.py   Diagnostic + CompileError shared by every phase
  lexer/lexer.py          regex longest-match scanner → Token(kind, lexeme, line, col)
  parser/ast_nodes.py     AST dataclasses (the contract between phases)
  parser/parser.py        recursive-descent LL(1) parser → AST
  semantics/analyzer.py   scoped symbol table, type checking, AST annotation
  ir/tac.py               TAC instruction definition and printer
  ir/codegen.py           AST → TAC (jumping code, short-circuit && / ||)
  runtime/interpreter.py  TAC loader + fetch/decode/execute interpreter
  driver.py               runs the phases in order; writes stage artifacts
scripts/                  compile.py, run.py, run_tests.py (+ .sh wrappers)
tests/programs/           NN_name.src + expected .tac / .out / .err / .rterr
tests/unit/               unit tests for each phase
examples/                 course example with every stage artifact
docs/                     language-spec.md, design-diagram.svg
.github/workflows/ci.yml  CI: unit + end-to-end tests on Linux and Windows
```

## 3. Modules and interfaces

| Phase | Input | Output (in memory) | Artifact (`--artifacts`) | Errors |
|---|---|---|---|---|
| Lexer | source text | `list[Token]` ending in `EOF` | `tokens.json` | lexical |
| Parser | tokens | `Program` AST | `ast.json` | syntax (first error, panic mode) |
| Semantics | AST | annotated AST + symbol table | `semantic.json` | semantic (all errors collected) |
| Codegen | annotated AST | `list[Instr]` → text | `program.tac` | none (internal asserts only) |
| Runtime | TAC text | printed lines | stdout / `output.txt` | runtime |

**Invariants.** Every token and AST node carries `line`/`col`. After semantic
analysis, every expression has a `type` and every variable reference has a
`storage` name that is unique in the whole program. Shadowed variables are
renamed `x_1`, `x_2`, …. Codegen runs only on an AST that passed every check,
so it never has to report a user error.

## 4. TAC instruction set

| Instruction | Meaning |
|---|---|
| `int x` / `bool x` | declare `x`, initialised to `0` / `false` |
| `x := a` | copy |
| `x := a op b` | `op ∈ + - * / < <= > >= == !=` |
| `x := -a` / `x := !a` | unary minus / logical not |
| `goto L` | unconditional jump |
| `if a relop b goto L` | jump if the relation holds |
| `ifFalse a relop b goto L` | jump if the relation does not hold |
| `if a goto L` / `ifFalse a goto L` | jump on a boolean value |
| `L:` | label (may share a line with an instruction: `L1: x := 1`) |
| `print a` | print the value of `a` and a newline |

Operands are variables, temporaries `t1, t2, …`, integer constants, or
`true`/`false`. `#` starts a comment.

## 5. Worked examples

### 5.1 Assignment

```c
x = a + 3;
```
```
t1 := a + 3
x := t1
```

### 5.2 Conditional

```c
if (x < y) { z = 1; } else { z = 0; }
```
```
if x < y goto L1
z := 0
goto L2
L1:
z := 1
L2:
```

### 5.3 Loop (course example, `examples/course_example`)

```c
int x; int sum; bool ok;
x = 1; sum = 0;
while (x <= 3) { sum = sum + x; x = x + 1; }
ok = sum == 6;
if (ok) { print(sum); } else { print(0); }
```
```
int x
int sum
bool ok
x := 1
sum := 0
L1:
ifFalse x <= 3 goto L2
t1 := sum + x
sum := t1
t2 := x + 1
x := t2
goto L1
L2:
t3 := sum == 6
ok := t3
if ok goto L3
print 0
goto L4
L3:
print sum
L4:
```
Output: `6`

### 5.4 Short-circuit (`tests/programs/08_short_circuit.src`)

`if (d != 0 && n / d > 1)` with `d = 0` compiles to jumping code. The
division is skipped entirely, so there is no runtime error:
```
ifFalse d != 0 goto L3
t1 := n / d
if t1 > 1 goto L1
L3:
...
```

## 6. Error handling

Diagnostics always have the form `file:line:col: phase error: message [hint: …]`.

```
12_err_syntax.src:3:6: syntax error: expected ';' after '1' but found 'print' [hint: statements end with ';']
09_err_undeclared.src:4:1: semantic error: undeclared identifier 'y' [hint: declare it first, e.g. 'int y;']
10_err_type_mismatch.src:7:7: semantic error: type error: operator '+' expects int operands, found int and bool
13_err_lexical.src:4:10: lexical error: unexpected character '&' [hint: did you mean '&&'?]
```

* **Lexer:** reports every bad character before stopping.
* **Parser:** stops at the first error (panic mode, no recovery).
* **Semantic analyzer:** collects every error in one pass.
* **Runtime:** division by zero and the step limit (default 1,000,000) stop
  execution with exit code 3.

## 7. Testing

`python scripts/run_tests.py` runs the real CLI (`compile.py` and then
`run.py`) on each program in `tests/programs` and compares the results with
the expected files.

| # | Test | Category | Checks |
|---|---|---|---|
| 01 | declarations | basic | defaults, multi-declaration |
| 02 | assignments | basic | README assignment example |
| 03 | arithmetic_precedence | basic | precedence, associativity, truncating `/`, unary `-` |
| 04 | bool_expressions | basic | relational / equality / logical values |
| 05 | if_else | control-flow | README conditional example, if without else |
| 06 | while_sum | control-flow | course example |
| 07 | nested_control | control-flow | nested while, else-if chain |
| 08 | short_circuit | control-flow | `&&`/`\|\|` skip a division by zero |
| 09 | err_undeclared | semantic error | two undeclared identifiers |
| 10 | err_type_mismatch | semantic error | bad assignments, bool in arithmetic |
| 11 | err_duplicate_condition | semantic error | duplicate declaration, int condition; legal shadowing |
| 12 | err_syntax | syntax error | missing `;` |
| 13 | err_lexical | lexical error | single `&` |
| 14 | runtime_div_zero | runtime error | partial output, then division by zero |
| 15 | integration_primes | integration | primes < 30 |
| 16 | integration_algorithms | integration | gcd, Fibonacci, 10!, Collatz(27), scoping |

Current result: **16/16 end-to-end tests and 28/28 unit tests pass.**
`run_tests.py --update` regenerates the `.tac` golden files. Review the diff
before you commit it.

## 8. Limitations

* There are no functions, arrays, strings, floats or input statements, and
  only one file per program.
* Integers are unbounded (Python `int`), so 32-bit overflow is not modelled.
* The parser does not recover from errors; it reports the first syntax error only.
* No optimisation is done. Each binary operation gets a fresh temporary,
  even when it could write straight into the target.

## 9. How to extend (example: `for` loop)

1. **Lexer:** add `"for": "FOR"` to `KEYWORDS`.
2. **Parser:** add `for -> "for" "(" assign expr ";" IDENT "=" expr ")" block`
   and a `For` node in `ast_nodes.py`.
3. **Semantics:** check the init and step like assignments, and the condition
   with `condition()`.
4. **Codegen:** emit `init; Lstart: ifFalse cond goto Lend; body; step; goto Lstart; Lend:`.
   The runtime does not change, because the TAC instruction set is closed.
5. **Tests:** add `tests/programs/17_for.src` and `.out`, then run `run_tests.py --update`.

## 10. Mapping to the evaluation rubric (ABET SO1)

* **Identify:** the scope, non-goals and risks are listed in the language
  spec and in §8.
* **Formulate:** the design is based on formal-language theory: regular
  expressions for tokens, an LL(1) CFG for syntax, typing rules for
  semantics, and TAC with jumping code for execution (§3–§5).
* **Evaluate:** the suite has 16 end-to-end programs, 6 of them negative,
  plus 28 unit tests, with expected outputs checked by `run_tests.py` (§7).
* **Apply resources:** the project uses Python, regex, argparse, unittest,
  Git with a tagged release `v1.0`, and GitHub Actions CI.
