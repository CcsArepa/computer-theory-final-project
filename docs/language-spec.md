# Mini-Lang Language Specification (v1.0)

Mini-Lang is a small, statically typed, imperative language with two types
(`int`, `bool`), block scoping, `if`/`else`, `while` and `print`. Programs
are plain-text `.src` files. The compiler translates them to Three-Address
Code (`.tac`), which the TAC interpreter runs.

## 1. Lexical structure

| Token class | Definition (regex) | Examples |
|---|---|---|
| Keywords | `int bool if else while print true false` | `while` |
| Identifier | `[a-zA-Z_][a-zA-Z0-9_]*` (not a keyword) | `sum`, `is_prime2` |
| Integer literal | `[0-9]+` (decimal, unbounded) | `0`, `123` |
| Arithmetic ops | `+ - * /` | |
| Relational ops | `< <= > >= == !=` | |
| Logical ops | `&& \|\| !` | |
| Assignment | `=` | |
| Delimiters | `; , ( ) { }` | |
| Whitespace | `[ \t\r\n]+` (ignored) | |
| Comments | `// ...` to end of line; `/* ... */` (not nested) | |

* **Longest match.** Two-character operators win over their prefixes (`<=` is
  one token, never `<` `=`).
* **Keywords** are reserved: they are matched as identifiers and then
  reclassified.
* **Errors.** Any other character (for example `@`, `#`, a single `&` or `|`)
  is a *lexical error* reported with line and column. An unterminated `/*`
  is also an error.

## 2. Grammar (EBNF)

```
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
```

The grammar is LL(1) and is parsed by recursive descent. The bodies of `if`,
`else` and `while` must be blocks in braces, so there is no dangling-else
ambiguity. `else if` is sugar for `else { if ... }`.

### Precedence and associativity (lowest to highest)

| Level | Operators | Associativity |
|---|---|---|
| 1 | `\|\|` | left |
| 2 | `&&` | left |
| 3 | `==` `!=` | left |
| 4 | `<` `<=` `>` `>=` | left |
| 5 | `+` `-` | left |
| 6 | `*` `/` | left |
| 7 | unary `!` `-` | right (prefix) |

## 3. Static semantics (typing rules)

Type judgements are written `Γ ⊢ e : τ`, where `Γ` is the scoped symbol table.

| Rule | Premises | Conclusion |
|---|---|---|
| T-Int | `n` is an integer literal | `Γ ⊢ n : int` |
| T-Bool | `b ∈ {true,false}` | `Γ ⊢ b : bool` |
| T-Var | `Γ(x) = τ` | `Γ ⊢ x : τ` |
| T-Arith | `Γ ⊢ e1 : int`, `Γ ⊢ e2 : int`, `op ∈ {+,-,*,/}` | `Γ ⊢ e1 op e2 : int` |
| T-Rel | `Γ ⊢ e1 : int`, `Γ ⊢ e2 : int`, `op ∈ {<,<=,>,>=}` | `Γ ⊢ e1 op e2 : bool` |
| T-Eq | `Γ ⊢ e1 : τ`, `Γ ⊢ e2 : τ`, `op ∈ {==,!=}` | `Γ ⊢ e1 op e2 : bool` |
| T-Logic | `Γ ⊢ e1 : bool`, `Γ ⊢ e2 : bool`, `op ∈ {&&,\|\|}` | `Γ ⊢ e1 op e2 : bool` |
| T-Not | `Γ ⊢ e : bool` | `Γ ⊢ !e : bool` |
| T-Neg | `Γ ⊢ e : int` | `Γ ⊢ -e : int` |
| S-Assign | `Γ(x) = τ`, `Γ ⊢ e : τ` | `x = e;` is well typed |
| S-If/While | `Γ ⊢ e : bool` | the condition is valid |
| S-Decl | `x ∉ dom(current scope)` | `Γ, x:τ` |

Scoping rules:

* Every `{ ... }` opens a new scope. A name is visible from its declaration to
  the end of the enclosing block.
* A name must be **declared before use** (S1).
* Re-declaring a name in the **same** scope is an error (S2). Shadowing a name
  from an outer scope is allowed.
* There are no implicit conversions between `int` and `bool`.

The analyzer collects **all** semantic errors in one pass, not just the first.

## 4. Dynamic semantics

* Variables are initialised when declared: `int` to `0`, `bool` to `false`.
  A declaration inside a loop body re-initialises the variable on every
  iteration.
* Statements run in order. `while` checks its condition before each iteration.
* `&&` and `||` **short-circuit**: the right operand is evaluated only when
  the left one does not decide the result.
* Integer arithmetic uses unbounded integers. `/` is integer division that
  truncates toward zero (C semantics), so `-7 / 2 == -3`.
* Division by zero is a **runtime error** that stops execution.
* `print(e)` writes the value of `e` and a newline. Booleans print as
  `true` / `false`.

## 5. Target: Three-Address Code

See the README section "TAC instruction set" for the full catalogue. Every
instruction has at most three addresses. Operands are variables,
temporaries (`t1, t2, ...`) or constants. Control flow uses labels
(`L1, L2, ...`), `goto`, `if ... goto` and `ifFalse ... goto`.
