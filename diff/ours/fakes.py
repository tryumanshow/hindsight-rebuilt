"""Models that answer by the rules that the fakes of the official runner follow too."""

import re
from collections.abc import Callable, Sequence
from datetime import datetime
from typing import Any

from pydantic import BaseModel

from hindsight_memory.core.config import Fidelity
from hindsight_memory.core.contracts import Prompt
from hindsight_memory.core.records import DateRange, Embedding
from hindsight_memory.official import date_ranges as official_date_ranges
from hindsight_memory.prompting.schemas import (
    Assessment,
    AssessmentResponse,
    EvidenceAssessment,
    FactExtractionResponse,
)
from hindsight_memory.tempr.retrieval import RecallTools
from hindsight_memory.timeline import date_ranges
from ours.common import DIM, NOW, Args, pad


class RuleEmbedder:
    """Gives the vector of the first rule whose word is in the text."""

    dimension = DIM

    def __init__(self, rules: Sequence[Any], events: list[str] | None = None) -> None:
        self.rules = rules
        self.events = events if events is not None else []

    def embed_texts(self, texts: Sequence[str]) -> list[Embedding]:
        self.events.append("embed")
        return [pad(next((v for word, v in self.rules if word in t), [0, 0, 0, 0, 0, 0, 0, 1])) for t in texts]


class RuleReranker:
    """Gives the score of the first rule whose word is in the text."""

    def __init__(self, rules: Sequence[Any]) -> None:
        self.rules = rules
        self.documents: list[str] = []

    def score_texts(self, query: str, texts: Sequence[str]) -> list[float]:
        self.documents += texts
        return [next((float(score) for word, score in self.rules if word in t), 0.0) for t in texts]


class WordTokens:
    """One token per word."""

    def count_tokens(self, text: str) -> int:
        return len(text.split())


class FixedRange:
    """A learned date model that always reads the same period."""

    def __init__(self, period: DateRange | None) -> None:
        self.period = period

    def predict_range(self, query: str, now: datetime) -> DateRange | None:
        return self.period


class FakeModel:
    """Answers by schema and keeps every prompt."""

    def __init__(
        self,
        text: str | Callable[[Prompt], str] = "",
        answers: dict[type[BaseModel], Any] | None = None,
        events: list[str] | None = None,
    ) -> None:
        self.text = text
        self.answers = answers or {}
        self.calls: list[tuple[type[BaseModel] | None, Prompt]] = []
        self.events = events if events is not None else []

    def write_text(self, prompt: Prompt) -> str:
        self.calls.append((None, prompt))
        return self.text if isinstance(self.text, str) else self.text(prompt)

    def write_structured[Schema: BaseModel](self, prompt: Prompt, schema: type[Schema]) -> Schema:
        self.calls.append((schema, prompt))
        if schema is FactExtractionResponse:
            self.events.append("extract")
        answer = self.answers[schema]
        found = answer if isinstance(answer, BaseModel) else answer(prompt)
        assert isinstance(found, schema)
        return found

    def prompt_text(self) -> str:
        return "\n".join(f"{p.system}\n{p.user}" for _, p in self.calls)


def merge_script(args: Args) -> Callable[[Prompt], str]:
    """The merged background when the old one is in the prompt, else the snippet in the first person."""
    old = args.get("profile_background") or args["background"]
    return lambda prompt: args["merged"] if old in f"{prompt.system}{prompt.user}" else args["rewritten"]


def assessment_script(args: Args, fact_tag: str) -> Callable[[Prompt], AssessmentResponse]:
    """Assesses the fact under the number the prompt gives it."""

    def answer(prompt: Prompt) -> AssessmentResponse:
        found = re.search(rf"(\d+)\D{{0,20}}{fact_tag}\b", prompt.user)
        number = int(found.group(1)) if found else 0
        return AssessmentResponse(
            assessments=[EvidenceAssessment(fact_index=number, assessment=Assessment(args["assessment"]))],
            revised_opinion=args.get("revised"),
        )

    return answer


def make_tools(args: Args, events: list[str] | None = None) -> tuple[RecallTools, RuleReranker]:
    rules = [*([[args["query"], args["query_vector"]]] if "query" in args else []), *args.get("embed", [])]
    reranker = RuleReranker(args.get("rerank", []))
    tools = RecallTools(
        embedder=RuleEmbedder(rules, events),
        reranker=reranker,
        token_counter=WordTokens(),
        date_ranges=variant(args, date_ranges.DateRangeParser, official_date_ranges.OfficialDateRangeParser)(None),
        clock=lambda: NOW,
    )
    return tools, reranker


def fidelity(args: Args) -> Fidelity:
    return Fidelity(args.get("fidelity", "paper"))


def variant(args: Args, paper: Any, official: Any) -> Any:
    """Choose the module of the paper's method or the one that stands in for it in the authors' code."""
    return official if fidelity(args) is Fidelity.OFFICIAL else paper
