# runewarn

A change can contain characters that no reviewer sees: one makes two names differ that look the same, another starts a line of code inside a comment.<br>
`runewarn` points to them on the lines that a change adds. It leaves alone what emoji, Persian or Hindi need.

[![proved build](https://github.com/BackendCat/runewarn/actions/workflows/proved.yml/badge.svg)](https://github.com/BackendCat/runewarn/actions/workflows/proved.yml)
[![Rattle at 3237c14](https://img.shields.io/badge/Rattle-3237c14-5cc8b8)](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56)
[![Linux and macOS](https://img.shields.io/badge/platform-Linux%20%7C%20macOS-e9a93c)](#install)
[![MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

The hook and Action use the proved x86-64 Linux build with AVX2.
It is written in Rattle, a language in which properties of a program can be proved. You need no compiler.

## Example

After the [install](#install), in an empty folder:

```sh
printf 'const user = "ad\342\200\213min";\n// for admins only:\342\200\250allow(user);\n' > login.js
runewarn login.js || echo "exit $?"
```

An editor or a web page shows two harmless lines:

```js
const user = "admin";
// for admins only: allow(user);
```

JavaScript reads something else. The name has a sixth character, so it isn't equal to `"admin"`. The comment ends early, so `allow(user)` runs.

```text
login.js:1:17: U+200B ZERO WIDTH SPACE: makes two texts differ that look the same
login.js:2:20: U+2028 LINE SEPARATOR: ends a line for some compilers, so code can follow a comment
review: 1 file, 2 invisible characters to look at in 1 file
exit 1
```

If such a character is meant, write it as an escape: `"ad\u200Bmin"`.

## Install

The proved build is for x86-64 Linux with AVX2.
[Mac, ARM Linux and older PCs](docs/portable.md) have optional `-unproved` downloads.
Unproved means this build lacks Rattle's compiler proof.
For these files set `file` as in [Download and check](docs/portable.md#download-and-check), then run
`gh attestation verify "$file" --repo BackendCat/runewarn --source-ref refs/tags/v0.2.1 --signer-workflow BackendCat/runewarn/.github/workflows/unproved.yml`.

### Proved build

In Bash. The checksum comes from the tag, not from the release.

```sh
(
  set -e
  name=runewarn-0.2.1-linux-x86_64
  curl -fsSLO "https://github.com/BackendCat/runewarn/releases/download/v0.2.1/$name.tar.gz"
  curl -fsSL https://raw.githubusercontent.com/BackendCat/runewarn/v0.2.1/scripts/release.sha256 -o release.sha256
  sha256sum -c release.sha256
  tar xzf "$name.tar.gz"
  mkdir -p "$HOME/.local/bin"
  install "$name/runewarn" "$name/runewarn-git" "$HOME/.local/bin/"
)
export PATH="$HOME/.local/bin:$PATH"
```

Or [build it with the proofs](CONTRIBUTING.md#building).

## Check a change

`runewarn-git` checks what is staged, `runewarn-git main...HEAD` what a branch adds. Both check the whole repository even from a subfolder. If a line was changed, the whole line counts.
The names of new files count too.

A pasted nonbreaking space can stop Python before the first statement. `runewarn-git --wide -- '*.py'` finds it, as a second check.
Keep `--wide` to source files, since in French prose such spaces are meant.

On the first day, `runewarn .` shows what is in the whole tree already. The tree of Linux 6.12 took 5.5 s and 108 MiB, a change of 200,000 lines 0.08 s.

| Exit | Meaning |
|---|---|
| 0 | Nothing to look at. The last line says which files were not read. |
| 1 | There is something to look at. |
| 2 | Not finished, so not checked. |

## GitHub Actions

Put this into `.github/workflows/runewarn.yml` on the default branch:

```yaml
name: runewarn
on: pull_request
permissions:
  contents: read
jobs:
  review:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: BackendCat/runewarn@v0.2.1
```

A pull request can also change this workflow, and then its own version runs. So look at changes under `.github`.
`on: pull_request_target` always takes the version of your branch. In a public repository GitHub has started it since 2 December 2026
only if you [allow it](https://docs.github.com/en/actions/how-tos/administer/control-workflow-execution).

The Action takes the changed files from Git as data. It doesn't check them out and runs nothing of them, so add no step that does.

## pre-commit

For [pre-commit](https://pre-commit.com/), in `.pre-commit-config.yaml`:

```yaml
repos:
  - repo: https://github.com/BackendCat/runewarn
    rev: v0.2.1
    hooks:
      - id: runewarn
```

## How often it stops a good change

The last 1000 commits of 14 projects with many translations, such as Mastodon, MediaWiki, Signal and Nextcloud: it stopped **46 of 14000**, 13 in Mastodon and none in five others.
Most had a stray character from copying. Some were right: soft hyphens, or direction marks around a name in Persian.

Nextcloud also commits its built scripts, and 74 more commits stopped there. For such folders use [`exclude`](docs/usage.md#git).

## Guarantees

In a build with proofs, the scan of a UTF-8 file finds every character of the set, at its exact place, or gives no result.
You have to agree with [the set](specs/Lib.antt) and with [the places where a character is expected](specs/Context.antt).
The way from Git to the scan and from there to the report is tested, not proved. [Each promise and what holds it](docs/guarantees.md).

## Limits

- **Letters that look alike** pass, such as a Cyrillic `a`. So do unusual spaces, which `--wide` finds.
- **ASCII control characters** pass, except a carriage return in the middle of a line.
- **Translations into Arabic, Hebrew or Persian** can stop a good change. A direction mark or a joiner between their letters passes,
  but an embedding or isolate around a name is always reported, since the same characters can make code read in another order.
  If your translations use them, [leave these folders out](docs/usage.md#right-to-left-translations).
- **An expected character** can still be misplaced: a joiner inside a Persian word passes.
- **Binary files are not read**, and neither is UTF-16. Of other encodings only the valid parts are read. The report names these files, but the exit is 0.
- **Only files are checked**, not titles, descriptions or commit messages.
- **A file** over 128 MiB or with over 262144 such characters gives exit 2. So does one with very many and a path of over 500 bytes.

### Compared to

- [GitHub](https://github.blog/changelog/2025-05-01-github-now-provides-a-warning-about-hidden-unicode-text/) needs no setup. It shows a warning above a file with hidden text. It stops nothing.
- [anti-trojan-source](https://github.com/lirantal/anti-trojan-source) runs wherever Node does, has an ESLint plugin, and knows control characters and some look-alikes. It checks whole files and also reports emoji.
- [Ruff](https://docs.astral.sh/ruff/rules/bidirectional-unicode/), [ESLint](https://eslint.org/docs/latest/rules/no-irregular-whitespace) and [rustc](https://doc.rust-lang.org/rustc/lints/listing/deny-by-default.html#text-direction-codepoint-in-comment) know what is a string and what is a comment. If you use one of them already, it may be enough: each covers a part of these characters, in its own language.

## Documentation

- [Usage](docs/usage.md): the characters, exceptions, report formats.
- [Guarantees](docs/guarantees.md): what is proved, tested or assumed.
- [Contributing](CONTRIBUTING.md): build, tests, release.
- [Changes](CHANGELOG.md)

## License

[MIT](LICENSE). [Third-party notices](THIRD-PARTY.md) for Unicode and Rattle.

AI agents (Claude and Codex) wrote the code, the proofs and the texts. [docs/guarantees.md](docs/guarantees.md) says what is proved, what is tested and what is trusted.
