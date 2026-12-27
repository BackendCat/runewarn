#!/bin/bash
# Prints the licences of all code and data by others that the built program contains.
# Rattle's library is linked into each program. Not every part of it is in this one, but all its licences are given, since
# that is simpler to keep true than a choice.
set -euo pipefail
unset CDPATH

cd "$(dirname "$0")/.."
upstream=.cache/upstream

echo "runewarn is under the MIT license, in the file LICENSE beside this one."
echo "It contains tables made from the Unicode Character Database, and code of Rattle's library, under the licenses below."

# The same text often lies in several folders.
declare -A printed
print() {
  test -s "$2"
  hash=$(sha256sum < "$2")
  printf '\n%s\n%s\n\n' "$(printf '=%.0s' {1..80})" "$1"
  if [[ -n ${printed[$hash]:-} ]]; then
    echo "The same text as for ${printed[$hash]}."
    return
  fi
  printed[$hash]=$1
  cat "$2"
}
print "Unicode Character Database 18.0, https://www.unicode.org/license.txt" tools/licenses/unicode.txt
print "Rattle, https://github.com/anthropics/rattle" $upstream/LICENSE
print "Rattle: NOTICE" $upstream/NOTICE
print "Rattle: rattle/NOTICE" $upstream/rattle/NOTICE
# The texts for what lies close to other projects are in third_party, not in the library itself.
others=("$upstream"/rattle/third_party/{bumpalo,crossbeam,fdlibm,flume,rustix})
for project in "${others[@]}"; do
  compgen -G "$project/LICENSE*" >/dev/null || { echo "Missing licenses in $project" >&2; exit 1; }
done
find "$upstream/rattle/library" "${others[@]}" -type f -path '*/third_party/*' ! -name '*.rt' \
  \( -iname '*license' -o -iname 'license*' -o -iname 'copying*' -o -iname 'copyright*' -o -iname 'notice*' \) -print0 |
  LC_ALL=C sort -z |
  while IFS= read -r -d '' file; do
    print "Rattle: ${file#"$upstream/"}" "$file"
  done
