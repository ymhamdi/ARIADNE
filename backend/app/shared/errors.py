"""Unified error codes, ErrorResponse envelope, and domain exception class.

Contract reference: docs/contracts/error-handling.md
"""

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field

from app.shared.time import utc_now


class ErrorCode(str, Enum):
    VALIDATION_ERROR = "VALIDATION_ERROR"
    INVALID_STATE_TRANSITION = "INVALID_STATE_TRANSITION"
    AUTH_TOKEN_MISSING = "AUTH_TOKEN_MISSING"
    AUTH_TOKEN_INVALID = "AUTH_TOKEN_INVALID"
    ACCESS_DENIED_ROLE = "ACCESS_DENIED_ROLE"
    ACCESS_DENIED_RELATIONSHIP = "ACCESS_DENIED_RELATIONSHIP"
    ACCESS_DENIED_SCOPE = "ACCESS_DENIED_SCOPE"
    CONSENT_REVOKED_OR_EXPIRED = "CONSENT_REVOKED_OR_EXPIRED"
    AI_AUTONOMOUS_ACTION_BLOCKED = "AI_AUTONOMOUS_ACTION_BLOCKED"
    RESOURCE_NOT_FOUND = "RESOURCE_NOT_FOUND"
    DUPLICATE_RESOURCE = "DUPLICATE_RESOURCE"
    DOCUMENT_TOO_LARGE = "DOCUMENT_TOO_LARGE"
    UNSUPPORTED_MEDIA_TYPE = "UNSUPPORTED_MEDIA_TYPE"
    SCHEMA_CONSTRAINT_FAILED = "SCHEMA_CONSTRAINT_FAILED"
    RATE_LIMIT_EXCEEDED = "RATE_LIMIT_EXCEEDED"
    AI_PROVIDER_UNAVAILABLE = "AI_PROVIDER_UNAVAILABLE"


class ErrorDetail(BaseModel):
    code: ErrorCode
    message: str
    details: dict[str, Any] = Field(default_factory=dict)
    request_id: str
    timestamp: datetime = Field(default_factory=utc_now)


class ErrorResponse(BaseModel):
    error: ErrorDetail


class WaselCareError(Exception):
    """Structured application error translated into HTTP ErrorResponse."""

    def __init__(
        self,
        *,
        status_code: int,
        code: ErrorCode,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or {}
