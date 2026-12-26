#!/usr/bin/env bash
# The step of action.yml. It fetches the two ends of the pull request into a repository of its own, without a working tree:
# no file of the pull request lies where a program could take it for a setting, and none is run.
set -euo pipefail
export LC_ALL=C GIT_TERMINAL_PROMPT=0 GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null

fail() { echo "::error::runewarn: $1"; exit 2; }

for tool in git curl jq awk; do command -v "$tool" >/dev/null || fail "this runner has no $tool"; done
case $GITHUB_EVENT_NAME in
    pull_request|pull_request_target) ends='.pull_request | .base.sha, .head.sha' ;;
    merge_group) ends='.merge_group | .base_sha, .head_sha' ;;
    *) fail "this works for pull_request_target, pull_request and merge_group, not for $GITHUB_EVENT_NAME" ;;
esac
{ read -r base && read -r head; } < <(jq -r "$ends" "$GITHUB_EVENT_PATH") || fail 'the event names no commits'
commit='^[0-9a-f]{40}([0-9a-f]{24})?$'
[[ $base =~ $commit && $head =~ $commit ]] || fail 'the event names no commits'

work=$(mktemp -d "${RUNNER_TEMP:-/tmp}/runewarn.XXXXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
here=$(dirname "$(readlink -f "$0")")
program=$("$here/get.sh" "$work/program") || fail 'the program could not be fetched, see above'

# Where the branch began. Asking for it saves fetching the whole history.
: >"$work/header"
if [[ -n $RUNEWARN_TOKEN ]]; then printf 'header = "Authorization: Bearer %s"\n' "$RUNEWARN_TOKEN" >"$work/header"; fi
fork=$(curl -qfsSL --retry 3 --max-time 120 -K "$work/header" -H 'Accept: application/vnd.github+json' \
    "$GITHUB_API_URL/repos/$GITHUB_REPOSITORY/compare/$base...$head?per_page=1" | jq -r .merge_base_commit.sha) || fail 'GitHub did not say where the branch began'
[[ $fork =~ $commit ]] || fail 'GitHub did not say where the branch began'

git init -q --bare "$work/repository"
cd "$work/repository"
git remote add origin "$GITHUB_SERVER_URL/$GITHUB_REPOSITORY"
if [[ -n $RUNEWARN_TOKEN ]]; then
    # In the environment, so that the token is in no command line and in no file of the repository.
    export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0="http.$GITHUB_SERVER_URL/.extraheader"
    GIT_CONFIG_VALUE_0="AUTHORIZATION: basic $(printf 'x-access-token:%s' "$RUNEWARN_TOKEN" | base64 -w0)"
    export GIT_CONFIG_VALUE_0
fi
git fetch -q --depth=1 --no-tags --filter=blob:none origin "$fork" "$head" || fail 'the commits could not be fetched'
# All changed files in one go. If this Git can't, each is fetched when it is read. An empty list would fetch the whole repository.
git diff --raw --no-abbrev -M100% -z --diff-filter=d "$fork" "$head" -- | tr '\0' '\n' |
    awk '/^:[0-7]+ [0-7]+ [0-9a-f]+ [0-9a-f]+ [AMT]/ { if ($1 != ":160000" && $3 !~ /^0+$/) print $3; if ($2 != "160000") print $4 }' |
    sort -u >"$work/wanted"
if [[ -s $work/wanted ]]; then
    git -c fetch.negotiationAlgorithm=noop fetch -q origin --no-tags --no-write-fetch-head --recurse-submodules=no \
        --filter=blob:none --stdin <"$work/wanted" 2>/dev/null || true
fi

patterns=()
while IFS= read -r pattern; do
    [[ -z ${pattern//[[:space:]]/} ]] || patterns+=(":(top,exclude)$pattern")
done <<<"${RUNEWARN_EXCLUDE:-}"
status=0
RUNEWARN=$program timeout 900 "$here/runewarn-git" --github "$fork" "$head" -- "${patterns[@]}" || status=$?
case $status in
    0|1) exit "$status" ;;
    124) fail 'stopped after 15 minutes' ;;
    *) fail 'not finished, see above' ;;
esac
