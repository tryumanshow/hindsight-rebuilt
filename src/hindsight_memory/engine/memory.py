"""The three operations on a bank: retain, recall and reflect (§3.2, §6.1)."""

import logging
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from typing import ClassVar, Final, Self

from hindsight_memory.cara.backgrounds import merge_background
from hindsight_memory.cara.opinions import OpinionKeeper, form_opinions
from hindsight_memory.cara.reflection import answer_query
from hindsight_memory.core.checks import checked, require_text
from hindsight_memory.core.config import REFLECT_TOKEN_BUDGET, Fidelity, Settings
from hindsight_memory.core.contracts import LanguageModel
from hindsight_memory.core.errors import InvalidArgumentError, MemoryClosedError, ModelResponseError, StoreError
from hindsight_memory.core.profile import BankProfile
from hindsight_memory.core.records import Fact, Network, RankedFact
from hindsight_memory.engine.background import ObservationRefresher
from hindsight_memory.prompting.schemas import FormedOpinion
from hindsight_memory.store.contract import BankCopy, MemoryStore, OpinionRevision, ProfileRevision
from hindsight_memory.tempr.extraction import Conversation, FactExtractor, NarrativeFact, list_mentions
from hindsight_memory.tempr.observations import ObservationWriter
from hindsight_memory.tempr.retention import FactRecorder
from hindsight_memory.tempr.retrieval import Recaller, RecallOptions, RecallTools, Recollection

__all__ = ["HindsightMemory", "MemoryParts", "Reflection", "RetainOutcome"]


logger = logging.getLogger(__name__)

_OPINION_PAGE: Final = 500  # [prod] not measured: rows read at a time
_MERGE_ATTEMPTS: Final = 5  # [prod] not measured: each lost attempt means that another writer changed the profile


@checked
@dataclass(frozen=True, slots=True)
class RetainOutcome:
    """What one retain changed."""

    facts: tuple[Fact, ...]
    revised_opinions: tuple[Fact, ...]


@checked
@dataclass(frozen=True, slots=True)
class Reflection:
    """An answer, the opinions formed while giving it and the facts it rests on.

    `has_lost_opinions` tells that the opinions could not be formed or stored. The answer stands all the same.
    `transcripts` are the conversations that were read beside the facts, when the settings ask for them.
    """

    answer: str
    new_opinions: tuple[Fact, ...]
    facts: tuple[RankedFact, ...]
    has_lost_opinions: bool = False
    transcripts: tuple[str, ...] = ()


@checked
@dataclass(frozen=True, slots=True)
class MemoryParts:
    """What a memory is assembled from."""

    extractor: FactExtractor
    recorder: FactRecorder
    recaller: Recaller
    opinions: OpinionKeeper
    writer: ObservationWriter


@checked
class HindsightMemory:
    """Banks that remember conversations, find what matters and answer in character.

    Once it is closed, every operation on a bank raises `MemoryClosedError`.
    """

    fidelity: ClassVar[Fidelity] = Fidelity.PAPER

    def __init__(
        self, store: MemoryStore, model: LanguageModel, tools: RecallTools, settings: Settings | None = None
    ) -> None:
        """Assemble the memory.

        Args:
            store: Where the banks are.
            model: Extracts, judges, summarizes and answers.
            tools: The embedder, reranker, token counter, date parser and clock.
            settings: Limits and graph settings.

        Raises:
            InvalidArgumentError: The settings ask for the other fidelity, which `open_memory` chooses.

        """
        self._store = store
        self._model = model
        self._clock = tools.clock
        settings = settings or Settings(fidelity=self.fidelity)
        if settings.fidelity is not self.fidelity:
            raise InvalidArgumentError(f"settings ask for {settings.fidelity} and this memory follows {self.fidelity}")
        parts = self._make_parts(store, model, tools, settings)
        self._extractor = parts.extractor
        self._recorder = parts.recorder
        self._recaller = parts.recaller
        self._opinions = parts.opinions
        self._writer = parts.writer
        self._refresher = ObservationRefresher(parts.writer)
        self._keeps_transcripts = settings.extra_context.transcript_tokens > 0
        self._is_closed = False

    def __enter__(self) -> Self:
        """Return the memory itself."""
        return self

    def __exit__(self, *_: object) -> None:
        """Close the memory."""
        self.close()

    @property
    def store(self) -> MemoryStore:
        """Where the banks are, for saving, loading and deleting them."""
        return self._store

    def create_bank(self, bank_id: str, profile: BankProfile) -> bool:
        """Create a bank. One that exists stays as it is, so an application can call this at every start.

        Args:
            bank_id: The bank.
            profile: Name, disposition and background of its agent.

        Returns:
            False when there already is such a bank.

        Raises:
            InvalidArgumentError: The bank id or the agent's name is blank.

        """
        self._require_open()
        return self._store.create_bank(require_text("bank_id", bank_id), BankCopy(profile, (), (), (), frozenset()))

    def set_profile(self, bank_id: str, profile: BankProfile) -> None:
        """Create a bank, or replace the whole profile of its agent, with what `extend_background` added.

        Args:
            bank_id: The bank.
            profile: Name, disposition and background.

        Raises:
            InvalidArgumentError: The bank id or the agent's name is blank.

        """
        self._require_open()
        require_text("bank_id", bank_id)
        self._store.save_profile(bank_id, profile)

    def get_profile(self, bank_id: str) -> BankProfile:
        """Read who the agent of a bank is.

        Args:
            bank_id: The bank.

        Returns:
            The profile.

        Raises:
            BankNotFoundError: There is no such bank.

        """
        self._require_open()
        return self._read_profile(bank_id)

    def retain(self, bank_id: str, conversation: Conversation, background: str | None = None) -> RetainOutcome:
        """Remember a conversation and let it move existing opinions (Eq. 31).

        Args:
            bank_id: The bank.
            conversation: What was said, and when.
            background: Something new about the agent itself, merged into its background.

        Returns:
            The stored facts and the opinions they changed.

        Raises:
            BankNotFoundError: There is no such bank.
            InvalidArgumentError: The transcript is blank, `mentioned_at` has no time zone or `background` does not fit.
            ModelResponseError: The model never gave a usable answer. Nothing is stored then.
            StoreError: The store failed, or the bank kept changing meanwhile. Nothing is stored then.

        """
        self._require_open()
        if background is not None:
            self._check_background(background)
        self._read_profile(bank_id)
        narratives = self._extractor.extract_facts(conversation)
        prepared = self._recorder.prepare_facts(bank_id, narratives, conversation.context)
        if self._keeps_transcripts:
            prepared = replace(prepared, transcript=conversation.transcript)
        judged = self._opinions.judge(bank_id, prepared.facts)
        profile = self._merge_background(bank_id, background) if background is not None else None

        # Every answer of the model is in. What follows is one write, so that a failure leaves nothing behind.
        def write(revisions: Sequence[OpinionRevision]) -> list[Fact]:
            nonlocal profile
            if background is not None and profile and self._read_profile(bank_id) != profile.before:
                profile = self._merge_background(bank_id, background)
            return self._recorder.store_facts(bank_id, prepared, [*revisions, *([profile] if profile else [])])

        facts, revisions = self._opinions.store_revised(bank_id, judged, write)
        self._refresh_observations(bank_id, facts)
        return RetainOutcome(tuple(facts), tuple(revision.after for revision in revisions))

    def extend_background(self, bank_id: str, snippet: str) -> None:
        """Merge something new about the agent into its background (Eq. 27).

        Args:
            bank_id: The bank.
            snippet: What is new. It wins over what it contradicts.

        Raises:
            BankNotFoundError: There is no such bank.
            InvalidArgumentError: The snippet is blank.
            ModelResponseError: The model never gave a usable answer.
            StoreError: The profile kept changing meanwhile.

        """
        self._require_open()
        require_text("snippet", snippet)
        for _ in range(_MERGE_ATTEMPTS):
            revision = self._merge_background(bank_id, snippet)
            if self._store.save_profile(bank_id, revision.after, expected=revision.before):
                return
        raise StoreError(f"the profile of bank {bank_id} kept changing while its background was being merged")

    def delete_facts(self, bank_id: str, fact_ids: Sequence[str]) -> int:
        """Forget facts, and summarize the entities they mentioned again from what is left.

        Args:
            bank_id: The bank.
            fact_ids: The facts.

        Returns:
            How many facts existed.

        Raises:
            BankNotFoundError: There is no such bank.

        """
        self._require_open()
        count = self._store.delete_facts(bank_id, fact_ids)
        self._request_refresh(bank_id)
        return count

    def recall(
        self, bank_id: str, query: str, token_budget: int, options: RecallOptions | None = None
    ) -> list[RankedFact]:
        """Find the facts that matter for a query (Eq. 32), and catch up on stale observations in the background.

        Args:
            bank_id: The bank.
            query: What to look for.
            token_budget: The most tokens the returned texts may have together.
            options: Effort, networks and the moment the question was asked.

        Returns:
            Facts in order of relevance.

        Raises:
            BankNotFoundError: There is no such bank.
            InvalidArgumentError: The query is blank or the budget is below 1.

        """
        self._require_open()
        found = self._recaller.recall(require_text("bank_id", bank_id), query, token_budget, options)
        self._request_refresh(bank_id, should_retry=False)  # another process may have left stale entities behind
        return found

    def recollect(
        self, bank_id: str, query: str, token_budget: int, options: RecallOptions | None = None
    ) -> Recollection:
        """Recall what an answer is written from: the facts, and the extra context that the settings ask for.

        Args:
            bank_id: The bank.
            query: The question.
            token_budget: The most tokens the texts of the facts may have together. Extra context has its own limits.
            options: Effort, networks and the moment the question was asked.

        Returns:
            The facts, with the summaries of the entities they mention, and the conversations they come from.

        Raises:
            BankNotFoundError: There is no such bank.
            InvalidArgumentError: The query is blank or the budget is below 1.

        """
        options = options or RecallOptions()
        options = replace(options, networks=self._recaller.list_answer_networks(options.networks))
        return self._recaller.add_context(bank_id, self.recall(bank_id, query, token_budget, options))

    def reflect(
        self, bank_id: str, query: str, token_budget: int = REFLECT_TOKEN_BUDGET, options: RecallOptions | None = None
    ) -> Reflection:
        """Answer in the character of the bank and remember the opinions formed on the way (Eq. 34).

        Args:
            bank_id: The bank.
            query: The question.
            token_budget: The most tokens of facts to answer from. Extra context has its own limits.
            options: Effort, networks and the moment the question was asked, which the model is then told.

        Returns:
            The answer, the new opinions and the facts used.

        Raises:
            BankNotFoundError: There is no such bank.
            InvalidArgumentError: The query is blank or the budget is below 1.
            ModelResponseError: The model never gave a usable answer.

        """
        options = options or RecallOptions()
        found = self.recollect(bank_id, query, token_budget, options)
        answer = self._answer(self._read_profile(bank_id), query, found, options.asked_at)
        formed_at = options.asked_at or self._clock()
        opinions: list[Fact] = []
        has_lost_opinions = False
        try:
            formed = self._form_opinions(query, answer)
            narratives = [
                (
                    NarrativeFact(
                        each.opinion.strip(),
                        Network.OPINION,
                        formed_at,
                        mentions=list_mentions(each.entities, formed_at),
                    ),
                    each.confidence,
                )
                for each in formed
            ]
            opinions = self._recorder.record_opinions(bank_id, narratives, f"formed while answering: {query}")
        except (ModelResponseError, StoreError):  # the answer is there, whatever happens to the opinions
            logger.exception("bank %s did not keep the opinions of an answer", bank_id)
            has_lost_opinions = True
        self._request_refresh(bank_id)
        return Reflection(answer, tuple(opinions), found.facts, has_lost_opinions, found.transcripts)

    def list_opinions(self, bank_id: str) -> Sequence[Fact]:
        """Read every opinion of a bank with its present confidence.

        Args:
            bank_id: The bank.

        Returns:
            The opinions in order of id.

        """
        self._require_open()
        self._read_profile(bank_id)
        opinions: list[Fact] = []
        page = self._store.list_page(bank_id, "", limit=_OPINION_PAGE)
        while page:
            opinions += [fact for fact in page if fact.network is Network.OPINION]
            page = self._store.list_page(bank_id, page[-1].fact_id, limit=_OPINION_PAGE)
        return opinions

    def wait_for_observations(self, timeout_s: float, bank_id: str | None = None) -> bool:
        """Wait until the background work asked for so far is finished.

        Args:
            timeout_s: The longest wait.
            bank_id: Wait only for this bank.

        Returns:
            Whether it finished in time.

        Raises:
            InvalidArgumentError: The wait is negative, or longer than a thread can wait.

        """
        return self._refresher.wait_until_idle(timeout_s, bank_id)

    def close(self) -> None:
        """Stop the background work and the search threads. Unfinished entities stay stale in the store.

        A retain or an answer that is running may still finish. Only a search that has not started fails.
        """
        self._is_closed = True
        self._refresher.close()
        self._recaller.close()

    def _require_open(self) -> None:
        """Refuse a new operation once the memory is closed."""
        if self._is_closed:
            raise MemoryClosedError("the memory is closed")

    def _read_profile(self, bank_id: str) -> BankProfile:
        """Read a profile, also for an operation that was running when the memory closed."""
        return self._store.get_profile(require_text("bank_id", bank_id))

    def _check_background(self, background: str) -> None:
        """Refuse what cannot be merged while a conversation is retained."""
        require_text("background", background)

    def _merge_background(self, bank_id: str, snippet: str) -> ProfileRevision:
        """Ask the model for the background with something new in it, without storing it."""
        profile = self._read_profile(bank_id)
        return ProfileRevision(profile, replace(profile, background=self._merge(profile.background, snippet)))

    def _make_parts(
        self, store: MemoryStore, model: LanguageModel, tools: RecallTools, settings: Settings
    ) -> MemoryParts:
        """Make what the operations consist of."""
        return MemoryParts(
            FactExtractor(model),
            FactRecorder(store, tools.embedder, settings.entity_match_threshold),
            Recaller(store, tools, settings),
            OpinionKeeper(store, model, tools.embedder, settings),
            ObservationWriter(store, model, tools.embedder, tools.clock, tools.token_counter, settings.summaries),
        )

    def _refresh_observations(self, bank_id: str, facts: Sequence[Fact]) -> None:
        """Bring the observations up to date after facts were stored."""
        self._request_refresh(bank_id)

    def _request_refresh(self, bank_id: str, should_retry: bool = True) -> None:
        """Have stale entities summarized in the background."""
        self._refresher.request_refresh(bank_id, should_retry=should_retry)

    def _answer(self, profile: BankProfile, query: str, found: Recollection, asked_at: datetime | None) -> str:
        """Answer from what was recalled."""
        if asked_at:  # "last week" means nothing without the day it was asked
            query = f"{query}\n(asked on {asked_at:%A, %B %d, %Y})"
        return answer_query(self._model, profile, query, found.facts, found.transcripts)

    def _form_opinions(self, query: str, answer: str) -> list[FormedOpinion]:
        """Find the opinions in an answer."""
        return form_opinions(self._model, query, answer)

    def _merge(self, background: str, snippet: str) -> str:
        """Merge something new into a background."""
        return merge_background(self._model, background, snippet)
