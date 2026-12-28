<p align="center">
  <img src="https://raw.githubusercontent.com/MuhammadShayan8401/whobrokekit/main/docs/banner.png" width="100%" alt="WhoBrokeKit: did your change break that test? Get proof, not a guess.">
</p>

<p align="center">
  <a href="https://pypi.org/project/whobrokekit/"><img src="https://img.shields.io/pypi/v/whobrokekit?color=6d28d9" alt="PyPI version"></a>
  <a href="https://github.com/MuhammadShayan8401/whobrokekit/actions/workflows/ci.yml"><img src="https://github.com/MuhammadShayan8401/whobrokekit/actions/workflows/ci.yml/badge.svg" alt="CI status"></a>
  <img src="https://img.shields.io/badge/python-3.10%2B-3776ab" alt="Python 3.10 or newer">
  <img src="https://img.shields.io/badge/license-MIT-34d399" alt="MIT license">
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#github-action">GitHub Action</a> ·
  <a href="#ai-coding-assistants">AI assistants</a> ·
  <a href="#usage">Usage</a> ·
  <a href="#limits">Limits</a>
</p>

A test is failing. **Is it your change, or was it already broken?** WhoBrokeKit answers by running
the test before and after your change, then narrows a broken test down to the responsible lines.
No AI key, server or account.

<p align="center"><img src="https://raw.githubusercontent.com/MuhammadShayan8401/whobrokekit/main/docs/demo.gif" alt="Animation of the whobroke demo command"></p>

## Why WhoBrokeKit

- **Evidence, not guesses.** Verdicts come from real test runs.
- **Finds the lines.** It undoes parts of your diff until the test passes.
- **Says when it is unsure,** and suggests what to try next.
- **Fits your workflow:** command line, pull requests and AI coding assistants.

Works with **pytest**, **Vitest** and **Jest**.

## Quick start
Needs Git and Python 3.10+.

```
pip install whobrokekit pytest
whobroke demo
```

Then, inside your own project:

```
whobroke doctor     # check your setup
whobroke init       # create the GitHub workflow and an example config
whobroke analyze    # check every failing test from your last commit
```

> [!WARNING]
> WhoBrokeKit runs your repository's code on your machine with no sandbox. Only use it on code you trust.

## GitHub Action
Run `whobroke init` in your project to create the workflow below, then check its install steps.

Comments on pull requests with which failures are new. Add `.github/workflows/whobroke.yml`:

```yaml
name: WhoBrokeKit
on: pull_request
permissions:
  contents: read
  pull-requests: write
jobs:
  whobroke:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
          persist-credentials: false
      - uses: actions/setup-python@v5
        with:
          python-version: "3.13"
      - run: pip install -r requirements.txt pytest   # your project's install step
      - uses: MuhammadShayan8401/whobrokekit@v0.7.0
```

For JavaScript, also add `actions/setup-node` and `npm ci`. It runs the pull request's code, so keep
the `pull_request` trigger and never use `pull_request_target`. Pull requests from forks get the job
summary but no comment.

## AI coding assistants
WhoBrokeKit can run as an MCP server, so an assistant can check a failure with real test runs
before it starts fixing. WhoBrokeKit needs no API key; your assistant supplies the AI.

Claude Code, from your project folder:

```
claude mcp add --transport stdio whobroke -- whobroke mcp
```

Cursor, in `.cursor/mcp.json`:

```json
{
  "mcpServers": {
    "whobroke": {"command": "whobroke", "args": ["mcp", "--repo", "${workspaceFolder}"]}
  }
}
```

Then ask: "Did my change break the failing tests?" If `whobroke` or your project's Python is inside
a virtual environment, give their full paths (`--python` sets the latter). The verdict, lines and
up to 1,500 characters of failure output go to your assistant, and so to its AI provider.

## Usage

```
whobroke analyze --base main                              # compare your branch with main
whobroke analyze --uncommitted                            # before you commit
whobroke analyze --test tests/test_app.py::test_total     # one test
whobroke analyze --test src/math.test.ts::"adds numbers"  # Vitest or Jest
whobroke analyze --report report.md                       # save the evidence
```

Without `--test`, your suites (pytest, Vitest, Jest) run once on the new code, then each failure is checked.
JavaScript needs Node.js and `npm install`. Without setup commands, both commits use your installed
packages, so dependency changes are not tested.

| Verdict | Meaning |
|---|---|
| related | your change broke it |
| unrelated | it was already failing |
| flaky | the same code gave different results |
| unsure | not enough evidence, and the reason is shown |

<details>
<summary><b>All options</b></summary>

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

</details>

### More commands

```
whobroke blame --test tests/test_app.py::test_total     # which commit broke it
whobroke verify --test tests/test_app.py::test_total    # fixed, and nothing else broken?
whobroke analyze --cache                                # reuse results for identical code
```

`blame` follows the main line of history and assumes the test broke once. `--cache` can be stale if
your packages or services change, so it is off by default.

### What gets compared
By default, the last commit: `HEAD~1` and `HEAD`. A bug from an earlier commit shows as unrelated.
To check your whole branch, use `--base main`, which compares with where the branch split from main.

### Setup commands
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

### Gitignored files
Temporary copies don't contain files such as `.env`. `--copy-ignored` adds them to both sides and
reruns. Your code then runs with your real keys and addresses, so use it only on code you trust.
Ignored build output is copied too, which can skew the "before" result. `setup.copy` picks exact files.

## Accuracy
On 31 rebuilt bugs from 7 pure-Python libraries, all three test scenarios gave the expected answer.
These are easy cases, not a real-world success rate: see [the method and its limits](https://github.com/MuhammadShayan8401/whobrokekit/blob/main/benchmarks/README.md).

## Limits
- `verify` checks the rest of the suite for pytest and the JavaScript runners it finds.
- Checks committed changes unless you pass `--uncommitted`.
- Large suites and diffs are slow, since each check is a real test run.
- The reported lines are one set that fixes the test, not always the only one.

## Roadmap
- Sandboxed runs with Docker
- Better detection of setup problems
- Faster search on large changes

## Contributing
Bug reports with the command and its output are very welcome: [open an issue](https://github.com/MuhammadShayan8401/whobrokekit/issues).
See [CONTRIBUTING.md](https://github.com/MuhammadShayan8401/whobrokekit/blob/main/CONTRIBUTING.md) to send a pull request.

If WhoBrokeKit saved you time, a star helps others find it.

## License
[MIT](https://github.com/MuhammadShayan8401/whobrokekit/blob/main/LICENSE) © 2026 Muhammad Shayan Ahmed
