# Changelog

## 0.4.0
- `whobroke analyze` without `--test` finds every failing pytest test and checks each one
- A change that stops a test file from loading is now related

## 0.3.1
- A test that fails before and after is now unsure when gitignored files such as `.env` are missing
- `--copy-ignored` reruns both sides with your gitignored files when a test fails before and after
- `setup.copy` copies chosen files into the temporary checkouts
- Thanks to Yash Parmar for reporting the problem

## 0.3.0
- `whobroke.toml` setup and teardown commands
- Jest support
- `--uncommitted` to check work before committing
- `--report` for a Markdown report
- `whobroke doctor`
- Workflow to publish to PyPI

## 0.2.1
- Shows the test output when a verdict is unsure or flaky
- A test that fails before and after with different errors is now unsure, not unrelated

## 0.2.0
- Vitest support for JavaScript and TypeScript tests, including packages in subfolders
- An unhandled error in Vitest counts as a failure, as it does in CI

## 0.1.0
First release.
- Runs one pytest test before and after a change, several times
- Verdicts: related, unrelated, flaky, unsure
- Finds the changed lines responsible for a related failure
- `whobroke demo` and `--json` output

Limits: pytest only, one test at a time, committed changes only, no sandbox.
