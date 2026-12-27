# What a result means

## Find the marks

These statements apply to a build with proofs. The library has separate
calls for finding spans and for judging context. The program chooses the
files, sets the limits, connects the calls and writes the report.

| Promise | Held by | Where |
|---|---|---|
| Given UTF-8 of the declared length with at most the allowed number of marks, the scan returns every marked scalar in order, with its exact start and exclusive end in bytes. | proof | [Verdict, Finish, spans](../specs/Lib.antt), [scan and scan_chunks](../src/lib.rt) |
| A wrong length, invalid UTF-8 or excess marks give `None`. The answer is unique. | proof | `Verdict`, [unique](../proofs/Coverage.antt) |
| An empty returned list means valid UTF-8 with no scalar in the chosen set. | proof | [clean](../proofs/Coverage.antt) |
| An overlong chunk leaves the accumulated bytes unchanged. | proof | [feed](../src/lib.rt) |
| Only file contents flag CR before more text on a line. | tests | `return` in [cli.py](../tests/cli.py) |
| Changes check new names. Whole files check all names. | tests | `in_name` in [cli.py](../tests/cli.py), [git.py](../tests/git.py) |
| The two sets agree with Unicode 18 and the documented additions for every scalar. | tests | [judge.py](../tests/judge.py) expands the data, [oracle](../tests/oracle/src/main.rt) visits every scalar and tests splits and cut prefixes |
| Classification follows the supplied text, rows, joining table and direction. | proof | `classify`, [Decision and Expected](../specs/Context.antt), [Found](../specs/Neighbors.antt) |
| For a position in one UTF-8 stretch the CLI passes the classifier the unique direction of the whole line between line feeds, using the supplied table. It also passes the prefix and suffix at the supplied offsets. | proof | [Flag and Judged](../cli/specs/Lib.antt), [unique](../cli/proofs/Direction.antt), [Context](../cli/src/context.rt) |
| The CLI supplies the intended rows, text and offsets in emoji, joining, direction and variation cases. | tests | `sequences`, `local` and `invalid-context` in [judge.py](../tests/judge.py), `order` in [cli.py](../tests/cli.py) |

`Verdict` forces acceptance on good input. `None` gives no reason.
The set in the proof is a list of ranges. Its agreement with Unicode is
checked separately. The CLI uses the same review mode for scanning whole
files and valid stretches, including names (see [Review::scan](../cli/src/main.rt)).
A bad byte separates stretches even within one file line. The direction
test uses both sides of the mark within its stretch. The proofs start
with the supplied bytes, offsets, code point and tables. Selecting the
right scan hit, loading the tables, looking up rows and parsing the
options are checked by tests.

## Finish a check

| Promise | Held by | Where |
|---|---|---|
| A successful library read received exactly the declared byte count and then obtained zero from one further read. | proof | `through_eof`, [ReadThrough](../specs/Delivery.antt) |
| A summary exists exactly when the two supplied name lists match in order, including repeats. Each entry counts once. Internal state 0 needs a nonempty list of clear entries with matching lengths and zero final reads. | proof | `checked_status`, [Finished, bucket and policy](../specs/Delivery.antt) |
| Before checking files, the CLI records each input in order. A summary requires one result per recorded input, including repeated paths. Errors and skips carry a reason. | proof | [Paired, Summary and Explained](../cli/specs/Lib.antt), [walk, collect and summary](../cli/src/main.rt), [loop invariants](../cli/proofs/Invariants.antt) |
| A failed report write takes precedence over review and gives exit 2. | proof from the supplied write result, with tests for the write and delivery of its result | [reported](../cli/src/main.rt), `exit_code`, [cli.py](../tests/cli.py) with `/dev/full` |
| Escaped path bytes fit inside a JSON string. | proof | `escape`, [json_text](../proofs/Lib.antt) |
| A normal file passes. A missing file or FIFO fails. The report survives unusual file names. | tests | `plain`, `missing`, `pipe` and `raw` in [cli.py](../tests/cli.py), [SARIF validation](../tests/sarif.py) |

The read contract is conditional on success. It does not promise
termination or acceptance. Internal state 0 is stronger than **process
exit 0**, which can include accepted or skipped entries. See
[report statuses](usage.md#what-passed).

The CLI records the raw path when it takes a request from the queue.
A directory successfully expanded by the system contributes its children.
A listing failure counts as an error even if some children were found.
The CLI then checks the fixed list in order. Two requests for the same
path can select different lines. The summary counts both.

The proof does not cover how the operating system walks directories,
which paths Git and the option parser supply, or how the report is
printed. A path left out before it reaches the queue cannot be detected
by matching results. The walk skips `.git` entries.

## Together

| Promise | Held by | Where |
|---|---|---|
| Valid stretches share the scan limit before carriage returns are added. | tests | `mixed` and `many` in [cli.py](../tests/cli.py) |
| From a subfolder, `diff.relative` does not hide staged or committed changes elsewhere. Explicit Git path patterns still select files. | tests | [git.py](../tests/git.py) |
| With `GIT_LITERAL_PATHSPECS=1`, a configured exclusion still leaves other files in the check. | tests | [git.py](../tests/git.py) |
| An edit next to an old marked line can pass. Staged content wins over unstaged changes. A new file replacing a submodule is read. | tests | [git.py](../tests/git.py) |
| The test finds one marked file among 400 and checks selected names, skips and submodule messages. | tests | "What an author may try" in [action.py](../tests/action.py) |
| A corrupt archive fails the hash check. A subsequent good download works, even after the cached program was replaced. | tests | `get` and the seeded cache histories in [action.py](../tests/action.py) |
| The local Action simulation uses the merge base and leaves the submitted executable alone. | tests | `action` and `ran` in [action.py](../tests/action.py) |
| The packaged tools produce the example output after installation. | tests | [readme.py](../tests/readme.py), using local downloads |

## What we rely on

- Rattle's [trusted base](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md),
  Linux and the processor must behave as assumed. Without proof checking a
  changed implementation can disagree with its contracts.
- The Unicode inputs and the generator determine names and exceptions.
  A data update can change review decisions. CI checks hashes and regenerates the table.
- Git selects blobs and added lines. A shallow local history can lack a merge
  base. Fetch enough history before comparing. GitHub must serve the specified
  commits and report the right merge base.
- The tagged commit pins the proved archive's SHA-256. The release has
  separate checksums for portable archives.
- A required check can name a source app. Jobs from the same app can still
  share a name. Review changes under `.github/workflows`.
- Trust the workflow, release reference, SHA-256, runner and local hook cache
  directory. A checksum cannot help if someone replaces the pin as well.
  Use a reviewed commit ID in place of a tag if the reference must stay fixed.

## What we do not promise

- A pass says nothing about intent, visual similarity, other encodings or
  the meaning of code. Review the source and use language-specific checks.
  For both sets, check whole files with `--strict --wide` and inspect skips.
- A directory scan is no snapshot. Size and timestamp checks can miss a
  concurrent change. Scan a stable tree or compare immutable commits.
- The program reads one whole file at a time. It keeps the full work list,
  paths, ranges, results and marks in memory. Since 0.2.0 it computes
  direction once per marked line.
  Git needs temporary space for changed blobs and diffs. Set job
  limits and treat a killed process as incomplete.
- Paths and positions appear in logs. Git writes blob contents to a private
  temporary directory. Normal exits remove it. A killed job can leave it
  behind. Use private temporary storage and clean it after interrupted jobs.
- Local tests cannot establish fork permissions, hosted annotations or tag
  provenance. Verify the release attestation and check the logs on GitHub.
