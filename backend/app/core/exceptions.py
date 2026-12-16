"""Domain exceptions for clean HTTP error mapping."""

from __future__ import annotations


class DomainError(Exception):
    def __init__(self, message: str, status_code: int = 400, code: str = "DOMAIN_ERROR") -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code


class EntityNotFoundError(DomainError):
    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=404, code="NOT_FOUND")


class ValidationDomainError(DomainError):
    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=422, code="VALIDATION_ERROR")


class RepositoryUnavailableError(DomainError):
    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=503, code="REPOSITORY_UNAVAILABLE")
