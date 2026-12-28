"""Live smoke check for a running TaxRecon deployment (plan 05 §16.4).

Usage:
    python scripts/smoke_live.py --base-url https://taxrecon-demo.onrender.com \
        --expect-version 0.1.0 --expect-revision <git-sha> --wait 600
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass

DEFAULT_TIMEOUT = 20.0
POLL_SECONDS = 5.0
SCRIPT_SRC = re.compile(r'<script[^>]+type="module"[^>]+src="(/assets/[^"]+)"')


@dataclass
class Response:
    status: int
    headers: dict[str, str]
    body: bytes


def fetch(url: str, *, method: str = "GET", timeout: float = DEFAULT_TIMEOUT) -> Response:
    request = urllib.request.Request(url, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as resp:
            headers = {k.lower(): v for k, v in resp.headers.items()}
            return Response(resp.status, headers, resp.read())
    except urllib.error.HTTPError as exc:
        headers = {k.lower(): v for k, v in exc.headers.items()}
        return Response(exc.code, headers, exc.read())


def fetch_json(url: str, *, method: str = "GET") -> tuple[Response, dict[str, object]]:
    resp = fetch(url, method=method)
    if resp.status != 200:
        raise AssertionError(f"{method} {url}: HTTP {resp.status}")
    payload = json.loads(resp.body)
    if not isinstance(payload, dict):
        raise AssertionError(f"{method} {url}: expected a JSON object")
    return resp, payload


def check_health(base: str, expect_version: str | None, expect_revision: str | None) -> None:
    _, body = fetch_json(f"{base}/api/v1/health")
    assert body.get("status") == "ok", f"health status is {body.get('status')!r}"
    if expect_version:
        assert body.get("version") == expect_version, (
            f"health version {body.get('version')!r} != expected {expect_version!r}"
        )
    if expect_revision:
        assert body.get("revision") == expect_revision, (
            f"health revision {body.get('revision')!r} != expected {expect_revision!r}"
        )


def check_ready(base: str) -> None:
    _, body = fetch_json(f"{base}/api/v1/ready")
    assert body.get("status") == "ready", f"readiness status is {body.get('status')!r}"


def _check_html(base: str, path: str) -> str:
    resp = fetch(f"{base}{path}")
    assert resp.status == 200, f"GET {path}: HTTP {resp.status}"
    assert resp.headers.get("content-type", "").startswith("text/html"), (
        f"GET {path}: content-type {resp.headers.get('content-type')!r}"
    )
    csp = resp.headers.get("content-security-policy", "")
    assert "default-src 'self'" in csp and "script-src 'self'" in csp, (
        f"GET {path}: CSP header missing or too loose: {csp!r}"
    )
    assert resp.headers.get("x-content-type-options") == "nosniff", (
        f"GET {path}: X-Content-Type-Options missing"
    )
    html = resp.body.decode("utf-8", errors="replace")
    assert 'id="root"' in html, f"GET {path}: not the SPA shell"
    assert "<script>" not in html, f"GET {path}: inline script would violate CSP"
    return html


def check_spa(base: str) -> None:
    home = _check_html(base, "/")
    _check_html(base, "/demo")
    match = SCRIPT_SRC.search(home)
    assert match, "GET /: no built module script found in index.html"
    asset = fetch(f"{base}{match.group(1)}")
    assert asset.status == 200, f"GET {match.group(1)}: HTTP {asset.status}"
    assert "javascript" in asset.headers.get("content-type", ""), (
        f"GET {match.group(1)}: content-type {asset.headers.get('content-type')!r}"
    )
    assert "immutable" in asset.headers.get("cache-control", ""), (
        f"GET {match.group(1)}: hashed asset is not cacheable"
    )
    theme = fetch(f"{base}/theme-init.js")
    assert theme.status == 200, f"GET /theme-init.js: HTTP {theme.status}"


def check_demo(base: str) -> None:
    _, state = fetch_json(f"{base}/api/v1/demo/enter", method="POST")
    assert state.get("demo") is True and state.get("synthetic") is True, "demo flags missing"
    exceptions = state.get("exceptions")
    assert isinstance(exceptions, list) and exceptions, "demo state has no exception cards"
    kpis = state.get("kpis")
    assert isinstance(kpis, dict) and kpis.get("matched", 0) > 0, "demo KPIs look empty"
    _, rerun = fetch_json(f"{base}/api/v1/demo/run", method="POST")
    assert rerun.get("demo") is True, "demo run did not return a demo payload"
    first = exceptions[0]
    assert isinstance(first, dict) and first.get("id"), "exception card has no id"
    card_id = urllib.parse.quote(str(first["id"]), safe="")
    _, detail = fetch_json(f"{base}/api/v1/demo/exceptions/{card_id}")
    assert detail.get("id") == first["id"], "exception detail id mismatch"
    _, again = fetch_json(f"{base}/api/v1/demo/state")
    assert len(again.get("exceptions", [])) == len(exceptions), "demo state changed after rerun"


def wait_for_health(
    base: str,
    expect_version: str | None,
    expect_revision: str | None,
    wait_seconds: float,
) -> None:
    deadline = time.monotonic() + wait_seconds
    last_error = "no attempt made"
    while True:
        try:
            check_health(base, expect_version, expect_revision)
            return
        except (AssertionError, urllib.error.URLError, OSError, json.JSONDecodeError) as exc:
            last_error = str(exc)
        if time.monotonic() >= deadline:
            raise AssertionError(f"service not healthy after {wait_seconds:.0f}s: {last_error}")
        time.sleep(POLL_SECONDS)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Smoke-check a live TaxRecon deployment.")
    parser.add_argument("--base-url", required=True, help="e.g. https://taxrecon-demo.onrender.com")
    parser.add_argument("--expect-version", default=None, help="expected /api/v1/health version")
    parser.add_argument("--expect-revision", default=None, help="expected /api/v1/health revision")
    parser.add_argument(
        "--wait",
        type=float,
        default=0.0,
        help="seconds to wait for health to report the expected build (cold start)",
    )
    args = parser.parse_args(argv)
    base = str(args.base_url).rstrip("/")

    if args.wait > 0:
        try:
            wait_for_health(base, args.expect_version, args.expect_revision, args.wait)
        except AssertionError as exc:
            print(f"FAIL wait-health: {exc}")
            return 1

    checks: list[tuple[str, Callable[[], None]]] = [
        ("health", lambda: check_health(base, args.expect_version, args.expect_revision)),
        ("ready", lambda: check_ready(base)),
        ("spa", lambda: check_spa(base)),
        ("demo", lambda: check_demo(base)),
    ]
    failed = 0
    for name, check in checks:
        try:
            check()
        except Exception as exc:
            failed += 1
            print(f"FAIL {name}: {exc}")
        else:
            print(f"PASS {name}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
