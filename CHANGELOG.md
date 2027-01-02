# Changelog

## 0.7.1
- Errors in `whobroke.toml` now name the file. Thanks to @MakaBaka67.

## 0.7.0
- `whobroke init` creates the GitHub workflow and an example config
- Unsure and flaky verdicts suggest a next step
- Accuracy measured on 31 real bugs, with its limits, in `benchmarks/`
- The GitHub Action is tested in CI and has a new `base` input
- Added `SECURITY.md`

## 0.6.3
- New README with a banner; purple Marketplace icon

## 0.6.2
Fixes wrong or unclear verdicts:
- `--base` compares with where your branch split off, so later changes on main are not blamed on you
- Editable installs: the temporary copy's code is imported, or the verdict is unsure
- A syntax error or broken import is related when you pass `--test`
- A test that starts timing out is related
- Missing variables, modules or services give unsure instead of unrelated
- Test paths from a subfolder, non-English file names, deleted files and one-commit repositories
- Output says which commits were compared

## 0.6.1
- Fixed: tests in a subfolder with its own pytest settings, such as `backend/`, now run from that folder
- Fixed: a suite with no tests is no longer reported as an error

## 0.6.0
- GitHub Action that comments the result on pull requests
- `whobroke verify` and the `verify_fix` assistant tool
- `whobroke blame` finds the commit where a test started failing
- `analyze` without `--test` also finds Vitest and Jest failures
- Progress messages, and `--cache` to reuse results

## 0.5.0
- `whobroke mcp`: AI coding assistants can run analyses. No API key is needed by WhoBrokeKit.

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
