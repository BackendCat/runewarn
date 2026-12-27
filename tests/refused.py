"""Plants faults one at a time in a copy. Separate proof failures from changes that the tests must catch.

  refused.py proofs FOLDER COMMAND...      COMMAND builds the library in a fresh copy under FOLDER, made for each fault
  refused.py cli-proofs FOLDER COMMAND...  as above, building the CLI
  refused.py scripts FOLDER PROGRAM        both tests must pass first, then the named check must catch each fault
  refused.py program NEW_FOLDER NUMBER         only writes the copy with fault NUMBER of the program (0: how many), to be built and tested with tests/cli.py
"""

from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

LIBRARY = [
    # What counts as invisible, and where it is.
    ("c == 0xad", "c == 0xae"),
    ("c <= 0xe0fff", "c < 0xe0fff"),
    ("c == 0x85 || (0x2028 <= c", "c == 0x85 || (0x2029 <= c"),
    ("hits.push((at, end, c))", "hits.push((end, end, c))"),
    ("hits.len() == limit", "hits.len() > limit"),
    # Input that is cut or not UTF-8 gets no answer.
    ("chunk.len() > declared", "chunk.len() >= declared"),
    ("bytes.len() != declared", "bytes.len() < declared"),
    ("Err(_) => None", "Err(_) => Some(Vec::new())"),
    ("Ok(n) if n == 0", "Ok(n) if n <= 1"),
    # Where a mark belongs.
    ("row.len()] == row", "row.len()] != row"),
    ("0xfeff && at == 0", "0xfeff && at <= 1"),
    ("form == 0 || form == shape", "form == 1 || form == shape"),
    ("unspaced(left) || unspaced(right)", "unspaced(left)"),
    ("mongolian(left) && mongolian(right)", "mongolian(left) || mongolian(right)"),
    ("(order_mark(c) && rtl)", "order_mark(c)"),
    ("class == b'D' || class == b'R'", "class == b'D' || class == b'U'"),
    ("joining(property(joins, base)) || ", ""),
    ("seek(line, false, 2, bidi)", "seek(line, false, 0, bidi)"),
    ("(mode == 2 && class == 0)", "mode == 2"),
    ("property(bidi, first.0) == b'R'", "property(bidi, first.0) != b'\\n'"),
    # Each file is in the account once, and only a file that was read to its end is clean.
    ("probe = [0u8; 1]", "probe = [0u8; 0]"),
    ("entry.1 == entry.2", "entry.1 >= entry.2"),
    ("bucket(entry) == kind", "bucket(entry) != kind"),
    ("if clean == entries.len()", "if clean <= entries.len()"),
    ("!same_path(name, &entry.0)", "!same_path(name, name)"),
    ("if !accounted(names, entries)", "if accounted(names, entries)"),
    ("if !written || state == 2", "if written || state == 2"),
    ("entry.3 == 0", "entry.3 <= 1"),
    ("entry.4 < ERROR", "entry.4 <= ERROR + 1"),
    ("count(entries, SKIPPED)", "count(entries, REVIEW)"),
    ("if errors > 0", "if errors > 1"),
    ("if entries.is_empty() || skipped > 0", "if skipped > 0"),
    ("pending.next().is_none()", "true"),
    ("if !written || state == 2", "if state == 2"),
    # Names can't disturb a report.
    ("b == b'_'", "b == b'_' || b == 34"),
    ("out.push(hex(b / 16))", "out.push(hex(b))"),
]
CONTEXT = [
    ("return lo;", "return lo - 1;"),
    ("return hi;", "return hi + 1;"),
    ("at < self.line_start || at >= self.line_end", "self.line_end == 0"),
    ("self.text[start..stop]", "self.text[at..stop]"),
    ("joins, self.rtl)", "joins, true)"),
    ("self.judge(rows,", "!self.judge(rows,"),
    ("rows, code, before, &self.text[end..]", 'rows, code, "", &self.text[end..]'),
    ("&self.text[end..]", "&self.text[at..]"),
]
CLI_PROOFS = [("cli/src/context.rt", old, new) for old, new in CONTEXT] + [
    ("cli/src/main.rt", "room, self.wide)", "room, false)"),
    ("cli/src/main.rt", "exit_code(state, write.is_ok())", "exit_code(state, true)"),
    ("cli/src/main.rt", "jobs.push(job);", "if !items.is_empty() { jobs.push(job); }"),
    ("cli/src/main.rt", "plan.jobs.as_slice()", "&plan.jobs[..plan.jobs.len() - 1]"),
    ("cli/src/main.rt", "let row = self.visit(job)?;",
     "if rows.len() + 1 == plan.jobs.len() { continue; }\n            let row = self.visit(job)?;"),
    ("cli/src/main.rt", "self.visit(job)?", "self.visit(&plan.jobs[0])?"),
    ("cli/src/main.rt", "rows.push(row);", "rows.push(row); rows.push(self.visit(job)?);"),
    ("cli/src/main.rt", "let entry = (raw.to_vec(), input.declared", 'let entry = (b"elsewhere".to_vec(), input.declared'),
    ("cli/src/main.rt", 'reason("link, not followed")', 'reason("")'),
    ("cli/src/main.rt", "let item = items.pop()?;", "if items.len() == 1 { return None; } let item = items.pop()?;"),
    ("cli/src/main.rt", "self.skip(job, skip.kind, skip.why)", 'self.skip(job, skip.kind, reason("other"))'),
    ("cli/src/main.rt", "summary(&plan, rows, opts.strict)", "summary(&plan, Vec::new(), opts.strict)"),
    ("cli/src/main.rt", "let input = match input::read(&item.path)",
     'let other = PathBuf::from(OsString::from_vec(b"plain".to_vec())); let input = match input::read(&other)'),
]
PROGRAM = [
    ("output.rt", "last.extra.push((p.code, name));", "last.extra.clear();"),
    ("output.rt", "!last.extra.iter().any", "true || last.extra.iter().any"),
    ("output.rt", "code, name, advice(code)", "code, name, advice(p.code)"),
    ("main.rt", "Err(_) if bytes[..bytes.len().min(HEAD)].contains(&0)", "_ if bytes[..bytes.len().min(HEAD)].contains(&0)"),
    ("main.rt", "ranges[range].1 < line", "ranges[range].1 <= line"),
    ("main.rt", "l[range].0 > line", "l[range].0 >= line"),
    ("main.rt", "out.sort_unstable();", ""),
    ("main.rt", "!(code == 0xfeff && byte != 0 && start == 0) && ", ""),
    ("main.rt", "room -= hits.len();", ""),
    ("main.rt", 'note = Some(message);\n                if self', 'note = Some(message);\n                if false && self'),
    ("main.rt", 'if names.last().is_some_and(|b| *b != 0) { return Err("the list on stdin is cut off: no NUL byte at its end"); }', ""),
    ("main.rt", "review.report.finish(&checked, review.wide)", "{ let _ = review.report.finish(&checked, review.wide); Ok(()) }"),
    ("main.rt", "} else if b & 0xc0 != 0x80 {", "} else {"),
    ("output.rt", "'\\n' => out.push_str(\"%0A\"),", ""),
    ("output.rt", "!c.is_control() && !runewarn::marked(true, c as u32)", "!c.is_control()"),
    ("output.rt", "last.line == p.line", "last.line <= p.line"),
    ("input.rt", "declared > MAX_BYTES", "declared > MAX_BYTES + 1"),
    ("main.rt", "bytes.len().min(HEAD)", "bytes.len()"),
    ("main.rt", "b'\\n' => inside = false,", "b'\\n' => inside = true,"),
    ("main.rt", "with_returns(text, bad > 0, hits)", "with_returns(text, false, hits)"),
    ("main.rt", "moved || lines.is_none()", "lines.is_none()"),
    ("main.rt", "name == runewarn::REVIEW || kind == runewarn::CLEAR", "kind == runewarn::CLEAR"),
    ("main.rt", "self.report.file_done(raw)?;\n        self.report.event(raw, Kind::Error", "self.report.event(raw, Kind::Error"),
    ("context.rt", "if at < self.line_start || at >= self.line_end {", "if true {"),
    ("main.rt", "runewarn::escape(raw).len() <= PATHS", "0 <= PATHS"),
    ("main.rt", "Ok(opts)\n}", "if opts.items.len() > 1 { opts.items.pop(); }\n    Ok(opts)\n}"),
    ("main.rt", "opts.strict) else", "false) else"),
    ("main.rt", "wide: opts.wide,", "wide: false,"),
]
SCRIPTS = [
    ("runewarn-git", 'flags+=("$1")', 'flags=("$1")', "github-options"),
    ("runewarn-git", '|| ${1:-} == --wide ', '', "wide-option"),
    ("action.yml", "RUNEWARN_EXCLUDE:", "RUNEWARN_EXCLUDES:", "inputs"),
    ("runewarn-git", "range=(--cached)", "range=(HEAD)", "only-staged"),
    ("runewarn-git", "--raw --no-relative", "--raw", "relative-diff"),
    ("runewarn-git", "--no-relative --text", "--text", "literal-hook"),
    ("runewarn-git", "unset GIT_LITERAL_PATHSPECS", ":", "literal-paths"),
    ("runewarn-git", "git diff --no-relative --text -U0", "git diff --no-relative --text -U1", "context"),
    ("runewarn-git", "--inter-hunk-context=0 ", "", "context"),
    ("runewarn-git", '"$old" "$new" >|"$tmp/diff"', '"$new" "$old" >|"$tmp/diff"', "added-lines"),
    ("runewarn-git", "100644|100755|120000) ;;", "100644|100755) ;; 120000) continue ;;", "link"),
    ("runewarn-git", "-M100%", "-M50%", "renames"),
    ("runewarn-git", "(( status <= 1 )) || exit 2", "", "scanner-status"),
    ("get.sh", 'right "$new/archive" || fail', 'true || fail', "archive"),
    ("get.sh", 'if ! right "$folder/$archive"; then', "if false; then", "archive"),
    ("action.sh", ".merge_group | .base_sha, .head_sha", ".pull_request | .base.sha, .head.sha", "event"),
    ("action.sh", '--github "$fork" "$head"', '--github "$base" "$head"', "merge-base"),
    ("action.sh", "if [[ -s $work/wanted ]]; then", "if true; then", "one-fetch"),
    ("action.sh", '"${patterns[@]}" || status=$?', '"${patterns[@]}" || true', "event"),
    ("action.sh", "*) fail 'not finished, see above' ;;", "*) exit 0 ;;", "incomplete"),
    ("runewarn-git", "lines=moved; fi", "continue; fi", "link"),
    ("runewarn-git", "set -euo pipefail -C", "set -euo pipefail", "duplicate-name"),
    ("pre-commit.sh", '$PRE_COMMIT_FROM_REF...$PRE_COMMIT_TO_REF', '$PRE_COMMIT_FROM_REF..$PRE_COMMIT_TO_REF', "hook-merge-base"),
    ("pre-commit.sh", "elif ! git diff --cached --quiet --no-ext-diff; then", "elif false; then", "clean-hook"),
]

root = Path(__file__).resolve().parents[1]


def copy_source(folder):
    shutil.copytree(root, folder, symlinks=True, ignore=shutil.ignore_patterns(".git", ".scratch", "bazel-*", "MODULE.bazel.lock", "__pycache__", ".cache"))
    if (root / ".cache/upstream").exists():
        (folder / ".cache").mkdir()
        (folder / ".cache/upstream").symlink_to((root / ".cache/upstream").resolve())


def plant(folder, file, old, new):
    copy_source(folder)
    path = folder / file
    text = path.read_text()
    assert text.count(old) == 1, (file, old, text.count(old))
    path.write_text(text.replace(old, new))


def script_tests(source, work, scanner):
    for test in ("git.py", "action.py"):
        cmd = [sys.executable, "-I", source / "tests" / test, scanner, Path(work) / test]
        yield test, subprocess.run(cmd, capture_output=True, text=True)


def main():
    if len(sys.argv) < 4 or (sys.argv[1] not in ("proofs", "cli-proofs") and len(sys.argv) != 4):
        sys.exit(__doc__)
    what, folder = sys.argv[1], Path(sys.argv[2]).resolve()
    if root in folder.parents and not any(part in (".cache", ".scratch") for part in folder.relative_to(root).parts[:1]):
        sys.exit("Use a folder outside the checkout or under .scratch")
    if what == "program":
        try:
            n = int(sys.argv[3])
        except ValueError:
            sys.exit(__doc__)
        if not 0 <= n <= len(PROGRAM):
            sys.exit(f"Use a number from 0 to {len(PROGRAM)}")
        if n == 0:
            return print(len(PROGRAM))
        file, old, new = PROGRAM[n - 1]
        return plant(folder, "cli/src/" + file, old, new)
    folder.mkdir(exist_ok=True)
    missed = 0
    if what in ("proofs", "cli-proofs"):
        with TemporaryDirectory(dir=folder) as work:
            copy = Path(work) / "copy"
            copy_source(copy)
            p = subprocess.run(sys.argv[3:], cwd=copy, capture_output=True, text=True)
            if p.returncode:
                sys.exit(f"Unmodified build failed\n{p.stdout}{p.stderr}")
        faults = [("src/lib.rt", old, new) for old, new in LIBRARY] if what == "proofs" else CLI_PROOFS
        for file, old, new in faults:
            with TemporaryDirectory(dir=folder) as work:
                copy = Path(work) / "copy"
                plant(copy, file, old, new)
                p = subprocess.run(sys.argv[3:], cwd=copy, capture_output=True, text=True)
            text = p.stdout + p.stderr
            # A fault that doesn't compile shows nothing about the proofs.
            proof_errors = ("has goals that its tactic", "found no proof", "finds no proof",
                            "the two types differ", "the two types first differ")
            refused = p.returncode != 0 and "Checking the " in text and any(msg in text for msg in proof_errors)
            if what == "cli-proofs":
                refused = refused and "Checking the theorem" in text and "//cli:cli failed" in text
            missed += not refused
            first = next((l for l in text.splitlines() if l.startswith("error")), "no error").strip()
            print("refused" if refused else "NOT REFUSED", "|", new, "|", first, flush=True)
    elif what == "scripts":
        with TemporaryDirectory(dir=folder) as work:
            for test, p in script_tests(root, work, sys.argv[3]):
                if p.returncode:
                    sys.exit(f"Unmodified {test} failed\n{p.stdout}{p.stderr}")
        for file, old, new, check in SCRIPTS:
            expected = "git.py" if file == "runewarn-git" else "action.py"
            with TemporaryDirectory(dir=folder) as work:
                plant(Path(work) / "copy", file if file == "action.yml" else "scripts/" + file, old, new)
                found = []
                for test, p in script_tests(Path(work) / "copy", work, sys.argv[3]):
                    # The caller line in the traceback identifies the assertion, including calls through helpers.
                    trace = p.stderr.splitlines()
                    if (test == expected and p.returncode == 1 and any(line.startswith("AssertionError") for line in trace)
                            and any(line.startswith("    ") and line.endswith("  # check " + check) for line in trace)):
                        found.append(test + ": " + p.stderr.strip().splitlines()[-1][:110])
            missed += not found
            print("found" if found else "NOT FOUND", "|", new, "|", *found, flush=True)
    else:
        sys.exit(__doc__)
    sys.exit(missed != 0)


if __name__ == "__main__":
    main()
