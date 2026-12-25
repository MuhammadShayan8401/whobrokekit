# WhoBrokeKit

![CI](https://github.com/MuhammadShayan8401/whobrokekit/actions/workflows/ci.yml/badge.svg)

![WhoBrokeKit demo](https://raw.githubusercontent.com/MuhammadShayan8401/whobrokekit/main/docs/demo.gif)

**Did your change break that test? Get proof, not a guess.**

No AI key, no server, no account. It runs on your machine.

```
base: 3 passed, 0 failed, 0 errors
head: 0 passed, 3 failed, 0 errors

Verdict: RELATED
Undoing these changes makes the test pass:
  app.py:2
```

`whobroke` runs the test before and after your change. If your change is responsible,
it undoes parts of the diff until it finds the lines that matter.

> **Warning:** it runs the repository's code on your machine with no sandbox.
> Only use it on code you trust.

## Quick start
Needs Git and Python 3.10+.

```
pip install whobrokekit pytest
whobroke demo
```

## Usage

```
whobroke doctor                                                  # check your setup
whobroke analyze --test tests/test_app.py::test_total            # last commit
whobroke analyze --test tests/test_app.py::test_total --uncommitted
whobroke analyze --test src/math.test.ts::"adds numbers" --base main
whobroke analyze --test <test> --report report.md                # save the evidence
```

The file type picks the runner: `.py` uses pytest. Other files use Vitest or Jest, whichever is installed.
For JavaScript, you need Node.js and must run `npm install` first. Without setup commands, both commits
use your installed packages, so dependency changes are not tested.

| Option | Meaning | Default |
|---|---|---|
| `--base` / `--head` | commits to compare | `HEAD~1` / `HEAD` |
| `--uncommitted` | test your uncommitted work against `HEAD` | off |
| `--runs` | times each test runs | 3 |
| `--timeout` | seconds per run | 300 |
| `--python` | Python with your project's packages | `python` |
| `--report` | save a Markdown report | off |
| `--copy-ignored` | if it fails both times, rerun with your gitignored files | off |
| `--json` | machine-readable output | off |

| Exit code | Meaning |
|---|---|
| 0 | unrelated to your change |
| 1 | related |
| 2 | flaky or unsure |
| 3 | setup error |

## Setup commands
Add `whobroke.toml` to the root of your project. Each command runs in every temporary checkout.

```toml
[setup]
copy = [".env"]   # gitignored files your tests need
run = ["npm ci"]
teardown = []
timeout = 600

[env]
CI = "1"
```

Commands must finish, so start services in detached mode (`docker compose up -d`) and stop
them in `teardown`. When `run` is set, your installed `node_modules` is not reused, so install
packages there. Setting `use_installed_node_modules = true` reuses it, but then a command such
as `npm ci` would delete your real packages.

## Gitignored files
Temporary copies don't contain files such as `.env`. `--copy-ignored` adds them to both sides and
reruns. Your code then runs with your real keys and addresses, so use it only on code you trust.
Ignored build output is copied too, which can skew the "before" result. `setup.copy` picks exact files.

## Limits
- pytest, Vitest and Jest only, one test or test file at a time.
- Checks committed changes unless you pass `--uncommitted`.
- Large diffs are slow, since each part is tried in turn.
- The reported lines are one set that fixes the test, not always the only one.

## Roadmap
AI-chosen experiments, Docker isolation, GitHub Action.

If this saved you time, a star helps others find it.

## Author
Muhammad Shayan Ahmed

## License
MIT