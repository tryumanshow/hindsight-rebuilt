"""Where the `claude` command is not installed, its stand-in answers: the check of what it sends runs everywhere."""

import os
import shutil
from pathlib import Path

if shutil.which("claude") is None:
    os.environ["PATH"] = os.pathsep.join([os.environ.get("PATH", os.defpath), str(Path(__file__).parent / "stand_in")])
