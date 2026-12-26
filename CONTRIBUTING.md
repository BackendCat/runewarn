# Contributing

A useful report gives the version, the command, the exit status and a
short input made for the report. Spell unusual characters as U+XXXX or
give the bytes. Leave private source and runner credentials out.

For a change, include a case that used to fail. Explain any new exception
with examples on both sides. Update the promises in
[docs/guarantees.md](docs/guarantees.md) with the code. Keep generated
data separate from changes to the rules.

## Building

Use Linux on x86-64-v3 with AVX2, GCC, [Bazelisk](https://bazel.build/install/bazelisk)
as `bazel`, Bash, curl, zstd and GNU tar, gzip and coreutils. Allow 16 GiB of
memory, 10 GB of free disk and network access for the first build.
The compiler and library are Rattle at
`3237c1496bb7566637d2bacf51c67d8c984d4e56`. The only module override points
to `.cache/upstream/rattle`. From a fresh checkout in Bash, use the
[same compiler as CI](https://github.com/BackendCat/rattle-prebuilt).

```sh
(
  set -e
  mkdir -p .cache/upstream
  archive=rattle-3237c1496-linux-x86_64.tar.zst
  curl -fsSL "https://github.com/BackendCat/rattle-prebuilt/releases/download/rattle-3237c1496/$archive" -o ".cache/$archive"
  digest=b731d6d0c3fdf9127c165cf757b36b632e22212b0be28afb4628922cb0bb698f
  echo "$digest  .cache/$archive" | sha256sum -c -
  tar --zstd -xf ".cache/$archive" -C .cache/upstream
  bazel build //...
  bazel test //:runewarn_test
)
bazel-bin/cli/cli --version
export RUNEWARN="$PWD/bazel-bin/cli/cli"
scripts/runewarn-git
```

To try the README example before publication, stage the archive with
`tools/release.sh 0.1.0 bazel-bin/cli/cli`, unpack it into a new directory
and add the directory containing `runewarn` and `runewarn-git` to PATH.

## Checks

Use Python 3.14 in a virtual environment, plus Git, jq, awk, GNU timeout,
file, sha256sum and ripgrep with PCRE2. Keep the virtual environment under
`.cache` or outside the checkout. In the project root after building, run

```sh
python3 -m pip install pre-commit PyYAML 'jsonschema[format]'
python3 -I tools/tables.py .cache/ucd
python3 -I tools/tables.py .cache/ucd .cache/unicode.rt
cmp cli/src/unicode.rt .cache/unicode.rt
tools/release.sh 0.1.0 bazel-bin/cli/cli
tests/run.sh 0.1.0
```

The first table command downloads missing inputs and verifies their hashes.
The second works offline. For a Unicode update, check the data license,
ranges, sequences and property names, then regenerate the table and run
the independent scalar and context tests. Changes to defaults need a
fresh look at actual diffs. For a second opinion on your own UTF-8 files
use `python3 -I tests/compare.py "$RUNEWARN" FILE...`. It makes damaged
copies in temporary storage. It never rewrites the originals.

`tests/run.sh` downloads pinned examples and the SARIF schema. It uses a
local HTTP server, disposable Git repositories and a real pre-commit
installation. No GitHub credentials are needed.

### Planting faults

Run the unmodified tests first. Use a fresh scratch folder. The proof
checks below start Bazel in separate copies. Batch mode avoids leaving
a server per copy. For a CLI fault, repeat the last three commands with
`n` from 1 through the number printed by the program count command.

```sh
work=$(mktemp -d)
python3 -I tests/refused.py scripts "$work/scripts" "$RUNEWARN"
python3 -I tests/refused.py proofs "$work/proofs" bazel --batch build //:runewarn
python3 -I tests/refused.py program "$work/count" 0
n=1
python3 -I tests/refused.py program "$work/p$n" "$n"
(cd "$work/p$n" && bazel --batch build //cli)
python3 -I tests/cli.py "$work/p$n/bazel-bin/cli/cli" "$work/check$n"
```

The last command should fail on the changed behavior. Inspect the assertion.
A syntax error or failed download tells us nothing about fault detection.

## Release order

1. Set the version in `MODULE.bazel` and `cli/src/main.rt`. Update the
   README, these instructions, `RELEASE.md` and the dated entry in
   `CHANGELOG.md`. The date fixes archive times. Commit and run the
   proved workflow on the branch. Wait for the tests to pass.
2. Download that run's `release` artifact. Check the two commands and
   license texts. Run `sha256sum -c *.tar.gz.sha256` beside the archive.
   Copy that checksum file to `scripts/release.sha256`, including the
   archive name. Commit only the pin if it changed. Neither the pin nor
   the commit ID is an archive input.
3. Rebuild the candidate on the same CI. Compare the new checksum file
   to the committed pin and the archives byte for byte. Stop on any
   difference. Resolve it before tagging.
4. Test the exact candidate in a separate repository before tagging.
   Use the README workflow on its default branch with the full reviewed
   commit ID instead of the tag. Provide the staged archive under
   `v0.1.0/` on a trusted test server and set `RUNEWARN_RELEASES` to its
   HTTPS parent URL in the step environment. Use the same commit and
   environment for pre-commit. Check a clean change, an added mark, an
   old mark, exclusions, fork access, annotation placement and failure
   on missing or mismatched bytes. No pull request code runs in this job.
5. Tag the tested commit `v0.1.0`. The release workflow rebuilds, compares
   the pin and runs the tests again. Only a tag gets attestation and a
   draft. Review the attached archive, checksum, provenance and notes.
   Publish by hand. Check both integrations again without the test URL.

A branch artifact can exist for a failed run. Never use one. The ordinary
download URL starts working only after publication. Never move an existing
release tag or replace published bytes.
