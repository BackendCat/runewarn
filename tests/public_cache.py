"""Tampered cache entries fail even under optimized Python."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class Cache(unittest.TestCase):
    def test_changed_inputs(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            name = (root / "tools/unicode.sha256").read_text().split()[1]
            (folder / name).write_bytes(b"changed")
            (folder / "DerivedCoreProperties.txt").touch()
            (folder / "PropList.txt").touch()
            (folder / "utf8_test.go").write_bytes(b"changed")
            for script, args in [("tools/tables.py", [folder]),
                                 ("tests/judge.py", [folder, "unused", folder, "unused"]),
                                 ("tests/sarif.py", ["unused", folder, folder / name])]:
                with self.subTest(script=script):
                    call = subprocess.run([sys.executable, "-IBO", root / script, *args],
                                          capture_output=True, timeout=20)
                    self.assertNotEqual(call.returncode, 0)
                    self.assertIn(b"wrong SHA-256", call.stderr)


if __name__ == "__main__":
    unittest.main()
