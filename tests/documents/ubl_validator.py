# SPDX-FileCopyrightText: 2026 Huismus contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The official SI-UBL 2.0 validation (XSLT 2.0) in a process of its own.

saxonche is a GraalVM program inside a Python module. It ends the whole
process, with exit code 99 and nothing Python can catch, when one of its
objects is freed in another thread than the one that made it. Python's
garbage collector does exactly that: it frees what a test left behind in
whatever thread it happens to run, such as one of the live server's. In a
pytest-xdist worker that was "node down: Not properly terminated", minutes
later and in a test that had nothing to do with it. So no test imports
saxonche: this program does, with one thread and nothing else in it.

One e-invoice per line on stdin, the report on it per line on stdout, both
as JSON text. Run as a script: ubl_validator.py <stylesheet>."""

import json
import subprocess
import sys
from pathlib import Path


class Validator:
    """Starts the program; report() gives the validation's own XML report."""

    def __init__(self, stylesheet: Path):
        self._process = subprocess.Popen(
            [sys.executable, __file__, str(stylesheet)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )

    def report(self, content: str) -> str:
        self._process.stdin.write(json.dumps(content) + "\n")
        self._process.stdin.flush()
        line = self._process.stdout.readline()
        if not line:
            raise RuntimeError(f"ubl_validator.py stopped, exit code {self._process.wait()}")
        return json.loads(line)

    def close(self) -> None:
        # Closes stdin, which ends the program's loop, and waits for it.
        self._process.communicate()


def main(stylesheet: str) -> None:
    import saxonche

    processor = saxonche.PySaxonProcessor(license=False)
    executable = processor.new_xslt30_processor().compile_stylesheet(stylesheet_file=stylesheet)
    for line in sys.stdin:
        node = processor.parse_xml(xml_text=json.loads(line))
        print(json.dumps(executable.transform_to_string(xdm_node=node)), flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
