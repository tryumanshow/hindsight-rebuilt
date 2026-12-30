"""Writes the comparison inputs. It knows neither implementation's output: python diff/make_cases.py <directory>."""

import json
import sys
from pathlib import Path

from inputs import extraction, graph, opinions, profiles, retain, search
from inputs.writer import CASES


def main(out):
    """Write every case. The order matters: the groups draw from one series of random numbers."""
    graph.write_entity_resolution()
    graph.write_links()
    graph.write_activation()
    search.write_channels()
    search.write_time_expressions()
    search.write_fusion()
    search.write_recall()
    profiles.write_profiles()
    extraction.write_extraction()
    retain.write_retain()
    opinions.write_opinions()
    opinions.write_reflect()
    for name, body in CASES.items():
        path = out / f"{name}.json"
        assert not path.exists(), name
        path.write_text(json.dumps(body, ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
