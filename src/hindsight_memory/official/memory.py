"""The three operations on a bank as the authors' code does them."""

import logging
from collections.abc import Sequence
from dataclasses import replace
from datetime import datetime
from typing import ClassVar, Final, override

from hindsight_memory.core.checks import checked
from hindsight_memory.core.config import REFLECT_TOKEN_BUDGET, Fidelity, Settings
from hindsight_memory.core.contracts import LanguageModel
from hindsight_memory.core.errors import InvalidArgumentError, StoreError
from hindsight_memory.core.profile import BankProfile
from hindsight_memory.core.records import Fact, Network
from hindsight_memory.engine import memory
from hindsight_memory.engine.memory import MemoryParts, Reflection
from hindsight_memory.official.cara.backgrounds import merge_background
from hindsight_memory.official.cara.opinions import OfficialOpinionKeeper, form_opinions
from hindsight_memory.official.cara.reflection import answer_query
from hindsight_memory.official.tempr.extraction import OfficialFactExtractor
from hindsight_memory.official.tempr.observations import OfficialObservationWriter
from hindsight_memory.official.tempr.retention import OfficialFactRecorder
from hindsight_memory.official.tempr.retrieval import OfficialRecaller
from hindsight_memory.prompting.schemas import FormedOpinion
from hindsight_memory.store.contract import MemoryStore
from hindsight_memory.tempr.retrieval import RecallOptions, RecallTools, Recollection

__all__ = ["OfficialHindsightMemory"]

logger = logging.getLogger(__name__)

_REFLECT_NETWORKS: Final = (Network.WORLD, Network.EXPERIENCE, Network.OPINION)


@checked
class OfficialHindsightMemory(memory.HindsightMemory):
    """A memory that follows the authors' code. Its store and date parser come from this package too."""

    fidelity: ClassVar[Fidelity] = Fidelity.OFFICIAL
    _writer: OfficialObservationWriter

    @override
    def reflect(
        self, bank_id: str, query: str, token_budget: int = REFLECT_TOKEN_BUDGET, options: RecallOptions | None = None
    ) -> Reflection:
        """Answer without the observations, and store the opinions formed on the way without returning them.

        Args:
            bank_id: The bank.
            query: The question.
            token_budget: The most tokens of memory to answer from.
            options: Effort and the moment the question was asked. The networks are fixed.

        Returns:
            The answer and the facts used.

        Raises:
            BankNotFoundError: There is no such bank.
            InvalidArgumentError: The query is blank or the budget is below 1.
            ModelResponseError: The model never gave a usable answer.

        """
        options = replace(options or RecallOptions(), networks=_REFLECT_NETWORKS)
        return replace(super().reflect(bank_id, query, token_budget, options), new_opinions=())

    @override
    def _make_parts(
        self, store: MemoryStore, model: LanguageModel, tools: RecallTools, settings: Settings
    ) -> MemoryParts:
        return MemoryParts(
            OfficialFactExtractor(model),
            OfficialFactRecorder(store, tools.embedder, settings.entity_match_threshold),
            OfficialRecaller(store, tools, settings),
            OfficialOpinionKeeper(store, model, tools.embedder, settings),
            OfficialObservationWriter(
                store, model, tools.embedder, tools.clock, tools.token_counter, settings.summaries
            ),
        )

    @override
    def _check_background(self, background: str) -> None:
        """Refuse every background: it has its own operation, `extend_background`."""
        raise InvalidArgumentError("background is not part of retain in the official code: use extend_background")

    @override
    def _refresh_observations(self, bank_id: str, facts: Sequence[Fact]) -> None:
        """Summarize at once. The facts are stored, whatever happens to the observations."""
        try:
            self._writer.refresh_like_official(bank_id, facts)
        except StoreError:
            logger.exception("bank %s did not get the observations of a conversation", bank_id)

    @override
    def _request_refresh(self, bank_id: str, should_retry: bool = True) -> None:
        """Do nothing: observations are only made while a conversation is retained."""

    @override
    def _answer(self, profile: BankProfile, query: str, found: Recollection, asked_at: datetime | None) -> str:
        """Answer from the facts. The model is not told when the question was asked."""
        return answer_query(self._model, profile, query, found.facts)

    @override
    def _form_opinions(self, query: str, answer: str) -> list[FormedOpinion]:
        return form_opinions(self._model, query, answer)

    @override
    def _merge(self, background: str, snippet: str) -> str:
        return merge_background(self._model, background, snippet)
