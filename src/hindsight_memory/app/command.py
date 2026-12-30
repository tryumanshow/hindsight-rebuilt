"""The `hindsight-memory` command: retain, recall, reflect, save, load and benchmark."""

import hashlib
import json
import os
import sys
from argparse import ArgumentParser, Namespace
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import asdict, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Final

import psycopg
from psycopg.conninfo import conninfo_to_dict
from psycopg_pool import ConnectionPool, PoolTimeout

from hindsight_memory.adapters.ways import CLAUDE_WAYS, GPT_WAYS, open_model
from hindsight_memory.app.assembly import choose_judge, open_memory, open_store
from hindsight_memory.core.checks import checked, require_text
from hindsight_memory.core.config import (
    AUTHORS_SCORING_CONTEXT,
    CONNECT_TIMEOUT_S,
    DEFAULT_MODEL,
    EMBEDDING_DIMENSION,
    EMBEDDING_MODEL,
    REFLECT_TOKEN_BUDGET,
    STATEMENT_TIMEOUT_S,
    Effort,
    ExtraContext,
    Fidelity,
    Settings,
    name_revision,
)
from hindsight_memory.core.contracts import LanguageModel
from hindsight_memory.core.errors import (
    HindsightError,
    InvalidArgumentError,
    ModelResponseError,
    ModelUnavailableError,
)
from hindsight_memory.core.profile import BankProfile
from hindsight_memory.engine.memory import HindsightMemory
from hindsight_memory.evaluation.benchmark import (
    CaseAnswerer,
    JudgedAnswer,
    answer_with_full_context,
    answer_with_memory,
    measure_accuracy,
    run_benchmark,
)
from hindsight_memory.evaluation.datasets import load_locomo, load_longmemeval
from hindsight_memory.store.bank_files import load_bank, save_bank
from hindsight_memory.store.contract import BankCopy
from hindsight_memory.store.migrations import migrate
from hindsight_memory.tempr.extraction import Conversation
from hindsight_memory.tempr.retrieval import RecallOptions

__all__ = ["main"]


_DSN_VARIABLE: Final = "HINDSIGHT_DSN"
# [prod] not measured: long enough for a slow model to rewrite the summaries of one retain
_OBSERVATION_WAIT_S: Final = 600.0
# [official] hindsight-dev/benchmarks/longmemeval/longmemeval_benchmark.py@fcea8af and .../locomo/locomo_benchmark.py
_BENCHMARKS: Final = {"longmemeval": (load_longmemeval, 8192), "locomo": (load_locomo, 4096)}


@checked
def main(arguments: Sequence[str] | None = None) -> int:
    """Run the command line.

    Args:
        arguments: The arguments, those of the process when left out.

    Returns:
        The exit status: 0 for success, 2 for a wrong argument, 1 for any other failure.

    """
    try:
        options = _build_parser().parse_args(arguments)
    except SystemExit as stop:  # argparse has printed the reason or the help
        return 2 if stop.code else 0
    run: Callable[[Namespace], None] = options.run
    try:
        run(options)
    except InvalidArgumentError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    except (HindsightError, psycopg.Error, PoolTimeout, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


def _build_parser() -> ArgumentParser:
    """Describe the commands."""
    parser = ArgumentParser(
        "hindsight-memory", description=f"Banks live in the PostgreSQL that ${_DSN_VARIABLE} names."
    )
    parser.add_argument("--model", default=DEFAULT_MODEL, help="the Claude or GPT model to ask")
    parser.add_argument(
        "--via",
        choices=[*CLAUDE_WAYS, *GPT_WAYS],
        help="how to reach the model; the API of its maker when left out. "
        "The local commands, claude-code and codex, are for personal research only, never in a product",
    )
    parser.add_argument(
        "--claude-code", action="store_const", const="claude-code", dest="via", help="the same as --via claude-code"
    )
    parser.add_argument(
        "--fidelity",
        type=Fidelity,
        choices=list(Fidelity),
        default=Fidelity.PAPER,
        help="follow the paper, or the authors' published code where it differs",
    )
    commands = parser.add_subparsers(required=True, metavar="command")

    retain = commands.add_parser("retain", help="remember a conversation")
    retain.add_argument("bank")
    retain.add_argument("file", type=Path, help="a text file")
    retain.add_argument("--at", type=_read_moment, help="when it was held, ISO 8601; now when left out")
    retain.add_argument("--context", default="")
    retain.add_argument("--background", help="something new about the agent itself")
    retain.add_argument("--agent", default="Assistant", help="the agent's name if the bank is new")
    retain.set_defaults(run=_retain)

    for name, run in (("recall", _recall), ("reflect", _reflect)):
        ask = commands.add_parser(name, help="find facts" if name == "recall" else "answer in character")
        ask.add_argument("bank")
        ask.add_argument("query")
        ask.add_argument("--tokens", type=int, default=REFLECT_TOKEN_BUDGET, help="the token budget")
        ask.add_argument("--effort", type=Effort, choices=list(Effort), default=Effort.MID)
        ask.add_argument("--asked-at", type=_read_moment)
        ask.set_defaults(run=run)

    for name, run in (("save", _save), ("load", _load)):
        move = commands.add_parser(name, help=f"{name} a bank {'to' if name == 'save' else 'from'} a file")
        move.add_argument("bank")
        move.add_argument("file", type=Path)
        move.set_defaults(run=run)

    benchmark = commands.add_parser("benchmark", help="score the memory, resuming from the output file")
    benchmark.add_argument("name", choices=sorted(_BENCHMARKS))
    benchmark.add_argument("file", type=Path, help="the published JSON file")
    benchmark.add_argument("output", type=Path, help="the options, then one JSON line per judged answer")
    benchmark.add_argument("--cases", type=int, help="how many cases to run, all when left out")
    benchmark.add_argument("--answer-model", help="writes the answers; reflect does when left out")
    benchmark.add_argument("--judge-model", help="judges the answers; --model does when left out")
    reads = benchmark.add_mutually_exclusive_group()
    reads.add_argument("--full-context", action="store_true", help="the baseline without a memory")
    reads.add_argument(
        "--authors-context",
        action="store_true",
        help="answer from entity summaries and conversations too, as the authors' scoring script does. "
        "The paper answers from recalled memories alone",
    )
    benchmark.set_defaults(run=_benchmark)
    return parser


def _read_moment(text: str) -> datetime:
    """Read an ISO 8601 time. Without a zone it counts as UTC."""
    moment = datetime.fromisoformat(text)
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def _open_model(options: Namespace, model_name: str | None = None) -> LanguageModel:
    """Make the model that the options choose."""
    return open_model(model_name or options.model, vars(options).get("via"))


def _open_memory(options: Namespace, pool: ConnectionPool | None = None) -> HindsightMemory:
    """Open a memory with the model, the fidelity and the extra context that the options choose."""
    extra = AUTHORS_SCORING_CONTEXT if vars(options).get("authors_context") else ExtraContext()
    return open_memory(_open_model(options), pool, Settings(fidelity=options.fidelity, extra_context=extra))


def _open_pool() -> ConnectionPool:
    """Connect to the database of the environment, with time limits unless its address sets others."""
    dsn = os.environ.get(_DSN_VARIABLE)
    if not dsn:
        raise InvalidArgumentError(f"{_DSN_VARIABLE} must name a PostgreSQL database")
    chosen = conninfo_to_dict(dsn)
    limits = {
        "connect_timeout": chosen.get("connect_timeout", CONNECT_TIMEOUT_S),
        "options": f"-c statement_timeout={STATEMENT_TIMEOUT_S}s {chosen.get('options', '')}",
    }
    return ConnectionPool(dsn, kwargs=limits, open=True)


@contextmanager
def _open_stored_memory(options: Namespace) -> Iterator[HindsightMemory]:
    """Open the memory on the database of the environment."""
    with _open_pool() as pool, _open_memory(options, pool) as memory:
        yield memory


def _retain(options: Namespace) -> None:
    """Remember a file and print what was learned."""
    held_at = options.at or datetime.now(UTC)
    try:
        conversation = Conversation(options.file.read_text(encoding="utf-8"), held_at, options.context)
    except UnicodeDecodeError as error:
        raise InvalidArgumentError(f"file is not UTF-8 text: {options.file}") from error
    require_text("bank_id", options.bank)
    with _open_stored_memory(options) as memory:
        memory.store.create_bank(options.bank, BankCopy(BankProfile(options.agent), (), (), (), frozenset()))
        outcome = memory.retain(options.bank, conversation, options.background)
        for fact in outcome.facts:
            print(f"[{fact.network}] {fact.text}")
        for opinion in outcome.revised_opinions:
            print(f"[revised opinion, {opinion.confidence:.2f}] {opinion.text}")
        if not memory.wait_for_observations(_OBSERVATION_WAIT_S, options.bank):
            print("some observations are not up to date yet", file=sys.stderr)


def _recall(options: Namespace) -> None:
    """Print the facts that matter for a query."""
    with _open_stored_memory(options) as memory:
        for ranked in memory.recall(options.bank, options.query, options.tokens, _recall_options(options)):
            print(f"{ranked.score:8.3f} [{ranked.fact.network}] {ranked.fact.text}")


def _reflect(options: Namespace) -> None:
    """Print an answer and the opinions it formed."""
    with _open_stored_memory(options) as memory:
        reflection = memory.reflect(options.bank, options.query, options.tokens, _recall_options(options))
    print(reflection.answer)
    for opinion in reflection.new_opinions:
        print(f"[new opinion, {opinion.confidence:.2f}] {opinion.text}")


def _recall_options(options: Namespace) -> RecallOptions:
    """Collect the search options of a command."""
    return RecallOptions(effort=options.effort, asked_at=options.asked_at)


def _save(options: Namespace) -> None:
    """Write a bank to a file."""
    with _open_pool() as pool:  # without a model: a machine for backups needs none
        print(f"saved {save_bank(open_store(pool, options.fidelity), options.bank, options.file)} facts")


def _load(options: Namespace) -> None:
    """Read a bank from a file."""
    with _open_pool() as pool:  # without a model, like _save, also into a database that no memory has used yet
        migrate(pool, EMBEDDING_DIMENSION, name_revision(EMBEDDING_MODEL))
        print(f"loaded {load_bank(open_store(pool, options.fidelity), options.bank, options.file)} facts")


def _benchmark(options: Namespace) -> None:
    """Judge the cases that the output file does not hold yet, then print the accuracy of all of them."""
    load_cases, token_budget = _BENCHMARKS[options.name]
    cases = load_cases(options.file)[: options.cases]
    judged = _open_output(options.output, _describe_run(options, token_budget))
    done = {answer.question_id for answer in judged}
    judge, ask_judge = _open_model(options, options.judge_model), choose_judge(options.fidelity)
    failed = []
    with _open_answerer(options, token_budget) as answer_case, options.output.open("a", encoding="utf-8") as output:

        def keep(answer: JudgedAnswer) -> None:
            print(json.dumps(asdict(answer)), file=output, flush=True)
            judged.append(answer)

        for case in cases:
            left = tuple(question for question in case.questions if question.question_id not in done)
            if not left:
                continue
            before = len(judged)
            try:
                run_benchmark([replace(case, questions=left)], answer_case, judge, keep, ask_judge)
            except ModelUnavailableError:  # the other cases would fail too
                raise
            except ModelResponseError as error:
                print(f"{case.case_id}: {error}", file=sys.stderr)
                failed.append(case.case_id)
            answers = judged[before:]
            print(f"{case.case_id}: {sum(answer.is_correct for answer in answers)} of {len(answers)} correct")
    if judged:
        for category, accuracy in measure_accuracy(judged).items():
            print(f"{category}: {accuracy:.1f}%")
    if failed:
        raise ModelResponseError(f"{len(failed)} cases lack answers, run the command again: {', '.join(failed)}")


@contextmanager
def _open_answerer(options: Namespace, token_budget: int) -> Iterator[CaseAnswerer]:
    """Open what answers the questions: a memory, or a model that reads everything."""
    if options.full_context:
        yield answer_with_full_context(_open_model(options, options.answer_model))
        return
    answerer = _open_model(options, options.answer_model) if options.answer_model else None
    with _open_memory(options) as memory:
        yield answer_with_memory(memory, token_budget, answerer)


def _describe_run(options: Namespace, token_budget: int) -> dict[str, object]:
    """Name everything that changes the answers or their judgement."""
    names = ("name", "model", "answer_model", "judge_model", "full_context", "authors_context", "via", "fidelity")
    digest = hashlib.sha256(options.file.read_bytes()).hexdigest()
    return {name: getattr(options, name) for name in names} | {"token_budget": token_budget, "file_sha256": digest}


def _open_output(path: Path, run: dict[str, object]) -> list[JudgedAnswer]:
    """Read the answers that were judged before under the same options, or start the file with the options."""
    header = f"{json.dumps(run)}\n".encode()
    written = path.read_bytes() if path.exists() else b""
    if header.startswith(written):  # new, or the run before was stopped in the middle of its first line
        path.write_bytes(header)
        return []
    complete = written[: written.rfind(b"\n") + 1]
    try:
        first, *rows = map(json.loads, complete.splitlines())
        judged = [JudgedAnswer(**row) for row in rows]
    except (ValueError, TypeError) as error:
        raise InvalidArgumentError(f"output is not a file of judged answers: {path}") from error
    if first != run:
        raise InvalidArgumentError(f"output was written with other options, {first}: {path}")
    if complete != written:  # the run before was stopped in the middle of a line
        path.write_bytes(complete)
    return judged
