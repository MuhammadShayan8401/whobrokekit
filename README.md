# WhoBrokeKit

![CI](https://github.com/MuhammadShayan8401/whobrokekit/actions/workflows/ci.yml/badge.svg)

![WhoBrokeKit demo](docs/demo.gif)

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
pip install "git+https://github.com/MuhammadShayan8401/whobrokekit" pytest
whobroke demo
```

## Usage

The file type picks the runner: `.py` uses pytest, anything else uses Vitest.

For Vitest, run `npm install` in your project first. Both commits use those installed
packages, so dependency changes are not tested. You need Node.js.

    whobroke analyze --test src/math.test.ts::"adds numbers"

    whobroke analyze --test tests/test_app.py::test_total --base main --head HEAD

| Option | Meaning | Default |
|---|---|---|
| `--runs` | times each test runs | 3 |
| `--timeout` | seconds per run | 300 |
| `--python` | Python with your project's packages | `python` |
| `--json` | machine-readable output | off |

| Exit code | Meaning |
|---|---|
| 0 | unrelated to your change |
| 1 | related |
| 2 | flaky or unsure |
| 3 | setup error |

## Limits
- pytest and Vitest only, one test or test file at a time.
- Checks committed changes only, so commit your work first.
- Large diffs are slow, since each part is tried in turn.
- The reported lines are one set that fixes the test, not always the only one.

## Roadmap
AI-chosen experiments, Docker isolation, GitHub Action.

If this saved you time, a star helps others find it.

## Author
Muhammad Shayan Ahmed

## License
MIT
