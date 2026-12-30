"""Who the agent of a bank is: name, disposition and background."""

from dataclasses import dataclass, field

from hindsight_memory.core.checks import checked, require_text, require_unit_interval
from hindsight_memory.core.errors import InvalidArgumentError

__all__ = ["BankProfile", "Disposition"]


TRAIT_LEVELS = range(1, 5 + 1)  # [paper] §5.2.1 Eq. 18


@checked
@dataclass(frozen=True, slots=True)
class Disposition:
    """The behavioral profile. Traits run from 1 to 5 and bias strength from 0 to 1."""

    skepticism: int = 3  # [paper] §7.3 neutral
    literalism: int = 3  # [paper] §7.3 neutral
    empathy: int = 3  # [paper] §7.3 neutral
    bias_strength: float = 0.5  # [ours] the paper's "moderate influence" is the middle of the range

    def __post_init__(self) -> None:
        """Check the ranges.

        Raises:
            InvalidArgumentError: A trait is not an integer from 1 to 5, or the bias strength is outside [0, 1].

        """
        for trait in ("skepticism", "literalism", "empathy"):
            level = getattr(self, trait)
            if isinstance(level, bool) or not isinstance(level, int) or level not in TRAIT_LEVELS:
                raise InvalidArgumentError(f"{trait} must be an integer from 1 to 5, not {level!r}")
        require_unit_interval("bias_strength", self.bias_strength)


@checked
@dataclass(frozen=True, slots=True)
class BankProfile:
    """The identity and disposition of one bank."""

    name: str
    disposition: Disposition = field(default_factory=Disposition)
    background: str = ""

    def __post_init__(self) -> None:
        """Check the name.

        Raises:
            InvalidArgumentError: The name is blank.

        """
        require_text("name", self.name)
