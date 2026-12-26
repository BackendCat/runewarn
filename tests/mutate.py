"""Prepare a fresh, isolated copy with one changed executable expression."""

from pathlib import Path
import shutil
import sys

changes = [
    ("c == 0xad", "c == 0xae"),
    ("c <= 0xe0fff", "c < 0xe0fff"),
    ("chunk.len() > declared", "chunk.len() >= declared"),
    ("bytes.len() != declared", "bytes.len() < declared"),
    ("Err(_) => None", "Err(_) => Some(Vec::new())"),
    ("hits.len() == limit", "hits.len() > limit"),
    ("hits.push((at, end, c))", "hits.push((end, end, c))"),
    ("row.len()] == row", "row.len()] != row"),
    ("0xfeff && at == 0", "0xfeff && at <= 1"),
    ("form == 0 || form == shape", "form == 1 || form == shape"),
    ("entry.3 == 0", "entry.3 <= 1"),
    ("entry.1 == entry.2", "entry.1 >= entry.2"),
    ("entry.4 < ERROR", "entry.4 <= ERROR + 1"),
    ("bucket(entry) == kind", "bucket(entry) != kind"),
    ("count(entries, BINARY)", "count(entries, REVIEW)"),
    ("if errors > 0", "if errors > 1"),
    ("if clean == entries.len()", "if clean <= entries.len()"),
    ("if !written || state == 2", "if written || state == 2"),
    ("Ok(n) if n == 0", "Ok(n) if n <= 1"),
    ("probe = [0u8; 1]", "probe = [0u8; 0]"),
    ("!same_path(name, &entry.0)", "!same_path(name, name)"),
    ("pending.next().is_none()", "true"),
    ("if !accounted(names, entries)", "if accounted(names, entries)"),
    ("b == b'_'", "b == b'_' || b == 34"),
    ("out.push(hex(b / 16))", "out.push(hex(b))"),
]

root = Path(__file__).resolve().parents[1]
dest = Path(sys.argv[1])
old, new = changes[int(sys.argv[2]) - 1]
dest.mkdir()
for name in ("MODULE.bazel", "BUILD.bazel"):
    shutil.copyfile(root / name, dest / name)
for name in ("proofs", "specs", "src"):
    shutil.copytree(root / name, dest / name)
lib = dest / "src/lib.rt"
original = lib.read_text()
assert original.count(old) == 1
lib.write_text(original.replace(old, new))
