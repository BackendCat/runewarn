# hidden

Draft for review. Scan an immutable source tree or the files about to
ship. No source is rewritten. The tool reads comments and literals too.

    python3 -I tools/tables.py .cache/ucd
    cargo build --release --locked
    target/release/hidden --help
    target/release/hidden src/
    target/release/hidden --json --all -- file.js
    target/release/hidden --sarif --strict path/to/package

Use Linux x86-64, Python 3, curl and Rust (tested with 1.93). The table
command fetches [Unicode 18.0 data](https://www.unicode.org/Public/18.0.0/)
and checks tools/unicode.sha256. Set HIDDEN_UCD to use a prepared directory
for Cargo. See [Unicode terms](https://www.unicode.org/license.txt) before
distributing data or builds.

## Read a result

    sample.py:1:12  bytes [11..15)  review  U+E0100 VARIATION SELECTOR-17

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

By default visit all entries including dotfiles. Symlinks and special files
are errors. --gitignore applies nested .gitignore patterns in directory
arguments and excludes .git entries. An explicit file still gets checked.
An excluded subtree is named and counted as a unit. There are no parent
or global rules. Never trust the submitted tree to set review policy.

NUL anywhere means binary. Name and count it after reading to EOF.
--skip-binary accepts that exclusion. A NUL can hide text, so reserve
this switch for a trusted scope. Other invalid UTF-8 is an error.
The reader checks file size and change stamps on an open descriptor.
Use a frozen tree, since path replacement and concurrent writes are
outside this guarantee. At most 128 MiB and 262144 hits per file.
A file beyond either limit fails without a partial finding list.

## Which characters

Both profiles include every Unicode 18.0 Default_Ignorable_Code_Point
(DICP), including reserved values. Use --dicp for this 4174-scalar list.

    00AD 034F 061C 115F..1160 17B4..17B5 180B..180F 200B..200F
    202A..202E 2060..206F 3164 FE00..FE0F FEFF FFA0 FFF0..FFF8
    1BCA0..1BCA3 1D173..1D17A E0000..E0FFF

The default wide profile has 4291 scalars. It adds non-ASCII White_Space,
C1 controls, U+2800 BRAILLE PATTERN BLANK and Noncharacter_Code_Point.
These cover blank-looking separators, nonprinting controls and values
reserved for internal use. U+3164 HANGUL FILLER is already in DICP.
C1 names use NameAliases. Unnamed values get a class label and code.
Private use depends on local fonts and agreements. Look-alike identifiers
need language and scope information. Neither class is a general trigger.
ASCII controls are outside both lists. A clean result says nothing about
escapes, a font's actual output, identifier safety or the program's intent.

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
    target/release/hidden --allow approvals.jsonl sample.py

Use the same path spelling. The hash is lowercase SHA-256 over the entire
file. Changing any byte, path or span invalidates the approval. Unmatched
entries fail review even for files outside this run. Keep approvals scoped
to the invocation. Protect the file in CI. There are no blanket exceptions.

## When an existing tool fits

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

## Evidence and limits

src/lib.rt carries the Rattle contracts. specs and proofs define the
numeric sets, encoded scalar lists, ordered half-open spans, chunk fold,
clean implication, unique answer and context witnesses. The Rattle targets
are @hidden//:hidden and @hidden//:hidden_test in a Rattle workspace.
Cargo builds the same function bodies after tools/prepare.rs removes
contracts. This adapter, Rust compilation and CLI, file I/O, table compiler,
table provenance, selection of candidate rows, input slices, names, line
and column calculation, hashing and output are outside the proof.

    cargo test --release --locked
    python3 -I tests/judge.py .cache/ucd target/release/hidden .cache/judge
    python3 -I tests/cli.py target/release/hidden .cache/new-cli-run
    python3 -I tests/speed.py target/release/hidden .cache

Use fresh test directories. The judge reads pinned external
[Go rows](https://github.com/golang/go/blob/go1.24.0/src/unicode/utf8/utf8_test.go)
and [research examples](https://github.com/nickboucher/trojan-source)
as data. No sample is executed.
