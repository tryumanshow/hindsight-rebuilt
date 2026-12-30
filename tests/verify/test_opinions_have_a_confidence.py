"""An opinion is a tuple with a confidence (Eq. 24 and §4.1). It is refused without one."""

from datetime import UTC, datetime

import numpy as np
import pytest

from hindsight_memory.core.errors import InvalidArgumentError
from hindsight_memory.core.profile import BankProfile
from hindsight_memory.core.records import Fact, Network
from hindsight_memory.store.in_process import InProcessMemoryStore


def test_opinion_requires_confidence() -> None:
    with pytest.raises(InvalidArgumentError, match="confidence"):
        Fact("o", "I favor tea", np.zeros(2, dtype=np.float32), Network.OPINION, datetime(2024, 6, 19, tzinfo=UTC))


def test_an_opinion_without_a_confidence_is_refused() -> None:
    now = datetime(2024, 5, 1, tzinfo=UTC)
    store = InProcessMemoryStore()
    store.save_profile("b", BankProfile("Ann"))
    with pytest.raises(ValueError, match="confidence"):
        store.add_facts("b", [Fact("o", "I think tea is best", np.ones(2, np.float32), Network.OPINION, now)], [], [])
