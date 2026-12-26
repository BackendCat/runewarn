# Reading a report

`runewarn [OPTIONS] [--] PATH...` checks whole files. Use `--` before a
name that begins with a dash. `--help` lists options and `--version` prints
the version. File contents never go to standard input.

Directories include hidden and ignored files. The walk skips entries named
`.git`. It counts a symlink as skipped. Naming a symlink directly is an
error. Keep parent directories stable and trusted. The final component
check does not prevent a parent from being a link.

For tracked paths on disk, run this from the repository root in Bash.

```sh
set -o pipefail
git ls-files -z | runewarn --files0
```

`--files0` takes NUL-terminated names, including the last one. A directory
or link on the list counts as skipped. `--lines0` takes pairs of fields,
each NUL-terminated. After each name write `all` for a new file, `moved`
for an old file with a new name, inclusive line ranges such as `1-1,4-7`,
or an empty field for no added lines. Neither option
takes paths on the command line. Repeated paths count each time.

## Which characters count

The default set is Unicode 18 `Default_Ignorable_Code_Point`, including
reserved positions, and U+0085, U+2028 and U+2029. JavaScript or C# end a
line at these three, Git and most viewers don't. `--wide` adds the other
non-ASCII white space, C1 controls, U+2800 BRAILLE PATTERN BLANK and
noncharacters. Neither set includes ASCII
control characters such as NUL or escape. The program adds U+000D where
text follows it on the same line, since many languages end a line there. A valid UTF-8 file with NUL is checked in full.

New file names, and all names in whole-file checks, use these rules except the carriage return check.
A byte order mark is never expected in a name.

`expected` means one of these rules matched. It says nothing about intent.

- U+FEFF at byte zero.
- An exact listed variation or emoji sequence covering the mark.
  Some Mongolian variants also require a matching joining form.
- U+180E between two Mongolian letters, U+1820 through U+18AA.
- U+200B beside a character of a script that is written without spaces:
  Thai, Lao, Myanmar, Khmer, Tai Le, New Tai Lue, Tai Tham or Tai Viet.
- U+061C, U+200E or U+200F with a character tagged R, AL or AN on the
  same LF-delimited line. The table excludes default ignorables.
  An Arabic number can suffice. Overrides, embeddings and isolates
  still need review.
- U+200C or U+200D beside a letter that joins its neighbors, as in Arabic,
  or beside any character of a script that has a virama, as Devanagari.
  Vowel signs between the letter and the mark are passed over. A foreign
  word can stand on the other side. Two in a row can pass, a third can't.

The exact [neighbor search](../specs/Neighbors.antt) and
[context tests](../specs/Context.antt) use [generated tables](../tools/tables.py).
A listed sequence can be part of a longer string. No normalization,
rendering or parsing of programming languages takes place.

## What passed

`clean` requires at least one entry and no marks or skips. `accepted` can
include expected marks and marks outside the added lines (`old`). The
expected check takes precedence. `skipped` includes an empty list.

Invalid UTF-8 with a NUL byte among the first 8000 bytes counts as
`binary`. Without one,
`encoding` means the program checked valid stretches separately. A mark
there can still cause `review`. Convert to UTF-8 and rerun for full coverage.

With `--github`, runewarn-git gives a notice if an existing file gains
a NUL among its first 8000 bytes. Git may stop showing the text diff.
The notice has no effect on status. Valid UTF-8 is still scanned even
with a NUL. Check the log for skipped files, including new binaries.

`--strict` implies `--all` and returns 1 for any mark, skip or empty list.
A file over 128 MiB or over 262144 marks, over 128 MiB of path for all its
marks together, a failed read or a failed report
write takes precedence and returns 2. Discard partial output after an
error. Signals, timeouts and missing tools can also stop a run. Treat
any other exit code as a failed check.

## Reports

Text groups marks on the same line, shows at most five such lines per file
and counts the rest. Text and GitHub annotations give the first mark
and one example for each other reason on that line. The column is that
of the first mark. `--all` prints every position and identifies skips.
Choose at most one other format.

- `--json` writes one object. `runewarn` is the version, `set` is `default`
  or `wide`, `status` is `clean`, `accepted`, `skipped`, `review` or
  `incomplete`. `counts` includes file totals and event totals, even
  for events omitted from `events`. Each event has `path`, `kind` and
  `name`. Kinds are `review`, `expected`, `old`, `binary`, `encoding`,
  `link`, `folder` or `error`. Use `--all` to include expected and old events.
- `--sarif` writes SARIF 2.1.0. Each result has the JSON event in
  `properties`. The run has the summary in its own `properties`.
- `--github` writes annotations for review and text for the summary.
  GitHub can limit the number shown. Use JSON for the full list.

In JSON and SARIF properties, percent-decode the path once as bytes.
A mark has a `code` such as `U+200B`. Its `byte` and `end` are zero-based
byte offsets, end excluded. For a mark in the name of a file `in_name` is
true, the offsets count in the name, and there is no line. `line` and `column` start at one. LF starts a
new line. A column counts Unicode scalars, including tabs and combining
marks, not screen cells. On damaged input it counts bytes other than UTF-8
continuation bytes. Use the byte offsets there.

## Git

`runewarn-git` requires Bash, Git and GNU command-line tools. Keep the
two programs together or set `RUNEWARN` to the absolute path of the scanner.
Use a trusted local Git configuration.

```sh
runewarn-git
runewarn-git main...HEAD
runewarn-git HEAD~1 HEAD -- src/
runewarn-git -- ':!tests/unicode/'
```

These check the index, the branch since the merge base, the last commit
under `src/` and the index except for one folder. Deletions and exact
renames add no lines. A new name is checked all the same. A renamed file with edits can count as entirely new.
A link contributes its stored target text. Submodules get a message and
are left out of file totals. Git can choose different added lines when
text repeats. Old marks still count toward the per-file limit.

From a subfolder, the check still covers the whole repository, even with
`diff.relative` set. Patterns after `--` are relative to the current folder
unless they start at the top, as in `:(top)src/`.
`runewarn-git` ignores `GIT_LITERAL_PATHSPECS` so that exclusions and the
pre-commit hook work. Use `:(literal)` for a literal file name.

Before the range, `--wide` selects the scanner's wider set. For example,
`runewarn-git --wide main...HEAD -- '*.py' '*.swift'` also checks for
nonbreaking spaces on the branch. Use this alongside the normal check
if other files matter too. It also flags deliberate spaces in strings.
Combine with `--github` in either order. The packaged hook and Action
keep the default set.

Use `git config --local --add runewarn.exclude tests/unicode/` for a local
exception. To remove all such exceptions use
`git config --local --unset-all runewarn.exclude`. The Action takes Git
path patterns from the trusted workflow, one per line under `with:`.

```yaml
- uses: BackendCat/runewarn@v0.2.1
  with:
    exclude: |
      tests/unicode/
      dist/
```

Leave out bundled scripts only if nobody relies on this check for them.
A bundle can hide more than a character.

### Right-to-left translations

U+200E, U+200F and U+061C pass on a line with a right-to-left letter, and joiners pass between letters that join. Embeddings (U+202A,
U+202B), overrides and isolates (U+2066 to U+2068) are reported everywhere. Some translations need them around a name or a number.
Leave these files out, and keep the check for the code:

```yaml
- uses: BackendCat/runewarn@v0.2.1
  with:
    exclude: |
      locales/ar/
      locales/fa/
      locales/he/
```

In a clone, `git config --local --add runewarn.exclude locales/ar/` does the same. Nothing in these files is checked then. For one
text in a source file, an escape such as `\u2068` passes.

For pre-commit use its own `exclude` regex on the hook. A hook runs from
a trusted local configuration. With `--from-ref A --to-ref B` it checks
`A...B`. Otherwise any staged change selects index mode, even with
`--all-files`. With nothing staged it checks selected files on disk in
full. Run `pre-commit run runewarn --all-files` with an empty index diff
to get that behavior. The hook sees a renamed file as a new one, and
pre-commit leaves out links. A local hook can be bypassed.
