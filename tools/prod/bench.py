"""Time one recall and one retain on a PostgreSQL bank of 10,000 facts. The models are stand-ins that answer at once."""

import json
import statistics
import time
from collections.abc import Callable
from datetime import UTC, datetime

from databases import open_schema, temporary_schema
from psycopg import sql
from random_banks import WORDS, fill_bank, list_people, list_random_causes, list_random_facts

from hindsight_memory import Conversation, HindsightMemory, RecallTools
from hindsight_memory.prompting.schemas import FactExtractionResponse, ObservationExtractionResponse
from hindsight_memory.store.migrations import migrate
from hindsight_memory.store.postgres import PostgresMemoryStore
from hindsight_memory.testing.fakes import OverlapReranker, ScriptedLanguageModel, WordCounter, WordEmbedder
from hindsight_memory.timeline.date_ranges import DateRangeParser

FACTS = 10_000
DIMENSION = 256
REPEATS = 30
TARGET_MS = 500
FACT = {"what": "word1 met word2", "when": "N/A", "where": "N/A", "who": "N/A", "why": "N/A", "fact_type": "world"}
PERSON = {"text": "Person 0001", "entity_type": "PERSON"}


def p95_ms(action: Callable[[int], object]) -> float:
    """Return the 95th percentile of the repeats in milliseconds."""
    durations = []
    for number in range(REPEATS):
        start = time.perf_counter()
        action(number)
        durations.append(time.perf_counter() - start)
    return round(statistics.quantiles(durations, n=20)[-1] * 1000, 1)


def main() -> None:
    """Print one EVIDENCE line."""
    people = list_people(500)
    facts = list_random_facts(FACTS, DIMENSION, people)
    now = datetime.now(UTC)
    answers = {
        FactExtractionResponse: FactExtractionResponse.model_validate({"facts": [{**FACT, "entities": [PERSON]}]}),
        ObservationExtractionResponse: ObservationExtractionResponse(),
    }
    tools = RecallTools(WordEmbedder(DIMENSION), OverlapReranker(), WordCounter(), DateRangeParser(), lambda: now)
    found = []
    with temporary_schema() as schema, open_schema(schema) as pool:
        migrate(pool, DIMENSION)
        store = PostgresMemoryStore(pool)
        fill_bank(store, facts, people, list_random_causes(facts, 1000))
        with pool.connection() as connection:
            for (table,) in connection.execute("SELECT tablename FROM pg_tables WHERE schemaname = %s", [schema]):
                connection.execute(sql.SQL("ANALYZE {}").format(sql.Identifier(table)))
        with HindsightMemory(store, ScriptedLanguageModel("An answer.", answers), tools) as memory:
            recall_ms = p95_ms(
                lambda number: found.append(
                    len(memory.recall("b", f"{WORDS[number]} and {WORDS[number + 9]} in May 2024", token_budget=4096))
                )
            )
            retain_ms = p95_ms(lambda number: memory.retain("b", Conversation(f"Note {number}.", now)))
    evidence = {
        "facts": FACTS,
        "empty_recalls": sum(not count for count in found),
        "p95_ms": recall_ms,
        "retain_p95_ms": retain_ms,
        "target_missed": (recall_ms > TARGET_MS) + (retain_ms > TARGET_MS),
    }
    print("EVIDENCE " + json.dumps(evidence))


if __name__ == "__main__":
    main()
