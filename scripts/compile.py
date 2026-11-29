#!/usr/bin/env python3
"""Compile a Mini-Lang program to TAC.

Usage:
    python scripts/compile.py input.src -o out.tac [--artifacts DIR]

Exit codes: 0 success, 1 compile error (diagnostics on stderr), 2 usage/IO.
"""

import argparse
import os
import sys

import _path  # noqa: F401
from common.diagnostics import CompileError
from driver import compile_source, write_artifacts


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Mini-Lang -> TAC compiler")
    ap.add_argument("source", help="input .src file")
    ap.add_argument("-o", "--output", help="output .tac file (default: <source>.tac)")
    ap.add_argument("--artifacts", metavar="DIR",
                    help="also write tokens.json, ast.json, semantic.json to DIR")
    args = ap.parse_args(argv)

    try:
        with open(args.source, encoding="utf-8") as fh:
            text = fh.read()
    except OSError as exc:
        print(f"error: cannot read {args.source}: {exc.strerror}", file=sys.stderr)
        return 2

    name = os.path.basename(args.source)
    try:
        result = compile_source(text)
    except CompileError as err:
        for d in err.diagnostics:
            print(d.format(name), file=sys.stderr)
        if args.artifacts:
            write_artifacts(err.partial, args.artifacts, err.diagnostics)
        print(f"compilation failed: {len(err.diagnostics)} error(s)", file=sys.stderr)
        return 1

    if args.artifacts:
        write_artifacts(result, args.artifacts)
    output = args.output or os.path.splitext(args.source)[0] + ".tac"
    with open(output, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(result.tac)
    print(f"ok: wrote {output} ({len(result.tac.splitlines())} lines of TAC)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
