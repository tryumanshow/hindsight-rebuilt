"""Calls of the package itself, its commands and its engine."""

import hindsight_memory as hm
from example_calls.outside import pool, wide_pool
from example_calls.parts import (
    NOW,
    PROFILE,
    Examples,
    fact,
    filled,
    memory,
    model,
    opinion,
    options,
    recorder,
    saved,
    tools,
    write,
    writer,
)
from hindsight_memory.cara.opinions import OpinionKeeper
from hindsight_memory.core.config import ExtraContext, GraphSettings, OpinionSettings, SummarySettings
from hindsight_memory.core.contracts import Prompt
from hindsight_memory.core.records import Network, RankedFact
from hindsight_memory.engine.background import ObservationRefresher
from hindsight_memory.official.prompting.schemas import Verdict
from hindsight_memory.store.in_process import InProcessMemoryStore
from hindsight_memory.tempr.extraction import FactExtractor
from hindsight_memory.tempr.retrieval import Recaller
from hindsight_memory.testing.fakes import OverlapReranker, WordCounter, WordEmbedder

EXAMPLES: Examples = {
    "hindsight_memory.BankProfile": lambda: {
        "name": "Marvin",
        "disposition": hm.Disposition(3, 3, 3, 0.5),
        "background": "I am a robot",
    },
    "hindsight_memory.Conversation": lambda: {"transcript": "Ann: hello", "mentioned_at": NOW, "context": "talk"},
    "hindsight_memory.Disposition": lambda: {"skepticism": 1, "literalism": 2, "empathy": 3, "bias_strength": 0.5},
    "hindsight_memory.HindsightMemory": lambda: {
        "store": filled(),
        "model": model(),
        "tools": tools(),
        "settings": hm.Settings(),
    },
    "hindsight_memory.HindsightMemory.get_profile": lambda: {"self": memory(), "bank_id": "b"},
    "hindsight_memory.HindsightMemory.list_opinions": lambda: {"self": memory(), "bank_id": "b"},
    "hindsight_memory.HindsightMemory.recall": lambda: {
        "self": memory(),
        "bank_id": "b",
        "query": "Ann",
        "token_budget": 50,
        "options": options(),
    },
    "hindsight_memory.HindsightMemory.recollect": lambda: {
        "self": memory(),
        "bank_id": "b",
        "query": "Ann",
        "token_budget": 50,
        "options": options(),
    },
    "hindsight_memory.HindsightMemory.reflect": lambda: {
        "self": memory(),
        "bank_id": "b",
        "query": "Ann",
        "token_budget": 50,
        "options": options(),
    },
    "hindsight_memory.HindsightMemory.extend_background": lambda: {
        "self": memory(),
        "bank_id": "b",
        "snippet": "I sail",
    },
    "hindsight_memory.HindsightMemory.retain": lambda: {
        "self": memory(),
        "bank_id": "b",
        "conversation": hm.Conversation("Ann: hello", NOW),
        "background": "I sail",
    },
    "hindsight_memory.HindsightMemory.create_bank": lambda: {"self": memory(), "bank_id": "c", "profile": PROFILE},
    "hindsight_memory.HindsightMemory.set_profile": lambda: {"self": memory(), "bank_id": "b", "profile": PROFILE},
    "hindsight_memory.HindsightMemory.wait_for_observations": lambda: {
        "self": memory(),
        "timeout_s": 1.0,
        "bank_id": "b",
    },
    "hindsight_memory.HindsightMemory.delete_facts": lambda: {"self": memory(), "bank_id": "b", "fact_ids": ["f"]},
    "hindsight_memory.RecallOptions": lambda: {
        "effort": hm.Effort.LOW,
        "networks": (Network.WORLD,),
        "asked_at": NOW,
    },
    "hindsight_memory.Reflection": lambda: {
        "answer": "Yes",
        "new_opinions": (opinion(),),
        "facts": (RankedFact(fact(), 1.0),),
        "has_lost_opinions": False,
        "transcripts": ("Ann: I sail",),
    },
    "hindsight_memory.RetainOutcome": lambda: {"facts": (fact(),), "revised_opinions": (opinion(),)},
    "hindsight_memory.Settings": lambda: {
        "graph": GraphSettings(),
        "opinions": OpinionSettings(),
        "summaries": SummarySettings(),
        "extra_context": ExtraContext(),
        "entity_match_threshold": 0.7,
        "visits": hm.Settings().visits,
        "fidelity": hm.Fidelity.PAPER,
    },
    "hindsight_memory.load_bank": lambda: {"store": InProcessMemoryStore(), "bank_id": "b", "path": saved()},
    "hindsight_memory.save_bank": lambda: {"store": filled(), "bank_id": "b", "path": write("")},
    "hindsight_memory.engine.background.ObservationRefresher": lambda: {"writer": writer()},
    "hindsight_memory.engine.background.ObservationRefresher.request_refresh": lambda: {
        "self": ObservationRefresher(writer()),
        "bank_id": "b",
        "should_retry": True,
    },
    "hindsight_memory.engine.background.ObservationRefresher.wait_until_idle": lambda: {
        "self": ObservationRefresher(writer()),
        "timeout_s": 1.0,
        "bank_id": "b",
    },
    "hindsight_memory.testing.fakes.OverlapReranker.score_texts": lambda: {
        "self": OverlapReranker(),
        "query": "Ann",
        "texts": ["Ann sails"],
    },
    "hindsight_memory.testing.fakes.ScriptedLanguageModel": lambda: {
        "text_answer": "yes",
        "structured_answers": {Verdict: Verdict(is_correct=True, explanation="same")},
    },
    "hindsight_memory.testing.fakes.ScriptedLanguageModel.write_structured": lambda: {
        "self": model(),
        "prompt": Prompt("a", "b"),
        "schema": Verdict,
    },
    "hindsight_memory.testing.fakes.ScriptedLanguageModel.write_text": lambda: {
        "self": model(),
        "prompt": Prompt("a", "b"),
    },
    "hindsight_memory.testing.fakes.WordCounter.count_tokens": lambda: {"self": WordCounter(), "text": "Ann sails"},
    "hindsight_memory.testing.fakes.WordEmbedder": lambda: {"dimension": 4},
    "hindsight_memory.testing.fakes.WordEmbedder.embed_texts": lambda: {
        "self": WordEmbedder(4),
        "texts": ["Ann sails"],
    },
    "hindsight_memory.open_memory": lambda: {
        "model": model(),
        "pool": wide_pool(),
        "settings": hm.Settings(),
        "tools": tools(),
    },
    "hindsight_memory.app.command.main": lambda: {"arguments": ["--help"]},
    "hindsight_memory.app.assembly.choose_judge": lambda: {"fidelity": hm.Fidelity.OFFICIAL},
    "hindsight_memory.app.assembly.open_store": lambda: {"pool": pool(), "fidelity": hm.Fidelity.OFFICIAL},
    "hindsight_memory.engine.memory.MemoryParts": lambda: {
        "extractor": FactExtractor(model()),
        "recorder": recorder(),
        "recaller": Recaller(filled(), tools(), hm.Settings()),
        "opinions": OpinionKeeper(filled(), model(), WordEmbedder(4), hm.Settings()),
        "writer": writer(),
    },
}
