"""Tests of runewarn-git and of the hook for pre-commit.com, in repositories made here. Pass the program and a folder that does not exist yet."""

import os
from pathlib import Path
import subprocess
import sys

scripts = Path(__file__).resolve().parents[1] / "scripts"
root = Path(sys.argv[2]).resolve()
root.mkdir()
(root / "tmp").mkdir()
env = dict(PATH=os.environ["PATH"], HOME=str(root), TMPDIR=str(root / "tmp"), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null",
           RUNEWARN=str(Path(sys.argv[1]).resolve()))
script = str(scripts / "runewarn-git")


def run(status, *args, **more):
    p = subprocess.run(args, env=env | more, capture_output=True, timeout=60)
    assert p.returncode == status, (args, p.returncode, p.stdout, p.stderr)
    assert not list((root / "tmp").iterdir())
    return (p.stdout + p.stderr).decode()


def git(*args):
    return run(0, "git", *args).strip()


def repository(name):
    path = root / name
    path.mkdir()
    os.chdir(path)
    git("init", "-q", "-b", "main")
    git("config", "user.name", "Test")
    git("config", "user.email", "test@example.invalid")


def commit():
    git("add", "-A")
    git("commit", "-qm", "x", "--no-verify", "--allow-empty")
    return git("rev-parse", "HEAD")


os.chdir(root)

outside = run(2, script, GIT_CEILING_DIRECTORIES=str(root.parent))

assert "runewarn PATH" in outside and "git diff" not in outside, outside

usage = run(2, script, "--help")

assert "usage: runewarn-git" in usage and "staged" in usage and "BASE...HEAD" in usage, usage

M = "\u202e"
repository("one")
assert "0 files" in run(0, script)  # check only-staged
assert "temporary" in run(2, script, TMPDIR="../missing")
Path("old").write_text(f"a{M}\nb\nc\n")
Path("gone").write_text(M)
git("add", "-A")
assert "2 invisible characters to look at in 2 files" in run(1, script)
assert "2 invisible characters to look at in 2 files" in run(1, script, TMPDIR="../tmp")
git("config", "runewarn.exclude", "")
assert "2 invisible characters to look at in 2 files" in run(1, script)
git("config", "--unset", "runewarn.exclude")
# Follow the abbreviated report against the same staged bytes.
Path("seven").write_text(f"z{M}\n" * 7)
git("add", "seven")
Path("seven").write_text("no mark")
assert "--all" in run(1, script, "--", "seven")
out = run(1, script, "--all", "--", "seven")
assert out.count("seven:") == 7 and "seven:7:2:" in out, out
git("rm", "-qf", "seven")
start = commit()

# A mark from before does not count when another line changes, and does when its own line changes.
Path("old").write_text(f"a{M}\nb\nc changed\n")
Path("gone").unlink()
git("add", "-A")
assert "1 from before" in run(0, script)
assert "1 from before" in run(0, script, GIT_DIFF_OPTS="--unified=3")
# Setup failures are not completed scans, even on a clean edit.
for tool, body in [
    ("git", '[ "$1" != config ] || exit 3\nPATH=$ORIGINAL_PATH exec git "$@"'),
    ("awk", "exit 1"),
    ("wc", "exit 1"),
    ("tr", "exit 1"),
]:
    folder = root / ("failed-" + tool)
    folder.mkdir()
    fake = folder / tool
    fake.write_text("#!/bin/sh\n" + body + "\n")
    fake.chmod(0o755)
    selection = ["--", "old"] if tool in ("wc", "tr") else []
    run(2, script, *selection, PATH=f"{folder}:{env['PATH']}", ORIGINAL_PATH=env["PATH"])
# A failed redirection can return 1 just like a missing configuration key.
fake = root / "mktemp"
fake.write_text('#!/bin/sh\nd=$(PATH=$ORIGINAL_PATH mktemp "$@") || exit 1\nmkdir "$d/$BLOCK"\necho "$d"\n')
fake.chmod(0o755)
for name in ("exclusions", "list"):
    run(2, script, BLOCK=name, PATH=f"{root}:{env['PATH']}", ORIGINAL_PATH=env["PATH"])
Path("old").write_text(f"a{M} changed\nb\nc\n")
git("add", "-A")
assert "old:1:2: " in run(1, script)
# Deleted lines alone add nothing. A new line at the end without a line feed is a line.
Path("old").write_text(f"a{M}\nb\n")
git("add", "-A")
assert "1 from before" in run(0, script)
Path("old").write_text(f"a{M}\nb\nc\nd{M}")
git("add", "-A")
assert "old:4:2: " in run(1, script) and "old:1:" not in run(1, script)  # check added-lines
# What is staged counts, not what lies in the folder.
Path("old").write_text(f"a{M}\nb\nc\n")
assert "old:4:2: " in run(1, script)
git("add", "-A")
Path("old").write_text(M * 5)
assert "0 files" in run(0, script)
git("checkout", "-q", "old")

# A submitted .gitattributes and the user's settings of git diff change nothing.
Path(".gitattributes").write_text("* -diff -text binary filter=evil diff=evil\n")
git("config", "filter.evil.smudge", f"touch '{root}/ran'; cat")
git("config", "diff.evil.textconv", "true")
git("config", "diff.external", "false")
git("config", "diff.interHunkContext", "9")
git("config", "diff.noprefix", "true")
git("config", "color.ui", "always")
Path("old").write_text(f"a{M}\nb\nc\nd\ne{M}\n")
git("add", "-A")
out = run(1, script)
assert "old:5:2: " in out and "old:1:" not in out, out
assert not (root / "ran").exists()
for key in ("diff.external", "color.ui", "filter.evil.smudge"):
    git("config", "--unset", key)
commit()

# Names, renames, links, submodules, patterns.
odd = "-,%:\n::error file=new::"
Path("sub").mkdir()
Path("sub", odd).write_text(f"\n{M}")
git("mv", "old", "new")
os.symlink(f"to{M}", "link")
Path("tests").mkdir()
Path("tests/bidi").write_text(M)
git("add", "-A")
git("update-index", "--add", "--cacheinfo", "160000," + start + ",module")
out = run(1, script)
assert "%3A%0A%3A%3Aerror" in out and "link:1:3: " in out and "tests/bidi:1:1: " in out and "new:" not in out and "2 from before" in out and "submodule not read: module" in out, out  # check link
out = run(1, script, "--github")
assert sum(l.startswith("::") for l in out.split("\n")) == 3, out
assert "tests/bidi" not in run(1, script, "--", ":!tests")
# The notice can fail before the scanner starts.
with open("/dev/full", "wb") as full:
    assert subprocess.run([script, "--bad"], env=env, stderr=full, timeout=60).returncode == 2
    for selection in (["--", "tests"], []):
        attempt = subprocess.run([script, *selection], env=env, stdout=full, stderr=subprocess.PIPE, timeout=60)
        assert attempt.returncode == 2, (selection, attempt.returncode, attempt.stderr)

git("config", "--add", "runewarn.exclude", "tests/")
git("config", "--add", "runewarn.exclude", "sub")
out = run(1, script)
assert "1 invisible character to" in out and "left out" in out, out
assert "0 files" in run(0, script, "--", "gone")
os.chdir("sub")
git("config", "diff.relative", "true")
assert "1 invisible character to" in run(1, script)  # check relative-diff
git("config", "--unset", "diff.relative")
os.chdir("..")
git("config", "--unset-all", "runewarn.exclude")
git("reset", "-q", "--hard")

# A mark from before between two changed lines, and a file that gets another name and a mark at once.
Path("long").write_text("".join(f"line {i}\n" for i in range(40)) + f"{M}\n" + "end\n" * 3)
commit()
Path("long").write_text(Path("long").read_text().replace("line 39", "line x").replace("end\nend\nend", "end\nx\nend"))
git("add", "-A")
assert "1 from before" in run(0, script)  # check context
git("mv", "long", "longer")
Path("longer").write_text(Path("longer").read_text().replace("line 7", "line 7" + M))
git("add", "-A")
assert "longer:8:7: " in run(1, script)  # check renames
git("reset", "-q", "--hard")

# A new name counts, of a new file and of a moved one. An old name doesn't.
Path(f"o{M}ld").write_text("plain\n")
git("add", "-A")
assert "o%E2%80%AEld: in its name: U+202E" in run(1, script)
commit()
Path(f"o{M}ld").write_text("plain\nmore\n")
git("add", "-A")
assert "clean: 1 file" in run(0, script)
git("reset", "-q", "--hard")
git("mv", f"o{M}ld", f"p{M}ld")
assert "p%E2%80%AEld: in its name: U+202E" in run(1, script)
git("reset", "-q", "--hard")

# Run from a subfolder with personal diff settings, also in a hook's environment.
repository_root = Path.cwd()
Path("sub").mkdir(exist_ok=True)
Path("sub/local").write_text("plain")
Path("cafe\u0301").write_text("plain\n")
base = commit()
Path("cafe\u0301").write_text(f"marked{M}\n")
git("add", "-A")
(root / "order").write_text("sub/*\n")
settings = {"diff.relative": "true", "diff.mnemonicPrefix": "true", "diff.renames": "false",
            "diff.orderFile": str(root / "order"), "diff.ignoreSubmodules": "all", "core.quotePath": "false"}
for key, value in settings.items():
    git("config", key, value)
hook_env = dict(GIT_DIR=str(repository_root / ".git"), GIT_WORK_TREE=str(repository_root))
os.chdir("sub")
assert "U+202E" in run(1, script, **hook_env)  # check literal-hook
git("config", "runewarn.exclude", "tests/")
assert "U+202E" in run(1, script, GIT_LITERAL_PATHSPECS="1")  # check literal-paths
git("config", "--unset", "runewarn.exclude")
assert "U+202E" in run(1, script, "--", "../cafe\u0301")
assert "0 files" in run(0, script, "--", ".")
os.chdir("..")
tip = commit()
os.chdir("sub")
assert "U+202E" in run(1, script, base, tip, **hook_env)
assert "U+202E" in run(1, script, base + "..." + tip, **hook_env)
assert "U+202E" in run(1, script, base, tip, "--", ":(top)cafe*")
os.chdir("..")
for key in settings:
    git("config", "--unset", key)

# Git's own trees can be damaged: the same path twice, or one path that is a file and a folder.
plain = run(0, "sh", "-c", "printf fine | git hash-object -w --stdin").strip()
marked = run(0, "sh", "-c", f"printf 'a{M}' | git hash-object -w --stdin").strip()
below = run(0, "sh", "-c", f"printf '100644 blob {plain}\\tx\\n' | git mktree").strip()
empty = run(0, "sh", "-c", "git mktree </dev/null").strip()
for entries in ([(b"100644 twice", marked), (b"100644 twice", plain)], [(b"100644 both", marked), (b"40000 both", below)]):
    raw = b"".join(kind + b"\0" + bytes.fromhex(blob) for kind, blob in entries)
    (root / "tree").write_bytes(raw)
    tree = git("hash-object", "-t", "tree", "-w", "--literally", str(root / "tree"))
    run(2, script, empty, tree)  # check duplicate-name

# A submodule turned into a file has no old blob to compare.
git("update-index", "--add", "--cacheinfo", "160000," + start + ",former")
git("commit", "-qm", "module")
Path("former").write_text(M)
git("add", "former")
assert "former:1:1: " in run(1, script)
git("reset", "-q", "--hard")

# Two commits, and a branch that is behind.
git("switch", "-qc", "topic", start)
Path("topic").write_text(f"x{M}")
Path("old").write_text(f"a{M}\nb\nc\nmore\n")
topic = commit()
out = run(1, script, "main...topic")
assert "topic:1:2: " in out and "1 from before" in out and "gone" not in out, out
assert "topic:1:2: " in run(1, script, start, topic)
for args in (["main"], ["--no-such"], ["a", "b", "c"], ["1" * 40, "2" * 40], ["main...nothing"]):
    run(2, script, *args)

# As the hook of a repository.
hook = Path(".git/hooks/pre-commit")
hook.write_text(f"#!/bin/sh\nexec '{script}'\n")
hook.chmod(0o755)
Path("more").write_text(M)
git("add", "-A")
assert "more:1:1: " in run(1, "git", "commit", "-qm", "x")
Path("more").write_text("fine")
git("add", "-A")
run(0, "git", "commit", "-qm", "x")

# A project can restrict the wider set to its source files.
repository("spaces")
Path("price.txt").write_text("10\u00a0euros\n")
Path("a.py").write_text("x\u00a0= 1\n")
git("add", "-A")
run(0, script)
out = run(1, script, "--wide", "--", "*.py")  # check wide-option
assert "a.py:1:2: U+00A0" in out and "price.txt" not in out, out
start = commit()
Path("a.py").write_text("x\u00a0= 1\ny\u00a0= 2\n")
end = commit()
for options in [("--github", "--wide"), ("--wide", "--github")]:
    out = run(1, script, *options, start, end)
    assert "::error file=a.py,line=2," in out and "line=1," not in out, out  # check github-options
run(2, script, "--wider")
# Git may stop showing a text diff after a change, even on a green job.
repository("binary")
odd = "old%0A\n::error::"
Path(odd).write_text("old text")
Path("image").write_bytes(b"\0\xff")
Path("late").write_text("text")
start = commit()
Path(odd).write_bytes(b"\xff" * 8000 + b"\0")
Path("image").write_bytes(b"x\0\xff")
Path("new").write_bytes(b"\0\xff")
Path("late").write_bytes(b"x" * 8000 + b"\0")
git("add", "-A")
assert "::notice" not in run(0, script, "--github")
Path(odd).write_bytes(b"\xff" * 7999 + b"\0")
git("add", "-A")
assert "::notice" not in run(0, script)
out = run(0, script, "--github")
assert out.count("::notice::") == 1 and "old%250A" in out.splitlines()[0] and "\n::error" not in out, out
end = commit()
assert run(0, script, "--github", start, end) == out
assert "::notice" not in run(0, script, "--github", end, start)

env["RUNEWARN"] = "/no/such/program"
Path("more").write_text("fine too")
git("add", "-A")
run(2, script)  # check scanner-status
print("git: passed")
