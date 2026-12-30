"""Fact extraction."""

import re

from authors.common import day, instant, op, when
from authors.fakes import FakeModel

OPS = {}


def extraction_answer(facts):
    """The model's answer to a fact extraction request."""
    return {"facts": facts}


def tag_of(text):
    found = re.search(r"\btag\w+", text)
    return found.group(0) if found else None


def features(text, words):
    return {name: bool(re.search(pattern, text, re.IGNORECASE | re.DOTALL)) for name, pattern in words.items()}


@op(OPS, "tempr.extraction.FactExtractor.extract_facts")
async def extract_facts(a):
    from hindsight_api.engine.retain import fact_extraction
    from hindsight_api.engine.retain.types import RetainContent

    model = FakeModel({"memory_extract_facts": extraction_answer(a["answer"])})
    content = RetainContent(
        content=a["transcript"] * a.get("repeat", 1), context=a.get("context", ""), event_date=when(a["mentioned_at"])
    )
    facts, _ = await fact_extraction.extract_facts_from_contents([content], model, "agent", False)
    shown = {
        "calls": len(model.calls),
        "tags": [tag_of(f.fact_text) for f in facts],
        "networks": [f.fact_type for f in facts],
        "occurred": [[day(f.occurred_start), day(f.occurred_end)] for f in facts],
        "times": [[instant(f.occurred_start), instant(f.occurred_end)] for f in facts],
        "contains": [[w for w in a.get("words", []) if w in f.fact_text] for f in facts],
        "entities": [
            [{"name": getattr(e, "text", e), "type": getattr(e, "type", None)} for e in f.entities] for f in facts
        ],
        "entity_names": [[getattr(e, "text", e) for e in f.entities] for f in facts],
        "prompt": features(model.prompt("memory_extract_facts"), a.get("prompt_words", {})),
    }
    return {k: shown[k] for k in a["show"]}
