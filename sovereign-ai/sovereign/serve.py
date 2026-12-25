"""Local HTTP inference endpoint (loopback only, stdlib http.server).

Reuses the same prompt template, answer parser and backends as the eval
harness, so a served answer is exactly what an eval run measures.

    python -m sovereign.serve --model-path models/Qwen3-0.6B --port 8000
    curl -X POST http://127.0.0.1:8000/answer -H "Content-Type: application/json" \
         -d '{"question": "Does X reduce Y?", "context": "..."}'
"""

from __future__ import annotations

import argparse
import ipaddress
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .backends import Backend, make_backend
from .config import ConfigError, Settings, load_settings
from .dataset import Example, build_prompt, parse_answer

MAX_BODY_BYTES = 1_000_000


def _is_loopback(host: str) -> bool:
    if host == "localhost":
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def _make_handler(backend: Backend, settings: Settings, max_new_tokens: int):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, status: int, payload: dict) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:  # noqa: N802 (http.server API)
            if self.path == "/health":
                self._send(200, {"status": "ok", "backend": backend.name})
            else:
                self._send(404, {"error": "not found (GET /health)"})

        def do_POST(self) -> None:  # noqa: N802 (http.server API)
            if self.path != "/answer":
                self._send(404, {"error": "not found (POST /answer)"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._send(400, {"error": "invalid Content-Length"})
                return
            if length <= 0 or length > MAX_BODY_BYTES:
                self._send(400, {"error": "body must be 1..1000000 bytes"})
                return
            try:
                raw = json.loads(self.rfile.read(length))
                if not isinstance(raw, dict):
                    raise ValueError("body must be a JSON object")
                question = str(raw.get("question", "")).strip()
                context = str(raw.get("context", "")).strip()
                if not question:
                    raise ValueError("'question' is required")
            except (ValueError, UnicodeDecodeError) as exc:
                self._send(400, {"error": str(exc)})
                return
            example = Example(
                pubid="serve",
                question=question,
                context=context,
                long_answer="",
                label="yes",
            )
            generation = backend.answer(
                build_prompt(example, settings.max_context_chars), max_new_tokens
            )
            self._send(
                200,
                {
                    "label": parse_answer(generation.text),
                    "answer": generation.text.strip(),
                    "completion_tokens": generation.completion_tokens,
                    "latency_ms": round(generation.latency_ms, 1),
                    "backend": backend.name,
                },
            )

        def log_message(self, fmt: str, *args) -> None:
            print(f"{self.address_string()} - {fmt % args}", file=sys.stderr)

    return Handler


def make_server(
    backend: Backend,
    settings: Settings,
    host: str = "127.0.0.1",
    port: int = 8000,
    max_new_tokens: int = 8,
) -> ThreadingHTTPServer:
    if not _is_loopback(host):
        raise ConfigError(
            f"refusing to bind non-loopback host {host!r}; this server is local-only"
        )
    if max_new_tokens <= 0:
        raise ConfigError("max_new_tokens must be positive")
    handler = _make_handler(backend, settings, max_new_tokens)
    return ThreadingHTTPServer((host, port), handler)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Local loopback-only inference server")
    parser.add_argument("--backend", default="hf", choices=("dummy", "hf", "ollama"))
    parser.add_argument("--model-path", default=None)
    parser.add_argument("--adapter-path", default=None)
    parser.add_argument("--model-name", default=None)
    parser.add_argument("--quantized", action="store_true")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--max-new-tokens", type=int, default=8)
    args = parser.parse_args(argv)
    try:
        settings = load_settings()
        backend = make_backend(
            settings,
            args.backend,
            model_path=args.model_path,
            adapter_path=args.adapter_path,
            model_name=args.model_name,
            quantized=args.quantized,
        )
        server = make_server(
            backend, settings, args.host, args.port, args.max_new_tokens
        )
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(
        f"serving {backend.name} on http://{args.host}:{server.server_address[1]} "
        f"(POST /answer, GET /health)",
        flush=True,
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
