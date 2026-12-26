# runewarn

Review invisible characters in UTF-8 text, including comments and literals.
The command is a static Rattle program for Linux x86-64. It writes no
changes to the files. See [Build and test](#build-and-test) below.

    runewarn src/ tests/
    runewarn --wide -- file.js
    runewarn --json --all -- file.js
    runewarn --sarif --strict path/to/package

## Read a result

    sample.js:1:6  review  U+E0100 VARIATION SELECTOR-17 - can hide bytes. Remove stray selectors.
    sample.js:2:6  review  U+202E RIGHT-TO-LEFT OVERRIDE - can reorder code. Check logical order and escape the control.
    sample.js:3:6  review  U+2066 LEFT-TO-RIGHT ISOLATE - can reorder code. Check logical order and escape the control.
    sample.js:4:6  review  U+E0061 TAG LATIN SMALL LETTER A - can hide text. Check the sequence or use escapes.
    sample.js:5:6  review  U+3164 HANGUL FILLER - can look blank. Retype the identifier.
    sample.js:6:6  review  U+200B ZERO WIDTH SPACE - can change spelling invisibly. Remove stray marks.
    sample.js:7:6  review  U+200C ZERO WIDTH NON-JOINER - can change spelling invisibly. Remove stray marks.
    sample.js:8:6  review  U+200D ZERO WIDTH JOINER - can change spelling invisibly. Remove stray marks.
    sample.js:9:6  review  U+FEFF ZERO WIDTH NO-BREAK SPACE - can change spelling invisibly. Remove stray marks.
    review (dicp)  1 text, 9 to review in 1 file, 0 expected, 0 allowed, 0 binary, 0 errors, 0 stale

The text view shows one location per character per file, with a count
when it repeats. Advice appears once per review character. The text
view shows up to three example binary paths. Use --all
for every position and binary path. JSON and SARIF list every review
position and binary path even without --all.

Byte offsets start at 0 and exclude the end. Lines and columns start at 1.
LF advances the line. Each other scalar, including CR or tab, takes one
column. There is no normalization. Path bytes outside ASCII letters,
digits, slash, dot, underscore and dash appear as %HH. No source snippets.
JSON has events, profile, status and counts. SARIF 2.1.0 carries the summary
in run properties.

| Status | Exit | Meaning |
| --- | --- | --- |
| clean | 0 | At least one file, all read to EOF, valid UTF-8, zero hits in the named profile, no skips |
| accepted | 0 | Expected or approved hits, no review left |
| scoped | 0 | Explicit exclusions or no text files |
| review | 1 | Review a finding, stale approval, binary exclusion or strict failure |
| incomplete | 2 | Input or scan failure |

Usage, configuration and output failures also exit 2 and may lack a report.
Check the exit status before trusting output. Use --strict for a raw gate.
It includes all hits and fails on any hit, skip or empty scope. --all shows
expected and approved spans without changing the gate.

Directory arguments include dotfiles and .git. Links encountered in the
walk and special files are errors. The command has no ignore language.
For tracked paths in a stable worktree, run from its root in Bash.

    set -o pipefail
    git ls-files -z | runewarn --files0

Check the whole pipeline. The scanner cannot see the status of a producer
that closed its pipe after a complete name. Each name must end with NUL.
Empty names and directory records fail. Repetitions count separately.
A tracked path can match .gitignore. The list picks the paths and this
command reads their current contents, including unstaged edits.

NUL anywhere means binary. Count it after reading to EOF.
--skip-binary accepts that exclusion. A NUL can hide text, so reserve
this switch for a trusted scope. Other invalid UTF-8 is an error.
The reader checks file size and change stamps on an open descriptor.
Use a frozen tree. Parent components can lead through links. Paths
with a trailing slash can resolve as directories. Concurrent writes and
path replacement are outside this guarantee. The limits are
128 MiB and 262144 hits per file.
A file beyond either limit fails without a partial finding list.

## Commit and pull request checks

Put runewarn on an absolute PATH outside the submitted tree. To install
a [Git hook](examples/pre-commit) in a repository without a hook, run
this from the runewarn checkout. Keep existing hooks and custom hooksPath
settings intact. If you already have a hook, invoke the script from it.

    test ! -e /path/to/project/.git/hooks/pre-commit &&
      install -m 755 examples/pre-commit /path/to/project/.git/hooks/pre-commit

The hook reads changed blobs from the index. A partly staged file gets
the same verdict as its staged bytes. It needs Bash, Git and GNU tools.
It uses a private temporary directory with room for the changed blobs.
A rename counts as a deletion and an addition. It skips deletions, fails
on links and submodules and runs no checkout filters. An empty change
list is scoped. Binary changes require review.

For [GitHub Actions](examples/pull-request.yml), provision runewarn and
the script as runewarn-git on a trusted, isolated, disposable Linux runner.
Use complete history and the PR base and head commit IDs. The example
runs this step from the repository root.

    runewarn-git "$BASE" "$HEAD"

The script compares the merge base to the head. It scans each changed
file in full. It emits [workflow commands](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands)
with a file and line for each warning or error. Names that cannot be
represented as UTF-8 or contain unsupported controls use escaped text
instead. Keep the script, workflow policy and scanner under trusted
control. An untrusted change to the check can disable it.

## Which characters

Both profiles include every Unicode 18.0 Default_Ignorable_Code_Point
(DICP), including reserved values. This 4174-scalar list is the default (--dicp).

    00AD 034F 061C 115F..1160 17B4..17B5 180B..180F 200B..200F
    202A..202E 2060..206F 3164 FE00..FE0F FEFF FFA0 FFF0..FFF8
    1BCA0..1BCA3 1D173..1D17A E0000..E0FFF

It covers the selectors used to carry bytes in GlassWorm, Trojan Source
bidi controls, tags, Hangul fillers and zero-width marks. The default
omits no-break spaces even in code. File names cannot reliably distinguish
code from prose. For spacing checks across all files use --wide.

The wide profile has 4291 scalars. It adds non-ASCII White_Space,
C1 controls, U+2800 BRAILLE PATTERN BLANK and Noncharacter_Code_Point.
These cover blank-looking separators, nonprinting controls and values
reserved for internal use. U+3164 HANGUL FILLER is already in DICP.
C1 names use NameAliases. Unnamed values get a class label and code.
Private use depends on local fonts and agreements. Look-alike identifiers
need language and scope information. Neither class is a general trigger.
ASCII controls are outside both lists. A clean result says nothing about
escapes, a font's actual output, identifier safety or the program's intent.

On regular archive members from Linux 6.12, React 19.0.0, CPython
3.13.0 and Django 5.2, the default left 271 review positions in 54 files
(84 file and character pairs). Wide left 4314 positions in 266 files,
including 3988 no-break spaces. Both runs counted 1565 binary inputs
and 24 decoding errors. These trees did not pass.

## Expected context

A mark stays in the raw answer. The following cases count as expected.
Everything else requires review or an exact approval. These rules are a
local policy informed by [UTS 55](https://www.unicode.org/reports/tr55/)
and [UTS 39](https://www.unicode.org/reports/tr39/). They do not certify
language, syntax, rendering or intent.

* U+FEFF at byte 0.
* The mark occupies its exact byte position in a complete listed sequence.
  Use StandardizedVariants, emoji-variation-sequences, emoji-zwj-sequences,
  and the keycap and RGI tag rows of emoji-sequences from
  [Unicode 18](https://www.unicode.org/Public/18.0.0/) and
  [UTS 51](https://www.unicode.org/reports/tr51/). A match may be a
  substring. A trailing extra selector needs a match of its own.
  No general exemption for supplementary selectors or unlisted variants.
* A form restriction on a Mongolian variant must also hold. Check the
  scalar before the base and the scalar after the selector. Count a
  neighbor as joining if it is U+1800..18AF with Joining_Type D.
  Neither, right, both and left correspond to isolate, initial, medial
  and final. U+180E requires U+1828..1842 immediately before it and
  U+1820 or U+1821 after it. This approximates
  [Mongolian shaping](https://www.unicode.org/versions/Unicode18.0.0/core-spec/chapter-13/).
* U+200B between two U+1780..17A2 Khmer consonants. Keep discouraged
  [Khmer inherent vowels](https://www.unicode.org/versions/Unicode18.0.0/core-spec/chapter-16/)
  U+17B4 and U+17B5 visible.
* U+200C between a left or dual joining scalar and an immediately
  following right or dual joining scalar of the same script. Skip
  transparent marks on the left as defined below.
* U+200C or U+200D after a letter, optional marks, combining class 9
  and optional nonzero-class marks. Require a following letter, allowing
  intervening nonzero-class marks for U+200C. The letters and virama must
  have the same script. For U+200D the following letter may instead be
  absent at EOF, ASCII space, U+0009..000A, U+000C..000D or ASCII
  punctuation except underscore.

Use Scripts excluding Common, Inherited and Unknown. Letter means an L
category record in UnicodeData. A skippable mark is Mn outside DICP,
excluding class 9 and Indic_Syllabic_Category Vowel_Dependent. Transparent
means Joining_Type T as well. Use --all to audit these decisions. A valid
emoji can still carry information. Use --strict where any such channel
is unacceptable.

## Approvals

Review a particular event. Save JSON lines outside the submitted tree.
For example, with a JSON report saved in report.json and this exact path
and byte offset checked by a reviewer, run

    jq -c '.events[] | select(.kind=="review" and .path=="sample.py" and .byte==11) | {path,byte,end,sha256}' report.json > approvals.jsonl
    runewarn --allow approvals.jsonl sample.py

Use the same path spelling. The hash is lowercase SHA-256 over the entire
file. Changing any byte, path or span invalidates the approval. Unmatched
entries fail review even for files outside this run. The parser accepts the
four shown fields, literal ASCII path IDs and decimal offsets. It rejects
duplicates and JSON escapes. Keep approvals scoped to the invocation.
Protect the file in CI. There are no blanket exceptions.

## When an existing tool fits

* [untrace](https://github.com/juriku/untrace) also covers documents,
  lookalike letters and image provenance. Here the focus is a checked
  raw scan of UTF-8 bytes and a complete count of delivered files.
* [anti-trojan-source](https://github.com/lirantal/anti-trojan-source)
  fits a Node hook with its own categories and severity policy. In a trial
  1.13.1 flagged a valid heart selector and passed a truncated UTF-8 file.
* [Ruff](https://docs.astral.sh/ruff/rules/bidirectional-unicode/) fits
  Python bidi and ambiguous-character lint. Version 0.17.8 with PLE2502
  and RUF001..003 flagged U+202E and passed U+E0100 in a string.
  [GitHub's warning](https://github.blog/changelog/2021-10-31-warning-about-bidirectional-unicode-text/)
  helps a person inspect bidi in a diff.
* Rust [unicode-security](https://docs.rs/unicode-security/latest/unicode_security/)
  provides identifier and confusable checks. Use those with a parser.
* [ripgrep with PCRE2](https://github.com/BurntSushi/ripgrep/blob/master/FAQ.md)
  is useful for known files. Check decoding separately and verify PCRE2's
  Unicode version. A no-match status can also occur on truncated UTF-8.

      iconv -f UTF-8 -t UTF-8 sample.py >/dev/null &&
      rg --no-config -a --no-encoding --json -P '\p{Default_Ignorable_Code_Point}' sample.py

* In Rattle, [PraxisGrove](https://github.com/PraxisGrove/rattle-unicode)
  covers bidi and display width. [utf8parse-rattle](https://github.com/jiayaoqijia/utf8parse-rattle)
  addresses incremental decoding. Here all bytes stay pending until EOF.

## Build and test

Use a Rattle build environment on Linux x86-64 with Bazel. Point
.cache/upstream at the Rattle checkout containing rattle/MODULE.bazel.
The command uses passhash's SHA-256. The table generator needs Python 3
and curl. It checks the eleven [Unicode 18.0 inputs](https://www.unicode.org/Public/18.0.0/)
against tools/unicode.sha256 before generating cli/src/unicode.rt.
Regenerate that file in each fresh checkout. No data download at runtime.

    python3 -I tools/tables.py .cache/ucd
    python3 -I tools/tables.py .cache/ucd cli/src/unicode.rt
    bazel build //cli //tests/oracle
    bazel test //:runewarn_test
    B="$PWD/bazel-bin/cli/cli"
    "$B" --help
    python3 -I tests/judge.py .cache/ucd "$B" .cache/judge bazel-bin/tests/oracle/oracle
    python3 -I tests/cli.py "$B" .cache/cli-run
    python3 -I tests/integrations.py "$B" .cache/git-run
    python3 -I tests/speed.py "$B" .cache

Use fresh test directories. The judge reads pinned external
[Go rows](https://github.com/golang/go/blob/go1.24.0/src/unicode/utf8/utf8_test.go)
and [research examples](https://github.com/nickboucher/trojan-source)
as data. No sample is executed. For an optional schema check with
Python jsonschema installed, reuse the CLI test directory.

    curl -qfsSL https://docs.oasis-open.org/sarif/sarif/v2.1.0/os/schemas/sarif-schema-2.1.0.json -o .cache/sarif.json
    python3 -I tests/sarif.py "$B" .cache/cli-run .cache/sarif.json

The local staging script tools/release.sh VERSION [PROGRAM] requires
a project LICENSE, a clean checkout and a fresh staging directory.
Set PASSHASH to a Git checkout with v0.2.0 and UNICODE_LICENSE to
the downloaded [Unicode licence](https://www.unicode.org/license.txt).
It checks the version and static linkage. It does not publish.

## Evidence and limits

The Rattle library in src/lib.rt has contracts for the character sets,
ordered half-open spans, chunk fold, UTF-8 validity and context decision.
The proofs in proofs/ cover these contracts, uniqueness of the answer,
the empty scan implication and path encoding. Arbitrary path bytes become
a restricted ASCII spelling safe inside JSON strings.

The logged reader's success contract requires exactly the declared
bytes and a read with room that returned zero. The summary compares
the delivered names with the result records in order. Each record goes
into one of five counts. Clear, accepted and flagged sum to text. Binary
and error make up the rest. Clean requires a nonempty list, matching
lengths, EOF evidence and a clear scan status on every record.

The proofs start with supplied lists, input slices and file sessions.
They do not certify OS enumeration, an immutable filesystem, the CLI
connections between calls, table provenance or generation, candidate row
selection, approvals, position formatting or the complete output writer.
The command tests exercise those connections.
