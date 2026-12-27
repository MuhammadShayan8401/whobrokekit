#!/usr/bin/env bash
# Creates one comment and updates it on later runs.
report="${RUNNER_TEMP:-/tmp}/whobroke.md"
[ -f "$report" ] || exit 0
marker="<!-- whobrokekit -->"
body="${RUNNER_TEMP:-/tmp}/whobroke-comment.md"
{ echo "$marker"; head -c 60000 "$report"; } > "$body"
id=$(gh api "repos/$GITHUB_REPOSITORY/issues/$WB_PR/comments" --paginate \
  --jq ".[] | select(.user.login == \"github-actions[bot]\" and (.body | startswith(\"$marker\"))) | .id" | head -n 1)
if [ -n "$id" ]; then
  gh api -X PATCH "repos/$GITHUB_REPOSITORY/issues/comments/$id" -F "body=@$body" >/dev/null
else
  gh api "repos/$GITHUB_REPOSITORY/issues/$WB_PR/comments" -F "body=@$body" >/dev/null
fi || echo "::warning::Could not comment (pull requests from forks are read-only). See the job summary."
