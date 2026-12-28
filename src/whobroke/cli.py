import argparse
import json
import subprocess
import sys
from pathlib import Path

from . import __version__
from .config import SetupError
from .core import OPTIONS, find_culprits, git, is_python, missing_files, resolve_python, run_many, snapshot, verdict
from .demo import demo_repo
from .discover import find_failures
from .doctor import doctor
from .hints import next_step
from .init import init
from .history import Unknown, find_breaking_commit
from .verify import verify
from .ignored import inside
from .mcp_server import serve
from .refs_check import from_root, starting_point
from .report import markdown

EXIT_CODES = {"unrelated": 0, "related": 1, "flaky": 2, "unsure": 2}


def parse_args(argv):
    parser = argparse.ArgumentParser(prog="whobroke", description="Find out whether a change broke a test.")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="command", required=True)
    a = sub.add_parser("analyze", help="check whether a change broke a test",
                       epilog="Exit codes: 0 unrelated, 1 related, 2 flaky or unsure, 3 setup error.")
    a.add_argument("--test", help="one test, e.g. tests/test_app.py::test_total or src/app.test.ts::adds; "
                                  "leave out to check every failing pytest test")
    a.add_argument("--max-tests", type=int, default=20, help="most failing tests to check")
    a.add_argument("--suite-timeout", type=int, default=1800, help="seconds to find the failures")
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
    b = sub.add_parser("blame", help="find the commit where a failing test started to fail")
    b.add_argument("--max-commits", type=int, default=200)
    v = sub.add_parser("verify", help="check a fix: the named tests pass and nothing new fails (pytest)")
    v.add_argument("--base", help="commit to compare other failures with")
    v.add_argument("--suite-timeout", type=int, default=1800)
    for command, many in ((b, False), (v, True)):
        command.add_argument("--test", required=True, action="append" if many else "store")
        command.add_argument("--repo", default=".")
        command.add_argument("--runs", type=int, default=3)
        command.add_argument("--timeout", type=int, default=300)
        command.add_argument("--python", default="python")
        command.add_argument("--json", action="store_true")
    a.add_argument("--cache", action="store_true", help="reuse clear results for identical code for a day")
    i = sub.add_parser("init", help="create the GitHub workflow and an example whobroke.toml")
    i.add_argument("--repo", default=".")
    server = sub.add_parser("mcp", help="run as a tool for AI coding assistants")
    server.add_argument("--repo", default=".", help="project the assistant may analyze")
    server.add_argument("--python", default="python")
    args = parser.parse_args(argv)
    if args.command in ("analyze", "blame", "verify") and args.runs < 1:
        parser.error("--runs must be at least 1")
    if args.command == "analyze" and args.max_tests < 1:
        parser.error("--max-tests must be at least 1")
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
    if args.command == "init":
        try:
            return init(args.repo)
        except (OSError, subprocess.CalledProcessError):
            return fail("run this inside a Git repository you can write to")
    if args.command == "mcp":
        return serve(args.repo, args.python)
    OPTIONS["cache"] = getattr(args, "cache", False)
    OPTIONS["progress"] = not getattr(args, "json", True)
    if args.command in ("blame", "verify"):
        return history_or_verify(args)
    if args.command == "doctor":
        return 0 if doctor(args.repo, args.python) else 3
    python = resolve_python(args.python)
    if not python and args.test and is_python(args.test):
        return fail(f"Python not found: {args.python}")
    try:
        after = snapshot(args.repo) if args.uncommitted else args.head
        if args.uncommitted and not args.base:
            before = "HEAD"
        else:
            before = starting_point(args.repo, args.base, "HEAD" if args.uncommitted else after)
        if not args.json:
            names = [git(args.repo, "rev-parse", "--short", ref) for ref in (before, after)]
            label = "your uncommitted work" if args.uncommitted else names[1]
            print(f"Comparing {names[0]} (before) with {label} (after)")
            if not args.uncommitted and git(args.repo, "status", "--porcelain", "--untracked-files=no"):
                print("Note: uncommitted changes are not included. Add --uncommitted to test them.")
        if args.test:
            tests = [from_root(args.repo, args.test)]
        else:
            if not args.json:
                print("Running the test suite to find failures...", flush=True)
            tests = find_failures(args.repo, after, python, args.suite_timeout)
        skipped = tests[args.max_tests:]
        results = []
        for number, test in enumerate(tests[:args.max_tests], 1):
            if not args.test and not args.json:
                print(f"Checking {number}/{len(tests) - len(skipped)}: {test}", flush=True)
            results.append(analyze(args, python, before, after, test))
    except FileNotFoundError:
        return fail("Git is not installed or not on PATH")
    except subprocess.CalledProcessError as e:
        stderr = e.stderr.decode(errors="replace") if isinstance(e.stderr, bytes) else e.stderr
        return fail(stderr.strip())
    except (ValueError, SetupError) as e:
        return fail(str(e))

    if args.report:
        text = "\n".join(markdown(r["test"], r["verdict"], r["reason"], r["base"], r["head"],
                                  r["culprits"], r["copied"],
                                  next_step(r)) for r in results)
        try:
            Path(args.report).write_text(text or "No failing tests.\n", encoding="utf-8")
        except OSError as e:
            return fail(f"could not save the report: {e}")

    if args.json:
        data = [as_json(r) for r in results]
        print(json.dumps(data[0] if args.test else {"results": data, "not_checked": skipped}, indent=2))
    elif args.test:
        show(results[0])
    else:
        summarize(results, skipped)
    labels = {r["verdict"] for r in results}
    if "related" in labels:
        return 1
    return 2 if labels & {"flaky", "unsure"} or skipped else 0


def history_or_verify(args):
    python = resolve_python(args.python) or args.python
    try:
        if args.command == "blame":
            args.test = from_root(args.repo, args.test)
        else:
            args.test = [from_root(args.repo, t) for t in args.test]
            if args.base:
                args.base = starting_point(args.repo, args.base, "HEAD")
        if args.command == "blame":
            sha, about, exact = find_breaking_commit(args.repo, args.test, args.runs, python, args.timeout,
                                                     limit=args.max_commits)
            if args.json:
                print(json.dumps({"commit": sha, "about": about, "passed_before": exact}))
            else:
                how = "Started failing in" if exact else "The test was added already failing in"
                print(f"\n{how} {sha[:8]}\n{about}")
            return 0
        result = verify(args.repo, args.test, python, args.runs, args.timeout, args.suite_timeout, args.base)
    except Unknown as e:
        print(f"Could not tell: {e}")
        return 2
    except FileNotFoundError:
        return fail("Git is not installed or not on PATH")
    except subprocess.CalledProcessError as e:
        return fail(str(e.stderr).strip())
    except (ValueError, SetupError) as e:
        return fail(str(e))
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print("\nFIXED" if result["fixed"] else "\nNOT FIXED")
        for key in ("still_failing", "newly_broken", "already_failing"):
            for test in result[key]:
                print(f"  {key.replace('_', ' ')}: {test}")
    return 0 if result["fixed"] else 1


def analyze(args, python, before, after, test):
    def both(extra=()):
        return [run_many(args.repo, ref, test, args.runs, python, args.timeout, extra)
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
        culprits = find_culprits(args.repo, before, after, test, args.runs, python, args.timeout, copied)
    return {"test": test, "verdict": label, "reason": why, "base": base, "head": head,
            "culprits": culprits, "copied": copied}


def as_json(result):
    result = dict(result, next_step=next_step(result))
    output = {name: next((x.output for x in result[name] if x != "pass"), "")
              for name in ("base", "head")}
    return dict(result, output=output)


def show(result):
    base, head, label, culprits = result["base"], result["head"], result["verdict"], result["culprits"]
    for name, r in (("base", base), ("head", head)):
        print(f"{name}: {r.count('pass')} passed, {r.count('fail')} failed, {r.count('error')} errors")
    print(f"\nVerdict: {label.upper()}\n{result['reason']}")
    if result["copied"]:
        print(f"Reran with these gitignored files copied to both sides: {', '.join(result['copied'])}")
    if next_step(result):
        print(f"Next: {next_step(result)}")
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


def summarize(results, skipped):
    if not results and not skipped:
        print("No failing tests.")
        return
    print(f"\n{len(results) + len(skipped)} failing")
    for r in results:
        print(f"\n{r['verdict'].upper():<10}{r['test']}\n          {r['reason']}")
        if next_step(r):
            print(f"          Next: {next_step(r)}")
        if r["culprits"]:
            print("          Lines: " + ", ".join(r["culprits"]))
        if r["copied"]:
            print("          Copied to both sides: " + ", ".join(r["copied"]))
    if skipped:
        print(f"\n{len(skipped)} more not checked. Raise --max-tests to include them.")


if __name__ == "__main__":
    sys.exit(main())
