"""Compares embeddings."""

from collections.abc import Sequence

import numpy as np
from numpy.typing import NDArray

from hindsight_memory.core.checks import checked
from hindsight_memory.core.errors import InvalidArgumentError
from hindsight_memory.core.records import Embedding

__all__ = ["cosine_similarities"]


@checked
def cosine_similarities(vector: Embedding, others: Sequence[Embedding]) -> NDArray[np.float64]:
    """Compare one vector with many by angle.

    Args:
        vector: The vector.
        others: The vectors to compare it with.

    Returns:
        One cosine per other vector, 0.0 where either is zero.

    Raises:
        InvalidArgumentError: The vectors differ in size.

    """
    if any(other.shape != vector.shape for other in others):
        raise InvalidArgumentError(f"others must have the shape {vector.shape} of vector")
    if not len(others):
        return np.empty(0)
    matrix = np.asarray(others, dtype=np.float64)
    wanted = vector.astype(np.float64)
    norms = np.linalg.norm(matrix, axis=1) * np.linalg.norm(wanted)
    cosines = np.divide(matrix @ wanted, norms, out=np.zeros(len(matrix)), where=norms > 0)
    return np.clip(cosines, -1.0, 1.0)
