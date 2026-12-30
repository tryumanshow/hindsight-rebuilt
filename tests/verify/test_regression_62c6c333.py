def test_observation_with_confidence_is_refused():
    from datetime import UTC, datetime

    import numpy as np
    import pytest

    from hindsight_memory.core.records import Fact, Network

    with pytest.raises(ValueError):
        Fact(
            fact_id="o",
            text="Alice is an engineer",
            embedding=np.zeros(4, dtype=np.float32),
            network=Network.OBSERVATION,
            mentioned_at=datetime(2025, 1, 1, tzinfo=UTC),
            confidence=0.5,
        )
