#!/usr/bin/env bash
# For https://pre-commit.com, which gives the names of files. If something is staged, or two commits are named, only the added
# lines count. With --all-files nothing is staged, and then the files count as a whole.
set -euo pipefail
here=$(dirname "$(readlink -f "$0")")
RUNEWARN=$("$here/get.sh" "$here/../.cache/program")
export RUNEWARN
names=()
for name in "$@"; do names+=(":(top,literal)$name"); done
if [[ -n ${PRE_COMMIT_FROM_REF:-} && -n ${PRE_COMMIT_TO_REF:-} ]]; then
    exec "$here/runewarn-git" "$PRE_COMMIT_FROM_REF...$PRE_COMMIT_TO_REF" -- "${names[@]}"
elif ! git diff --cached --quiet --no-ext-diff; then
    exec "$here/runewarn-git" -- "${names[@]}"
fi
exec "$RUNEWARN" -- "$@"
