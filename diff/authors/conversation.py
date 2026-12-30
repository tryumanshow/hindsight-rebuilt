"""One conversation from the first session to the answers."""

import hashlib
import math
import re
from unittest import mock

from authors.common import DIM, op, when
from authors.engine import World, new_bank
from authors.extraction import extraction_answer, tag_of
from authors.fakes import FakeModel
from authors.memory import bank_facts

OPS = {}


def written_facts(text, names):
    """The facts of a transcript: every line that carries a tag."""
    return [
        {
            "what": said,
            "when": "N/A",
            "where": "N/A",
            "who": "N/A",
            "why": "N/A",
            "fact_type": "opinion" if "I believe" in said else "world",
            "fact_kind": "conversation",
            "entities": [{"text": n, "entity_type": "PERSON"} for n in names if re.search(rf"\b{n}\b", said)],
        }
        for said in re.findall(r"^\w+: (tag\d+ .+)$", text, re.MULTILINE)
    ]


def told_in_short(text):
    """What a model says about an entity: a sentence for each of the first five facts it reads."""
    return [f"known from {t}" for t in list(dict.fromkeys(re.findall(r"\btag\d+", text)))[:5]]


def word_vector(text):
    """A direction for each word, so that texts with the same words are near each other."""
    vector = [0.0] * DIM
    for word in re.findall(r"[a-z]+", text.lower()):
        vector[int(hashlib.md5(word.encode()).hexdigest(), 16) % DIM] += 1.0
    size = math.sqrt(sum(x * x for x in vector)) or 1.0
    return [x / size for x in vector]


def shared_words(query, text):
    return float(len(set(re.findall(r"[a-z]+", query.lower())) & set(re.findall(r"[a-z]+", text.lower()))))


class ReadingModel(FakeModel):
    """Answers from what it is shown, as a real model does, and keeps the requests."""

    def __init__(self, names, events):
        super().__init__({}, events)
        self.names = names

    async def call(self, messages, response_format=None, scope="", skip_validation=False, **options):
        text = "\n".join(m["content"] for m in messages)
        self.answers = {
            "memory_extract_facts": lambda: extraction_answer(written_facts(text, self.names)),
            "memory_extract_observation": lambda: {"observations": [{"observation": s} for s in told_in_short(text)]},
            "memory_evaluate_opinion": lambda: {"action": "update", "reasoning": "agrees", "new_confidence": 0.75},
            "memory_think": lambda: " ".join(told_in_short(text)),
            "memory_extract_opinion": lambda: {"opinions": []},
        }
        self.answers = {scope: self.answers[scope]()}
        return await super().call(messages, response_format, scope, skip_validation, **options)


@op(OPS, "whole.conversation")
async def whole_conversation(a):
    world, bank = await World.get(), new_bank()
    await world.engine.get_bank_profile(bank)
    world.engine._llm_config = model = ReadingModel(a["names"], world.embeddings.events)
    with (
        mock.patch.object(world.embeddings, "find", word_vector),
        mock.patch.object(world.cross_encoder, "predict", lambda pairs: [shared_words(q, t) for q, t in pairs]),
    ):
        for session in a["sessions"]:
            await world.engine.retain_async(
                bank, session["transcript"], context="", event_date=when(session["mentioned_at"])
            )
            await world.tasks.run()
        answers = [(await world.engine.reflect_async(bank, q)).text for q in a["asked"]]
        await world.tasks.run()
    rows, _, _ = await bank_facts(world, bank)
    return {
        "facts": sorted(tag_of(r["text"]) for r in rows if r["fact_type"] != "observation"),
        "answered": [bool(t) for t in answers],
        "work": {
            "model_calls": len(model.calls),
            "characters_read": sum(len(m["content"]) for c in model.calls for m in c["messages"]),
        },
    }
