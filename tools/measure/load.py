"""Put a load on a memory in PostgreSQL: retain conversations, wait for the summaries, then recall and reflect.

$HINDSIGHT_LOAD_MODEL picks the model: "fake" answers at once and always the same, "real" asks Claude Code.
$PERF_PG_DSN names a database for this alone, which keeps the bank of the last run. Prints one PERF line.
"""

import hashlib
import json
import os
import random
import threading
import time
import uuid
from collections import defaultdict
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from unittest import mock

from psycopg_pool import ConnectionPool
from pydantic import BaseModel

from hindsight_memory import BankProfile, Conversation, HindsightMemory, RecallTools, open_memory
from hindsight_memory.adapters.language_models import ClaudeCodeLanguageModel
from hindsight_memory.core.contracts import LanguageModel, Prompt
from hindsight_memory.prompting.schemas import FactExtractionResponse, ObservationExtractionResponse
from hindsight_memory.testing.fakes import OverlapReranker, ScriptedLanguageModel, WordCounter, WordEmbedder
from hindsight_memory.timeline.date_ranges import DateRangeParser

BANK = "load"
STARTS_AT = datetime(2024, 1, 1, tzinfo=UTC)
PEOPLE = ("Alice", "Boris", "Chidi", "Dolores", "Emeka", "Fumiko", "Goran", "Hyejin")
TOPICS = ("sailing", "chess", "pottery", "running", "baking", "physics", "gardening", "painting", "cycling", "opera")
FACTS_PER_TALK = 20
# Conversations, recalls and reflections. A real model costs money, so it gets a small load.
SIZES = {"fake": (60, 100, 20), "real": (1, 2, 1)}


class Clock:
    """Adds up how long each kind of work took, over all threads."""

    def __init__(self) -> None:
        """Start with nothing measured."""
        self._lock = threading.Lock()
        self._seconds: defaultdict[str, list[float]] = defaultdict(list)

    @contextmanager
    def time(self, name: str) -> Iterator[None]:
        """Time what runs inside."""
        start = time.perf_counter()
        try:
            yield
        finally:
            with self._lock:
                self._seconds[name].append(time.perf_counter() - start)

    def count(self, name: str) -> int:
        """Return how often something ran."""
        return len(self._seconds[name])

    def spans(self) -> dict[str, dict[str, float]]:
        """Return the total time and the count of each kind of work."""
        return {
            name: {"total_ms": round(1000 * sum(each), 1), "count": len(each)} for name, each in self._seconds.items()
        }


class TimedModel:
    """Passes every request on and times it."""

    def __init__(self, model: LanguageModel, clock: Clock) -> None:
        """Wrap a model."""
        self._model = model
        self._clock = clock

    def write_text(self, prompt: Prompt) -> str:
        """Time a request for text."""
        with self._clock.time("model"):
            return self._model.write_text(prompt)

    def write_structured[Schema: BaseModel](self, prompt: Prompt, schema: type[Schema]) -> Schema:
        """Time a request for an answer in a schema."""
        with self._clock.time("model"):
            return self._model.write_structured(prompt, schema)


def write_talk(number: int) -> str:
    """Write a conversation. Every line holds one fact, and no two talks are the same."""
    lines = []
    for line in range(FACTS_PER_TALK):
        person, friend = PEOPLE[(number + line) % len(PEOPLE)], PEOPLE[(number + 3 * line + 1) % len(PEOPLE)]
        lines.append(
            f"{person}: I did {TOPICS[(number * 7 + line) % len(TOPICS)]} with {friend}, visit {number}-{line}."
        )
    return "\n".join(lines)


def extract_lines(prompt: Prompt) -> FactExtractionResponse:
    """Turn every line that somebody says into a fact about the people it names."""
    said = [line for line in prompt.user.splitlines() if line.partition(":")[0] in PEOPLE and ", visit " in line]
    blank = {"when": "N/A", "where": "N/A", "who": "N/A", "why": "N/A", "fact_type": "world"}
    facts = []
    for line in said:
        named = [{"text": person, "entity_type": "PERSON"} for person in PEOPLE if person in line]
        facts.append(blank | {"what": line, "entities": named})
    return FactExtractionResponse.model_validate({"facts": facts})


def open_loaded_memory(kind: str, pool: ConnectionPool, clock: Clock) -> HindsightMemory:
    """Open a memory with stand-ins, or with the paper's local models and a real language model."""
    if kind == "real":
        return open_memory(TimedModel(ClaudeCodeLanguageModel("claude-haiku-5-5"), clock), pool)
    observation = ObservationExtractionResponse.model_validate({"observations": [{"observation": "Keeps busy."}]})
    answers: dict[type[BaseModel], BaseModel | Callable[[Prompt], BaseModel]] = {
        FactExtractionResponse: extract_lines,
        ObservationExtractionResponse: observation,
    }
    now = STARTS_AT + timedelta(days=365)
    tools = RecallTools(WordEmbedder(), OverlapReranker(), WordCounter(), DateRangeParser(), lambda: now)
    return open_memory(TimedModel(ScriptedLanguageModel("They keep busy.", answers), clock), pool, tools=tools)


def repeat_ids() -> Callable[[], uuid.UUID]:
    """Make ids that are the same in every run, because ids decide between equal facts.

    Every thread has a sequence of its own, so that it does not matter which one is faster.
    """
    sequences: dict[str, random.Random] = {}

    def make_id() -> uuid.UUID:
        name = threading.current_thread().name
        return uuid.UUID(int=sequences.setdefault(name, random.Random(name)).getrandbits(128), version=4)

    return make_id


def main() -> None:
    """Run the load and print where the time went."""
    kind = os.environ.get("HINDSIGHT_LOAD_MODEL", "fake")
    talks, recalls, reflections = SIZES[kind]
    clock = Clock()
    found = []
    with (
        mock.patch.object(uuid, "uuid4", repeat_ids()),
        ConnectionPool(os.environ["PERF_PG_DSN"], open=True, max_size=8) as pool,
        open_loaded_memory(kind, pool, clock) as memory,
        clock.time("load"),
    ):
        memory.store.delete_bank(BANK)
        memory.set_profile(BANK, BankProfile("Marvin"))
        for number in range(talks):
            with clock.time("retain"):
                memory.retain(BANK, Conversation(write_talk(number), STARTS_AT + timedelta(days=number)))
            with clock.time("observe"):
                memory.wait_for_observations(600, BANK)
        for number in range(recalls + reflections):
            query = f"Who did {TOPICS[number % len(TOPICS)]} with {PEOPLE[number % len(PEOPLE)]} in March 2024?"
            if number < recalls:
                with clock.time("recall"):
                    ranked = memory.recall(BANK, query, token_budget=4096)
                found.append(sorted(each.fact.text for each in ranked))
            else:
                with clock.time("reflect"):
                    found.append([memory.reflect(BANK, query).answer])
    digest = hashlib.sha256(json.dumps(found).encode()).hexdigest()
    calls = {"model": clock.count("model")}
    print("EVIDENCE " + json.dumps({"items": talks + recalls + reflections}))
    print("PERF " + json.dumps({"result_digest": digest, "calls": calls, "root": "load", "spans": clock.spans()}))


if __name__ == "__main__":
    main()
