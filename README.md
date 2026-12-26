# runewarn

Check added lines for Unicode characters that can change what you read.
One rule covers source, translations and data, with exceptions for common uses such as emoji.

[![proved build](https://github.com/BackendCat/runewarn/actions/workflows/proved.yml/badge.svg)](https://github.com/BackendCat/runewarn/actions/workflows/proved.yml)
[![Rattle at 3237c14](https://img.shields.io/badge/Rattle-3237c14-5cc8b8)](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56)
[![Linux x86-64](https://img.shields.io/badge/platform-x86--64%20Linux-e9a93c)](#install)
[![MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

[Install](#install) on Linux with an x86-64-v3 CPU (including AVX2).
Rattle is a language that lets the author prove properties of the code.
You need no compiler to run the release.

## Example

You see `const user = "admin";` in a review. The string has six characters.
There is a U+200B ZERO WIDTH SPACE between `ad` and `min`. A lookup for
`"admin"` will miss it.

In an empty folder, make the file and check it.

```sh
printf 'const user = "ad\342\200\213min";\n' > login.js
status=0
runewarn login.js || status=$?
echo "exit $status"
```

```text
login.js:1:17: U+200B ZERO WIDTH SPACE: makes two texts differ that look the same
review: 1 file, 1 invisible character to look at in 1 file
exit 1
```

Check the spelling with the author. If the space is intentional, an explicit
escape such as `"ad\u200Bmin"` makes it visible in JavaScript.

## Install

The commands and integrations below need the v0.1.0 release. Before
publication, [build from source](CONTRIBUTING.md#building) instead.

In Bash, in a fresh directory, check the download against the tag before
unpacking it. Keep both commands together.

```sh
(
  set -e
  name=runewarn-0.1.0-linux-x86_64
  curl -fsSLO "https://github.com/BackendCat/runewarn/releases/download/v0.1.0/$name.tar.gz"
  curl -fsSL https://raw.githubusercontent.com/BackendCat/runewarn/v0.1.0/scripts/release.sha256 -o release.sha256
  sha256sum -c release.sha256
  tar xzf "$name.tar.gz"
  mkdir -p "$HOME/.local/bin"
  install "$name/runewarn" "$name/runewarn-git" "$HOME/.local/bin/"
)
export PATH="$HOME/.local/bin:$PATH"
```

For a build with proofs use Rattle `3237c1496bb7566637d2bacf51c67d8c984d4e56`
and `bazel build //...`. The [setup](CONTRIBUTING.md#building) includes the compiler.

## Check a change

From the root of a Git repository run `runewarn-git` for the staged changes,
or `runewarn-git main...HEAD` for the branch. Both use Git's added lines.
If a line changes, every mark on it counts. For whole files use `runewarn src/`.

| Exit | What to do |
|---|---|
| 0 | Read the summary. Expected marks, old lines and skipped files can pass. |
| 1 | Review the findings or a failed `--strict` requirement. |
| 2 | The check did not finish. Fix the error and run it again. |

For example, `runewarn` without a path prints `runewarn: no path given, see --help`.
Use `runewarn --all --json src/` for every position. Use `--strict` to require
at least one file, no skips and no marks. It also reports expected marks.

## GitHub Actions

Put this workflow on the default branch. Keep this job separate, with no
checkout or other steps. The [event](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#pull_request_target)
runs the trusted workflow. The Action checks its own release checksum, asks
GitHub for the merge base and reads changed blobs without running the patch.

```yaml
name: runewarn
on: pull_request_target
permissions:
  contents: read
jobs:
  review:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: BackendCat/runewarn@v0.1.0
```

## pre-commit

Add this to `.pre-commit-config.yaml` and run `pre-commit install`.
The first run downloads the same archive. The hook checks staged lines in
regular files selected by [pre-commit](https://pre-commit.com/).

```yaml
repos:
  - repo: https://github.com/BackendCat/runewarn
    rev: v0.1.0
    hooks:
      - id: runewarn
```

## Guarantees

In a build with proofs, the library gives every matching byte span in order
for complete UTF-8 input of the declared length within the mark limit.
It rejects invalid UTF-8, a wrong length or too many marks.

Read the [set definition](specs/Lib.antt) and [context rules](specs/Context.antt).
A caller can pass the wrong surrounding text and still satisfy the proof.
The CLI, Git and Action use tests for these connections.

## Limits

The default checks Unicode 18 default ignorables, including bidi controls,
selectors and tags. A mark can be expected in context and still matter.
This misses look-alike letters and code hidden in plain sight. It does
not unpack or explain minified code.

Invalid UTF-8 with NUL is skipped. Without NUL the valid stretches are checked.
The CLI holds a file in memory. The limits are 128 MiB and 262144 marks
per file. Exceeding either gives exit 2. Memory can run out. We rely on the compiler,
the Unicode data and the operating system. A build without proofs omits
the check of the contracts.

### When another tool is enough

- For reading a diff in a browser, [GitHub](https://github.blog/changelog/2021-10-31-warning-about-bidirectional-unicode-text/) warns about bidirectional text.
- For an existing Node project, [anti-trojan-source](https://github.com/lirantal/anti-trojan-source) checks bidi controls and selectors with npm tooling.
- For Python bidi controls, enable [Ruff PLE2502](https://docs.astral.sh/ruff/rules/bidirectional-unicode/).
- For unusual JavaScript spaces, [ESLint](https://eslint.org/docs/latest/rules/no-irregular-whitespace) lets you choose how to treat strings and comments.
- For direction controls in Rust comments and literals, [rustc](https://doc.rust-lang.org/rustc/lints/listing/deny-by-default.html#text-direction-codepoint-in-comment) already denies them by default.

## Documentation

- [Usage](docs/usage.md) covers exclusions, context and report formats.
- [Guarantees](docs/guarantees.md) separates proofs, tests and assumptions.
- [Contributing](CONTRIBUTING.md) explains builds, checks and releases.
- [Changes](CHANGELOG.md) lists what shipped in each version.

## License

[MIT](LICENSE). See [third-party notices](THIRD-PARTY.md) for Unicode and Rattle.
