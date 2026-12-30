"""Runs the comparison cases through this package: python diff/run_ours.py <cases> <out>.

The outputs have the same shape as those of run_official.py. Only the models are fakes, and they follow the
same rules there.
"""

import json
import logging
import sys
from pathlib import Path

from ours import benchmark, conversation, extraction, graph, memory, observations, opinions, profiles, search

logger = logging.getLogger(__name__)
GROUPS = (benchmark, conversation, extraction, graph, memory, observations, opinions, profiles, search)
OPS = {name: run for group in GROUPS for name, run in group.OPS.items()}


def main(cases: Path, out: Path) -> int:
    failed = 0
    for path in sorted(cases.glob("*.json")):
        case = json.loads(path.read_text())["input"]
        try:
            result = OPS[case["call"]](case["args"])
            (out / path.name).write_text(json.dumps(result, ensure_ascii=False, sort_keys=True))
        except Exception:  # one broken case must not hide the others
            logger.exception("case %s failed", path.stem)
            failed += 1
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), Path(sys.argv[2])))
