"""One valid call of every public function, from which the test of the arguments makes wrong ones.

With the `models` extra it uses the real local models, without it stand-ins. The calls on PostgreSQL need
`HINDSIGHT_TEST_DSN` and are named as skipped without it.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))  # the check of the arguments loads this file from elsewhere

from example_calls import adapters, answers, authors, package, rules, stores, tempr
from example_calls.outside import install_commands, install_model_libraries
from example_calls.parts import Examples

GROUPS = (package, rules, tempr, answers, stores, adapters, authors)
EXAMPLES: Examples = {name: example for group in GROUPS for name, example in group.EXAMPLES.items()}
ACCEPTS = {
    "hindsight_memory.ranking.fusion.fuse_rankings.rankings": "it fuses lists of any hashable keys",
}
install_commands()
install_model_libraries()
