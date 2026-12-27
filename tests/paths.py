"""A matching directory on CDPATH must not change the source of a release."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

with tempfile.TemporaryDirectory() as parent:
    work = Path(parent)
    other = work / "other"
    for name in ("tools/licenses.sh", "tools/release.sh", "tests/run.sh"):
        (other / name).parent.mkdir(parents=True, exist_ok=True)
        (work / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(Path(__file__).resolve().parents[1] / name, work / name)
        # No arguments or cache. Stop at the first missing input, before any build.
        def probe(path):
            p = subprocess.run(["bash", name], cwd=work, capture_output=True, timeout=5,
                               env=dict(os.environ, CDPATH=path))
            assert p.returncode != 0
            return p.stdout, p.stderr
        assert probe("") == probe(str(other)), name
