#!/usr/bin/env bash
# get.sh FOLDER: puts the program of exactly this version into FOLDER and prints its path.
# release.sha256 beside this script names the archive and its SHA-256. An archive with another one is not opened.
set -euo pipefail

fail() { echo "runewarn: $1" >&2; exit 2; }

[[ $(uname -sm) == 'Linux x86_64' ]] || fail 'there is a program for Linux on x86-64 only'
here=$(dirname "$(readlink -f "$0")")
folder=${1:?name a folder}
read -r hash archive <"$here/release.sha256" || fail 'release.sha256 has no line'
[[ $hash =~ ^[0-9a-f]{64}$ && $archive =~ ^runewarn-([0-9]+\.[0-9]+\.[0-9]+)-linux-x86_64\.tar\.gz$ ]] ||
    fail 'this commit belongs to no release: take a tag such as v0.1.0'
version=${BASH_REMATCH[1]}
address=${RUNEWARN_RELEASES:-https://github.com/BackendCat/runewarn/releases/download}/v$version/$archive

right() { [[ -f $1 && $(sha256sum <"$1") == "$hash  -" ]]; }

mkdir -p "$folder"
folder=$(cd "$folder" && pwd)
if ! right "$folder/$archive" || [[ ! -x $folder/runewarn ]]; then
    # Several of these can run at once, so each works in a place of its own and then moves its result.
    new=$(mktemp -d "$folder/new.XXXXXXXX")
    trap 'rm -rf -- "$new"' EXIT
    curl -qfsSL --proto '=https,http' --retry 3 --max-time 120 -o "$new/archive" "$address" || fail "cannot fetch $address"
    right "$new/archive" || fail "the archive at $address is not the one that this version names"
    tar -xzOf "$new/archive" "${archive%.tar.gz}/runewarn" >"$new/runewarn"
    chmod 755 "$new/runewarn"
    mv -f "$new/runewarn" "$folder/runewarn"
    mv -f "$new/archive" "$folder/$archive"
fi
echo "$folder/runewarn"
