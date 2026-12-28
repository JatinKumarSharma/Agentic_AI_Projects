"""Exception classes and the API error envelope (plan 05 §6)."""

from __future__ import annotations

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_404_NOT_FOUND,
    HTTP_413_REQUEST_ENTITY_TOO_LARGE,
    HTTP_422_UNPROCESSABLE_ENTITY,
    HTTP_500_INTERNAL_SERVER_ERROR,
    HTTP_507_INSUFFICIENT_STORAGE,
)

from taxrecon.obs.logging import request_id_var


class TaxReconError(Exception):
    """Base class for domain errors surfaced with a stable code."""

    status_code = HTTP_400_BAD_REQUEST
    code = "bad_request"

    def __init__(self, message: str, *, details: dict[str, object] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


class IngestError(TaxReconError):
    status_code = HTTP_422_UNPROCESSABLE_ENTITY
    code = "ingest_rejected"


class UploadTooLargeError(TaxReconError):
    status_code = HTTP_413_REQUEST_ENTITY_TOO_LARGE
    code = "upload_too_large"


class StorageLimitReachedError(TaxReconError):
    status_code = HTTP_507_INSUFFICIENT_STORAGE
    code = "storage_limit_reached"


class ExceptionNotFoundError(TaxReconError):
    status_code = HTTP_404_NOT_FOUND
    code = "not_found"


def error_response(
    status_code: int, code: str, message: str, details: object = None
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "error": {
                "code": code,
                "message": message,
                "details": details,
                "request_id": request_id_var.get(),
            }
        },
    )


async def domain_error_handler(request: Request, exc: TaxReconError) -> JSONResponse:
    return error_response(exc.status_code, exc.code, exc.message, exc.details)


async def validation_error_handler(request: Request, exc: Exception) -> JSONResponse:
    details = exc.errors() if isinstance(exc, RequestValidationError) else None
    return error_response(
        HTTP_422_UNPROCESSABLE_ENTITY, "validation_error", "Request validation failed", details
    )


async def http_error_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    code = "not_found" if exc.status_code == HTTP_404_NOT_FOUND else "http_error"
    return error_response(exc.status_code, code, str(exc.detail))


async def unhandled_error_handler(request: Request, exc: Exception) -> JSONResponse:
    return error_response(
        HTTP_500_INTERNAL_SERVER_ERROR, "internal_error", "Unexpected server error"
    )
