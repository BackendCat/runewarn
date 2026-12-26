# Third-party notices

The ranges and tables in this project use the
[Unicode Character Database and emoji data, 18.0.0](https://www.unicode.org/Public/18.0.0/).
See the [Unicode License v3](tools/licenses/unicode.txt).
The inputs and their SHA-256 sums are in [tools/unicode.sha256](tools/unicode.sha256).

The binary links the library of
[Rattle at 3237c14](https://github.com/anthropics/rattle/tree/3237c1496bb7566637d2bacf51c67d8c984d4e56).
Its license, notices and the license texts for third-party code are in
`LICENSES-OF-OTHERS.txt` in the release archive. [tools/licenses.sh](tools/licenses.sh)
collects them from the same source tree used for the build. It includes texts
from the whole library and from bumpalo, crossbeam, fdlibm, flume and rustix.

The tests download UTF-8 cases from Go, examples from the Trojan Source
research repository and the OASIS SARIF schema. These files stay outside
the release archive. See [tests/judge.py](tests/judge.py) and [tests/run.sh](tests/run.sh).
