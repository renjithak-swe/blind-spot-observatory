"""Errors shared by the engine, the child runner and the operations."""


class OperationError(Exception):
    """A failure the operation understands. `retryable` says whether another attempt may succeed."""

    def __init__(self, code: str, message: str, *, retryable: bool) -> None:
        super().__init__(message)
        self.code = code
        self.retryable = retryable
