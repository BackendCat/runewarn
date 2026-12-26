"""Fetch external Unicode 18 inputs explicitly, or compile pinned inputs offline."""

import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = "https://www.unicode.org/Public/18.0.0/"
FORMS = {"any": 0, "isolate": 1, "initial": 2, "medial": 3, "final": 4}
SOURCES = {
    "emoji-variation-sequences": "ucd/emoji/",
    "emoji-zwj-sequences": "emoji/",
    "emoji-sequences": "emoji/",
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
    for code, name, category, combining, *_ in rows(files["UnicodeData"]):
        c = int(code, 16)
        if c in raw or c in spaces or c == 0x2800:
            names[c] = name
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
    (out / "props").write_bytes(marks + scripts + joining)
    (out / "names").write_text("".join(f"{c}\t{name}\n" for c, name in sorted(names.items())))
    with (out / "sequences").open("w") as stream:
        for source in ("StandardizedVariants", "emoji-variation-sequences",
                       "emoji-zwj-sequences", "emoji-sequences"):
            for codes, kind, shape, *_ in rows(files[source]):
                if source == "emoji-sequences" and kind not in (
                        "RGI_Emoji_Tag_Sequence", "Emoji_Keycap_Sequence"):
                    continue
                word = "".join(chr(int(n, 16)) for n in codes.split())
                forms = shape.split() if source == "StandardizedVariants" and shape else ["any"]
                for i, ch in enumerate(word):
                    if ord(ch) in raw:
                        back = len(word[:i].encode())
                        for form in forms:
                            print(ord(ch), ord(word[i-1]), back, FORMS[form], word,
                                  sep="\t", file=stream)


if __name__ == "__main__":
    home = Path(sys.argv[1])
    fetch = len(sys.argv) == 2
    if fetch:
        home.mkdir(parents=True, exist_ok=True)
    files = inputs(home, fetch)
    if not fetch:
        make_tables(files, Path(sys.argv[2]))
