"""Tests of the program. Pass it and a folder that does not exist yet."""

import json
import os
from pathlib import Path
import resource
import subprocess
import sys
from urllib.parse import quote_from_bytes, unquote_to_bytes

exe = Path(sys.argv[1]).resolve()
Path(sys.argv[2]).mkdir()
os.chdir(sys.argv[2])


def call(code, *args, data=b"", env=None):
    proc = subprocess.run([exe, *args], input=data, capture_output=True, timeout=30, env=env)
    assert proc.returncode == code, (args, proc.returncode, proc.stderr, proc.stdout[:600])
    return proc


def doc(code, state, *args, data=b""):
    out = call(code, "--json", *args, data=data).stdout
    assert out.isascii()
    report = json.loads(out)
    assert report["status"] == state, report
    c = report["counts"]
    assert c["files"] == sum(c[k + "_files"] for k in ("clear", "accepted", "review", "skipped", "error"))
    return report


def kinds(code, state, *args, data=b""):
    return [e["kind"] for e in doc(code, state, *args, data=data)["events"]]


def put(path, data):
    Path(path).write_bytes(data if isinstance(data, bytes) else data.encode())


# What was read, and what was not.
Path("empty").mkdir()
assert kinds(0, "skipped", "empty") == []
kinds(1, "review", "--strict", "empty")
put("plain", "")
assert kinds(0, "clean", "--strict", "plain") == []
assert kinds(2, "incomplete", "plain", "missing") == ["error"]
put("binary", b"\x89PNG\x00\xff\xe2\x80\xae")
assert kinds(0, "skipped", "binary", "plain") == ["binary"]
assert kinds(1, "review", "--strict", "binary") == ["binary"]
# A clean first file must never stand for both inputs.
put("last", "one\n\u202e")
assert kinds(1, "review", "--strict", "plain", "last") == ["review"]
# Two occurrences of the same name can require different work.
twice = doc(1, "review", "--all", "--lines0", data=b"last\0001-1\0last\0002-2\0")
assert [e["kind"] for e in twice["events"]] == ["old", "review"]
assert twice["counts"]["accepted_files"] == twice["counts"]["review_files"] == 1
# A NUL byte in text does not make it binary, and a mark beside it is found.
put("nul", "/* \0 */ a\u202e")
assert kinds(1, "review", "nul") == ["review"]
# Only what Git takes for binary is left out. A bad byte further down doesn't hide the rest of a file.
put("late", b"a\xe2\x80\xae\n" + b"x" * 7995 + b"\0\xff")
assert kinds(1, "review", "late") == ["encoding", "review"]
put("late", b"a\xe2\x80\xae\n" + b"x" * 7994 + b"\0\xff")
assert kinds(0, "skipped", "late") == ["binary"]
# These end a line of JavaScript or C#, and Git shows none of them.
put("breaks", "// one\u2028two()\n// one\u2029two()\n// one\u0085two()\n")
assert [e["code"] for e in doc(1, "review", "breaks")["events"]] == ["U+2028", "U+2029", "U+0085"]
# So does a carriage return, unless a line feed follows. A file with old Macintosh line ends is one line for Git.
put("return", "// one\rtwo()\r\nthree\r\r\n\rfour\nfive\r")
assert [(e["code"], e["line"], e["column"]) for e in doc(1, "review", "return")["events"]] == [("U+000D", 1, 7), ("U+000D", 3, 1)]
put("return", "one\r\ntwo\r\n")
assert kinds(0, "clean", "--strict", "return") == []
put("return", b"a\r\xffb\r\xe2\x80\xaec\r")
assert [(e.get("code"), e.get("byte")) for e in doc(1, "review", "return")["events"]] == [(None, None), ("U+000D", 1), ("U+000D", 4), ("U+202E", 5)]
put("return", "a\rb\nc\n")
assert kinds(0, "accepted", "--all", "--lines0", data=b"return\0002-2\0") == ["old"]
put("return", "a\r" * 300000)
out = call(1, "return").stdout.splitlines()
assert len(out) == 2 and out[0].startswith(b"return:1:2: 299999 times U+000D CARRIAGE RETURN"), out
# Other encodings: each valid stretch is read, with the right place.
put("latin", b"# \xe9t\xe9\nname\n")
assert kinds(0, "skipped", "latin") == ["encoding"]
put("mixed", b"# \xe9\nab\xe2\x80\xaec\xff\xef\xbb\xbf\xff\xe2\x80")
report = doc(1, "review", "mixed")
assert [(e["kind"], e.get("line"), e.get("column"), e.get("byte")) for e in report["events"]] == [
    ("encoding", None, None, None), ("review", 2, 3, 6), ("review", 2, 6, 11)], report
# A direction mark cannot borrow a letter across a broken byte, even on the same raw line.
put("broken-line", b"\xd7\x90\xffA\xe2\x80\x8e\n")
assert kinds(1, "review", "broken-line") == ["encoding", "review"]
for data in (b"\xc3", b"\xc0\x80", b"x\xed\xa0\x80", b"\xf4\x90\x80\x80"):
    put("bad", data)
    assert kinds(0, "skipped", "bad") == ["encoding"]
Path("link").symlink_to("plain")
os.mkfifo("pipe")
assert kinds(2, "incomplete", "pipe", "link") == ["error"] * 2
Path("walk/.git").mkdir(parents=True)
Path("walk/sub").mkdir()
put("walk/.git/x", "\u202e")
put("walk/sub/.hidden", "\u202e")
Path("walk/sub/link").symlink_to("/etc")
assert kinds(1, "review", "walk") == ["review", "link"]
os.mkfifo("walk/pipe")
assert "error" in kinds(2, "incomplete", "walk")
with open("large", "wb") as f:
    f.truncate(128 * 1024**2 + 1)
assert kinds(2, "incomplete", "large") == ["error"]
put("many", "\u200b" * 262145)
assert kinds(2, "incomplete", "many") == ["error"]
put("many", b"\xff" + "\u200b".encode() * 262145)
assert kinds(2, "incomplete", "many") == ["error"]
# The budget is per file, even across a break in the encoding.
put("many", b"\xff".join(["\u200b".encode() * 131073] * 2))
assert kinds(2, "incomplete", "many") == ["error"]
put("edge", b"x" * 65535 + "\U000e0100".encode())
assert doc(1, "review", "edge")["events"][0]["byte"] == 65535

assert b"--strict requires" in call(1, "--strict", "empty").stdout

# Where marks belong, and --strict.
put("emoji", "\ufeff\u2764\ufe0f\ufe0f")
assert kinds(1, "review", "emoji") == ["review"]
assert kinds(1, "review", "--all", "emoji") == ["expected", "expected", "review"]
put("emoji", "\ufeff\u2764\ufe0f")
assert kinds(0, "accepted", "emoji") == []
assert kinds(1, "review", "--strict", "emoji") == ["expected"] * 2
assert b"--strict requires" in call(1, "--strict", "emoji").stdout
put("space", "\u00a0")
assert kinds(0, "clean", "space") == []
assert doc(1, "review", "--wide", "space")["set"] == "wide"
put("wide-part", b"\xff\xc2\xa0")
assert kinds(1, "review", "--wide", "wide-part") == ["encoding", "review"]
put("sample", "a\r\n\U0001f335\u0301\u3164\u2800")
a, b = doc(1, "review", "--wide", "sample")["events"]
assert [a[k] for k in ("line", "column", "byte", "end", "code")] == [2, 3, 9, 12, "U+3164"]
assert b["byte"] == 12 and b["column"] == 4 and b["name"] == "BRAILLE PATTERN BLANK"

# The list on stdin.
assert kinds(0, "skipped", "--files0") == []
assert doc(0, "clean", "--files0", data=b"space\0plain\0plain\0")["counts"]["files"] == 3
assert kinds(0, "skipped", "--files0", data=b"walk/sub\0link\0") == ["folder", "link"]
assert kinds(2, "incomplete", "--files0", data=b"plain\0gone\0") == ["error"]
mixed = doc(2, "incomplete", "--files0", data=b"plain\0missing\0link\0walk/sub\0binary\0")
assert mixed["counts"]["files"] == 5
assert [(e["path"], e["kind"], e["name"]) for e in mixed["events"]] == [
    ("missing", "error", "cannot be found or looked at"),
    ("link", "link", "link, not followed"),
    ("walk/sub", "folder", "folder or submodule, not read"),
    ("binary", "binary", "binary, not read"),
]
for args, data in [(["--files0"], b"plain"), (["--files0"], b"plain\0\0"), (["--files0"], b"\0"), (["--files0", "plain"], b""), ([], b""),
                   (["--files0", "--lines0"], b""), (["--json", "--sarif", "plain"], b""), (["--jsno"], b"")] + [
                   (["--lines0"], b"sample\0" + x) for x in (b"", b"all", b"1\0", b"0-1\0", b"2-1\0", b"1-\0", b"1-2,\0", b"+1-2\0", b"1-99999999999999999999999\0")]:
    proc = call(2, *args, data=data)
    assert not proc.stdout and proc.stderr.startswith(b"runewarn: "), (args, data)

# Only the lines that a change adds count.
put("lines", "\u202e\n\u202e\n\u202e\n\u2764\ufe0f\n")
for lines, code, state, want in [
        (b"all", 1, "review", ["review"] * 3 + ["expected"]), (b"", 0, "accepted", ["old"] * 3 + ["expected"]),
        (b"2-2", 1, "review", ["old", "review", "old", "expected"]), (b"4-9", 0, "accepted", ["old"] * 3 + ["expected"]),
        (b"3-3,1-3,1-1,2-2", 1, "review", ["review"] * 3 + ["expected"]),
        (b"3-3,1-1", 1, "review", ["review", "old", "review", "expected"])]:
    assert kinds(code, state, "--all", "--lines0", data=b"lines\0" + lines + b"\0") == want
report = doc(0, "accepted", "--lines0", data=b"lines\0" + b"\0")
assert report["events"] == [] and report["counts"]["old"] == 3

# A new name counts, whether the file is new or moved. An old one doesn't.
for name, code, want in [("a\u200bb.js", 1, ["review"]), ("\u0646\u0645\u06cc\u200c\u062e", 0, ["expected"]), ("\ufeffa", 1, ["review"])]:
    put(name, "plain\n")
    raw = name.encode()
    for lines in (b"all", b"moved"):
        report = doc(code, "review" if code else "accepted", "--all", "--lines0", data=raw + b"\0" + lines + b"\0")
        assert [e["kind"] for e in report["events"]] == want and report["events"][0]["in_name"] is True, report
    assert kinds(0, "clean", "--all", "--lines0", data=raw + b"\0" + b"1-1\0") == []
    assert kinds(code, "review" if code else "accepted", "--all", name) == want
put("a\u200bb.js", "\u202e")
event, inside = doc(1, "review", "a\u200bb.js")["events"]
assert (event["byte"], event["end"], event["code"]) == (1, 4, "U+200B") and "line" not in event and inside["line"] == 1
assert kinds(1, "review", "--all", "--lines0", data="a\u200bb.js".encode() + b"\0moved\0") == ["review", "old"]
out = call(1, "a\u200bb.js").stdout.splitlines()
assert out[0].startswith(b"a%E2%80%8Bb.js: in its name: U+200B ") and out[1].startswith(b"a%E2%80%8Bb.js:1:1: U+202E "), out
assert call(1, "--github", "a\u200bb.js").stdout.startswith(b"::error file=a\xe2\x80\x8bb.js,line=1,")
result = json.loads(call(1, "--sarif", "a\u200bb.js").stdout)["runs"][0]["results"][0]
assert "region" not in result["locations"][0]["physicalLocation"]
put("a\u200bb.png", b"\x89PNG\0\xff")
assert kinds(1, "review", "a\u200bb.png") == ["review", "binary"]
put("a\u200bb.many", "\u202e" * 262145)
assert kinds(2, "incomplete", "a\u200bb.many") == ["review", "error"]
# What was found before the error stays with its own file.
out = call(2, "a\u200bb.many", "plain").stdout.splitlines()
assert len(out) == 3 and out[0].startswith(b"a%E2%80%8Bb.many: in its name: ") and out[1].startswith(b"a%E2%80%8Bb.many: has more"), out
assert out[2] == b"incomplete: 2 files, 1 invisible character to look at, 1 could not be read", out

# A literal percent sequence must differ from an escaped name in text.
put("a%E2%80%8Bb.js", "\u202e")
out = call(1, "a%E2%80%8Bb.js", "a\u200bb.js").stdout.splitlines()
assert out[0].startswith(b"a%25E2%2580%258Bb.js:1:1: ") and out[2].startswith(b"a%E2%80%8Bb.js:1:1: "), out

# Names, in each form of the report.
raw = bytes(b for b in range(1, 256) if b != 47)
for name in [b"--help", b'%"\\\x01\t\n\r\x1b\xff?#:,', b"::error file=X::", b"abc\xe2\x80\xae", b" #[]@", raw]:
    put(os.fsdecode(name), "\n\u202e")
    *named, event = doc(1, "review", "--files0", data=name + b"\0")["events"]
    assert len(named) == (b"\xe2\x80\xae" in name)
    assert unquote_to_bytes(event["path"]) == name
    assert event["path"] == quote_from_bytes(name).replace("~", "%7E")
    run, = json.loads(call(1, "--sarif", "--files0", data=name + b"\0").stdout)["runs"]
    result = run["results"][-1]
    place = result["locations"][0]["physicalLocation"]
    assert unquote_to_bytes(place["artifactLocation"]["uri"]) == name
    assert result["properties"] == event and place["region"]["startLine"] == 2
    text = call(1, "--files0", data=name + b"\0").stdout
    assert len(text.splitlines()) == 2 + len(named) and b"\x1b" not in text and b"\xe2\x80\xae" not in text
    for more in ([], ["--all"]):
        text = call(1, "--github", *more, "--files0", data=name + b"\0").stdout
        commands = [l for l in text.split(b"\n") if l.startswith(b"::")]
        assert len(commands) == 1 + len(named) and commands[-1].startswith(b"::error") and b"\r" not in text, text
    put("strange", b"\x00\xff")
    os.replace("strange", os.fsdecode(name))
    assert len(named) == sum(l.startswith(b"::") for l in call(len(named), "--github", "--files0", data=name + b"\0").stdout.split(b"\n"))
put("line\nbreak", "\u202e")
out = call(1, "--github", "line\nbreak").stdout
assert b"file=line%0Abreak," in out and len(out.splitlines()) == 2
put("\u6587 file", "\u202e")
assert "\u6587 file:1:1: ".encode() in call(1, "\u6587 file").stdout

# The text for people: a line of the file is a line of the report.
put("long", "x" + "".join(map(chr, range(0xe0100, 0xe01f0))) + "\n")
out = call(1, "long").stdout.splitlines()
assert len(out) == 2 and out[0].startswith(b"long:1:2: 240 invisible characters from U+E0100 to U+E01EF, first U+E0100 VARIATION SELECTOR-17"), out
put("long", "x\u202e\u202e\n" * 500)
out = call(1, "long").stdout.splitlines()
assert len(out) == 7 and out[4].startswith(b"long:5:2: 2 times U+202E") and out[5] == b"long: and 495 more lines" and b"--all" in out[6], out
assert len(call(1, "--all", "long").stdout.splitlines()) == 1001
for n in (5, 6, 7):
    put("long", "x\u202e\n" * n)
    out = call(1, "long").stdout.splitlines()
    assert len(out) == 6 + (n > 5) and (n == 5 or out[5].startswith(b"long: and %d more line" % (n - 5))), out
assert call(0, "binary", "plain").stdout == b"skipped: 2 files, no invisible character to look at (1 binary file not read)\n"
with open("/dev/full", "wb") as sink:
    for args in (["plain"], ["nul"], ["--json", "plain"], ["--help"], ["--version"]):
        assert subprocess.run([exe, *args], stdout=sink, stderr=subprocess.PIPE, timeout=5).returncode == 2

marks = [0xe0100, 0x202e, 0x2066, 0xe0061, 0x3164, 0x200b, 0x200c, 0x200d, 0xfeff]
put("sample.js", "".join("let a" + chr(c) + "b = 1\n" for c in marks))
events = doc(1, "review", "sample.js")["events"]
assert [e["code"] for e in events] == [f"U+{c:04X}" for c in marks]

# One annotation per line, but a repeated space must not bury a change of order.
put("several", "x\u200b\u202e\u202e\u2028\u2029\n")
for opts in [(), ("--github",)]:
    line, summary = call(1, *opts, "several").stdout.splitlines()
    assert b"several:1:2:" in line and b"5 invisible" in line, line
    assert line.count(b"RIGHT-TO-LEFT OVERRIDE") == 1 and b"another order" in line, line
    assert b"LINE SEPARATOR" in line and b"ends a line" in line, line
    assert b"ZERO WIDTH SPACE" in line and b"makes two texts" in line, line
assert len(doc(1, "review", "several")["events"]) == 5
# A small file can't take minutes or fill the disk.
order, letter = "\u200e", "\u05d0"
for name, text, expected in [
    ("left-only", "A" + order + "\n", 0),
    ("empty-between", letter + order + "\n\n" + order + "\n", 1),
    ("side-by-side", order * 200000, 0),
    ("before-a-letter", order * 100000 + letter, 100000),
    ("behind-a-letter", letter + order * 100000, 100000),
    ("lines", (order + "\n" + letter + order + "\n" + order + "\n") * 1000, 1000),
    ("first-line", letter + order + "\n" + order * 2, 1),
    ("last-line", order * 2 + "\n" + order + letter, 1),
]:
    put(name, text)
    counts = doc(1 if text.count(order) > expected else 0, "review" if text.count(order) > expected else "accepted", name)["counts"]
    assert (counts["expected"], counts["review"]) == (expected, text.count(order) - expected), (name, counts)

long = "/".join(["d" * 250] * 8)
Path(long).mkdir(parents=True)
for marks, code in (60000, 1), (70000, 2):
    put(long + "/f", ("a\u200b" * marks))
    events = doc(code, "review" if code == 1 else "incomplete", long + "/f")["events"]
    assert len(events) == (marks if code == 1 else 1)
assert events[0]["name"] == "has too many invisible characters for a path of this length"

# Ranges may come in any order and overlap, and there may be many.
put("ranges", "\u200b\n" * 200000)
odd = ",".join(f"{n}-{n}" for n in range(199999, 0, -2))
report = doc(1, "review", "--lines0", data=f"ranges\0{odd}\0".encode())
assert (report["counts"]["review"], report["counts"]["old"]) == (100000, 100000)
assert {e["line"] % 2 for e in report["events"]} == {1}
report = doc(1, "review", "--lines0", data=b"ranges\x009-9,2-7,3-4,7-8,20-21\0")
assert [e["line"] for e in report["events"]] == [2, 3, 4, 5, 6, 7, 8, 9, 20, 21]
assert resource.getrusage(resource.RUSAGE_CHILDREN).ru_utime < 10

print("program: passed")
