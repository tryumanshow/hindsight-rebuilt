"""Calls of what retains and recalls."""

import hindsight_memory as hm
from example_calls.parts import (
    CAUSAL,
    MENTION,
    NOW,
    PERIOD,
    PROFILE,
    Examples,
    ann,
    fact,
    filled,
    model,
    narrative,
    options,
    recorder,
    tools,
    writer,
)
from hindsight_memory.core.config import SummarySettings
from hindsight_memory.core.records import CausalRelation, Network, RankedFact
from hindsight_memory.prompting.schemas import ExtractedEntity
from hindsight_memory.store.contract import ProfileRevision, StaleEntity
from hindsight_memory.tempr.extraction import FactExtractor
from hindsight_memory.tempr.retention import PreparedFacts
from hindsight_memory.tempr.retrieval import Recaller
from hindsight_memory.testing.fakes import OverlapReranker, WordCounter, WordEmbedder
from hindsight_memory.timeline.date_ranges import DateRangeParser

EXAMPLES: Examples = {
    "hindsight_memory.tempr.extraction.list_mentions": lambda: {
        "entities": [ExtractedEntity(text="Ann")],
        "seen_at": NOW,
    },
    "hindsight_memory.tempr.retention.PreparedFacts": lambda: {
        "facts": (fact(),),
        "entities": (ann(),),
        "links": (CAUSAL,),
        "transcript": "Ann: I sail",
    },
    "hindsight_memory.tempr.retention.FactRecorder.prepare_facts": lambda: {
        "self": recorder(),
        "bank_id": "b",
        "narratives": [narrative(Network.OPINION)],
        "context": "talk",
        "confidences": [0.5],
    },
    "hindsight_memory.tempr.retention.FactRecorder.record_opinions": lambda: {
        "self": recorder(),
        "bank_id": "b",
        "opinions": [(narrative(Network.OPINION), 0.5)],
        "context": "talk",
    },
    "hindsight_memory.tempr.retention.FactRecorder.store_facts": lambda: {
        "self": recorder(),
        "bank_id": "b",
        "prepared": PreparedFacts((fact("n"),), (ann(),), ()),
        "revisions": [ProfileRevision(PROFILE, PROFILE)],
    },
    "hindsight_memory.tempr.extraction.FactExtractor": lambda: {"model": model()},
    "hindsight_memory.tempr.extraction.FactExtractor.extract_facts": lambda: {
        "self": FactExtractor(model()),
        "conversation": hm.Conversation("Ann: hello", NOW),
    },
    "hindsight_memory.tempr.extraction.NarrativeFact": lambda: {
        "strengths": (1.0,),
        "text": "Ann sails",
        "network": Network.WORLD,
        "mentioned_at": NOW,
        "occurred": PERIOD,
        "mentions": (MENTION,),
        "causes": ((0, CausalRelation.CAUSES),),
    },
    "hindsight_memory.tempr.extraction.embedding_text": lambda: {"fact": narrative()},
    "hindsight_memory.tempr.observations.ObservationWriter": lambda: {
        "store": filled(),
        "model": model(),
        "embedder": WordEmbedder(4),
        "clock": lambda: NOW,
        "token_counter": WordCounter(),
        "settings": SummarySettings(),
    },
    "hindsight_memory.tempr.observations.ObservationWriter.refresh_entity": lambda: {
        "self": writer(),
        "bank_id": "b",
        "entity": ann(),
        "claimed": StaleEntity(ann(), 1, ("f",)),
    },
    "hindsight_memory.tempr.observations.ObservationWriter.claim_next": lambda: {"self": writer(), "bank_id": "b"},
    "hindsight_memory.tempr.observations.ObservationWriter.release": lambda: {
        "self": writer(),
        "bank_id": "b",
        "claimed": StaleEntity(ann(), 1, ("f",)),
    },
    "hindsight_memory.tempr.observations.ObservationWriter.refresh_next": lambda: {"self": writer(), "bank_id": "b"},
    "hindsight_memory.tempr.observations.ObservationWriter.refresh_stale": lambda: {"self": writer(), "bank_id": "b"},
    "hindsight_memory.tempr.retention.FactRecorder": lambda: {
        "store": filled(),
        "embedder": WordEmbedder(4),
        "entity_match_threshold": 0.7,
    },
    "hindsight_memory.tempr.retention.FactRecorder.record_facts": lambda: {
        "self": recorder(),
        "bank_id": "b",
        "narrative_facts": [narrative()],
        "context": "talk",
    },
    "hindsight_memory.tempr.retention.FactRecorder.record_opinion": lambda: {
        "self": recorder(),
        "bank_id": "b",
        "opinion": narrative(Network.OPINION),
        "confidence": 0.5,
        "context": "talk",
    },
    "hindsight_memory.tempr.retrieval.RecallTools": lambda: {
        "embedder": WordEmbedder(4),
        "reranker": OverlapReranker(),
        "token_counter": WordCounter(),
        "date_ranges": DateRangeParser(),
        "clock": lambda: NOW,
        "embedding_model": "words@1",
    },
    "hindsight_memory.tempr.retrieval.Recaller": lambda: {
        "store": filled(),
        "tools": tools(),
        "settings": hm.Settings(),
    },
    "hindsight_memory.tempr.retrieval.Recollection": lambda: {
        "facts": (RankedFact(fact(), 1.0),),
        "transcripts": ("Ann: I sail",),
    },
    "hindsight_memory.tempr.retrieval.Recaller.add_context": lambda: {
        "self": Recaller(filled(), tools(), hm.Settings()),
        "bank_id": "b",
        "facts": [RankedFact(fact(), 1.0)],
    },
    "hindsight_memory.tempr.retrieval.Recaller.list_answer_networks": lambda: {
        "self": Recaller(filled(), tools(), hm.Settings()),
        "networks": [Network.WORLD],
    },
    "hindsight_memory.tempr.retrieval.Recaller.recall": lambda: {
        "self": Recaller(filled(), tools(), hm.Settings()),
        "bank_id": "b",
        "query": "Ann",
        "token_budget": 50,
        "options": options(),
    },
    "hindsight_memory.tempr.retention.see_again": lambda: {"found": ann(), "mention": MENTION},
    "hindsight_memory.tempr.retrieval.fuse_channels": lambda: {"rankings": {"semantic": [RankedFact(fact(), 1.0)]}},
}
