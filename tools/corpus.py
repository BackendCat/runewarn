"""Measure regular archive members as inert bytes. Never use a member name as a path."""

import collections
import json
from pathlib import Path
import subprocess
import sys
import tarfile


def measure(exe, archive, scratch):
    if "/" in str(exe):
        exe = Path(exe).absolute()
    totals = collections.Counter()
    kinds = collections.Counter()
    skipped = collections.Counter()
    names = {}
    size = 0
    with tarfile.open(archive, "r|*") as stream:
        for member in stream:
            if not member.isfile():
                skipped[member.type] += 1
                continue
            if member.size > 128 * 1024**2:
                raise ValueError("oversized member")
            path = scratch / f"member{len(names):04}"
            names[path.name] = member.name
            with stream.extractfile(member) as src:
                path.write_bytes(src.read())
            size += member.size
            if size >= 32 * 1024**2 or len(names) == 256:
                batch(exe, scratch, names, totals, kinds)
                names.clear()
                size = 0
    if names:
        batch(exe, scratch, names, totals, kinds)
    print(archive.name, totals, file=sys.stderr)
    print(kinds, skipped, file=sys.stderr)


def batch(exe, scratch, names, totals, kinds):
    proc = subprocess.run([exe, "--json", "--all", *sys.argv[4:], "--", *names], stdout=subprocess.PIPE,
                          cwd=scratch, timeout=45, check=False)
    report = json.loads(proc.stdout)
    counts = report["counts"]
    assert counts["files"] == len(names)
    assert sum(counts[k + "_files"] for k in ("clear", "accepted", "review", "skipped", "error")) == len(names)
    strict = "--strict" in sys.argv[4:]
    review = counts["review"] or (strict and counts["clear_files"] != len(names))
    assert proc.returncode == (2 if counts["error_files"] else int(bool(review)))
    totals.update(counts)
    content = {}
    for event in report["events"]:
        path = event["path"]
        source = names[path]
        kind = event["kind"]
        code = event.get("code", "")
        kinds[kind, code] += 1
        if kind == "review":
            if path not in content:
                content[path] = (scratch / path).read_bytes()
            b = content[path]
            offset = event["byte"]
            snippet = b[max(0,offset-38):event["end"]+38].decode("utf-8", "replace")
            print(json.dumps([source, event["line"], code, snippet], ensure_ascii=True))
        elif kind == "error":
            print(json.dumps([source, event["name"]]), file=sys.stderr)


if __name__ == "__main__":
    directory = Path(sys.argv[3])
    directory.mkdir()
    measure(sys.argv[1], Path(sys.argv[2]), directory)
