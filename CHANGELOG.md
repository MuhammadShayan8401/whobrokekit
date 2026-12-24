# Changelog

## 0.1.0
First release.
- Runs one pytest test before and after a change, several times
- Verdicts: related, unrelated, flaky, unsure
- Finds the changed lines responsible for a related failure
- `whobroke demo` and `--json` output

Limits: pytest only, one test at a time, committed changes only, no sandbox.
