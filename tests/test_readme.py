"""Do what the README says: save each example under its name, run it and compare what it prints."""

import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTED_MODEL = ROOT / "tests" / "readme_model.py"  # stands in for the real model, where an example calls one
RUN_IN_ORDER = "import runpy, sys; [runpy.run_path(path, run_name='__main__') for path in sys.argv[1:]]"
CREDENTIAL = re.compile(r"(?:API_KEY|AUTH_TOKEN|ACCESS_TOKEN|BASE_URL)$")
EXAMPLE = re.compile(
    r"`([\w.-]+\.py)`[^\n]*\n\n```python\n(.*?)^```\n\n[^\n]*\n\n```bash\n([^\n]+)\n```\n\n[^\n]*\n\n```text\n(.*?)^```$",
    re.MULTILINE | re.DOTALL,
)


@pytest.mark.parametrize("readme", ["README.md", "README.ko.md"])
def test_the_examples_print_what_is_written_below_them(readme: str, tmp_path: Path) -> None:
    page = ROOT / readme
    text = page.read_text(encoding="utf-8") if page.is_file() else ""
    if "```python" not in text:
        pytest.skip("no example is written yet")
    examples = EXAMPLE.findall(text)
    assert len(examples) == text.count("```python"), "an example lacks its file name, its command or what it prints"
    environment = {name: value for name, value in os.environ.items() if not CREDENTIAL.search(name)}
    environment["PATH"] = os.pathsep.join([str(Path(sys.executable).parent), os.defpath])  # no command of a real model
    environment["PYTHONPATH"] = str(ROOT / "src")
    for name, code, command, printed in examples:
        assert command == f".venv/bin/python {name}"
        (tmp_path / name).write_text(code, encoding="utf-8")
        scripts = [str(SCRIPTED_MODEL)] * SCRIPTED_MODEL.is_file() + [name]
        done = subprocess.run(
            [sys.executable, "-c", RUN_IN_ORDER, *scripts],
            cwd=tmp_path,
            env=environment,
            capture_output=True,
            text=True,
            check=False,
        )
        assert done.returncode == 0, done.stderr
        assert done.stdout.strip() == printed.strip()
        assert printed.strip(), "an example that prints nothing shows nothing"
