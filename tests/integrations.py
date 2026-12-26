"""Exercise the command, real Git hook and Actions shell step without a network."""

import os
from pathlib import Path
import shutil
import subprocess
import sys

examples = Path(__file__).resolve().parents[1] / "examples"
root = Path(sys.argv[2]).resolve()
root.mkdir()
bin_dir = root / "bin"
bin_dir.mkdir()
(bin_dir / "runewarn").symlink_to(Path(sys.argv[1]).resolve())
shutil.copy(examples / "pre-commit", bin_dir / "runewarn-git")
step, = [s.split("run: ", 1)[1] for s in (examples / "pull-request.yml").read_text().splitlines()
         if s.strip().startswith("run: ")]
env = dict(PATH=f"{bin_dir}:/usr/bin:/bin", TMPDIR=str(root), HOME=str(root),
           GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null", LC_ALL="C")
repo = root / "repo"
repo.mkdir()
os.chdir(repo)


def run(status, *args, data=None):
    p = subprocess.run(args, input=data, env=env, capture_output=True, timeout=15)
    assert p.returncode == status, (args, p.returncode, p.stdout, p.stderr)
    assert not list(root.glob("runewarn.*"))
    return p.stdout + p.stderr


def git(*args):
    return run(0, "git", *args)


def commit(allowed=True):
    return run(0 if allowed else 1, "git", "commit", "-qm", "fixture")


git("init", "-q", "-b", "base")
git("config", "user.name", "Test")
git("config", "user.email", "test@example.invalid")
Path("old").write_text("a\u202e")
Path("gone").write_text("b\u202e")
git("add", "old", "gone")
commit()
git("switch", "-qc", "topic")
Path("src").mkdir()
Path(".gitignore").write_text("*.tmp\n")
Path("src/tracked.tmp").write_text("ok")
Path("src/untracked.tmp").write_text("\u200b")
git("add", "-f", "src/tracked.tmp", ".gitignore")
git("rm", "-q", "gone")
shutil.copy(examples / "pre-commit", ".git/hooks/pre-commit")
Path("src/tracked.tmp").write_text("a\nx\U000e0100")
assert b"U+E0100" in run(1, "runewarn", "src/tracked.tmp")
files = git("ls-files", "-z")
assert b"src/tracked.tmp\0" in files and b"untracked" not in files
assert b"2 to review in 2 files" in run(1, "runewarn", "--files0", data=files)
assert b"clean (dicp)" in commit()
clean = git("rev-parse", "HEAD").strip().decode()
git("add", "-u")
Path("src/tracked.tmp").write_text("ok")
assert b"src/tracked.tmp:2:2" in commit(False)
odd = "src/-,%:\n::error file=new::"
Path(odd).write_text("\n\u3164")
git("add", "--", odd)
assert b"%0A%3A%3Aerror" in commit(False)
git("commit", "-qnm", "fixture")
env["HEAD"] = git("rev-parse", "HEAD").strip().decode()
git("switch", "-qf", "base")
Path("base-change").write_text("\u200d")
git("add", "base-change")
git("commit", "-qnm", "base change")
env["BASE"] = git("rev-parse", "HEAD").strip().decode()
out = run(1, "bash", "-e", "-c", step)
assert out.count(b"::warning ") == 2 and b"::error " not in out, out
assert b"file=src/tracked.tmp,line=2::U+E0100" in out
assert b"file=src/-%2C%25%3A%0A%3A%3Aerror file=new%3A%3A,line=2::U+3164" in out
assert b"old" not in out and b"gone" not in out and b"base-change" not in out
env["HEAD"] = clean
assert b"clean (dicp)" in run(0, "bash", "-e", "-c", step)
env["HEAD"] = "2" * 40
assert b"clean (dicp)" not in run(2, "bash", "-e", "-c", step)
git("mv", "old", "renamed")
assert b"renamed:1:2" in commit(False)
Path("link").symlink_to("renamed")
git("add", "link")
assert b"Changed link" in commit(False)

other = root / "other"
other.mkdir()
os.chdir(other)
git("init", "-q")
Path("-test").write_text("ok")
git("add", "--", "-test")
assert b"clean (dicp)" in run(0, "runewarn-git")
print("PATHS, manifest, staged changes and PR step passed")
