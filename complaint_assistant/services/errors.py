"""Errors and failure injection shared by all mock back-end services."""
from __future__ import annotations


class ServiceError(Exception):
    """Raised when a mock back-end service is unavailable or fails.

    The dialogue manager catches this and tells the user the action did NOT happen.
    `status_code` mimics the HTTP status a real back end would have returned, and
    `retryable` tells the caller whether trying the same call again makes sense.
    """

    def __init__(self, service: str, message: str, status_code: int = 503, retryable: bool = True):
        super().__init__(f"{service}: {message}")
        self.service = service
        self.message = message
        self.status_code = status_code
        self.retryable = retryable


class FailureInjectionMixin:
    """Deterministic failure injection, used to test and demo honest error handling.

    A service sets SERVICE_NAME / FAILURE_MESSAGE and calls `_maybe_fail()` at the top
    of every API method that a real network back end could fail on. `fail_next` holds
    the number of upcoming calls that should fail; each injected failure consumes one,
    so the call after the failure succeeds again (which is what lets retries work).
    """

    SERVICE_NAME = "service"
    FAILURE_MESSAGE = "Service is temporarily unavailable."

    fail_next: int = 0

    def inject_failures(self, count: int = 1) -> None:
        """Arrange for the next `count` service calls to fail."""
        self.fail_next += count

    def _maybe_fail(self) -> None:
        if self.fail_next > 0:
            self.fail_next -= 1
            raise ServiceError(self.SERVICE_NAME, self.FAILURE_MESSAGE)
