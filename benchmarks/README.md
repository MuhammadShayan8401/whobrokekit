# Accuracy on real bugs

31 bug fixes from click, itsdangerous, MarkupSafe, more-itertools, PyJWT, boltons and toolz.
For each, the source files were put back to their state before the fix, so the fix's own test fails.
Measured with WhoBrokeKit 0.6.3 code, 2 runs per test, on Linux.

| Scenario | Correct answer | Right | Wrong | Unsure |
|---|---|---|---|---|
| The change brings the bug back | related | 31 | 0 | 0 |
| The bug was there before the change | unrelated | 31 | 0 | 0 |
| A harmless change, test passing | unsure (nothing to reproduce) | 31 | 0 | 0 |

In all 31 "related" cases, every reported line was in a file that carried the bug.

## Read this before quoting the numbers
These results show the method works on **easy** cases. They are not a real-world success rate.

- The bugs are rebuilt by undoing fixes, not taken from the commits that first introduced them.
- All projects are pure Python with fast, repeatable tests and no services.
- Each change is small, and only one harmless file is added as noise.
- Cases where the test could not run at either commit were not selected.

Not measured here: flaky tests, databases or servers, environment variables, compiled extensions,
dependency changes, large diffs, and bugs from several commits back. These are where wrong or
unsure answers are more likely. If you find one, please open an issue.

## Reproduce

    pip install -e . pytest
    python benchmarks/accuracy.py run     # uses cases.json; delete results.json first
