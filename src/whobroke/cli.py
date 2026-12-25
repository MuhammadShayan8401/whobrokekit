import argparse
import json
import subprocess
import sys
from pathlib import Path

from . import __version__
from .config import SetupError
from .core import find_culprits, git, is_python, missing_files, resolve_python, run_many, snapshot, verdict
from .demo import demo_repo
from .doctor import doctor
from .ignored import inside
from .report import markdown

EXIT_CODES = {"unrelated": 0, "related": 1, "flaky": 2, "unsure": 2}


def parse_args(argv):
    parser = argparse.ArgumentParser(prog="whobroke", description="Find out whether a change broke a test.")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)
    a = sub.add_parser("analyze", help="check whether a change broke a test",
                       epilog="Exit codes: 0 unrelated, 1 related, 2 flaky or unsure, 3 setup error.")
    a.add_argument("--test", required=True, help="tests/test_app.py::test_total or src/app.test.ts::adds numbers")
    a.add_argument("--repo", default=".")
    a.add_argument("--base", help="commit before the change (default: HEAD~1)")
    a.add_argument("--head", default="HEAD", help="commit after the change")
    a.add_argument("--uncommitted", action="store_true", help="test your uncommitted work against HEAD")
    a.add_argument("--copy-ignored", action="store_true",
                   help="if it fails both times, rerun with your gitignored files (runs with your real settings)")
    a.add_argument("--report", metavar="FILE", help="also save a Markdown report")
    a.add_argument("--runs", type=int, default=3)
    a.add_argument("--timeout", type=int, default=300, help="seconds per test run")
    a.add_argument("--python", default="python", help="Python that has your project's packages")
    a.add_argument("--json", action="store_true", help="print machine-readable output")
    sub.add_parser("demo", help="try it on a sample broken project (needs pytest)")
    d = sub.add_parser("doctor", help="check that your setup is ready")
    d.add_argument("--repo", default=".")
    d.add_argument("--python", default="python")
    args = parser.parse_args(argv)
    if args.command == "analyze" and args.runs < 1:
        parser.error("--runs must be at least 1")
    return args


def fail(message):
    print(f"error: {message}", file=sys.stderr)
    return 3


def main(argv=None):
    args = parse_args(argv)
    if args.command == "demo":
        try:
            with demo_repo() as path:
                return main(["analyze", "--repo", path, "--test", "test_app.py::test_total",
                             "--python", sys.executable])
        except FileNotFoundError:
            return fail("Git is not installed or not on PATH")
    if args.command == "doctor":
        return 0 if doctor(args.repo, args.python) else 3
    python = resolve_python(args.python)
    if not python and is_python(args.test):
        return fail(f"Python not found: {args.python}")
    try:
        before = args.base or ("HEAD" if args.uncommitted else "HEAD~1")
        after = snapshot(args.repo) if args.uncommitted else args.head
        def both(extra=()):
            return [run_many(args.repo, ref, args.test, args.runs, python, args.timeout, extra)
                    for ref in (before, after)]

        base, head = both()
        label, why = verdict(base, head)
        copied = []
        if args.copy_ignored and set(base) == set(head) == {"fail"} and missing_files(base, head):
            root = git(args.repo, "rev-parse", "--show-toplevel")
            copied = [n for n in missing_files(base, head) if inside(root, n)]
            base, head = both(copied)
            label, why = verdict(base, head)
        culprits = []
        if label == "related":
            culprits = find_culprits(args.repo, before, after, args.test,
                                     args.runs, python, args.timeout, copied)
    except FileNotFoundError:
        return fail("Git is not installed or not on PATH")
    except subprocess.CalledProcessError as e:
        stderr = e.stderr.decode(errors="replace") if isinstance(e.stderr, bytes) else e.stderr
        return fail(stderr.strip())
    except (ValueError, SetupError) as e:
        return fail(str(e))
    if args.report:
        try:
            Path(args.report).write_text(
                markdown(args.test, label, why, base, head, culprits, copied), encoding="utf-8")
        except OSError as e:
            return fail(f"could not save the report: {e}")

    if args.json:
        print(json.dumps({"verdict": label, "reason": why, "base": base,
                          "head": head, "culprits": culprits, "copied": copied,
                          "output": {n: next((x.output for x in r if x != "pass"), "")
                                     for n, r in (("base", base), ("head", head))}}, indent=2))
    else:
        for name, r in (("base", base), ("head", head)):
            print(f"{name}: {r.count('pass')} passed, {r.count('fail')} failed, {r.count('error')} errors")
        print(f"\nVerdict: {label.upper()}\n{why}")
        if copied:
            print(f"Reran with these gitignored files copied to both sides: {', '.join(copied)}")
        if label in ("unsure", "flaky"):
            for name, r in (("base", base), ("head", head)):
                bad = next((x for x in r if x != "pass" and x.output), None)
                if bad:
                    print(f"\n--- last output on {name} ---\n{bad.output}")
        if culprits:
            print("\nUndoing these changes makes the test pass:")
            print("\n".join(f"  {c}" for c in culprits))
        elif label == "related":
            print("\nCould not narrow it down to specific lines.")
    return EXIT_CODES[label]


if __name__ == "__main__":
    sys.exit(main())
