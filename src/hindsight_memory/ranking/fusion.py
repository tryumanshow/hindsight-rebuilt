"""Merges ranked lists and cuts the outcome to a token budget (§4.2.3, §4.2.5)."""

from bisect import bisect_right
from collections.abc import Hashable, Sequence

from hindsight_memory.core.checks import checked, require_positive
from hindsight_memory.core.contracts import TokenCounter
from hindsight_memory.core.errors import InvalidArgumentError
from hindsight_memory.core.records import RankedFact

__all__ = ["cut_to_tokens", "fit_token_budget", "fuse_rankings"]


@checked
def fuse_rankings[Key: Hashable](rankings: Sequence[Sequence[Key]], rrf_k: int) -> list[tuple[Key, float]]:
    """Merge ranked lists by reciprocal rank (Eq. 15).

    Args:
        rankings: The lists, best first. A key missing from a list simply gains nothing from it.
        rrf_k: The constant added to every rank.

    Returns:
        Every key with its score, best first. Equal scores keep the order of first appearance.

    Raises:
        InvalidArgumentError: The constant is below 1.

    """
    require_positive("rrf_k", rrf_k)
    scores: dict[Key, float] = {}
    for ranking in rankings:
        for rank, key in enumerate(dict.fromkeys(ranking), start=1):
            scores[key] = scores.get(key, 0.0) + 1.0 / (rrf_k + rank)
    return sorted(scores.items(), key=lambda pair: -pair[1])


@checked
def fit_token_budget(ranking: Sequence[RankedFact], token_budget: int, counter: TokenCounter) -> list[RankedFact]:
    """Keep facts from the top until the next one would exceed the budget (Eq. 17).

    Args:
        ranking: The facts, best first.
        token_budget: The most tokens the kept texts may have together.
        counter: Counts the tokens of a text.

    Returns:
        The longest prefix that fits.

    Raises:
        InvalidArgumentError: The budget is below 1.

    """
    require_positive("token_budget", token_budget)
    used = 0
    for position, ranked in enumerate(ranking):
        used += counter.count_tokens(ranked.fact.text)
        if used > token_budget:
            return list(ranking[:position])
    return list(ranking)


@checked
def cut_to_tokens(text: str, token_budget: int, counter: TokenCounter) -> str:
    """Keep the beginning of a text that fits a token budget.

    Args:
        text: The text.
        token_budget: The most tokens to keep.
        counter: Counts the tokens of a text.

    Returns:
        The text itself when it fits, otherwise its beginning.

    Raises:
        InvalidArgumentError: The budget is negative.

    """
    if token_budget < 0:
        raise InvalidArgumentError(f"token_budget must not be below 0, not {token_budget}")
    if counter.count_tokens(text) <= token_budget:
        return text
    # The first length that is too long, less one.
    lengths = range(len(text) + 1)
    return text[: bisect_right(lengths, token_budget, key=lambda length: counter.count_tokens(text[:length])) - 1]
