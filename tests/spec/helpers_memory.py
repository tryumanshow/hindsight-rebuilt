"""Builders shared by the memory specs. Product imports stay inside the functions."""

import hashlib
from datetime import UTC, datetime, timedelta

import numpy as np

NOW = datetime(2024, 7, 1, 12, tzinfo=UTC)
JUNE_8 = datetime(2024, 6, 8, tzinfo=UTC)
BANK = "ava"


class TopicEmbedder:
    """One axis per topic word. A text without any topic gets its own near-orthogonal direction."""

    def __init__(self, *topics):
        self.topics = topics
        self.texts = []

    @property
    def dimension(self):
        return len(self.topics) + 64

    def _embed(self, text):
        vector = np.zeros(self.dimension, dtype=np.float32)
        for axis, topic in enumerate(self.topics):
            vector[axis] = float(topic in text.lower())
        if not vector.any():
            seed = int.from_bytes(hashlib.sha256(text.encode()).digest()[:8], "big")
            vector[len(self.topics) :] = np.random.default_rng(seed).normal(size=64)
        return vector / np.linalg.norm(vector)

    def embed_texts(self, texts):
        self.texts.extend(texts)
        return [self._embed(text) for text in texts]


class RecordingReranker:
    """Prefers texts with the favorite word and remembers what it was asked."""

    def __init__(self, favorite):
        self.favorite = favorite
        self.calls = []

    def score_texts(self, query, texts):
        self.calls.append((query, list(texts)))
        return [float(self.favorite in text) for text in texts]


def make_profile(skepticism=3, literalism=3, empathy=3, bias_strength=0.5, background="I work in research."):
    from hindsight_memory.core.profile import BankProfile, Disposition

    disposition = Disposition(
        skepticism=skepticism, literalism=literalism, empathy=empathy, bias_strength=bias_strength
    )
    return BankProfile(name="Ava", disposition=disposition, background=background)


def period(start_hours, end_hours, origin=JUNE_8):
    from hindsight_memory.core.records import DateRange

    return DateRange(start=origin + timedelta(hours=start_hours), end=origin + timedelta(hours=end_hours))


def make_fact(fact_id, text="a memory", embedding=(1.0, 0.0), occurred=None, mentioned_at=NOW, network=None):
    from hindsight_memory.core.records import Fact, Network

    return Fact(
        fact_id=fact_id,
        text=text,
        embedding=np.asarray(embedding, dtype=np.float32),
        network=network or Network.WORLD,
        mentioned_at=mentioned_at,
        occurred=occurred,
        confidence=None,
        context="",
        access_count=0,
        entity_ids=(),
    )


def store_with(facts):
    from hindsight_memory.store.in_process import InProcessMemoryStore

    store = InProcessMemoryStore()
    store.save_profile(BANK, make_profile())
    if facts:
        store.add_facts(BANK, facts, [], [])
    return store


def world_scope(bank_id=BANK):
    from hindsight_memory.core.records import Network
    from hindsight_memory.store.contract import SearchScope

    return SearchScope(bank_id=bank_id, network=Network.WORLD, period=None)


def extracted(what, fact_type="world", names=(), day=None, causes=(), who="the people named above"):
    from hindsight_memory.core.records import EntityType
    from hindsight_memory.prompting.schemas import ExtractedCause, ExtractedEntity, ExtractedFact

    return ExtractedFact(
        what=what,
        when="Saturday, June 8, 2024",
        where="Mountain View",
        who=who,
        why="it matters to them",
        fact_type=fact_type,
        fact_kind="event" if day else "conversation",
        occurred_start=day.isoformat() if day else None,
        occurred_end=(day + timedelta(hours=2)).isoformat() if day else None,
        mentioned_at=None,
        entities=[ExtractedEntity(text=name, entity_type=EntityType.PERSON) for name in names],
        causal_relations=[
            ExtractedCause(target_fact_index=index, relation_type=relation, strength=0.4) for index, relation in causes
        ],
    )


def scripted_model(facts=None, opinions=None, assessments=None, observations=(), text="An answer."):
    """Answer by content:

    `facts` by transcript, `opinions` by answer, `assessments` by evidence word.
    """
    from hindsight_memory.prompting import schemas
    from hindsight_memory.testing.fakes import ScriptedLanguageModel

    def pick(table, prompt, default):
        asked = prompt.system + "\n" + prompt.user
        return next((value for key, value in (table or {}).items() if key in asked), default)

    def assess(prompt):
        verdict, revised = pick(assessments, prompt, (schemas.Assessment.NEUTRAL, None))
        judged = [schemas.EvidenceAssessment(fact_index=0, assessment=verdict)]
        return schemas.AssessmentResponse(assessments=judged, revised_opinion=revised)

    def form(prompt):
        formed = [
            schemas.FormedOpinion(opinion=opinion, confidence=confidence, reasoning="the facts say so")
            for opinion, confidence in pick(opinions, prompt, ())
        ]
        return schemas.OpinionExtractionResponse(opinions=formed)

    return ScriptedLanguageModel(
        text_answer=text,
        structured_answers={
            schemas.FactExtractionResponse: lambda p: schemas.FactExtractionResponse(facts=pick(facts, p, [])),
            schemas.OpinionExtractionResponse: form,
            schemas.AssessmentResponse: assess,
            schemas.ObservationExtractionResponse: schemas.ObservationExtractionResponse(
                observations=[schemas.ObservationStatement(observation=each) for each in observations]
            ),
        },
    )


def make_tools(embedder=None, reranker=None):
    from hindsight_memory.tempr.retrieval import RecallTools
    from hindsight_memory.testing.fakes import OverlapReranker, WordCounter
    from hindsight_memory.timeline.date_ranges import DateRangeParser

    return RecallTools(
        embedder=embedder or TopicEmbedder(),
        reranker=reranker or OverlapReranker(),
        token_counter=WordCounter(),
        date_ranges=DateRangeParser(),
        clock=lambda: NOW,
    )


def make_memory(model, embedder=None, reranker=None, banks=(BANK,)):
    from hindsight_memory.engine.memory import HindsightMemory
    from hindsight_memory.store.in_process import InProcessMemoryStore

    memory = HindsightMemory(InProcessMemoryStore(), model, make_tools(embedder, reranker))
    for bank_id in banks:
        memory.set_profile(bank_id, make_profile())
    return memory


def talk(transcript, mentioned_at=NOW):
    from hindsight_memory.tempr.extraction import Conversation

    return Conversation(transcript=transcript, mentioned_at=mentioned_at, context="a chat")


def only(*networks):
    from hindsight_memory.core.config import Effort
    from hindsight_memory.tempr.retrieval import RecallOptions

    return RecallOptions(effort=Effort.MID, networks=networks, asked_at=None)


def every_fact(memory, bank_id=BANK):
    return memory.store.list_page(bank_id, "", 1000)
