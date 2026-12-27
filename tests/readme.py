"""Run the example and the install instructions using a local stand-in for the download."""

import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

import yaml

exe = Path(sys.argv[1]).resolve()
root = Path(sys.argv[2]).resolve()
root.mkdir()
text = Path("README.md").read_text(encoding="ascii")
example, install = re.findall(r"```sh\n(.*?)```", text, re.S)
answer, = re.findall(r"```text\n(.*?)```", text, re.S)
version = subprocess.check_output([exe, "--version"], text=True).strip().split()[1]
name = f"runewarn-{version}-linux-x86_64"
workflow, hook = [yaml.load(block, Loader=yaml.BaseLoader) for block in re.findall(r"```yaml\n(.*?)```", text, re.S)]
assert workflow["on"] == "pull_request"
# The example runs just the review Action, without checking out the change.
actions = [step.get("uses") for job in workflow["jobs"].values() for step in job["steps"]]
assert actions == [f"BackendCat/runewarn@v{version}"]
assert any(repo["repo"] == "https://github.com/BackendCat/runewarn" and repo["rev"] == f"v{version}"
           and any(item["id"] == "runewarn" for item in repo["hooks"]) for repo in hook["repos"])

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
shown, = re.findall(r"```js\n(.*?)```", text, re.S)
for file in ("login.js", "fa.txt"):
    assert (root / file).read_bytes() == Path("examples", file).read_bytes()
source = (root / "login.js").read_text(encoding="utf-8")
assert source.count("\u2028") == 1 and source.replace("\u2028", " ") == shown
# What the page says about JavaScript.
if shutil.which("node"):
    seen = subprocess.check_output(["node", "-e", "const user = 42; function allow(name) { console.log(name) }\n" + source], text=True, timeout=15)
    assert seen == "42\n"
print("README installation and example passed")
