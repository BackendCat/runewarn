#!/usr/bin/env bash
# Read material from the same upstream sources used for the build.
set -euo pipefail
cd "$(dirname "$0")/.."
export LC_ALL=C
up=.cache/upstream
passhash=${PASSHASH:-.cache/passhash}
unicode=${UNICODE_LICENSE:-.cache/Unicode-License.txt}
rev=b2ea0442c9769d2a63950806354c7e241262e7b1
[[ $(git -C "$passhash" rev-parse 'v0.2.0^{commit}') == "$rev" ]] || exit 1
digest=$(sha256sum <"$unicode")
[[ ${digest%% *} == e7a93b009565cfce55919a381437ac4db883e9da2126fa28b91d12732bc53d96 ]] || {
    echo "Review the Unicode licence before changing its recorded digest" >&2
    exit 1
}

printf 'Unicode 18.0 data (https://www.unicode.org/license.txt)\n\n'
cat "$unicode"
for path in LICENSE hashing/licenses/sha2-MIT; do
    printf '\nBackendCat/passhash v0.2.0, %s\n\n' "$path"
    git -C "$passhash" show "$rev:$path"
done

# Include the standard library notices and the separately stored sources.
{
    printf '%s\0' "$up"/{LICENSE,NOTICE,rattle/NOTICE}
    find "$up/rattle/library" "$up"/rattle/third_party/{bumpalo,crossbeam,fdlibm,flume,rustix} \
        -type f ! -name '*.rt' \( -iname '*license*' -o -iname 'copying*' \
            -o -iname 'copyright*' -o -iname 'notice*' \) -print0
} | sort -zu | while IFS= read -r -d '' path; do
    printf '\nRattle, %s\n\n' "${path#"$up/"}"
    cat "$path"
done
