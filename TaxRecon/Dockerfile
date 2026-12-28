# syntax=docker/dockerfile:1
# TaxRecon hosted image (ADR-0004): FastAPI serves the API and the built SPA on
# one port. Base images are pinned by tag + digest; bump both together.
ARG NODE_IMAGE=node:24-bookworm-slim@sha256:57701ab7c5e907b8a28c043c4ae5dad66156fc2016bc05602f07d688cf2c0202
ARG PYTHON_IMAGE=python:3.12-slim-bookworm@sha256:632b142d1919e68b62ff253ce73cec78dc0ea7ae7809f096f50e36311ac3d0b2
ARG UV_IMAGE=ghcr.io/astral-sh/uv:0.13.10@sha256:a3ea1357342c1a4bf9a0c53a3deb1b55379aefa037338d8113d5771efa01774f

FROM ${UV_IMAGE} AS uv

FROM ${NODE_IMAGE} AS frontend
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
# The landing page reads evals/reports/engine-spike.json at build time.
COPY evals/reports/engine-spike.json /build/evals/reports/engine-spike.json
COPY frontend/ ./
RUN npm run build

FROM ${PYTHON_IMAGE} AS deps
COPY --from=uv /uv /uvx /bin/
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project

FROM ${PYTHON_IMAGE} AS runtime
ARG GIT_REVISION=unknown
ARG BUILD_DATE=unknown
ARG VERSION=0.0.0
LABEL org.opencontainers.image.title="TaxRecon" \
      org.opencontainers.image.description="GST input tax credit reconciliation" \
      org.opencontainers.image.source="https://github.com/JatinKumarSharma/Agentic_AI_Projects" \
      org.opencontainers.image.revision="${GIT_REVISION}" \
      org.opencontainers.image.version="${VERSION}" \
      org.opencontainers.image.created="${BUILD_DATE}" \
      org.opencontainers.image.licenses="Apache-2.0"
ENV VIRTUAL_ENV=/app/.venv \
    PATH="/app/.venv/bin:${PATH}" \
    PYTHONPATH=/app/src \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TAXRECON_DATA_DIR=/tmp/taxrecon
RUN groupadd --system --gid 10001 taxrecon \
    && useradd --system --uid 10001 --gid taxrecon --no-create-home --shell /usr/sbin/nologin taxrecon \
    && mkdir -p /tmp/taxrecon \
    && chown 10001:10001 /tmp/taxrecon
WORKDIR /app
COPY --from=deps /app/.venv /app/.venv
COPY src ./src
COPY migrations ./migrations
COPY alembic.ini ./
COPY deploy/docker-entrypoint.sh /usr/local/bin/taxrecon-entrypoint
COPY --from=frontend /build/frontend/dist ./frontend/dist
RUN printf '%s\n' "${GIT_REVISION}" > /app/REVISION \
    && chmod 0755 /usr/local/bin/taxrecon-entrypoint
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import os, sys, urllib.request; port = os.environ.get('PORT', '8000'); sys.exit(0 if urllib.request.urlopen(f'http://127.0.0.1:{port}/api/v1/health', timeout=4).status == 200 else 1)"
ENTRYPOINT ["/usr/local/bin/taxrecon-entrypoint"]
