"""The channels, time expressions, fusion and recall."""

from collections.abc import Callable
from typing import Any

from hindsight_memory.core.config import RERANKER_MODEL, RRF_K, TEMPORAL_FALLBACK_MODEL, Effort, Settings
from hindsight_memory.core.records import Network, RankedFact
from hindsight_memory.official import date_ranges as official_date_ranges
from hindsight_memory.official import ranking as official_ranking
from hindsight_memory.official.tempr import retrieval as official_retrieval
from hindsight_memory.ranking import channels
from hindsight_memory.ranking.channels import rank_by_similarity
from hindsight_memory.ranking.fusion import fit_token_budget, fuse_rankings
from hindsight_memory.store.contract import SearchScope
from hindsight_memory.tempr import retrieval
from hindsight_memory.tempr.retrieval import RecallOptions
from hindsight_memory.timeline import date_ranges
from ours.common import BANK, NOW, Args, days, op, pad, period_of, pick, span, when
from ours.facts import make_fact, seeded_store
from ours.fakes import FixedRange, WordTokens, fidelity, make_tools, variant

OPS: dict[str, Callable[[Args], Any]] = {}


@op(OPS, "ranking.channels.rank_by_similarity")
def run_rank_by_similarity(a: Args) -> Any:
    facts = [make_fact({"id": k, "vector": v, "mentioned_at": NOW.isoformat()}) for k, v in a["facts"].items()]
    return [{"id": r.fact.fact_id, "score": r.score} for r in rank_by_similarity(pad(a["query"]), facts, a["limit"])]


@op(OPS, "store.in_process.InProcessMemoryStore.search_by_keywords")
def run_search_by_keywords(a: Args) -> Any:
    store = seeded_store(a, [{"id": k, "text": v, "mentioned_at": NOW.isoformat()} for k, v in a["facts"].items()])
    found = store.search_by_keywords(SearchScope(BANK, Network.WORLD), a["query"], a["limit"])
    return {"ids": [r.fact.fact_id for r in found]}


@op(OPS, "ranking.channels.temporal_score")
def run_temporal_score(a: Args) -> Any:
    module = variant(a, channels, official_ranking)
    return {"score": module.temporal_score(period_of(a["fact"]), period_of(a["period"]))}


@op(OPS, "ranking.channels.rank_by_period")
def run_rank_by_period(a: Args) -> Any:
    module = variant(a, channels, official_ranking)
    found = module.rank_by_period([make_fact(f) for f in a["facts"]], period_of(a["period"]), a["limit"])
    return {"ids": sorted(r.fact.fact_id for r in found)}


@op(OPS, "ranking.fusion.fuse_rankings")
def run_fuse_rankings(a: Args) -> Any:
    return [{"id": k, "score": s} for k, s in fuse_rankings(a["rankings"], a.get("rrf_k") or RRF_K)]


@op(OPS, "ranking.fusion.fit_token_budget")
def run_fit_token_budget(a: Args) -> Any:
    ranking = [
        RankedFact(make_fact({"id": f"f{i}", "text": " ".join(["word"] * n), "mentioned_at": NOW.isoformat()}), 1.0)
        for i, n in enumerate(a["words"])
    ]
    kept = fit_token_budget(ranking, a["budget"], WordTokens())
    return {"kept": [r.fact.fact_id for r in kept], "total": sum(len(r.fact.text.split()) for r in kept)}


@op(OPS, "timeline.date_ranges.DateRangeParser.find_range")
def run_find_range(a: Args) -> Any:
    fallback = FixedRange(span(a["fallback"])) if "fallback" in a else None
    parser = variant(a, date_ranges.DateRangeParser, official_date_ranges.OfficialDateRangeParser)(fallback)
    found = parser.find_range(a["query"], when(a["now"]))
    if a.get("show") == "detected":
        return {"detected": found is not None}
    return {"period": days(found) if found else None}


@op(OPS, "core.config.TEMPORAL_FALLBACK_MODEL")
def run_temporal_fallback_model(_: Args) -> Any:
    return {"model": TEMPORAL_FALLBACK_MODEL}


@op(OPS, "core.config.RERANKER_MODEL")
def run_reranker_model(_: Args) -> Any:
    return {"model": RERANKER_MODEL}


@op(OPS, "tempr.retrieval.Recaller.recall")
def run_recall(a: Args) -> Any:
    tools, reranker = make_tools(a)
    recaller = variant(a, retrieval.Recaller, official_retrieval.OfficialRecaller)(
        seeded_store(a, a["facts"]), tools, Settings(fidelity=fidelity(a))
    )
    options = RecallOptions(
        Effort(a.get("effort", "mid")), tuple(Network(n) for n in a["networks"]), when(a["asked_at"])
    )
    try:
        found = recaller.recall(BANK, a["query"], a["token_budget"], options)
    finally:
        recaller.close()
    return pick(a, {"ids": [r.fact.fact_id for r in found], "documents": sorted(set(reranker.documents))})
