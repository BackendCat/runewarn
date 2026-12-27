"""Measure full command startup, EOF, scan and output on warm files."""

from pathlib import Path
import statistics
import subprocess
import sys
import time

exe = Path(sys.argv[1]).resolve()
for name, line in [
    ("ascii", "    let result = count + table[index] * 2;\n"),
    ("mixed", "    let result = count + table[index]; // \u05e9\u05dc\u05d5\u05dd \u03b1\n"),
]:
    path = Path(sys.argv[2]) / name
    path.write_bytes(line.encode() * 1_000_000)
    times = []
    for _ in range(7):
        start = time.perf_counter()
        text = subprocess.check_output([exe, "--strict", name], cwd=path.parent, timeout=15)
        times.append(time.perf_counter() - start)
        assert text.startswith(b"clean: 1 file,")
    print(name, path.stat().st_size, "median", round(statistics.median(times), 3),
          "seconds", [round(t, 3) for t in times])
