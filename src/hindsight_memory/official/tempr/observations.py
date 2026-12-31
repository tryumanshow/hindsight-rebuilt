"""Summarizes entities while a conversation is retained, as the authors' code does."""

import logging
from collections import Counter
from collections.abc import Sequence
from typing import override

from hindsight_memory.core.checks import checked
from hindsight_memory.core.contracts import Prompt
from hindsight_memory.core.errors import ModelUnavailableError
from hindsight_memory.core.records import Entity, Fact
from hindsight_memory.official.config import OBSERVED_ENTITIES, OBSERVED_FACTS, OBSERVED_MINIMUM
from hindsight_memory.official.graph import event_date
from hindsight_memory.official.prompting.prompts import observation_prompt
from hindsight_memory.store.contract import OBSERVED_NETWORKS
from hindsight_memory.tempr import observations

__all__ = ["OfficialObservationWriter"]

logger = logging.getLogger(__name__)


@checked
class OfficialObservationWriter(observations.ObservationWriter):
    """Summarizes few entities, only well-known ones, from their recent facts."""

    def refresh_like_official(self, bank_id: str, new_facts: Sequence[Fact]) -> None:
        """Summarize the entities that new facts mention most.

        Args:
            bank_id: The bank.
            new_facts: Facts that were just stored.

        """
        mentions = Counter(entity_id for fact in new_facts for entity_id in fact.entity_ids)
        entities = {known.entity.entity_id: known.entity for known in self._store.list_entities(bank_id)}
        for entity_id, _ in mentions.most_common(OBSERVED_ENTITIES):
            facts = self._store.list_facts_about(bank_id, [entity_id], OBSERVED_NETWORKS)
            if len(facts) < OBSERVED_MINIMUM:
                continue
            recent = sorted(facts, key=event_date, reverse=True)[:OBSERVED_FACTS]
            try:
                if summary := self._summarize(entities[entity_id], recent):
                    self._store.replace_observations(bank_id, entity_id, summary)
            except ModelUnavailableError:  # the other entities would fail too
                logger.exception("could not summarize entity %s of bank %s", entity_id, bank_id)
                break
            except Exception:  # like the authors' code: whatever fails here, the conversation stays stored
                logger.exception("could not summarize entity %s of bank %s", entity_id, bank_id)

    @override
    def _write_prompt(self, entity: Entity, facts: Sequence[Fact]) -> Prompt:
        return observation_prompt(entity.name, facts)
