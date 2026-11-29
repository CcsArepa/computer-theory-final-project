#!/usr/bin/env python3
"""End-to-end test harness for the Mini-Lang compiler.

For every tests/programs/NAME.src it runs the real CLI tools
(scripts/compile.py, then scripts/run.py) in subprocesses and compares:

    NAME.err    expected compiler diagnostics (stderr)  -> compile must FAIL
    NAME.tac    expected TAC (golden file)               -> compile must succeed
    NAME.out    expected program output (stdout)
    NAME.rterr  expected runtime error message (stderr of run.py)

Usage:
    python scripts/run_tests.py            # run all, print pass/fail matrix
    python scripts/run_tests.py --update   # (re)write .tac golden files
    python scripts/run_tests.py -k while   # only tests whose name contains 'while'

Exit code 0 iff every test passes (used by CI).
"""

import argparse
import difflib
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TESTS = os.path.join(ROOT, "tests", "programs")
COMPILE = os.path.join(ROOT, "scripts", "compile.py")
RUN = os.path.join(ROOT, "scripts", "run.py")

CATEGORY = {
    "01": "basic", "02": "basic", "03": "basic", "04": "basic",
    "05": "control-flow", "06": "control-flow", "07": "control-flow", "08": "control-flow",
    "09": "semantic-error", "10": "semantic-error", "11": "semantic-error",
    "12": "syntax-error", "13": "lexical-error", "14": "runtime-error",
    "15": "integration", "16": "integration",
}


def read(path):
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as fh:
        return fh.read().replace("\r\n", "\n")


def norm(text):
    return (text or "").replace("\r\n", "\n").strip("\n")


def diff(expected, actual, label):
    lines = difflib.unified_diff(norm(expected).splitlines(), norm(actual).splitlines(),
                                 f"expected {label}", f"actual {label}", lineterm="")
    return "\n".join(lines)


def sh(*args):
    return subprocess.run([sys.executable, *args], capture_output=True, text=True,
                          encoding="utf-8", cwd=os.path.join(TESTS))


def run_one(name, update):
    base = os.path.join(TESTS, name)
    exp_err, exp_tac = read(base + ".err"), read(base + ".tac")
    exp_out, exp_rterr = read(base + ".out"), read(base + ".rterr")

    with tempfile.TemporaryDirectory() as tmp:
        tac_path = os.path.join(tmp, name + ".tac")
        c = sh(COMPILE, name + ".src", "-o", tac_path)
        if exp_err is not None:                       # negative compile test
            if c.returncode == 0:
                return False, "expected a compile error but compilation succeeded"
            actual = "\n".join(l for l in c.stderr.splitlines()
                               if not l.startswith("compilation failed"))
            if norm(actual) != norm(exp_err):
                return False, diff(exp_err, actual, "diagnostics")
            return True, f"rejected with {len(norm(actual).splitlines())} diagnostic(s)"
        if c.returncode != 0:
            return False, "unexpected compile error:\n" + c.stderr
        tac = read(tac_path)
        if update:
            with open(base + ".tac", "w", encoding="utf-8", newline="\n") as fh:
                fh.write(tac)
            exp_tac = tac
        if exp_tac is not None and norm(tac) != norm(exp_tac):
            return False, diff(exp_tac, tac, "TAC")

        r = sh(RUN, tac_path)
        if exp_rterr is not None:
            if r.returncode == 0:
                return False, "expected a runtime error but the program finished"
            actual = r.stderr[r.stderr.find("line "):]   # drop the temp file path
            if norm(actual) != norm(exp_rterr):
                return False, diff(exp_rterr, actual, "runtime error")
        elif r.returncode != 0:
            return False, "unexpected runtime error:\n" + r.stderr
        if exp_out is not None and norm(r.stdout) != norm(exp_out):
            return False, diff(exp_out, r.stdout, "output")
        n_instr = len([l for l in tac.splitlines() if l and not l.endswith(":")])
        detail = f"{n_instr} TAC instr., output matches ({len(norm(r.stdout).splitlines())} lines)"
        if exp_rterr is not None:
            detail += ", runtime error as expected"
        return True, detail


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--update", action="store_true", help="rewrite .tac golden files")
    ap.add_argument("-k", default="", help="substring filter on test names")
    args = ap.parse_args(argv)

    names = sorted(f[:-4] for f in os.listdir(TESTS) if f.endswith(".src") and args.k in f)
    passed = 0
    print(f"{'#':<3} {'test':<30} {'category':<15} {'result':<6} detail")
    print("-" * 100)
    for name in names:
        ok, detail = run_one(name, args.update)
        passed += ok
        cat = CATEGORY.get(name[:2], "other")
        first, *rest = detail.splitlines() or [""]
        print(f"{name[:2]:<3} {name[3:]:<30} {cat:<15} {'PASS' if ok else 'FAIL':<6} {first}")
        for line in rest:
            print("      " + line)
    print("-" * 100)
    print(f"{passed}/{len(names)} tests passed")
    return 0 if passed == len(names) else 1


if __name__ == "__main__":
    sys.exit(main())
