"""Integration tests. Pass a release executable and a fresh directory."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

exe = Path(sys.argv[1]).resolve()
Path(sys.argv[2]).mkdir()
os.chdir(sys.argv[2])


def run(code, *args, fmt="--json"):
    proc = subprocess.run([exe, fmt, *args], capture_output=True, timeout=15)
    assert proc.returncode == code, (args, proc.returncode, proc.stderr, proc.stdout[:300])
    assert proc.stdout.isascii()
    return json.loads(proc.stdout)


def status(code, state, *args):
    doc = run(code, *args)
    assert doc["status"] == state, doc
    return doc["events"]


def put(path, data):
    Path(path).write_bytes(data if isinstance(data, bytes) else data.encode())


Path("empty").mkdir()
status(0, "scoped", "empty")
status(1, "review", "--strict", "empty")
put("plain", "")
assert status(0, "clean", "--strict", "plain") == []
assert status(2, "incomplete", "plain", "missing")[0]["path"] == "missing"
for data in (b"\xc3", b"\xc0\x80", b"x\xed\xa0\x80", b"\xf4\x90\x80\x80"):
    put("bad", data)
    status(2, "incomplete", "bad")
put("binary", b"\x00\xff")
assert status(1, "review", "binary")[0]["kind"] == "binary"
status(0, "scoped", "--skip-binary", "binary")
status(1, "review", "--strict", "--skip-binary", "binary")
Path("link").symlink_to("plain")
os.mkfifo("pipe")
assert len(status(2, "incomplete", "pipe", "link")) == 2
with open("large", "wb") as f:
    f.truncate(128 * 1024**2 + 1)
status(2, "incomplete", "large")
put("many", "\u200b" * 262145)
status(2, "incomplete", "many")
put("split", b"x" * 65535 + "\U000e0100".encode())
assert status(1, "review", "split")[0]["byte"] == 65535

put("emoji", "\ufeff\u2764\ufe0f\ufe0f")
assert len(status(1, "review", "emoji")) == 1
assert [e["kind"] for e in status(1, "review", "--all", "emoji")] == ["expected", "expected", "review"]
put("emoji", "\ufeff\u2764\ufe0f")
assert not status(0, "accepted", "emoji")
assert len(status(1, "review", "--strict", "emoji")) == 2
put("space", "\u00a0")
assert run(0, "--dicp", "space")["profile"] == "dicp"
assert status(1, "review", "space")[0]["name"] == "NO-BREAK SPACE"

content = "a\r\n\U0001f335\u0301\u3164\u2800"
put("sample", content)
a, b = status(1, "review", "sample")
assert [a[k] for k in ("line", "column", "byte", "end", "code")] == [2, 3, 9, 12, "U+3164"]
assert b["byte"] == 12 and b["column"] == 4 and b["name"] == "BRAILLE PATTERN BLANK"
assert a["sha256"] == hashlib.sha256(content.encode()).hexdigest()
sarif, = run(1, "sample", fmt="--sarif")["runs"]
assert sarif["properties"]["counts"]["review"] == 2
assert sarif["results"][0]["locations"][0]["physicalLocation"]["region"]["byteOffset"] == 9
rows = [json.dumps({k: e[k] for k in ("path", "byte", "end", "sha256")}) for e in (a, b)]
put("allow", rows[0])
assert status(1, "review", "--allow", "allow", "sample") == [b]
put("allow", "\n".join(rows))
assert not status(0, "accepted", "--allow", "allow", "sample")
assert len(status(1, "review", "--allow", "allow", "--strict", "sample")) == 2
put("other", content)
for path in ("other", "sample"):
    put("sample", content + "!")
    counts = run(1, "--allow", "allow", path)["counts"]
    assert counts["stale"] == counts["review"] == 2
    assert not counts["allowed"]
for bad in ["{}", "not json", "\n".join([rows[0]] * 2)]:
    put("allow", bad)
    proc = subprocess.run([exe, "--allow", "allow", "sample"], capture_output=True, timeout=5)
    assert proc.returncode == 2 and not proc.stdout

Path("tree/sub").mkdir(parents=True)
put("tree/.gitignore", "*.tmp\nskip/\n")
put("tree/sub/.gitignore", "!keep.tmp\n")
Path("tree/skip").mkdir()
for path in ("tree/a.tmp", "tree/sub/keep.tmp", "tree/skip/a"):
    put(path, "\u202e")
assert len(status(1, "review", "tree")) == 3
events = status(1, "review", "--gitignore", "tree")
assert [e["path"] for e in events if e["kind"] == "review"] == ["tree/sub/keep.tmp"]
assert sum(e["kind"] == "ignored" for e in events) == 2
assert status(1, "review", "--gitignore", "tree/a.tmp")[0]["kind"] == "review"
name = os.fsdecode(b"%\xff\n\x1b")
put(name, "\u202e")
assert status(1, "review", name)[0]["path"] == "%25%FF%0A%1B"
proc = subprocess.run([exe, name], capture_output=True, timeout=5)
assert b"%25%FF%0A%1B:1:1" in proc.stdout and b"\x1b" not in proc.stdout
with open("/dev/full", "wb") as sink:
    assert subprocess.run([exe, "plain"], stdout=sink, stderr=subprocess.PIPE, timeout=5).returncode == 2
print("CLI checks passed")
