"""Calls of the functions that follow the authors' code."""

from collections.abc import Callable
from typing import Any

import hindsight_memory as hm
from example_calls import adapters, answers, package, rules, stores, tempr
from example_calls.parts import CASE, NOW, PERIOD, PROFILE, Example, Examples, fact, fill, filled, model, opinion, tools
from hindsight_memory.core.config import GraphSettings
from hindsight_memory.core.records import RankedFact
from hindsight_memory.evaluation.benchmark import answer_with_full_context
from hindsight_memory.official.ranking import Candidate
from hindsight_memory.testing.fakes import WordEmbedder

PAPER = package.EXAMPLES | rules.EXAMPLES | tempr.EXAMPLES | answers.EXAMPLES | stores.EXAMPLES | adapters.EXAMPLES


def same_call(paper: str, **changes: Callable[[], Any]) -> Example:
    """Call a function of the authors' code like the one of the method that it stands in for."""
    example = PAPER[f"hindsight_memory.{paper}"]
    assert callable(example)
    return lambda: example() | {name: make() for name, make in changes.items()}


def official_memory() -> hm.official.memory.OfficialHindsightMemory:
    """Open a memory of the authors' code on a small bank."""
    store = fill(hm.official.stores.OfficialInProcessMemoryStore())
    return hm.official.memory.OfficialHindsightMemory(store, model(), tools())


_IN_PROCESS = "store.in_process.InProcessMemoryStore"


_OWN: Examples = {
    "hindsight_memory.official.prompting.prompts.official_revision_prompt": lambda: {
        "opinion": opinion(),
        "evidence": [fact()],
        "entity_name": "Ann",
    },
    "hindsight_memory.official.ranking.Candidate": lambda: {"fact": fact(), "fused_score": 0.1, "closeness": 0.5},
    "hindsight_memory.official.ranking.blend_scores": lambda: {
        "candidates": [Candidate(fact(), 0.1)],
        "relevance": [0.5],
        "now": NOW,
    },
}


EXAMPLES: Examples = _OWN | {
    f"hindsight_memory.official.{name}": example
    for name, example in {
        "benchmark.run_benchmark": lambda: {
            "cases": [CASE],
            "answer_case": answer_with_full_context(model()),
            "judge": model(),
            "keep": lambda _: None,
        },
        "cara.backgrounds.merge_background": same_call("cara.backgrounds.merge_background"),
        "cara.opinions.OfficialOpinionKeeper.find_candidates": same_call(
            "cara.opinions.OpinionKeeper.find_candidates",
            self=lambda: hm.official.cara.opinions.OfficialOpinionKeeper(
                filled(), model(), WordEmbedder(4), hm.Settings()
            ),
        ),
        "cara.opinions.form_opinions": same_call("cara.opinions.form_opinions"),
        "cara.reflection.answer_query": lambda: {
            "model": model(),
            "profile": PROFILE,
            "query": "Who?",
            "facts": [RankedFact(fact(), 1.0)],
        },
        "cara.reflection.reflection_prompt": lambda: {
            "profile": PROFILE,
            "query": "Who?",
            "facts": [RankedFact(fact(), 1.0)],
        },
        "date_ranges.OfficialDateRangeParser": same_call("timeline.date_ranges.DateRangeParser"),
        "graph.entity_links": same_call("graph.links.entity_links"),
        "graph.event_date": lambda: {"fact": fact()},
        "graph.link_multiplier": same_call("graph.activation.link_multiplier"),
        "graph.resolve_mention": same_call("graph.entity_resolution.resolve_mention"),
        "graph.semantic_links": same_call("graph.links.semantic_links"),
        "graph.spread_activation": same_call("graph.activation.spread_activation"),
        "graph.temporal_links": same_call("graph.links.temporal_links"),
        "graph.temporal_weight": same_call("graph.links.temporal_weight"),
        "judging.judge_answer": same_call("evaluation.judging.judge_answer"),
        "judging.judge_prompt": same_call("evaluation.judging.judge_prompt"),
        "memory.OfficialHindsightMemory.reflect": same_call("HindsightMemory.reflect", self=official_memory),
        "prompting.prompts.background_merge_prompt": lambda: {"background": "a", "snippet": "b"},
        "prompting.prompts.fact_extraction_prompt": same_call(
            "prompting.prompts.fact_extraction_prompt", piece=lambda: (1, 1)
        ),
        "prompting.prompts.format_facts": lambda: {"facts": [fact()]},
        "prompting.prompts.observation_prompt": lambda: {"entity_name": "Ann", "facts": [fact()]},
        "prompting.prompts.opinion_formation_prompt": same_call("prompting.prompts.opinion_formation_prompt"),
        "ranking.is_in_period": lambda: {"fact": fact(), "period": PERIOD},
        "ranking.rank_by_keywords": same_call("ranking.channels.rank_by_keywords"),
        "ranking.rank_by_period": same_call("ranking.channels.rank_by_period"),
        "ranking.rank_by_similarity": same_call("ranking.channels.rank_by_similarity"),
        "ranking.searched_words": lambda: {"fact": fact()},
        "ranking.temporal_score": same_call("ranking.channels.temporal_score"),
        "stores.OfficialLinkRules.derive_links": same_call(
            "store.link_rules.LinkRules.derive_links",
            self=lambda: hm.official.stores.OfficialLinkRules(GraphSettings()),
        ),
        "stores.OfficialLinkRules.multiplier": same_call(
            "store.link_rules.LinkRules.multiplier", self=lambda: hm.official.stores.OfficialLinkRules(GraphSettings())
        ),
        "tempr.extraction.OfficialFactExtractor.extract_facts": same_call(
            "tempr.extraction.FactExtractor.extract_facts",
            self=lambda: hm.official.tempr.extraction.OfficialFactExtractor(model()),
        ),
        "tempr.observations.OfficialObservationWriter.refresh_like_official": lambda: {
            "self": hm.official.tempr.observations.OfficialObservationWriter(
                filled(), model(), WordEmbedder(4), lambda: NOW
            ),
            "bank_id": "b",
            "new_facts": [fact()],
        },
        "tempr.retention.OfficialFactRecorder.prepare_facts": same_call(
            "tempr.retention.FactRecorder.prepare_facts",
            self=lambda: hm.official.tempr.retention.OfficialFactRecorder(filled(), WordEmbedder(4)),
        ),
        **{
            f"stores.OfficialInProcessMemoryStore.search_by_{kind}": same_call(
                f"{_IN_PROCESS}.search_by_{kind}", self=lambda: fill(hm.official.stores.OfficialInProcessMemoryStore())
            )
            for kind in ("keywords", "period", "similarity")
        },
    }.items()
}
