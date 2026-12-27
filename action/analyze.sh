#!/usr/bin/env bash
# Writes the report. Test failures never fail this step; only a setup error does.
report="${RUNNER_TEMP:-/tmp}/whobroke.md"
rm -f "$report"
if [ -z "$WB_BASE" ]; then
  echo "WhoBrokeKit only runs on pull_request events."; exit 0
fi
read -r -a extra <<< "$WB_ARGS"
"$WB_PYTHON" -m whobroke.cli analyze --base "$WB_BASE" --python "$WB_PYTHON" --report "$report" "${extra[@]}" && code=0 || code=$?
if [ -f "$report" ] && [ -n "$GITHUB_STEP_SUMMARY" ]; then cat "$report" >> "$GITHUB_STEP_SUMMARY"; fi
if [ "$code" -ge 3 ]; then
  echo "::error::WhoBrokeKit could not run. Use actions/checkout with fetch-depth: 0 and install your dependencies first."
  exit "$code"
fi
