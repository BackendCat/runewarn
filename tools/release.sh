#!/bin/bash
# Makes the archive of a release in .scratch/release/ and beside it its SHA-256. This publishes nothing.
# Usage: tools/release.sh VERSION [PROGRAM]
# PROGRAM is what a build with all proofs made. Without it, that build is done first.
# scripts/release.sha256 has to name this archive before the tag is set, so nothing in the archive may depend on that file or on
# the commit: the times in it are the date of the version in CHANGELOG.md.
set -euo pipefail

cd "$(dirname "$0")/.."
version=${1:-}
if [[ ! $version =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || (( $# > 2 )); then
  echo "usage: tools/release.sh VERSION [PROGRAM]" >&2
  exit 1
fi
if [[ $# -lt 2 ]]; then
  bazel build //cli
fi
program=${2:-bazel-bin/cli/cli}
if [[ $(file -bL "$program") != *x86-64*static* ]]; then
  echo "$program is not a program for x86-64 without libraries of the system" >&2
  exit 1
fi
if [[ $("$program" --version) != "runewarn $version" ]]; then
  echo "$program is another version" >&2
  exit 1
fi
day=$(sed -n "s/^## ${version//./\\.} - \([0-9]\{4\}-[0-9][0-9]-[0-9][0-9]\)$/\1/p" CHANGELOG.md)
if [[ -z $day ]]; then
  echo "CHANGELOG.md has no date for $version" >&2
  exit 1
fi

name=runewarn-$version-linux-x86_64
out=.scratch/release
umask 022
mkdir -p "$out"
work=$(mktemp -d "$out/build.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
mkdir "$work/$name"
install -m 755 "$program" "$work/$name/runewarn"
install -m 755 scripts/runewarn-git "$work/$name/"
tools/licenses.sh > "$work/$name/LICENSES-OF-OTHERS.txt"
install -m 644 LICENSE "$work/$name/"

export LC_ALL=C
tar --format=ustar --sort=name --owner=0 --group=0 --numeric-owner --mode=u=rwX,go=rX \
  --mtime="$day 00:00:00 UTC" -C "$work" -c "$name" | gzip -n9 > "$work/$name.tar.gz"
(cd "$work" && sha256sum "$name.tar.gz" > "$name.tar.gz.sha256")
mv -f "$work/$name.tar.gz" "$work/$name.tar.gz.sha256" "$out/"
cat "$out/$name.tar.gz.sha256"
