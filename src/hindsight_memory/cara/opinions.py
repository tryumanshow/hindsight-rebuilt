"""Forms opinions and moves them with new evidence (§5.4, §5.5, Eq. 24-26)."""

from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from typing import Final

from hindsight_memory.cara.verbalization import reflection_system_message
from hindsight_memory.core.checks import checked, require_open_unit_interval, require_unit_interval
from hindsight_memory.core.config import CONTRADICTION_STEPS, WRITE_ATTEMPTS, Settings
from hindsight_memory.core.contracts import Embedder, LanguageModel
from hindsight_memory.core.errors import RevisionConflictError, StoreError
from hindsight_memory.core.records import Fact, Network, dated_text
from hindsight_memory.prompting.prompts import assessment_prompt, opinion_formation_prompt
from hindsight_memory.prompting.schemas import (
    Assessment,
    AssessmentResponse,
    FormedOpinion,
    OpinionExtractionResponse,
)
from hindsight_memory.store.contract import MemoryStore, OpinionRevision, SearchScope

__all__ = ["JudgedOpinion", "OpinionKeeper", "form_opinions", "update_confidence"]


_MOVES: Final = {
    Assessment.REINFORCE: 1,
    Assessment.WEAKEN: -1,
    Assessment.CONTRADICT: -CONTRADICTION_STEPS,
    Assessment.NEUTRAL: 0,
}
_FIRST_PAGE: Final = 64  # [prod] not measured: most entities have fewer opinions, so one query is enough


@checked
def update_confidence(confidence: float, assessment: Assessment, step: float) -> float:
    """Move a confidence by one piece of evidence (Eq. 26).

    Args:
        confidence: The confidence before.
        assessment: How the evidence bears on the opinion.
        step: The step size, between 0 and 1.

    Returns:
        The confidence after, kept within [0, 1].

    """
    require_unit_interval("confidence", confidence)
    require_open_unit_interval("step", step)
    return min(max(confidence + _MOVES[assessment] * step, 0.0), 1.0)


@checked
def form_opinions(model: LanguageModel, query: str, answer: str) -> list[FormedOpinion]:
    """Extract the opinions an answer expresses (Appendix A.2).

    Args:
        model: Reads the answer.
        query: The question that was answered.
        answer: The answer.

    Returns:
        The opinions, none when the answer only states facts.

    """
    response = model.write_structured(opinion_formation_prompt(query, answer), OpinionExtractionResponse)
    return [opinion for opinion in response.opinions if opinion.opinion.strip()]


@checked
@dataclass(frozen=True, slots=True)
class JudgedOpinion:
    """An opinion with new evidence, and what the model says that evidence does to it."""

    opinion: Fact
    evidence: tuple[Fact, ...]
    change: Callable[[Fact], Fact]

    def find_revision(self) -> OpinionRevision | None:
        """Work out the new opinion.

        Returns:
            The opinion before and after, or None when the evidence changes nothing.

        """
        after = self.change(self.opinion)
        if (after.text, after.confidence) == (self.opinion.text, self.opinion.confidence):
            return None
        return OpinionRevision(self.opinion, after)


@checked
class OpinionKeeper:
    """Revises existing opinions when related facts arrive."""

    def __init__(self, store: MemoryStore, model: LanguageModel, embedder: Embedder, settings: Settings) -> None:
        """Create a keeper.

        Args:
            store: Holds the opinions.
            model: Judges how evidence bears on an opinion.
            embedder: Embeds an opinion again when its wording changes.
            settings: Step size and similarity threshold.

        """
        self._store = store
        self._model = model
        self._embedder = embedder
        self._settings = settings.opinions

    def find_candidates(self, bank_id: str, fact: Fact) -> list[Fact]:
        """Find opinions that share an entity with a fact or are similar to it (Eq. 25).

        Args:
            bank_id: The bank.
            fact: The new fact.

        Returns:
            The opinions, each once.

        """
        about = self._store.list_facts_about(bank_id, fact.entity_ids, [Network.OPINION]) if fact.entity_ids else []
        similar = self._list_similar(SearchScope(bank_id, Network.OPINION), fact)
        return list({opinion.fact_id: opinion for opinion in [*about, *similar]}.values())

    def reinforce(self, bank_id: str, new_facts: Sequence[Fact]) -> list[Fact]:
        """Revise every opinion the new facts bear on.

        Args:
            bank_id: The bank.
            new_facts: Facts that were just stored.

        Returns:
            The opinions that changed, as they are now.

        """

        def write(revisions: Sequence[OpinionRevision]) -> None:
            if revisions:
                self._store.add_facts(bank_id, [], [], [], revisions)

        _, revisions = self.store_revised(bank_id, self.judge(bank_id, new_facts), write)
        return [revision.after for revision in revisions]

    def store_revised[Stored](
        self, bank_id: str, judged: Sequence[JudgedOpinion], write: Callable[[Sequence[OpinionRevision]], Stored]
    ) -> tuple[Stored, list[OpinionRevision]]:
        """Write what the evidence does to opinions, and start over when somebody else changed the bank meanwhile.

        Args:
            bank_id: The bank.
            judged: The opinions the evidence bears on.
            write: Stores the revisions together with what else belongs to them, all or nothing.

        Returns:
            What `write` returned and the revisions it stored.

        Raises:
            StoreError: The bank kept changing. Nothing is stored then.

        """
        for _ in range(WRITE_ATTEMPTS):
            revisions = [revision for each in judged if (revision := each.find_revision())]
            try:
                return write(revisions), revisions
            except RevisionConflictError:
                judged = self.follow_changes(bank_id, judged)
        raise StoreError(f"bank {bank_id} kept changing while its opinions were being revised")

    def judge(self, bank_id: str, new_facts: Sequence[Fact]) -> list[JudgedOpinion]:
        """Ask the model what new facts mean for the opinions of a bank, without storing anything.

        Args:
            bank_id: The bank.
            new_facts: The facts. They need not be stored yet.

        Returns:
            Every opinion the facts bear on.

        """
        opinions: dict[str, Fact] = {}
        evidence: defaultdict[str, list[Fact]] = defaultdict(list)
        new_ids = {fact.fact_id for fact in new_facts}
        for fact in new_facts:
            for opinion in self.find_candidates(bank_id, fact):
                if opinion.fact_id not in new_ids:
                    opinions[opinion.fact_id] = opinion
                    evidence[opinion.fact_id].append(fact)
        return [self._judge(bank_id, opinion, tuple(evidence[key])) for key, opinion in opinions.items()]

    def follow_changes(self, bank_id: str, judged: Sequence[JudgedOpinion]) -> list[JudgedOpinion]:
        """Read judged opinions again after somebody else changed one.

        The evidence still counts, from where an opinion is now. Only one with a new wording is judged again.

        Args:
            bank_id: The bank.
            judged: The opinions as they were judged.

        Returns:
            Those that still exist, as they are now.

        """
        current = {
            fact.fact_id: fact for fact in self._store.list_facts(bank_id, [each.opinion.fact_id for each in judged])
        }
        followed = []
        for each in judged:
            opinion = current.get(each.opinion.fact_id)
            if opinion is None:
                continue
            is_same = opinion.text == each.opinion.text
            followed.append(replace(each, opinion=opinion) if is_same else self._judge(bank_id, opinion, each.evidence))
        return followed

    def _list_similar(self, scope: SearchScope, fact: Fact) -> list[Fact]:
        """Read every opinion above the similarity threshold, however many there are."""
        limit = _FIRST_PAGE
        while True:
            found = self._store.search_by_similarity(scope, fact.embedding, limit)
            similar = [ranked.fact for ranked in found if ranked.score > self._settings.similarity_threshold]
            if len(similar) < limit:
                return similar
            limit *= 2

    def _judge(self, bank_id: str, opinion: Fact, evidence: tuple[Fact, ...]) -> JudgedOpinion:
        """Ask the model what the evidence means for one opinion."""
        character = reflection_system_message(self._store.get_profile(bank_id))
        response = self._model.write_structured(assessment_prompt(opinion, evidence, character), AssessmentResponse)
        return JudgedOpinion(opinion, evidence, lambda current: self._apply(current, response, len(evidence)))

    def _reword(self, opinion: Fact, text: str, confidence: float) -> Fact:
        """Give an opinion a new wording and the vector that belongs to it."""
        (embedding,) = self._embedder.embed_texts([dated_text(text, opinion.occurred, opinion.mentioned_at)])
        return replace(opinion, text=text, confidence=confidence, embedding=embedding)

    def _apply(self, opinion: Fact, response: AssessmentResponse, evidence_count: int) -> Fact:
        """Move the confidence once per fact (Eq. 26) and take over a new wording when the evidence bears on it."""
        by_fact = {each.fact_index: each.assessment for each in response.assessments}
        assessments = [assessment for index, assessment in by_fact.items() if 0 <= index < evidence_count]
        confidence = opinion.confidence or 0.0
        for assessment in assessments:
            confidence = update_confidence(confidence, assessment, self._settings.step)
        text = (response.revised_opinion or "").strip()
        if not text or text == opinion.text or not {*assessments} - {Assessment.NEUTRAL}:
            return replace(opinion, confidence=confidence)
        return self._reword(opinion, text, confidence)
