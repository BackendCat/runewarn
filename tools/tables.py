"""Fetch external Unicode 18 inputs explicitly, or compile pinned inputs offline."""

import hashlib
import itertools
import struct
import subprocess
import sys
from pathlib import Path

ROOT = "https://www.unicode.org/Public/18.0.0/"
FORMS = {"any": 0, "isolate": 1, "initial": 2, "medial": 3, "final": 4}
SOURCES = {
    "emoji-variation-sequences": "ucd/emoji/",
    "emoji-zwj-sequences": "emoji/",
    "emoji-sequences": "emoji/",
    "emoji-test": "emoji/",
    "DerivedJoiningType": "ucd/extracted/",
}


def inputs(home, fetch):
    files = {}
    manifest = Path(__file__).with_name("unicode.sha256")
    for line in manifest.read_text().splitlines():
        digest, name = line.split()
        path = home / name
        if fetch and not path.exists():
            url = ROOT + SOURCES.get(path.stem, "ucd/") + name
            raw = subprocess.check_output(["curl", "-qfsSL", "--max-time", "60", url])
        else:
            raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise SystemExit("wrong SHA-256 for " + name)
        if fetch and not path.exists():
            path.write_bytes(raw)
        files[path.stem] = raw.decode()
    return files


def rows(text):
    for line in text.splitlines():
        row = line.partition("#")[0].strip()
        if row:
            yield [part.strip() for part in row.split(";")]


def ranges(text):
    for bounds, value, *_ in rows(text):
        lo, *hi = bounds.split("..")
        yield range(int(lo, 16), int(hi[0] if hi else lo, 16) + 1), value


def make_tables(files, out):
    raw = {c for group, key in ranges(files["DerivedCoreProperties"])
           if key == "Default_Ignorable_Code_Point" for c in group}
    spaces = {c for group, key in ranges(files["PropList"])
              if key == "White_Space" for c in group if c >= 128}
    names = {}
    marks = bytearray(0x110000)
    bidi = bytearray(len(marks))
    bidi[10] = 10
    for code, name, category, combining, direction, *_ in rows(files["UnicodeData"]):
        c = int(code, 16)
        if c in raw or c in spaces or c == 0x2800:
            names[c] = name
        # U+200F and U+061C have such a direction themselves, and must not vouch for each other.
        if direction in ("R", "AL", "AN") and c not in raw:
            bidi[c] = ord("R")
        if category.startswith("L"):
            marks[c] = ord("L")
        if category == "Mn" and c not in raw:
            marks[c] = ord("M" if combining == "0" else "N")
        if combining == "9":
            marks[c] = ord("V")
    for code, name, kind in rows(files["NameAliases"]):
        c = int(code, 16)
        if 128 <= c < 160 and kind in ("control", "figment"):
            names[c] = name
    for group, key in ranges(files["IndicSyllabicCategory"]):
        if key == "Vowel_Dependent":
            for c in group:
                marks[c] = ord("D")

    scripts = bytearray(len(marks))
    values = {"Common": 0, "Inherited": 0, "Unknown": 0}
    for group, name in ranges(files["Scripts"]):
        value = values.setdefault(name, len(values))
        scripts[group.start:group.stop] = bytes([value]) * len(group)
    joining = bytearray(len(marks))
    for group, key in ranges(files["DerivedJoiningType"]):
        joining[group.start:group.stop] = key.encode() * len(group)
    runs = bytearray()
    for value, group in itertools.groupby(marks + scripts + joining + bidi):
        runs.extend(struct.pack("<IB", sum(1 for _ in group), value))
    for name in names.values():
        if not name.isascii() or not name.isprintable() or any(ch in name for ch in ('"', chr(92), '%')):
            raise ValueError("unsafe character name")
    labels = "".join(f"{c} {name}\n" for c, name in sorted(names.items()))
    sequences = bytearray()
    seen = set()
    # emoji-test also has the spellings without U+FE0F that keyboards and older data give.
    for source in ("StandardizedVariants", "emoji-variation-sequences",
                   "emoji-zwj-sequences", "emoji-sequences", "emoji-test"):
        for codes, kind, *more in rows(files[source]):
            shape = more[0] if more else ""
            if source == "emoji-sequences" and kind not in (
                    "RGI_Emoji_Tag_Sequence", "Emoji_Keycap_Sequence"):
                continue
            word = "".join(chr(int(n, 16)) for n in codes.split())
            forms = shape.split() if source == "StandardizedVariants" and shape else ["any"]
            for i, ch in enumerate(word):
                if ord(ch) in raw:
                    back = len(word[:i].encode())
                    for form in forms:
                        if (word, i, form) in seen:
                            continue
                        seen.add((word, i, form))
                        raw_word = word.encode()
                        sequences.extend(struct.pack("<IIBBB", ord(ch), ord(word[i-1]), back,
                                                     FORMS[form], len(raw_word)))
                        sequences.extend(raw_word)

    with out.open("w", encoding="ascii") as stream:
        print("// Unicode 18.0. Generated by tools/tables.py from tools/unicode.sha256.", file=stream)
        print('pub const NAMES: &str = "' + labels + '";', file=stream)
        # Keep byte literals small enough for proof generation.
        for name, packed in [("runs", runs), ("rows", sequences)]:
            print(f"pub fn {name}() -> Vec<u8> {{", file=stream)
            print(f"    let mut bytes = Vec::with_capacity({len(packed)});", file=stream)
            for i in range(0, len(packed), 16384):
                escaped = "".join(f"\\x{b:02x}" for b in packed[i:i+16384])
                print(f'    bytes.extend_from_slice(b"{escaped}");', file=stream)
            print("    bytes\n}", file=stream)


if __name__ == "__main__":
    home = Path(sys.argv[1])
    fetch = len(sys.argv) == 2
    if fetch:
        home.mkdir(parents=True, exist_ok=True)
    files = inputs(home, fetch)
    if not fetch:
        make_tables(files, Path(sys.argv[2]))
