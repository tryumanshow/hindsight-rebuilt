def test_negative_rrf_k_is_rejected_by_name():
    import pytest

    from hindsight_memory.core.errors import InvalidArgumentError
    from hindsight_memory.ranking.fusion import fuse_rankings

    with pytest.raises(InvalidArgumentError, match="rrf_k"):
        fuse_rankings([["a"]], -1)
