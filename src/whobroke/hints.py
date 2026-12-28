"""Turn an "unsure" or "flaky" verdict into a next step the user can take."""

HINTS = [
    ("did not reproduce", "Check you compared the right commits: try --base main, or --uncommitted."),
    ("--copy-ignored", "Run the same command again with --copy-ignored."),
    ("environment variable", "Set it in your shell, or under [env] in whobroke.toml."),
    ("is not installed or not found", "Install it, or add the install command to setup.run in whobroke.toml."),
    ("service is not running", "Start the service first, or add it to setup.run in whobroke.toml."),
    ("working folder", "Add setup.run = [\"pip install .\"] (or your install command) to whobroke.toml."),
    ("Timed out", "Raise the limit, for example --timeout 900."),
    ("Setup command failed", "Run that command by hand in a fresh clone to see why it fails."),
    ("same code gave different results", "Run with --runs 10 to measure how often it fails, then fix the flakiness."),
    ("could not run", "Run `whobroke doctor`, then run the test yourself on both commits."),
]


def next_step(result):
    if result["verdict"] not in ("unsure", "flaky"):
        return ""
    outputs = [x.output for x in result["head"] + result["base"] if x != "pass"]
    # The reason is more specific than raw output, so look there first.
    for text in (result["reason"], "\n".join(outputs)):
        for clue, hint in HINTS:
            if clue in text:
                return hint
    return ""
