"""Build the wheel, install it with the locked dependencies into an empty environment and use it there."""

import argparse
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
IMPORT_CODE = "import hindsight_memory; print(hindsight_memory.__file__)"


def run(*command: str, cwd: Path) -> str:
    """Run one command and return its output. A failure raises."""
    return subprocess.run(command, cwd=cwd, check=True, capture_output=True, text=True).stdout


def main() -> None:
    """Print one EVIDENCE line for the install check, or for the smoke check with ``--smoke``."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--smoke", action="store_true")
    is_smoke = parser.parse_args().smoke
    with tempfile.TemporaryDirectory() as folder:
        work = Path(folder)
        run("uv", "build", "--wheel", "--out-dir", str(work / "dist"), cwd=ROOT)
        wheels = list((work / "dist").glob("*.whl"))
        run("uv", "export", "--locked", "--no-dev", "--no-emit-project", "-o", str(work / "locked.txt"), cwd=ROOT)
        run("uv", "venv", "--python", "3.12", str(work / "env"), cwd=work)
        python = str(work / "env" / "bin" / "python")
        run("uv", "pip", "install", "--python", python, "-r", str(work / "locked.txt"), str(wheels[0]), cwd=work)
        location = run(python, "-c", IMPORT_CODE, cwd=work)
        is_installed = str((work / "env").resolve()) in str(Path(location.strip()).resolve())
        if is_smoke:
            shutil.copy(Path(__file__).with_name("use_memory.py"), work)
            printed = run(python, str(work / "use_memory.py"), cwd=work)
            used = json.loads(printed.splitlines()[-1])  # the lines before it are for people
            used["failures"] += int(not is_installed)
            print("EVIDENCE " + json.dumps(used))
        else:
            print("EVIDENCE " + json.dumps({"built": len(wheels), "installed": int(is_installed)}))


if __name__ == "__main__":
    main()
