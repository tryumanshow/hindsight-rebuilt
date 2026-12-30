"""Fact extraction."""

from collections.abc import Callable
from datetime import UTC
from typing import Any

from hindsight_memory.official.tempr import extraction as official_extraction
from hindsight_memory.prompting.schemas import FactExtractionResponse
from hindsight_memory.tempr import extraction
from hindsight_memory.tempr.extraction import Conversation
from ours.common import Args, days, features, op, pick, tag_of, when
from ours.fakes import FakeModel, variant

OPS: dict[str, Callable[[Args], Any]] = {}


@op(OPS, "tempr.extraction.FactExtractor.extract_facts")
def run_extract_facts(a: Args) -> Any:
    model = FakeModel(answers={FactExtractionResponse: FactExtractionResponse.model_validate({"facts": a["answer"]})})
    talk = Conversation(a["transcript"] * a.get("repeat", 1), when(a["mentioned_at"]), a.get("context", ""))
    facts = variant(a, extraction.FactExtractor, official_extraction.OfficialFactExtractor)(model).extract_facts(talk)
    return pick(
        a,
        {
            "calls": len(model.calls),
            "tags": [tag_of(f.text) for f in facts],
            "networks": [f.network.value for f in facts],
            "occurred": [days(f.occurred) for f in facts],
            "times": [
                [t.astimezone(UTC).isoformat(timespec="seconds") for t in (f.occurred.start, f.occurred.end)]
                if f.occurred
                else [None, None]
                for f in facts
            ],
            "contains": [[w for w in a.get("words", []) if w in f.text] for f in facts],
            "entities": [[{"name": m.name, "type": m.entity_type.value} for m in f.mentions] for f in facts],
            "entity_names": [[m.name for m in f.mentions] for f in facts],
            "prompt": features(model.prompt_text(), a.get("prompt_words", {})),
        },
    )
