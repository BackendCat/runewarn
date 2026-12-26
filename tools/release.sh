#!/usr/bin/env bash
# Stage a local archive. Usage is tools/release.sh VERSION [PROGRAM].
set -euo pipefail
cd "$(dirname "$0")/.."
version=${1:?supply a version}
[[ $version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ && $# -le 2 ]] || exit 2
[[ -s LICENSE ]] || { echo "Missing project LICENSE" >&2; exit 1; }
status=$(git status --porcelain)
[[ -z $status ]] || { echo "Commit the inputs before staging" >&2; exit 1; }
if (( $# == 1 )); then
    python3 -I tools/tables.py .cache/ucd cli/src/unicode.rt
    bazel build //cli
fi
program=${2:-bazel-bin/cli/cli}
info=$(file -bL "$program")
[[ $info == *x86-64* && $info == *static* ]] || { echo "Expected a static x86-64 executable" >&2; exit 1; }
[[ $("$program" --version) == "runewarn $version" ]] || { echo "Version mismatch" >&2; exit 1; }
name=runewarn-$version-linux-x86_64
out=.scratch/release
umask 022
mkdir -p "$out"
mkdir "$out/$name"
install -m 755 "$program" "$out/$name/runewarn"
install -m 755 examples/pre-commit "$out/$name/runewarn-git"
install -m 644 LICENSE README.md "$out/$name/"
tools/licenses.sh >"$out/$name/LICENSES-OF-OTHERS.txt"
committed=$(git log -1 --format=%ct)
cd "$out"
set -C
tar --sort=name --owner=0 --group=0 --numeric-owner --mtime="@$committed" -cf - "$name" \
    | gzip -n9 >"$name.tar.gz"
sha256sum "$name.tar.gz" >"$name.tar.gz.sha256"
sha256sum -c "$name.tar.gz.sha256"
