"""The channels, time expressions, fusion and recall."""

import math
import uuid

from authors.common import QUERY_FACT_TYPE, day, op, pad, when
from authors.engine import World, new_bank, seed
from authors.fakes import WordEncoding

OPS = {}


@op(OPS, "graph.activation.spread_activation")
async def spread_activation(a):
    from hindsight_api.engine.search.graph_retrieval import BFSGraphRetriever

    world, bank = await World.get(), new_bank()
    names = list(dict.fromkeys([*a["entries"], *(n for link in a["links"] for n in link[:2])]))
    said = "2024-06-01T00:00:00+00:00"
    ids, back = await seed(
        world,
        bank,
        [
            {
                "id": n,
                "mentioned_at": said,
                "vector": [s, math.sqrt(1 - s * s)] if (s := a["entries"].get(n)) is not None else [0, 0, 1],
            }
            for n in names
        ],
    )
    async with world.pool.acquire() as conn:
        for source, target, kind, weight in a["links"]:
            entity = None
            if kind == "entity":
                entity = await conn.fetchval(
                    """INSERT INTO entities (bank_id, canonical_name, first_seen, last_seen, mention_count)
                    VALUES ($1, $2, now(), now(), 1) RETURNING id""",
                    bank,
                    f"{source}-{target}",
                )
            await conn.execute(
                "INSERT INTO memory_links (from_unit_id, to_unit_id, link_type, weight, entity_id) "
                "VALUES ($1, $2, $3, $4, $5)",
                uuid.UUID(ids[source]),
                uuid.UUID(ids[target]),
                kind,
                weight,
                entity,
            )
        found = await BFSGraphRetriever()._retrieve_with_conn(
            conn, str(pad([1])), bank, QUERY_FACT_TYPE, a["visit_limit"]
        )
    return {back[r.id]: r.activation for r in found}


@op(OPS, "ranking.channels.rank_by_similarity")
async def rank_by_similarity(a):
    from hindsight_api.engine.search.retrieval import retrieve_semantic

    world, bank = await World.get(), new_bank()
    _, back = await seed(
        world,
        bank,
        [{"id": k, "vector": v, "mentioned_at": "2024-06-01T00:00:00+00:00"} for k, v in a["facts"].items()],
    )
    async with world.pool.acquire() as conn:
        found = await retrieve_semantic(conn, str(pad(a["query"])), bank, QUERY_FACT_TYPE, a["limit"])
    return [{"id": back[r.id], "score": r.similarity} for r in found]


@op(OPS, "store.in_process.InProcessMemoryStore.search_by_keywords")
async def search_by_keywords(a):
    from hindsight_api.engine.search.retrieval import retrieve_bm25

    world, bank = await World.get(), new_bank()
    _, back = await seed(
        world, bank, [{"id": k, "text": v, "mentioned_at": "2024-06-01T00:00:00+00:00"} for k, v in a["facts"].items()]
    )
    async with world.pool.acquire() as conn:
        found = await retrieve_bm25(conn, a["query"], bank, QUERY_FACT_TYPE, a["limit"])
    return {"ids": [back[r.id] for r in found]}


async def temporal_channel(a, facts):
    from hindsight_api.engine.search.retrieval import retrieve_temporal

    world, bank = await World.get(), new_bank()
    _, back = await seed(world, bank, [{**f, "vector": [1]} for f in facts])
    async with world.pool.acquire() as conn:
        found = await retrieve_temporal(conn, str(pad([1])), bank, QUERY_FACT_TYPE, *map(when, a["period"]), budget=100)
    return {back[r.id]: r.temporal_proximity for r in found}


@op(OPS, "ranking.channels.temporal_score")
async def temporal_score(a):
    return {
        "score": (
            await temporal_channel(
                a, [{"id": "fact", "occurred": a["fact"], "mentioned_at": "1990-01-01T00:00:00+00:00"}]
            )
        )["fact"]
    }


@op(OPS, "ranking.channels.rank_by_period")
async def rank_by_period(a):
    return {"ids": sorted(await temporal_channel(a, a["facts"]))}


@op(OPS, "ranking.fusion.fuse_rankings")
async def fuse_rankings(a):
    from hindsight_api.engine.search.fusion import reciprocal_rank_fusion
    from hindsight_api.engine.search.types import RetrievalResult

    lists = [[RetrievalResult(id=i, text=i, fact_type="world") for i in ids] for ids in a["rankings"]]
    options = {} if a.get("rrf_k") is None else {"k": a["rrf_k"]}
    return [{"id": m.id, "score": m.rrf_score} for m in reciprocal_rank_fusion(lists, **options)]


@op(OPS, "ranking.fusion.fit_token_budget")
async def fit_token_budget(a):
    from hindsight_api.engine import memory_engine

    memory_engine._TIKTOKEN_ENCODING = WordEncoding()
    facts = [{"id": f"f{i}", "text": " ".join(["word"] * n)} for i, n in enumerate(a["words"])]
    kept, total = memory_engine.MemoryEngine._filter_by_token_budget(None, facts, a["budget"])
    return {"kept": [f["id"] for f in kept], "total": total}


@op(OPS, "timeline.date_ranges.DateRangeParser.find_range")
async def find_range(a):
    from hindsight_api.engine.search.temporal_extraction import extract_temporal_constraint

    found = extract_temporal_constraint(a["query"], reference_date=when(a["now"]).replace(tzinfo=None))
    if a.get("show") == "detected":
        return {"detected": found is not None}
    return {"period": [day(x) for x in found] if found else None}


@op(OPS, "core.config.TEMPORAL_FALLBACK_MODEL")
async def temporal_fallback_model(a):
    from hindsight_api.engine.query_analyzer import TransformerQueryAnalyzer

    return {"model": TransformerQueryAnalyzer().model_name}


@op(OPS, "core.config.RERANKER_MODEL")
async def reranker_model(a):
    from hindsight_api.config import HindsightConfig

    return {"model": HindsightConfig.from_env().reranker_local_model}


@op(OPS, "tempr.retrieval.Recaller.recall")
async def recall(a):
    from hindsight_api.engine.memory_engine import Budget

    world, bank = await World.get(), new_bank()
    _, back = await seed(world, bank, a["facts"])
    world.embeddings.rules = [[a["query"], a["query_vector"]]]
    world.cross_encoder.rules = a["rerank"]
    result = await world.engine.recall_async(
        bank,
        a["query"],
        [n for n in a["networks"] if n != "observation"],
        budget=Budget(a.get("effort", "mid")),
        max_tokens=a["token_budget"],
        question_date=when(a["asked_at"]).replace(tzinfo=None),
    )
    shown = {"ids": [back[r.id] for r in result.results], "documents": sorted(set(world.cross_encoder.documents))}
    return {k: shown[k] for k in a["show"]}
