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
`tools/release.sh 0.2.2 bazel-bin/cli/cli`, unpack it into a new directory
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
tools/release.sh 0.2.2 bazel-bin/cli/cli
tests/run.sh 0.2.2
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
a server per copy. For a CLI fault outside the proofs, repeat the last three commands with
`n` from 1 through the number printed by the program count command.

```sh
work=$(mktemp -d)
python3 -I tests/refused.py scripts "$work/scripts" "$RUNEWARN"
python3 -I tests/refused.py proofs "$work/proofs" bazel --batch build //:runewarn
python3 -I tests/refused.py cli-proofs "$work/context" bazel --batch build //cli
python3 -I tests/refused.py program "$work/count" 0
n=1
python3 -I tests/refused.py program "$work/p$n" "$n"
(cd "$work/p$n" && bazel --batch build //cli)
python3 -I tests/cli.py "$work/p$n/bazel-bin/cli/cli" "$work/check$n"
```

The last command should fail on the changed behavior. Inspect the assertion.
A syntax error or failed download tells us nothing about fault detection.

## Release

The Action and the hook accept one archive only, by the SHA-256 in
`scripts/release.sha256`. The archive is built once, before the tag, and
the checksum is copied from it.

1. Set the version in `MODULE.bazel` and `cli/src/main.rt`, the date in
   `CHANGELOG.md` and the version in `README.md`. Push to main and wait
   until the proved build has passed.
2. Build, sign and draft. This takes as long as the proved build.

   ```sh
   version=0.2.2
   gh workflow run release.yml --ref main
   ```

3. Check the draft, pin it and set the tag. Nothing but the pin may
   change between the build and the tag.

   ```sh
   git pull --ff-only
   gh release download "v$version" --dir .scratch/draft
   (cd .scratch/draft && sha256sum -c ./*.sha256)
   gh attestation verify .scratch/draft/*.tar.gz --repo BackendCat/runewarn --source-digest "$(git rev-parse HEAD)"
   cp .scratch/draft/*.sha256 scripts/release.sha256
   git commit -m "Pin the archive of $version" -- scripts/release.sha256
   git tag "v$version"
   git push origin main "v$version"
   ```

   The tag starts a separate comparison for the optional archives.
   It checks the pin and the attestation of the existing draft.
   To include those archives, leave the draft open until they arrive.
   You can publish the proved file alone. A failed comparison leaves
   the pin, the Action and the hook unchanged.

4. Publish, then fetch it as a stranger does.

   ```sh
   gh release edit "v$version" --draft=false --latest --notes-file NOTES
   git clone -q --depth 1 --branch "v$version" https://github.com/BackendCat/runewarn .scratch/tag
   .scratch/tag/scripts/get.sh .scratch/tag/program
   ```

5. Open a pull request with a marked line in a test repository that has
   the workflow of the README. The check has to fail and to name the line.

If step 3 or 4 shows a difference, delete the draft and begin again at
step 1. Never move a published tag and never replace a published file.
