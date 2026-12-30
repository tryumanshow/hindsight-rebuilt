"""The one exception hierarchy of the package."""

__all__ = [
    "BankNotFoundError",
    "HindsightError",
    "InvalidArgumentError",
    "MemoryClosedError",
    "ModelResponseError",
    "ModelUnavailableError",
    "RevisionConflictError",
    "StoreError",
]


class HindsightError(Exception):
    """Base of every error this package raises on purpose."""


class InvalidArgumentError(HindsightError, ValueError):
    """An argument has the wrong type, shape or range. The message names the argument."""


class BankNotFoundError(HindsightError, LookupError):
    """The named memory bank does not exist."""


class MemoryClosedError(HindsightError):
    """The memory was closed, so it does nothing any more. Its store can still be used."""


class ModelResponseError(HindsightError):
    """A model kept answering with something that does not fit the requested schema."""


class ModelUnavailableError(ModelResponseError):
    """No answer came at all: no credentials, no connection or no quota. The next request will fail as well."""


class StoreError(HindsightError):
    """The store could not complete an operation. Nothing was partly written."""


class RevisionConflictError(StoreError):
    """What a revision starts from was changed by somebody else meanwhile."""
