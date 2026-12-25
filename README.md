# WhoBrokeKit

![CI](https://github.com/MuhammadShayan8401/whobrokekit/actions/workflows/ci.yml/badge.svg)

![WhoBrokeKit demo](https://raw.githubusercontent.com/MuhammadShayan8401/whobrokekit/main/docs/demo.gif)

**Which failing tests did your change break? Get proof, not a guess.**

WhoBrokeKit runs failing tests before and after your change, tells your failures apart from old
ones, and narrows a broken test down to the changed lines. No AI key, server or account.

```
2 failing

RELATED   test_app.py::test_total
          Passes before the change and fails after it.
          Lines: app.py:2

UNRELATED test_app.py::test_login
          Already failing before the change.
```

> **Warning:** it runs the repository's code on your machine with no sandbox.
> Only use it on code you trust.

## Quick start
Needs Git and Python 3.10+.

```
pip install whobrokekit pytest
whobroke demo
```

Then, inside your own project:

```
whobroke doctor     # check your setup
whobroke analyze    # check every failing pytest test from your last commit
```

## Usage

```
whobroke analyze --base main                              # compare your branch with main
whobroke analyze --uncommitted                            # before you commit
whobroke analyze --test tests/test_app.py::test_total     # one test
whobroke analyze --test src/math.test.ts::"adds numbers"  # Vitest or Jest
whobroke analyze --report report.md                       # save the evidence
```

Without `--test`, your pytest suite runs once on the new code, then each failure is checked.
Vitest and Jest need `--test`, Node.js and `npm install`. Without setup commands, both commits use
your installed packages, so dependency changes are not tested.

| Verdict | Meaning |
|---|---|
| related | your change broke it |
| unrelated | it was already failing |
| flaky | the same code gave different results |
| unsure | not enough evidence, and the reason is shown |

| Option | Meaning | Default |
|---|---|---|
| `--test` | check one test | all failing pytest tests |
| `--base` / `--head` | commits to compare | `HEAD~1` / `HEAD` |
| `--uncommitted` | test uncommitted work against `HEAD` | off |
| `--runs` | times each test runs | 3 |
| `--timeout` | seconds per test run | 300 |
| `--suite-timeout` | seconds to find the failures | 1800 |
| `--max-tests` | most failures to check | 20 |
| `--python` | Python with your project's packages | `python` |
| `--copy-ignored` | if a test fails both times, rerun with gitignored files | off |
| `--report` | save a Markdown report | off |
| `--json` | machine-readable output | off |

| Exit code | Meaning |
|---|---|
| 0 | nothing related to your change |
| 1 | at least one related failure |
| 2 | flaky, unsure or not all tests checked |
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
- Automatic detection works with pytest only.
- Checks committed changes unless you pass `--uncommitted`.
- Large suites and diffs are slow, since each check is a real test run.
- The reported lines are one set that fixes the test, not always the only one.

## Roadmap
GitHub Action for pull requests, automatic failure detection for Vitest and Jest, Docker isolation.

If this saved you time, a star helps others find it.

## Author
Muhammad Shayan Ahmed

## License
MIT
