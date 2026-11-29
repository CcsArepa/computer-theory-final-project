#!/usr/bin/env python3
"""Execute a TAC file with the Mini-Lang TAC interpreter.

Usage:
    python scripts/run.py out.tac [-o output.txt] [--step-limit N]
"""

import argparse
import sys

import _path  # noqa: F401
from runtime.interpreter import DEFAULT_STEP_LIMIT, TacRuntimeError, run_tac


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Mini-Lang TAC interpreter")
    ap.add_argument("tac", help="input .tac file")
    ap.add_argument("-o", "--output", help="also save printed output to this file")
    ap.add_argument("--step-limit", type=int, default=DEFAULT_STEP_LIMIT)
    args = ap.parse_args(argv)

    try:
        with open(args.tac, encoding="utf-8") as fh:
            text = fh.read()
    except OSError as exc:
        print(f"error: cannot read {args.tac}: {exc.strerror}", file=sys.stderr)
        return 2

    try:
        lines = run_tac(text, args.step_limit, out=print)
    except TacRuntimeError as err:
        print(f"{args.tac}:{err}", file=sys.stderr)
        return 3

    if args.output:
        with open(args.output, "w", encoding="utf-8", newline="\n") as fh:
            fh.write("".join(line + "\n" for line in lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
