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
    proc = subprocess.run([exe, fmt, "--wide", *args], capture_output=True, timeout=15)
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
name = os.fsdecode(b"%\xff\n\x1b")
put(name, "\u202e")
assert status(1, "review", name)[0]["path"] == "%25%FF%0A%1B"
proc = subprocess.run([exe, name], capture_output=True, timeout=5)
assert b"%25%FF%0A%1B:1:1" in proc.stdout and b"\x1b" not in proc.stdout
with open("/dev/full", "wb") as sink:
    assert subprocess.run([exe, "plain"], stdout=sink, stderr=subprocess.PIPE, timeout=5).returncode == 2

def manifest(code, names, fmt="--json"):
    proc = subprocess.run([exe, "--files0", fmt], input=names, capture_output=True, timeout=10)
    assert proc.returncode == code, (proc.returncode, proc.stderr, proc.stdout[:250])
    if proc.stdout:
        return json.loads(proc.stdout)
    assert code == 2


assert manifest(0, b"")["status"] == "scoped"
assert manifest(0, b"space\0")["status"] == "clean"
assert manifest(0, b"plain\0plain\0")["counts"]["text"] == 2
assert manifest(2, b"tree\0")["counts"]["errors"] == 1
assert manifest(2, b"plain\0missing\0binary\0plain\0")["status"] == "incomplete"
for names in [b"plain", b"plain\0\0", b"\0"]:
    assert manifest(2, names) is None

from urllib.parse import quote_from_bytes, unquote_to_bytes

for raw in [b'--help', b'%"\\\x01\t\n\r\x1b\xff?#:,', b'::warning file=X::', b'abc\xe2\x80\xae', b' #[]@']:
    put(os.fsdecode(raw), "\n\u202e")
    event, = manifest(1, raw + b"\0")["events"]
    assert unquote_to_bytes(event["path"]) == raw
    sarif, = manifest(1, raw + b"\0", "--sarif")["runs"]
    result, = sarif["results"]
    place = result["locations"][0]["physicalLocation"]
    assert unquote_to_bytes(place["artifactLocation"]["uri"]) == raw
    assert result["properties"] == event and place["region"]["startLine"] == 2

# Every Linux name byte except slash and NUL. Tilde is escaped too.
raw = bytes(b for b in range(1, 256) if b != 47)
put(os.fsdecode(raw), "\u202e")
encoded = quote_from_bytes(raw).replace("~", "%7E")
event, = manifest(1, raw + b"\0")["events"]
assert event["path"] == encoded
result, = manifest(1, raw + b"\0", "--sarif")["runs"][0]["results"]
assert result["locations"][0]["physicalLocation"]["artifactLocation"]["uri"] == encoded

for cp in [0x202e, 0xe0100, 0xfe00, 0xe007f, 0x3164, 0xffa0, 0x200b, 0x200c, 0x200d]:
    put("source", "name" + chr(cp) + "more")
    hit, = manifest(1, b"source\0")["events"]
    assert hit["code"] == f"U+{cp:04X}" and hit["kind"] == "review"
put("source", "x\u202e" * 500)
lines = subprocess.run([exe, "source"], capture_output=True, timeout=5).stdout.splitlines()
assert len(lines) == 2 and b"(x500)" in lines[0] and b"--all" in lines[1]
assert len(manifest(1, b"source\0")["events"]) == 500
out = subprocess.run([exe, "source", "source"], capture_output=True, timeout=5)
assert out.returncode == 1 and out.stdout.count(b"can reorder") == 1
assert out.stdout.count(b"U+202E RIGHT-TO-LEFT OVERRIDE") == 2
paths = ["binary"] * 15
for flags, length in [([], 5), (["--all"], 16)]:
    out = subprocess.run([exe, *flags, *paths], timeout=5, capture_output=True)
    assert out.returncode == 1 and len(out.stdout.splitlines()) == length
    assert b"15 binary" in out.stdout and (b"12 more" in out.stdout) == (length == 5)
assert len(manifest(1, b"binary\0" * 15)["events"]) == 15
marks = [0xe0100, 0x202e, 0x2066, 0xe0061, 0x3164, 0x200b, 0x200c, 0x200d, 0xfeff]
put("sample.js", "".join("let a" + chr(c) + "b = 1\n" for c in marks))
example = subprocess.run([exe, "sample.js"], capture_output=True, timeout=5)
lines = example.stdout.splitlines()
assert example.returncode == 1 and len(lines) == 10
for line, (i, c) in zip(lines, enumerate(marks, 1)):
    assert line.startswith(f"sample.js:{i}:6  review  U+{c:04X} ".encode())
assert b"9 to review in 1 file," in lines[-1]
print("CLI checks passed")
