from datetime import UTC


def test_negative_access_count_is_named():
    from datetime import datetime

    import numpy as np
    import pytest

    from hindsight_memory.core.errors import InvalidArgumentError
    from hindsight_memory.core.records import Fact, Network

    with pytest.raises(InvalidArgumentError, match="access_count"):
        Fact(
            fact_id="a",
            text="Alice hiked",
            embedding=np.ones(3, dtype=np.float32),
            network=Network.WORLD,
            mentioned_at=datetime(2025, 1, 1, tzinfo=UTC),
            access_count=-1,
        )
