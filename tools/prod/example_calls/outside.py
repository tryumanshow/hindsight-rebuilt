"""Stand-ins for what is outside the process: clients, commands, databases and local models."""

import json
import os
import sys
from collections.abc import Callable
from functools import cache
from importlib.util import find_spec
from itertools import count
from types import ModuleType, SimpleNamespace
from unittest import SkipTest
from unittest.mock import Mock

import anthropic
import openai
import psycopg
from psycopg import sql
from psycopg_pool import ConnectionPool

from example_calls.parts import write
from hindsight_memory.adapters.local_models import CrossEncoderReranker, SentenceEmbedder, TranslatingDateRangeModel
from hindsight_memory.store.migrations import migrate

VERDICT = '{"is_correct": true, "explanation": "same"}'


def client() -> anthropic.Anthropic:
    """Make a client that never sends anything and always gets the same answer."""
    text = SimpleNamespace(type="text", text=VERDICT)
    offline = anthropic.Anthropic(api_key="none")

    def create(**_: object) -> SimpleNamespace:
        return SimpleNamespace(stop_reason="end_turn", content=[text])

    vars(offline)["messages"] = SimpleNamespace(create=create)
    return offline


def openai_client() -> openai.OpenAI:
    """Make a client that never sends anything and always gets the same answer."""
    offline = openai.OpenAI(api_key="none")
    said = SimpleNamespace(finish_reason="stop", message=SimpleNamespace(content=VERDICT, refusal=None))
    completions = SimpleNamespace(create=lambda **_: SimpleNamespace(choices=[said]))
    vars(offline)["chat"] = SimpleNamespace(completions=completions)
    return offline


def install_commands() -> None:
    """Put a `claude` and a `codex` command in front that always give the same answer."""
    answer = json.dumps({"result": VERDICT, "stop_reason": "end_turn"})
    find_file = 'while [ "$1" != --output-last-message ]; do shift; done'
    scripts = {
        "claude": f"cat <<'END'\n{answer}\nEND\n",
        "codex": f"{find_file}\ncat > \"$2\" <<'END'\n{VERDICT}\nEND\n",
    }
    for name, script in scripts.items():
        command = write(f"#!/bin/sh\ncat > /dev/null\n{script}")
        command.chmod(0o755)
        command = command.rename(command.with_name(name))
        os.environ["PATH"] = f"{command.parent}{os.pathsep}{os.environ['PATH']}"


def install_model_libraries() -> None:
    """Without the `models` extra, let its libraries be ones whose models know nothing. Installed ones stay."""
    encoder = SimpleNamespace(
        get_embedding_dimension=lambda: 2,
        encode=lambda texts, **_: [[1.0, 0.0] for _ in texts],
        predict=lambda pairs, **_: [0.0 for _ in pairs],
    )
    tokenizer = Mock(return_value={}, batch_decode=lambda *_, **__: ["none"])
    library = {
        "sentence_transformers": {
            "SentenceTransformer": lambda *_, **__: encoder,
            "CrossEncoder": lambda *_, **__: encoder,
        },
        "transformers": {
            "AutoTokenizer": SimpleNamespace(from_pretrained=lambda *_, **__: tokenizer),
            "AutoModelForSeq2SeqLM": SimpleNamespace(from_pretrained=lambda *_, **__: Mock()),
        },
    }
    for name, parts in library.items():
        if find_spec(name) is None:
            sys.modules[name] = ModuleType(name)
            vars(sys.modules[name]).update(parts)


def once_loaded(load: Callable[[], object], **arguments: object) -> dict[str, object]:
    """Load the model before the call is timed. The first load also reads the libraries, slowly on a busy machine."""
    load()
    return arguments


def database() -> str:
    """Name the test database, or say that the call cannot be tried without one."""
    dsn = os.environ.get("HINDSIGHT_TEST_DSN")
    if not dsn:
        reason = "HINDSIGHT_TEST_DSN names no PostgreSQL"
        raise SkipTest(reason)
    return dsn


@cache
def held_slot() -> tuple[psycopg.Connection, int]:
    """Hold the first free number, so that two runs at once do not empty each other's schemas.

    The database gives it back when the process ends, however it ends.
    """
    connection = psycopg.connect(database(), autocommit=True)
    for slot in count():
        taken = connection.execute("SELECT pg_try_advisory_lock(hashtext('arg_examples'), %s)", (slot,)).fetchone()
        if taken == (True,):
            return connection, slot
    raise AssertionError


def open_empty_schema(name: str) -> ConnectionPool:
    """Open an empty schema that only this run uses."""
    connection, slot = held_slot()
    schema = f"{name}_{slot}"
    connection.execute("CREATE EXTENSION IF NOT EXISTS vector SCHEMA public")
    connection.execute(sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(sql.Identifier(schema)))
    connection.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
    options = {"options": f"-c search_path={schema},public"}
    return ConnectionPool(database(), kwargs=options, open=True, min_size=1)


@cache
def pool() -> ConnectionPool:
    """Open a schema with the tables in it."""
    opened = open_empty_schema("arg_examples")
    migrate(opened, 4)
    return opened


def pool_to_empty() -> ConnectionPool:
    """Open a schema that the call under test may empty."""
    return open_empty_schema("arg_examples_empty")


@cache
def wide_pool() -> ConnectionPool:
    """Open a schema for the vectors of the real embedder."""
    return open_empty_schema("arg_examples_wide")


@cache
def embedder() -> SentenceEmbedder:
    """Load the embedder once."""
    return SentenceEmbedder()


@cache
def reranker() -> CrossEncoderReranker:
    """Load the reranker once."""
    return CrossEncoderReranker()


@cache
def date_model() -> TranslatingDateRangeModel:
    """Load the date model once."""
    return TranslatingDateRangeModel()
