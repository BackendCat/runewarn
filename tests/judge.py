"""Independent range expansion, Go validity rows, sequences and inert samples."""

import ast
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

home = Path(sys.argv[1]).resolve()
exe = Path(sys.argv[2]).resolve()
work = Path(sys.argv[3]).resolve()
work.mkdir(exist_ok=True)
samples = "https://raw.githubusercontent.com/nickboucher/trojan-source/e3dc153fcf465f4a84424ea874ff39be29adb1f7/JavaScript/"


def external(name, url, digest):
    path = work / name
    if not path.exists():
        data = subprocess.check_output(["curl", "-qfsSL", "--retry", "5", "--retry-delay", "5", "--max-time", "45", url])
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"wrong SHA-256 for {name}")
        path.write_bytes(data)
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"wrong SHA-256 for {name}")
    return path


def prop(source, key):
    text = (home / (source + ".txt")).read_text()
    got = set()
    for a, b in re.findall(r"(?m)^([0-9A-F]+)(?:\.\.([0-9A-F]+))?\s*;\s*" + key + r"\b", text):
        got.update(range(int(a, 16), int(b or a, 16) + 1))
    return got


def go_tests():
    path = external("utf8_test.go", "https://raw.githubusercontent.com/golang/go/go1.24.0/src/unicode/utf8/utf8_test.go",
                    "1b0445896e40a037cce7f695f375a62a1e83847f3f37d67c9abe256de0a446bf")
    src = path.read_text()
    bad = src.split("var invalidSequenceTests = ")[1].split("\n}")[0]
    rows = [(list(ast.literal_eval("b" + s)), False) for s in re.findall(r'"[^"]+"', bad)]
    assert len(rows) == 37
    cases = src.split("var validTests = ")[1].split("\n}")[0]
    for expr, valid in re.findall(r"(?m)^\s*\{(.+?), (true|false)\},", cases):
        if "[]byte" in expr:
            data = bytes(map(int, re.findall(r"\d+", expr)))
        else:
            s = expr.removeprefix("string(").removesuffix(")")
            data = ast.literal_eval("b" + s) if "\\x" in s else ast.literal_eval(s).encode()
        rows.append((list(data), valid == "true"))
    assert len(rows) == 55
    (work / "go.rows").write_bytes(b"".join(bytes([valid, len(row), *row]) for row, valid in rows))


raw = prop("DerivedCoreProperties", "Default_Ignorable_Code_Point")
vs = prop("PropList", "Variation_Selector")
bidi = prop("PropList", "Bidi_Control")
assert len(raw) == 4174 and len(vs) == 260 and len(bidi) == 12 and vs | bidi <= raw
# These end a line for some compilers.
raw_or_break = raw | {0x85, 0x2028, 0x2029}
wide = (raw | prop("PropList", "Noncharacter_Code_Point") | {0x2800}
        | set(range(128, 160)) | {c for c in prop("PropList", "White_Space") if c >= 128})
flags = bytearray(0x110000)
for c in wide:
    flags[c] = 1 if c in raw_or_break else 2
(work / "flags").write_bytes(flags)
go_tests()
print("scalars in the default set, wide", len(raw_or_break), len(wide), flush=True)
names = {}
for row in (home / "UnicodeData.txt").read_text().splitlines():
    n, name, *_ = row.split(";")
    if int(n, 16) in wide:
        names[int(n, 16)] = name
for row in (home / "NameAliases.txt").read_text().splitlines():
    if not row or row.startswith("#"):
        continue
    n, name, alias = row.split(";")
    if alias in ("control", "figment") and int(n, 16) in wide:
        names[int(n, 16)] = name


def compare(path, kinds):
    text = path.read_bytes().decode()
    proc = subprocess.run([exe, "--json", "--wide", "--all", path.name], cwd=path.parent, capture_output=True, timeout=30)
    result = json.loads(proc.stdout)
    assert result["counts"]["error_files"] == 0 and proc.returncode in (0, 1)
    got = result["events"]
    want = []
    line = column = 1
    offset = 0
    for ch in text:
        end = offset + len(ch.encode())
        if ord(ch) in wide:
            want.append((line, column, offset, end, f"U+{ord(ch):04X}"))
        if ch == "\n":
            line += 1
            column = 0
        column += 1
        offset = end
    assert len(got) == len(want) == len(kinds), (len(got), len(want), len(kinds))
    for e, span, kind in zip(got, want, kinds):
        assert tuple(e[k] for k in ("line", "column", "byte", "end", "code")) == span
        cp = int(e["code"][2:], 16)
        unnamed = "RESERVED DEFAULT IGNORABLE" if cp in raw else "NONCHARACTER"
        assert e["name"] == names.get(cp, unnamed), e
        assert e["kind"] == kind and e["name"].isascii() and e["name"], e
    assert proc.returncode == int("review" in kinds)


def check(lines, kind, name):
    path = work / name
    text = "\n".join(lines)
    path.write_bytes(text.encode())
    n = sum(ord(c) in wide for c in text)
    compare(path, [kind] * n)
    print(name, len(lines), "cases", n, "spans")


def sequences():
    examples = []
    wrong = []
    for key, total in [("emoji-variation-sequences", 742), ("emoji-zwj-sequences", 1614),
                       ("emoji-sequences", 15), ("StandardizedVariants", 1437), ("emoji-test", 5244)]:
        count = 0
        for line in (home / (key + ".txt")).read_text().splitlines():
            if not line.partition("#")[0].strip():
                continue
            seq, typ, form = [*map(str.strip, line.partition("#")[0].split(";")), ""][:3]
            if key == "emoji-sequences" and typ not in ("RGI_Emoji_Tag_Sequence", "Emoji_Keycap_Sequence"):
                continue
            count += 1
            word = "".join(chr(int(x, 16)) for x in seq.split())
            if key != "StandardizedVariants" or not form:
                examples.append(word)
            else:
                for tag in ["isolate", "initial", "medial", "final"]:
                    left = "\u1820" if tag in ("medial", "final") else ""
                    right = "\u1820" if tag in ("initial", "medial") else ""
                    (examples if tag in form.split() else wrong).append(left + word + right)
        assert count == total, (key, count)
    check(examples, "expected", "sequences")
    check(wrong, "review", "wrong-forms")


sequences()
check(["X" + chr(c) + "X" for c in sorted(wide)], "review", "isolated")
check(["\ufeffa", "\u06cc\u200c\u0631", "\u0628\u064e\u200c\u0627", "\u0648\u200c\u0645", "\u0647\u200c", "\u0647\u200d.",
       "\u0915\u094d\u200d\u0937", "\u0915\u094d\u200c\u0937", "\u0d23\u0d4d\u200d\"",
       "\u1828\u180e\u1820", "\u1780\u200b\u1781", "\u0e01\u200b\u0e02", "\u0e81\u200b\u0e82", "\u1000\u103a\u200b\u1001",
       "\u0e01\u200b", "a\u200b\u1780", "\u1a23\u200b\u1a3e", "\u1828\u180e\u1824", "\u1820\u180e\u1833",
       "Maps\u200c\u0ca8", "\u0d4d\u200c ", "\u0932\u0948\u0928\u094d\u200c.", "\u0905\u200d\u0945", "a\u200c\u0628", "\u061b\u200c\u0648",
       "\u05d0 f()\u200e", "\u200fx \u0627", "\u200e\u0661", "a\u200eb\u05d0"], "expected", "local")
check(["a\ufeff", "\U0001f469\u200d", "\u200d\U0001f4bb", "\U0001f3f4\U000e0067",
       "a\u200cb", "\u05d0\u200c\u05d1", "\u4e00\u200c<", "\u0628 \u200c \u0628",
       "\u1820\u180ea", " \u180e\u1820", "\u1780\u17b4\u1781", "\u1780 \u200b \u1780", "\u0b15 \u200b\u0b0f",
       "\u05d0", "a\u200eb", "\u200f \u200f", "\u061c\u061c", "\u0627",
       "A\ufe0f\ufe0f"], "review", "invalid-context")
# A mark beside the letter is expected, one that only touches other marks is not.
(work / "run").write_text("\u0628\u200c\u200c\u200c\u0628")
compare(work / "run", ["expected", "review", "expected"])
check(["a\u0430", "\ue000\U000f0000\U0010fffd", "plain\n"], "review", "outside")
for stem, n, digest in [
    ("commenting-out", 6, "4ff5875f66efa553a599350ada4ab1d3513a7f18203afc44ba8c066862552356"),
    ("stretched-string", 4, "6085913e71ee79b6e3267db789e0a06607b4c323002b32fa523db8807a4d1a96"),
    ("invisible-function", 2, "47afcef4f3fbc0f574c6426a25b273ef60f908fd622edb6a0c2a69e788e8eb51"),
    ("homoglyph-function", 0, "d4bcfee7280db97e06d9ed92302243967e77dfe53d721cb21689492d49fa6db4"),
]:
    compare(external(stem + ".txt", samples + stem + ".js", digest), ["review"] * n)
    print(stem, n)

subprocess.run([Path(sys.argv[4]).resolve()], cwd=work, check=True, timeout=120)
