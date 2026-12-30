"""Retain, recall and reflect through the public API of the installed wheel."""

import subprocess
import sys
from pathlib import Path

if __name__ == "__main__":
    command = [sys.executable, str(Path(__file__).with_name("install.py")), "--smoke"]
    raise SystemExit(subprocess.run(command, check=False).returncode)
