"""Runs the cases in /cases through the official code and writes /out/<same file name>.

Only the language model, the embedder, the cross-encoder, the tokenizer and the task queue are fakes. The database is a
real PostgreSQL inside the container. Every value that is written comes from an official function.
"""

import asyncio
import json
import logging
import sys
import types
from pathlib import Path

from authors import benchmark, conversation, extraction, graph, memory, observations, opinions, profiles, search

ROOT = Path("/work/official")
sys.path[:0] = [str(ROOT / "hindsight-api"), str(ROOT / "hindsight-dev")]
logger = logging.getLogger(__name__)
GROUPS = (benchmark, conversation, extraction, graph, memory, observations, opinions, profiles, search)
OPS = {name: run for group in GROUPS for name, run in group.OPS.items()}


async def main():
    sys.modules.setdefault("pg0", types.SimpleNamespace(Pg0=None))  # a server binary the runner replaces with its own
    failed = 0
    for path in sorted(Path("/cases").glob("*.json")):
        case = json.loads(path.read_text())["input"]
        try:
            out = await asyncio.wait_for(OPS[case["call"]](case["args"]), 120)
            (Path("/out") / path.name).write_text(json.dumps(out, ensure_ascii=False, sort_keys=True))
        except Exception:  # one broken case must not hide the others
            failed += 1
            logger.exception("case %s failed", path.stem)
    print(f"{failed} failed", file=sys.stderr)


asyncio.run(main())
