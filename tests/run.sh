#!/usr/bin/env bash
# Run after a proved build, Unicode comparison and tools/release.sh.
set -euo pipefail
unset CDPATH
cd "$(dirname "$0")/.."
version=$1
oracle=${2:-bazel-bin/tests/oracle/oracle}
name=runewarn-$version-linux-x86_64
archive=.scratch/release/$name.tar.gz
work=$(mktemp -d .scratch/test.XXXXXXXX)
trap 'rm -rf -- "$work"' EXIT
command -v pre-commit
(cd .scratch/release && sha256sum -c "$name.tar.gz.sha256")
tar xzf "$archive" -C "$work"
exe=$PWD/$work/$name/runewarn
cmp scripts/runewarn-git "$work/$name/runewarn-git"
cmp LICENSE "$work/$name/LICENSE"
tools/licenses.sh | cmp - "$work/$name/LICENSES-OF-OTHERS.txt"
for project in bumpalo crossbeam fdlibm flume rustix; do
    grep -qF "rattle/third_party/$project/" "$work/$name/LICENSES-OF-OTHERS.txt"
done

python3 -I tests/paths.py
python3 -I tests/public_cache.py
python3 -I tests/readme.py "$exe" "$work/example"
python3 -I tests/cli.py "$exe" "$work/files"
schema=.cache/sarif-schema-2.1.0.json
if [[ ! -f $schema ]]; then
    curl -qfsSL --max-time 45 https://docs.oasis-open.org/sarif/sarif/v2.1.0/os/schemas/sarif-schema-2.1.0.json -o "$work/schema"
    mv "$work/schema" "$schema"
fi
python3 -I tests/sarif.py "$exe" "$work/files" "$schema"
python3 -I tests/judge.py .cache/ucd "$exe" .cache/judge "$oracle"
printf 'a\rb\r\rc\r\r\nlast\r' >"$work/returns"
mkdir "$work/"$'dir\u200b'
TMPDIR="$PWD/$work/"$'dir\u200b' python3 -I tests/compare.py "$exe" "$work/returns" "$work/files/sample.js" .cache/judge/{commenting-out,stretched-string,invisible-function,homoglyph-function}.txt
tar -cf "$work/examples.tar" -C examples login.js fa.txt
python3 -I tools/corpus.py "$exe" "$work/examples.tar" "$work/"$'dir\u200b'/members >"$work/reviews"
grep -qF '["login.js", 1, "U+2028",' "$work/reviews"
# A broken setup must not get credit for catching any planted fault.
if python3 -I tests/refused.py scripts "$work/control" "$PWD/$work/absent" >"$work/refused" 2>&1; then
    exit 1
fi
grep -qF "Unmodified git.py failed" "$work/refused"
if python3 -I tests/refused.py program "$work/invalid" -1 2>"$work/usage"; then
    exit 1
fi
grep -qF "Use a number from 0 to" "$work/usage"
python3 -I tests/git.py "$exe" "$work/git"
python3 -I tests/action.py "$exe" "$work/action" "$archive"
