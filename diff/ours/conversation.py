"""One conversation from the first session to the answers."""

import hashlib
import re
from collections.abc import Callable, Sequence
from dataclasses import replace
from typing import Any

import numpy as np

from hindsight_memory.core.config import Settings
from hindsight_memory.core.contracts import Prompt
from hindsight_memory.core.profile import BankProfile
from hindsight_memory.core.records import Embedding, Network
from hindsight_memory.engine import memory as engine
from hindsight_memory.prompting.schemas import (
    Assessment,
    AssessmentResponse,
    EvidenceAssessment,
    FactExtractionResponse,
    ObservationExtractionResponse,
    OpinionExtractionResponse,
)
from hindsight_memory.store.in_process import InProcessMemoryStore
from hindsight_memory.tempr.extraction import Conversation
from ours.common import BANK, DIM, MANY, Args, op, tag_of, when
from ours.fakes import FakeModel, RuleEmbedder, RuleReranker, make_tools
from ours.observations import observed

OPS: dict[str, Callable[[Args], Any]] = {}


def written_facts(text: str, names: Sequence[str]) -> list[Args]:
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


def told_in_short(text: str) -> list[str]:
    """What a model says about an entity: a sentence for each of the first five facts it reads."""
    return [f"known from {t}" for t in list(dict.fromkeys(re.findall(r"\btag\d+", text)))[:5]]


class WordEmbedder(RuleEmbedder):
    """A direction for each word, so that texts with the same words are near each other."""

    def __init__(self) -> None:
        super().__init__([])

    def embed_texts(self, texts: Sequence[str]) -> list[Embedding]:
        vectors = np.zeros((len(texts), DIM), dtype=np.float32)
        for row, text in zip(vectors, texts, strict=True):
            for word in re.findall(r"[a-z]+", text.lower()):
                row[int(hashlib.md5(word.encode(), usedforsecurity=False).hexdigest(), 16) % DIM] += 1.0
            row /= float(np.linalg.norm(row)) or 1.0
        return list(vectors)


class WordReranker(RuleReranker):
    """Counts the words a text shares with the query."""

    def score_texts(self, query: str, texts: Sequence[str]) -> list[float]:
        asked = set(re.findall(r"[a-z]+", query.lower()))
        return [float(len(asked & set(re.findall(r"[a-z]+", t.lower())))) for t in texts]


def judge_all(prompt: Prompt) -> AssessmentResponse:
    """Every fact shown supports the opinion."""
    numbers = re.findall(r"(\d+)\D{0,20}tag\d+", prompt.user)
    return AssessmentResponse(
        assessments=[EvidenceAssessment(fact_index=int(n), assessment=Assessment.REINFORCE) for n in numbers]
    )


@op(OPS, "whole.conversation")
def run_whole_conversation(a: Args) -> Any:
    """The settings are the defaults: this is the code that a paid measurement runs."""
    store = InProcessMemoryStore()
    store.save_profile(BANK, BankProfile("agent"))
    model = FakeModel(
        lambda prompt: " ".join(told_in_short(prompt.user)),
        {
            FactExtractionResponse: lambda p: FactExtractionResponse.model_validate(
                {"facts": written_facts(p.user, a["names"])}
            ),
            ObservationExtractionResponse: lambda p: observed(told_in_short(p.user)),
            AssessmentResponse: judge_all,
            OpinionExtractionResponse: OpinionExtractionResponse(opinions=[]),
        },
    )
    tools = replace(make_tools({})[0], embedder=WordEmbedder(), reranker=WordReranker([]))
    with engine.HindsightMemory(store, model, tools, Settings()) as memory:
        for session in a["sessions"]:
            memory.retain(BANK, Conversation(session["transcript"], when(session["mentioned_at"]), ""))
            memory.wait_for_observations(30)
        answers = [memory.reflect(BANK, q).answer for q in a["asked"]]
        memory.wait_for_observations(30)
    return {
        "facts": sorted(
            tag_of(f.text) or "" for f in store.list_page(BANK, "", MANY) if f.network is not Network.OBSERVATION
        ),
        "answered": [bool(t) for t in answers],
        "work": {
            "model_calls": len(model.calls),
            "characters_read": sum(len(p.system) + len(p.user) for _, p in model.calls),
        },
    }
