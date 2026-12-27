"""Compare every raw span to ripgrep with PCRE2. Pass the program and UTF-8 files."""

from heapq import merge
import json
import re
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


def spans(data):
    # Keep the original bytes and offsets even beside a broken UTF-8 sequence.
    cmd = ["rg", "--no-config", "--json", "-a", "--no-encoding", "-P", r"[\p{Default_Ignorable_Code_Point}\x{85}\x{2028}\x{2029}]"]
    proc = subprocess.run(cmd, input=data, stdout=subprocess.PIPE, timeout=30)
    assert proc.returncode in (0, 1), proc.returncode
    for row in proc.stdout.splitlines():
        record = json.loads(row)
        if record["type"] == "match":
            match = record["data"]
            for part in match["submatches"]:
                yield tuple(match["absolute_offset"] + part[k] for k in ("start", "end"))


def returns(data):
    # Count a whole run when more text follows before LF, even in a damaged copy.
    for run in re.finditer(rb"\r+", data):
        if run.end() < len(data) and data[run.end()] != 10:
            for start in range(run.start(), run.end()):
                yield start, start + 1


def compare(path, data, broken):
    path.write_bytes(data)
    proc = subprocess.run([exe, "--all", "--json", path.name], cwd=path.parent, stdout=subprocess.PIPE, timeout=30)
    assert proc.returncode in ((1,) if broken else (0, 1)), proc.returncode
    events = json.loads(proc.stdout)["events"]
    assert [e["kind"] for e in events if "byte" not in e] == (["encoding"] if broken else [])
    actual = [(e["byte"], e["end"]) for e in events if "byte" in e]
    want = list(merge(spans(data), returns(data)))
    assert actual == want, (actual[:10], want[:10])
    return len(actual)


if len(sys.argv) < 3:
    sys.exit(__doc__)
exe = Path(sys.argv[1]).resolve()
total = damaged = 0
with TemporaryDirectory() as work:
    copy = Path(work) / "sample"
    for name in sys.argv[2:]:
        raw = Path(name).read_bytes()
        raw.decode("utf-8")
        total += compare(copy, raw, False)
        # Invalid UTF-8 with NUL is binary. Test partial scans here instead.
        cut = raw.replace(b"\0", b"_") + b"\xe2\x80\x8b\xff\xe2\x80\xae\xf0\x90"
        damaged += compare(copy, cut, True)
print(len(sys.argv) - 2, "files and their damaged copies:", total, "and", damaged, "marks")
