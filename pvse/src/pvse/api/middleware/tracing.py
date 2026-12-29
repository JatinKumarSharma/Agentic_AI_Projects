"""Distributed tracing middleware using OpenTelemetry."""

from opentelemetry import trace
from opentelemetry.propagate import extract
from typing import Any, cast
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from pvse.observability.tracing import get_tracer


class TracingMiddleware(BaseHTTPMiddleware):
    """Extracts trace context from incoming requests and creates spans."""

    async def dispatch(self, request: Request, call_next: Any) -> Response:
        ctx = extract(request.headers)
        tracer = trace.get_tracer("pvse.api.middleware.tracing")
        with tracer.start_as_current_span(
            f"HTTP {request.method} {request.url.path}",
            context=ctx,
        ) as span:
            span.set_attribute("http.method", request.method)
            span.set_attribute("http.url", str(request.url))
            span.set_attribute("http.route", request.url.path)
            response = await call_next(request)
            span.set_attribute("http.status_code", response.status_code)
            return cast(Response, response)


__all__ = ["TracingMiddleware"]