"""Custom error hierarchy for Atlas Copilot.

The hierarchy lets callers distinguish recoverable problems (bad input,
invalid state transitions) from fatal/internal ones:

- ``ValidationError`` / ``InvalidStateTransitionError`` are recoverable —
  the caller can fix the input or retry with a different state.
- ``AtlasInternalError`` signals an unexpected failure that should not be
  swallowed.
"""


class AtlasError(Exception):
    """Base class for all Atlas Copilot errors."""


class ValidationError(AtlasError, ValueError):
    """Recoverable: input failed domain validation."""


class NotFoundError(AtlasError):
    """Recoverable: a referenced entity does not exist."""


class InvalidStateTransitionError(AtlasError):
    """Recoverable: an operation is not allowed in the current state."""


class AtlasInternalError(AtlasError):
    """Fatal: an unexpected internal failure."""
