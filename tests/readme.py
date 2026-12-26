"""Run the example and the install instructions using a local stand-in for the download."""

import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

exe = Path(sys.argv[1]).resolve()
root = Path(sys.argv[2]).resolve()
root.mkdir()
text = Path("README.md").read_text(encoding="ascii")
example, install = re.findall(r"```sh\n(.*?)```", text, re.S)
answer, = re.findall(r"```text\n(.*?)```", text, re.S)
version = subprocess.check_output([exe, "--version"], text=True).strip().split()[1]
name = f"runewarn-{version}-linux-x86_64"
assert f"uses: BackendCat/runewarn@v{version}" in text
assert f"rev: v{version}" in text
assert "on: pull_request_target" in text and "actions/checkout" not in text

env = dict(HOME=str(root), PATH=f"{root}:{os.environ['PATH']}")
# The pin is committed after the first build. The tag job checks it separately.
archive = Path(".scratch/release") / (name + ".tar.gz")
shutil.copyfile(archive, root / "archive")
shutil.copyfile(str(archive) + ".sha256", root / "pin")
curl = root / "curl"
curl.write_text(f"""#!/bin/bash
set -eu
case "$*" in
  '-fsSLO https://github.com/BackendCat/runewarn/releases/download/v{version}/{archive.name}') cp archive {archive.name} ;;
  '-fsSL https://raw.githubusercontent.com/BackendCat/runewarn/v{version}/scripts/release.sha256 -o release.sha256') cp pin release.sha256 ;;
  *) exit 2 ;;
esac
""")
curl.chmod(0o755)
subprocess.run(["bash", "-eu", "-c", install], env=env, cwd=root, check=True, timeout=15)
installed = root / ".local/bin"
assert (installed / "runewarn").read_bytes() == exe.read_bytes()
assert (installed / "runewarn-git").read_bytes() == Path("scripts/runewarn-git").read_bytes()
env["PATH"] = str(installed) + ":" + env["PATH"]
output = subprocess.check_output(["bash", "-eu", "-c", example], env=env, cwd=root, timeout=15, text=True)
assert output == answer, output
assert (root / "login.js").read_bytes() == 'const user = "ad\u200bmin";\n'.encode()
p = subprocess.run(["runewarn"], env=env, capture_output=True, timeout=10)
assert p.returncode == 2 and p.stderr.decode().strip() == "runewarn: no path given, see --help"
assert p.stderr.decode().strip() in text
print("README installation and example passed")
