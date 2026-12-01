from __future__ import annotations

from typing import Any


class AppError(Exception):
    status_code = 500
    code = "internal_error"

    def __init__(self, message: str, *, details: Any = None):
        super().__init__(message)
        self.message = message
        self.details = details


class ValidationAppError(AppError):
    status_code = 422
    code = "validation_error"


class NotFoundAppError(AppError):
    status_code = 404
    code = "not_found"


class ConflictAppError(AppError):
    status_code = 409
    code = "conflict"


class DependencyUnavailableError(AppError):
    status_code = 503
    code = "dependency_unavailable"
