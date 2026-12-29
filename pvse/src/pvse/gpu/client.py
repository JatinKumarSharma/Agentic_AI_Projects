"""Minimal Kaggle Kernels API client: verify, push a private GPU script, poll, download output."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

import httpx

from .config import KaggleAuth

DEFAULT_BASE_URL = "https://www.kaggle.com"
USER_AGENT = "pvse-gpu/1.0"


class KaggleAPIError(RuntimeError):
    def __init__(self, message: str, status_code: Optional[int] = None):
        super().__init__(message)
        self.status_code = status_code


@dataclass(frozen=True)
class KernelState:
    state: str
    raw: str = ""
    failure_message: str = ""

    @property
    def done(self) -> bool:
        return self.state in ("complete", "error", "canceled")


def normalize_state(raw: Any) -> str:
    text = str(raw or "").strip().lower()
    if "." in text:
        text = text.rsplit(".", 1)[-1]
    if text in ("queued", "new_script", "new_notebook", "pending"):
        return "queued"
    if text == "running":
        return "running"
    if text in ("complete", "completed", "success"):
        return "complete"
    if text in ("error", "failed", "failure"):
        return "error"
    if text.startswith("cancel"):
        return "canceled"
    return text or "unknown"


def _error_text(response: httpx.Response) -> str:
    try:
        body = response.json()
    except Exception:
        body = None
    if isinstance(body, dict):
        for key in ("errorMessage", "message", "error", "errors"):
            value = body.get(key)
            if value:
                if isinstance(value, list):
                    return "; ".join(str(v) for v in value)[:400]
                return str(value)[:400]
    return (response.text or "").strip()[:400] or response.reason_phrase or "request failed"


class KaggleClient:
    def __init__(
        self,
        auth: KaggleAuth,
        *,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = 30.0,
        poll_timeout: float = 15.0,
        transport: Optional[httpx.BaseTransport] = None,
    ):
        self.auth = auth
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.poll_timeout = poll_timeout
        self._transport = transport

    def _request(self, method: str, path: str, *, timeout: Optional[float] = None, **kwargs: Any) -> httpx.Response:
        headers = dict(kwargs.pop("headers", {}))
        headers.setdefault("User-Agent", USER_AGENT)
        auth = None
        if self.auth.token:
            headers["Authorization"] = f"Bearer {self.auth.token}"
        else:
            auth = httpx.BasicAuth(self.auth.username, self.auth.key)
        try:
            with httpx.Client(
                base_url=self.base_url,
                timeout=timeout or self.timeout,
                auth=auth,
                headers=headers,
                transport=self._transport,
                follow_redirects=True,
            ) as client:
                return client.request(method, path, **kwargs)
        except httpx.HTTPError as exc:
            raise KaggleAPIError(f"Could not reach Kaggle: {type(exc).__name__}: {exc}") from exc

    def verify(self) -> dict[str, Any]:
        """Check that the credentials are accepted (lists one kernel)."""
        try:
            response = self._request(
                "GET",
                "/api/v1/kernels/list",
                params={"userName": self.auth.username, "page": 1, "pageSize": 1},
            )
        except KaggleAPIError as exc:
            return {"ok": False, "error": str(exc)}
        if response.status_code in (401, 403):
            return {"ok": False, "error": "Kaggle rejected these credentials (unauthorized)."}
        if response.status_code >= 400:
            return {"ok": False, "error": f"Kaggle answered {response.status_code}: {_error_text(response)}"}
        return {"ok": True, "username": self.auth.username}

    def push(
        self,
        slug: str,
        source: str,
        *,
        title: Optional[str] = None,
        enable_gpu: bool = True,
        enable_internet: bool = False,
    ) -> dict[str, Any]:
        body = {
            "slug": f"{self.auth.username}/{slug}",
            "newTitle": title or slug,
            "text": source,
            "language": "python",
            "kernelType": "script",
            "isPrivate": True,
            "enableGpu": bool(enable_gpu),
            "enableInternet": bool(enable_internet),
            "datasetDataSources": [],
            "competitionDataSources": [],
            "kernelDataSources": [],
            "modelDataSources": [],
        }
        response = self._request("POST", "/api/v1/kernels/push", json=body)
        if response.status_code >= 400:
            raise KaggleAPIError(
                f"Kaggle refused the render job ({response.status_code}): {_error_text(response)}",
                status_code=response.status_code,
            )
        payload: Any = None
        try:
            payload = response.json()
        except Exception:
            payload = None
        if isinstance(payload, dict):
            err = payload.get("errorMessage") or payload.get("error")
            if err:
                raise KaggleAPIError(f"Kaggle refused the render job: {str(err)[:400]}")
        return payload if isinstance(payload, dict) else {"ok": True}

    def status(self, slug: str) -> KernelState:
        response = self._request(
            "GET",
            "/api/v1/kernels/status",
            params={"userName": self.auth.username, "kernelSlug": slug},
            timeout=self.poll_timeout,
        )
        if response.status_code >= 400:
            raise KaggleAPIError(
                f"Kaggle status check failed ({response.status_code}): {_error_text(response)}",
                status_code=response.status_code,
            )
        try:
            payload = response.json()
        except Exception as exc:
            raise KaggleAPIError("Kaggle status answer was not JSON") from exc
        if not isinstance(payload, dict):
            raise KaggleAPIError("Kaggle status answer had an unexpected shape")
        raw = payload.get("status", "")
        message = payload.get("failureMessage") or payload.get("failure_message") or ""
        return KernelState(state=normalize_state(raw), raw=str(raw), failure_message=str(message or ""))

    def output_zip(self, slug: str) -> bytes:
        attempts = [
            ("/api/v1/kernels/output", {"userName": self.auth.username, "kernelSlug": slug}),
            (f"/api/v1/kernels/output/download/{self.auth.username}/{slug}", None),
        ]
        last_error = "no output"
        for path, params in attempts:
            response = self._request("GET", path, params=params, timeout=max(self.timeout, 120.0))
            if response.status_code == 404:
                last_error = f"output not found ({response.status_code})"
                continue
            if response.status_code >= 400:
                raise KaggleAPIError(
                    f"Could not download the Kaggle output ({response.status_code}): {_error_text(response)}",
                    status_code=response.status_code,
                )
            content = response.content
            if content[:2] != b"PK":
                last_error = "Kaggle output was not a zip file"
                continue
            return content
        raise KaggleAPIError(f"Could not download the Kaggle output: {last_error}")
