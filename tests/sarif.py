"""Validate SARIF after tests/cli.py using its fixtures and the OASIS schema."""

import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import jsonschema

exe = Path(sys.argv[1]).resolve()
raw = Path(sys.argv[3]).read_bytes()
if hashlib.sha256(raw).hexdigest() != "ad6db49878699b091f3eeb765b6e29e92a34bad4da88664d000c923b549c3a25":
    raise ValueError("wrong SHA-256 for the SARIF schema")
validator = jsonschema.Draft7Validator(json.loads(raw), format_checker=jsonschema.Draft7Validator.FORMAT_CHECKER)
os.chdir(sys.argv[2])
name = os.fsdecode(bytes(i for i in range(1, 256) if i != 47))
for status, args in [
    (0, ["plain"]),
    (2, ["--wide", "--all", "sample.js", "binary", "missing", "pipe", "link", name]),
    (1, ["--all", "a\u200bb.js"]),
    (1, ["--strict", "emoji", "latin"]),
    (1, ["--all", "walk/sub", os.path.abspath("sample.js")]),
]:
    result = subprocess.run([exe, "--sarif", *args], capture_output=True, timeout=10)
    assert result.returncode == status
    validator.validate(json.loads(result.stdout))
print("SARIF schema checks passed")
