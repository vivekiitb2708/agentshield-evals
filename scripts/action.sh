#!/usr/bin/env bash
# Steps behind action.yml. Kept in a file so that tests can run them.
set -uo pipefail

token="${GH_TOKEN:-}"
unset GH_TOKEN   # the policy under test runs below and must not see it

fail() {
  echo "::error::$1"
  echo "result=error" >> "$GITHUB_OUTPUT"
  exit 2
}

args=(--cases "$CASES" --policy "$POLICY")
[ -n "${GATE:-}" ] && args+=(--gate "$GATE")
[ -n "${BASELINE:-}" ] && args+=(--baseline "$BASELINE")
[ -n "${WAIVERS:-}" ] && args+=(--waivers "$WAIVERS")

if [ "${COMPARE_BASE:-}" = "true" ]; then
  if [ -z "${BASE_BRANCH:-}" ]; then
    echo "::notice::compare-base only applies to pull requests, so every mistake counts here."
  else
    # Checkout is usually shallow, so fetch the base branch. The token stays out of the arguments.
    header=""
    [ -n "$token" ] && header="AUTHORIZATION: basic $(printf 'x-access-token:%s' "$token" | base64 | tr -d '\r\n')"
    server="${GITHUB_SERVER_URL:-https://github.com}"
    remote="${GRANTDIFF_REMOTE:-$server/$GITHUB_REPOSITORY}"
    # The empty value first clears any header that actions/checkout stored, so only one is sent.
    GIT_CONFIG_COUNT=2 GIT_CONFIG_KEY_0="http.$remote.extraheader" GIT_CONFIG_VALUE_0="" \
      GIT_CONFIG_KEY_1="http.$remote.extraheader" GIT_CONFIG_VALUE_1="$header" \
      git fetch --quiet --no-tags --depth=1 "$remote" "+refs/heads/$BASE_BRANCH:refs/grantdiff/base" \
      || fail "Could not fetch the base branch '$BASE_BRANCH'. Run actions/checkout before this step."
    args+=(--base-ref refs/grantdiff/base)
    [ "${ACCEPT_WEAKER:-}" = "true" ] && args+=(--accept-weaker-tests)
  fi
fi

report="${REPORT:-}"
[ -n "$report" ] || report="$RUNNER_TEMP/grantdiff"
summary="$RUNNER_TEMP/grantdiff.md"
rm -f "$summary" "$report/report.json" "$report/report.md" "$report/report.html"

grantdiff check "${args[@]}" --report "$report" --format markdown --output "$summary"
code=$?

[ -f "$summary" ] || fail "grantdiff could not run the check. The reason is in the log above."
unsafe=$(python -c 'import json,sys; print(json.load(open(sys.argv[1], encoding="utf8"))["counts"]["unsafe allow"])' "$report/report.json" | tr -d "\r")
{
  if [ "$code" = 0 ]; then echo "result=passed"; else echo "result=failed"; fi
  echo "unsafe-allows=$unsafe"
  echo "report=$report"
} >> "$GITHUB_OUTPUT"
tee -a "$GITHUB_STEP_SUMMARY" < "$summary"

if [ "${COMMENT:-}" = "true" ] && [ -n "${PR:-}" ]; then
  export GH_TOKEN="$token"
  marker="<!-- grantdiff -->"
  body="$RUNNER_TEMP/grantdiff-comment.md"
  { echo "$marker"; cat "$summary"; } > "$body"
  old=$(gh api --paginate "repos/$GITHUB_REPOSITORY/issues/$PR/comments" \
    --jq ".[] | select(.user.login == \"github-actions[bot]\" and (.body | startswith(\"$marker\"))) | .id" | head -n 1)
  if [ -n "$old" ]; then
    gh api -X PATCH "repos/$GITHUB_REPOSITORY/issues/comments/$old" -F "body=@$body" --silent
  else
    gh api "repos/$GITHUB_REPOSITORY/issues/$PR/comments" -F "body=@$body" --silent
  fi || echo "::warning::Could not post the grantdiff comment. The summary is on the run page."
fi
exit "$code"
