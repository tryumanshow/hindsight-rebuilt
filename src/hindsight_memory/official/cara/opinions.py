"""Revises opinions as the authors' code does: the model writes the new confidence itself."""

import logging
import re
from collections.abc import Callable, Sequence
from dataclasses import replace
from typing import Final, override

from hindsight_memory.cara import opinions
from hindsight_memory.cara.opinions import JudgedOpinion
from hindsight_memory.core.checks import checked
from hindsight_memory.core.contracts import LanguageModel
from hindsight_memory.core.errors import ModelResponseError, ModelUnavailableError
from hindsight_memory.core.records import Fact, Network
from hindsight_memory.official.prompting.prompts import official_revision_prompt, opinion_formation_prompt
from hindsight_memory.official.prompting.schemas import OfficialRevision
from hindsight_memory.prompting.schemas import FormedOpinion, OpinionExtractionResponse

__all__ = ["OfficialOpinionKeeper", "form_opinions"]

logger = logging.getLogger(__name__)

_NOTICEABLE: Final = 0.01  # [official] hindsight-api/hindsight_api/engine/memory_engine.py@fcea8af
# How the authors' code tells who holds an opinion.  [official] hindsight_api/engine/search/think_utils.py@fcea8af
_FIRST_PERSON: Final = ("I think", "I believe", "I feel", "In my view", "I've come to believe", "Previously I")
_THIRD_PERSON: Final = re.compile(
    r"^(?:The speaker|The user|They|It is believed) (believes?|thinks?|feels?|says|asserts?|considers?)(.*)$",
    re.IGNORECASE,
)


@checked
def form_opinions(model: LanguageModel, query: str, answer: str) -> list[FormedOpinion]:
    """Extract the opinions an answer expresses, and put into the first person what the model did not.

    Args:
        model: Reads the answer.
        query: The question that was answered.
        answer: The answer.

    Returns:
        The opinions, none when the answer only states facts.

    """
    response = model.write_structured(opinion_formation_prompt(query, answer), OpinionExtractionResponse)
    return [
        opinion.model_copy(update={"opinion": _as_own_view(opinion.opinion)})
        for opinion in response.opinions
        if opinion.opinion.strip()
    ]


def _as_own_view(opinion: str) -> str:
    """Write an opinion as one of the speaker's own."""
    if other := _THIRD_PERSON.match(opinion):
        verb, rest = other.groups()
        opinion = f"I {verb.removesuffix('s')}{rest}"
    if opinion.startswith(_FIRST_PERSON):
        return opinion
    return f"I believe that {opinion[0].lower()}{opinion[1:]}"


@checked
class OfficialOpinionKeeper(opinions.OpinionKeeper):
    """Revises opinions that share an entity with a new fact."""

    @override
    def find_candidates(self, bank_id: str, fact: Fact) -> list[Fact]:
        """Find opinions that share an entity with a fact, however similar others are.

        Args:
            bank_id: The bank.
            fact: The new fact.

        Returns:
            The opinions.

        """
        return self._store.list_facts_about(bank_id, fact.entity_ids, [Network.OPINION]) if fact.entity_ids else []

    @override
    def _judge(self, bank_id: str, opinion: Fact, evidence: tuple[Fact, ...]) -> JudgedOpinion:
        return JudgedOpinion(opinion, evidence, self._ask_for_change(bank_id, opinion, evidence))

    def _ask_for_change(self, bank_id: str, opinion: Fact, evidence: Sequence[Fact]) -> Callable[[Fact], Fact]:
        """Let the model write the new confidence itself. An opinion it fails on stays as it is."""
        shared = {entity_id for fact in evidence for entity_id in fact.entity_ids}.intersection(opinion.entity_ids)
        known = (each.entity for each in self._store.list_entities(bank_id))
        names = [entity.name for entity in known if entity.entity_id in shared]
        prompt = official_revision_prompt(opinion, evidence, ", ".join(names))
        try:
            revision = self._model.write_structured(prompt, OfficialRevision)
        except ModelUnavailableError:
            raise
        except ModelResponseError:
            logger.exception("could not judge opinion %s of bank %s", opinion.fact_id, bank_id)
            return lambda current: current
        return lambda current: self._take_over(current, revision)

    def _take_over(self, opinion: Fact, revision: OfficialRevision) -> Fact:
        """Use the confidence and the wording the model wrote itself."""
        if revision.action == "update" and (text := (revision.new_opinion_text or "").strip()):
            return replace(opinion, text=text, confidence=revision.new_confidence)  # its vector stays the old one
        if revision.action == "keep" and abs(revision.new_confidence - (opinion.confidence or 0.0)) < _NOTICEABLE:
            return opinion
        return replace(opinion, confidence=revision.new_confidence)
