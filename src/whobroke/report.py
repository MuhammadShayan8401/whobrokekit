"""Markdown report for an issue or pull request."""


def markdown(test, label, why, base, head, culprits, copied=(), hint=""):
    lines = [f"## WhoBrokeKit: {label.upper()}", "", why, "", f"Test: `{test}`", "",
             "| Commit | Passed | Failed | Errors |", "|---|---|---|---|"]
    for name, r in (("before", base), ("after", head)):
        lines.append(f"| {name} | {r.count('pass')} | {r.count('fail')} | {r.count('error')} |")
    if hint:
        lines += ["", f"**Next step:** {hint}"]
    if copied:
        lines += ["", "Gitignored files copied to both sides: " + ", ".join(f"`{n}`" for n in copied)]
    if culprits:
        lines += ["", "Undoing these changes makes the test pass:", ""]
        lines += [f"- `{c}`" for c in culprits]
    for name, r in (("before", base), ("after", head)):
        bad = next((x for x in r if x != "pass" and x.output), None)
        if bad:
            lines += ["", f"### Output {name}", "", "~~~~text", bad.output, "~~~~"]
    return "\n".join(lines) + "\n"
