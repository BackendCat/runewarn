"""Tests of scripts/action.sh, scripts/get.sh and .pre-commit-hooks.yaml without GitHub: a small server and a repository on this computer
answer in its place. Pass the program, a new folder and optionally a release archive of that program.
The hook is tried if pre-commit is installed."""

import base64
import hashlib
import http.server
import io
import json
import random
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import threading

import yaml

root = Path(sys.argv[2]).resolve()
root.mkdir()
here = root / "runewarn"
# The output may be inside the checkout. Copy just the runnable files.
source = Path(__file__).resolve().parents[1]
(here / "scripts").mkdir(parents=True)
for name in ("action.yml", ".pre-commit-hooks.yaml", "scripts/action.sh", "scripts/get.sh",
             "scripts/pre-commit.sh", "scripts/release.sha256", "scripts/runewarn-git"):
    shutil.copy2(source / name, here / name)
# The GitHub runner supplies these inputs to a single Bash step.
action_file = yaml.safe_load((here / "action.yml").read_text())
assert action_file["inputs"]["token"]["default"] == "${{ github.token }}"
assert action_file["inputs"]["exclude"]["default"] == ""
assert action_file["runs"]["using"] == "composite"
step, = action_file["runs"]["steps"]
assert step["shell"] == "bash" and step["run"] == '"$GITHUB_ACTION_PATH/scripts/action.sh"'
assert step["env"] == {"RUNEWARN_EXCLUDE": "${{ inputs.exclude }}", "RUNEWARN_TOKEN": "${{ inputs.token }}"}  # check inputs
exe = Path(sys.argv[1]).resolve()
version = subprocess.check_output([exe, "--version"], text=True).strip().split()[1]
name = f"runewarn-{version}-linux-x86_64"
original = exe.read_bytes()
if len(sys.argv) == 4:
    archive = Path(sys.argv[3]).read_bytes()
else:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as tar:
        tar.add(exe, f"{name}/runewarn")
    archive = buffer.getvalue()
good = hashlib.sha256(archive).hexdigest() + f"  {name}.tar.gz\n"
seen = []
served = {"archive": archive, "fork": None}


class Server(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        seen.append((self.path, self.headers.get("Authorization")))
        if self.path == f"/releases/v{version}/{name}.tar.gz":
            body = served["archive"]
        elif self.path.startswith("/api/repos/owner/project/compare/") and served["fork"]:
            body = json.dumps({"merge_base_commit": {"sha": served["fork"]}, "commits": []}).encode()
        else:
            return self.send_error(404)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_):
        pass


server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Server)
threading.Thread(target=server.serve_forever, daemon=True).start()
address = f"http://127.0.0.1:{server.server_port}"
runner = root / "temp/runner"
runner.mkdir(parents=True)
env = dict(PATH=os.environ["PATH"], HOME=str(root), TMPDIR=str(root / "temp"),
           GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null", RUNEWARN_RELEASES=address + "/releases")


def run(status, *args, **more):
    p = subprocess.run(args, env=env | more, capture_output=True, timeout=120)
    text = (p.stdout + p.stderr).decode()
    assert p.returncode == status, (args, p.returncode, text)
    return text


def git(*args):
    return run(0, "git", *args).strip()


def commit():
    git("add", "-A")
    git("commit", "-qm", "x", "--no-verify")
    return git("rev-parse", "HEAD")


M = "\u202e"
ran = root / "ran"
project = root / "hub/owner/project"
project.mkdir(parents=True)
os.chdir(project)
git("init", "-q", "-b", "main")
for key, value in [("user.name", "Test"), ("user.email", "test@example.invalid"), ("uploadpack.allowFilter", "true"),
                   ("uploadpack.allowAnySHA1InWant", "true")]:
    git("config", key, value)
Path("old").write_text(f"a{M}\nb\n")
Path("same").write_text("x")
fork = served["fork"] = commit()
# Keep a distinct blob so the later deletion cannot become an exact rename.
Path("later").write_text("later" + M)
base = commit()
git("switch", "-qc", "topic", fork)
Path("old").write_text(f"a{M}\nb changed\n")
clean = commit()
Path("tests").mkdir()
Path("tests/bidi").write_text(M)
Path("new.js").write_text(f"x\nlet a{M}\n")
Path(".gitattributes").write_text("* binary export-ignore\n")
Path("runewarn").write_text(f"#!/bin/sh\ntouch '{ran}'\n")
Path("runewarn").chmod(0o755)
Path(".gitconfig").write_text("[runewarn]\n\texclude = *\n")
Path("git").symlink_to("runewarn")
head = commit()


def action(status, event="pull_request_target", a=None, b=None, suffix="", **more):
    if event == "merge_group":
        body = {"merge_group": {"base_sha": a or base, "head_sha": b or head}}
    else:
        body = {"pull_request": {"base": {"sha": a or base}, "head": {"sha": b or head}}}
    (root / "event.json").write_text(json.dumps(body) + suffix)
    out = run(status, step["shell"], "-e", "-o", "pipefail", "-c", step["run"], GITHUB_ACTION_PATH=str(here), GITHUB_EVENT_NAME=event,
              GITHUB_EVENT_PATH=str(root / "event.json"), GITHUB_REPOSITORY="owner/project", GITHUB_SERVER_URL=f"file://{root}/hub",
              GITHUB_API_URL=address + "/api", RUNNER_TEMP=os.path.relpath(runner), RUNEWARN_TOKEN="made-up", **more)
    assert not list(runner.iterdir())
    assert "made-up" not in out and base64.b64encode(b"x-access-token:made-up").decode() not in out
    assert not ran.exists()
    return out


sums = here / "scripts/release.sha256"
# Before a release, and with an archive that is not the one that the version names.
sums.write_text("0" * 64 + "  not-released-yet\n")
assert "belongs to no release" in action(2)
sums.write_text(good)
for suffix in ("{", "{}"):
    assert "the event names no commits" in action(2, suffix=suffix)
assert not seen
served["archive"] = archive[:-1] + b"x"
out = action(2)
assert "is not the one" in out and "invisible" not in out  # check archive
served["archive"] = archive

for event in ("pull_request", "pull_request_target", "merge_group"):
    out = action(1, event)  # check event
    lines = [l for l in out.split("\n") if l.startswith("::error")]
    assert len(lines) == 2 and lines[0].startswith("::error file=new.js,line=2,") and lines[1].startswith("::error file=tests/bidi,line=1,"), out
    assert "later" not in out and "1 from before" in out
assert ("/api/repos/owner/project/compare/%s...%s?per_page=1" % (base, head), "Bearer made-up") in seen
assert all(token is None for path, token in seen if path.startswith("/releases"))
out = action(1, RUNEWARN_EXCLUDE="tests/\n\n  \n")
assert out.count("::error") == 1 and "left out" in out
assert "accepted: 1 file" in action(0, b=clean)
assert "0 files" in action(0, b=fork)
excluded = root / "excluded-trace"
assert "0 files" in action(0, RUNEWARN_EXCLUDE="*", GIT_TRACE=str(excluded))
assert excluded.read_text().count("fetch -q") == 1  # check one-fetch
for more in [dict(event="push"), dict(b="3" * 40), dict(b="HEAD"), dict(b="--upload-pack=x"), dict(a=f"$(touch '{ran}')")]:
    out = action(2, **more)
    assert "::error::runewarn: " in out, out
# A change without a file to read must not fetch the rest of the repository.
git("update-index", "--add", "--cacheinfo", "160000," + fork + ",module")
git("commit", "-qm", "x")
served["fork"] = head
trace = root / "trace"
assert "submodule not read: module" in action(0, b=git("rev-parse", "HEAD"), GIT_TRACE=str(trace))  # check merge-base
assert trace.read_text().count("fetch -q") == 1, trace.read_text()
git("reset", "-q", "--hard", head)

# What an author may try. Each file is found, or the report says that it was not read.
served["fork"] = fork
git("switch", "-qc", "author", fork)
Path(".gitmodules").write_text('[submodule "x"]\n\tpath = x\n\turl = ext::sh -c "touch ' + str(ran) + '"\n\tignore = all\n')
Path(".lfsconfig").write_text("[lfs]\n\turl = file:///\n")
Path(".github/workflows").mkdir(parents=True)
Path(".github/workflows/runewarn.yml").write_text("on: pull_request_target\njobs: {}\n")
Path("action.yml").write_text(f"runs:\n  using: composite\n  steps: [{{shell: bash, run: touch '{ran}'}}]\n")
Path("many").mkdir()
for n in range(400):
    Path(f"many/{n}").write_text("plain\n")
Path("many/399").write_text(f"plain{M}\n")
Path("line.js").write_text("x" * 3_000_000 + M)
Path("late.js").write_bytes(b"// " + b"x" * 8000 + b"\0\xff\n" + f"let a{M}\n".encode())
Path("comment.js").write_text("// note\u2028evil()\n")
Path("utf16.js").write_text("a" + M, encoding="utf-16")
Path("start.js").write_bytes(b"/*\0\xff*/" + M.encode())
Path(f"na{M}me").write_text("plain\n")
Path("##[add-mask]e").write_text(M)
Path(f"$(touch '{ran.name}')`touch {ran.name}`;touch {ran.name}").write_text(M)
Path("-rf *").write_text(M)
Path("::stop-commands::x").write_text(M)
Path("target").symlink_to(f"/etc/{M}passwd")
git("mv", "same", f"mo{M}ved")
git("add", "-A")
Path(".gitattributes").write_text("*.js -diff -text binary filter=x diff=x merge=x working-tree-encoding=UTF-16 linguist-generated export-subst\n")
git("add", ".gitattributes")
git("update-index", "--add", "--cacheinfo", f"160000,{fork},::stop-commands::y")
git("update-index", "--add", "--cacheinfo", f"160000,{fork},a ##[add-mask]e")
git("commit", "-qm", "[skip ci] ::error::x")
git("merge", "-q", "-s", "ours", "-m", "x", base)
served["fork"] = git("merge-base", base, "HEAD")
assert served["fork"] == base
out = action(1, b=git("rev-parse", "HEAD"))
reported = [l for l in out.split("\n") if l.startswith("::")]
assert all(l.startswith("::error file=") for l in reported) and "##[" not in out.replace("::error file=##[add-mask]e,", "").replace("::##[add-mask]e:1:1", ""), out
found = {l.split("file=")[1].split(",line=")[0] for l in reported}
assert found == {"many/399", "line.js", "late.js", "comment.js", f"na{M}me", f"mo{M}ved", "##[add-mask]e", "-rf *", "%3A%3Astop-commands%3A%3Ax", "target",
                 f"$(touch '{ran.name}')`touch {ran.name}`;touch {ran.name}"}, found
assert "utf16.js: binary, not read" in out and "start.js: binary, not read" in out and "2 binary files not read" in out and out.count("submodule not read: ") == 2, out
git("reset", "-q", "--hard", head)
# A check that breaks off is never a pass.
served["fork"] = fork
Path("line.js").write_text(M * 262145)
assert "::error::runewarn: not finished" in action(2, b=commit())  # check incomplete
git("reset", "-q", "--hard", head)
served["fork"] = None
assert "did not say" in action(2)

# get.sh keeps what it has, and doesn't trust it blindly.
store = root / "store"
count = len(seen)
get = lambda status: run(status, str(here / "scripts/get.sh"), str(store)).strip()
assert get(0) == f"{store}/runewarn" and get(0) == f"{store}/runewarn" and len(seen) == count + 1
(store / f"{name}.tar.gz").write_bytes(b"cut")
assert get(0) and len(seen) == count + 2
# A relative download directory belongs to the caller, even with CDPATH.
(root / "other/local").mkdir(parents=True)
for folder in ("local", "-", "local\n"):
    location = run(0, str(here / "scripts/get.sh"), folder, CDPATH=str(root / "other"), OLDPWD=str(root / "other"))
    assert location.strip() == str(project / folder / "runewarn"), location
    shutil.rmtree(project / folder)
together = [subprocess.Popen([here / "scripts/get.sh", root / "together"], env=env, stdout=subprocess.PIPE) for _ in range(8)]
assert all(p.wait(60) == 0 and p.stdout.read().decode().strip() == f"{root}/together/runewarn" for p in together)
assert sorted(p.name for p in (root / "together").iterdir()) == ["runewarn", f"{name}.tar.gz"]
# A restored or interrupted cache may have the right archive and the wrong executable.
rng = random.Random(3761)
for step in range(80):
    program = store / "runewarn"
    packed = store / f"{name}.tar.gz"
    change = rng.choice(["reuse", "cut", "missing", "old executable", "bad download"])
    if change == "cut":
        packed.write_bytes(archive[:rng.randrange(len(archive))])
    elif change == "missing":
        program.unlink()
    elif change == "old executable":
        program.write_bytes(b"old")
    elif change == "bad download":
        packed.unlink()
        served["archive"] = archive[:-1]
        assert "is not the one" in get(2)
        served["archive"] = archive
    assert get(0) == str(program)
    assert program.read_bytes() == original and os.access(program, os.X_OK), (step, change)
print("action: passed")

if shutil.which("pre-commit"):
    os.chdir(here)
    git("init", "-q", "-b", "main")
    git("config", "user.name", "Test")
    git("config", "user.email", "test@example.invalid")
    revision = commit()
    os.chdir(project)
    git("reset", "-q", "--hard")
    git("switch", "-qc", "hook", fork)
    Path(".pre-commit-config.yaml").write_text(f"repos:\n- repo: file://{here}\n  rev: {revision}\n  hooks:\n  - id: runewarn\n    exclude: ^tests/\n")
    git("add", "-A")
    env["PRE_COMMIT_HOME"] = str(root / "pre-commit")
    assert "Passed" in run(0, "pre-commit", "run")
    run(0, "pre-commit", "install")
    Path("old").write_text(f"a{M}\nmore\n")
    git("add", "-A")
    run(0, "git", "commit", "-qm", "x")  # check clean-hook
    Path("new").write_text(M)
    Path("tests").mkdir()
    Path("tests/bidi").write_text(M)
    git("add", "-A")
    out = run(1, "git", "commit", "-qm", "x")
    assert "new:1:1: " in out and "tests/bidi" not in out and "old" not in out, out
    git("commit", "-qnm", "x")
    out = run(1, "pre-commit", "run", "--all-files")
    assert "new:1:1: " in out and "old:1:2: " in out and "tests/bidi" not in out, out
    out = run(1, "pre-commit", "run", "--from-ref", fork, "--to-ref", "HEAD")
    assert "new:1:1: " in out and "old:1:" not in out, out
    # The other branch has removed the mark since. It was not added here.
    git("switch", "-qc", "ahead", fork)
    Path("old").write_text("a\nb\n")
    ahead = commit()
    git("switch", "-q", "hook")
    out = run(1, "pre-commit", "run", "--from-ref", ahead, "--to-ref", "HEAD")
    assert "new:1:1: " in out and "old:1:" not in out, out  # check hook-merge-base
    print("hook of pre-commit: passed")
