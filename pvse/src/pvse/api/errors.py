"""RFC 7807 Problem Details error handlers.

Provides consistent error response format across all API endpoints.
"""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from starlette.status import (
    HTTP_400_BAD_REQUEST,
    HTTP_422_UNPROCESSABLE_ENTITY,
    HTTP_500_INTERNAL_SERVER_ERROR,
)

from pvse.observability.logging import get_logger

logger = get_logger("pvse.api.errors")


def add_error_handlers(app: FastAPI) -> None:
    """Register exception handlers on the FastAPI app."""

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        errors = []
        for error in exc.errors():
            errors.append(
                {
                    "code": "VALIDATION_ERROR",
                    "path": ".".join(str(loc) for loc in error.get("loc", [])),
                    "message": error.get("msg", "Validation failed"),
                }
            )

        return JSONResponse(
            status_code=HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "type": "https://pvse.dev/problems/validation-error",
                "title": "Validation Error",
                "status": 422,
                "detail": "Request validation failed",
                "instance": str(request.url.path),
                "errors": errors,
                "request_id": getattr(request.state, "request_id", None),
            },
        )

    @app.exception_handler(ValidationError)
    async def pydantic_validation_exception_handler(request: Request, exc: ValidationError) -> JSONResponse:
        errors = []
        for error in exc.errors():
            errors.append(
                {
                    "code": "PYDANTIC_VALIDATION_ERROR",
                    "path": ".".join(str(loc) for loc in error.get("loc", [])),
                    "message": error.get("msg", "Validation failed"),
                }
            )

        return JSONResponse(
            status_code=HTTP_400_BAD_REQUEST,
            content={
                "type": "https://pvse.dev/problems/pydantic-validation-error",
                "title": "Pydantic Validation Error",
                "status": 400,
                "detail": "Data validation failed",
                "instance": str(request.url.path),
                "errors": errors,
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception(
            "unhandled_exception",
            path=str(request.url.path),
            method=request.method,
            error_type=type(exc).__name__,
        )
        return JSONResponse(
            status_code=HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "type": "https://pvse.dev/problems/internal-server-error",
                "title": "Internal Server Error",
                "status": 500,
                "detail": "An unexpected error occurred",
                "instance": str(request.url.path),
            },
        )


__all__ = ["add_error_handlers"]