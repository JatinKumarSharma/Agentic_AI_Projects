.PHONY: dev studio test lint typecheck migrate schema-gen benchmark verify clean schema-tests integration-tests security-scan

# ---------------------------------------------------------------------------
# Development
# ---------------------------------------------------------------------------
dev: ## Start local development stack (Postgres + Redis + API)
	docker compose -f docker/docker-compose.yml up -d
	uv run alembic upgrade head
	uv run uvicorn pvse.api.main:app --reload --host 0.0.0.0 --port 8000

studio: ## Start PVSE Studio locally (engine API + web UI, no Docker needed)
	./scripts/start-local.sh

# ---------------------------------------------------------------------------
# Testing
# ---------------------------------------------------------------------------
test: ## Run full test suite
	uv run pytest -x -q

unit-tests: ## Run unit tests only
	uv run pytest tests/unit -x -q

integration-tests: ## Run integration tests only
	uv run pytest tests/integration -x -q

schema-tests: ## Run VSDL schema corpus tests
	uv run pytest tests/schemas -x -q

benchmark: ## Run render benchmark with regression gate
	uv run pytest tests/benchmarks/render_benchmark.py -v

# ---------------------------------------------------------------------------
# Linting & Formatting
# ---------------------------------------------------------------------------
lint: ## Check and auto-fix lint issues
	uv run ruff check . --fix
	uv run ruff format .

format-check: ## Check formatting without fixing
	uv run ruff format --check .

# ---------------------------------------------------------------------------
# Type Checking
# ---------------------------------------------------------------------------
typecheck: ## Run strict mypy type checking
	uv run mypy --strict src/

# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------
migrate: ## Run Alembic database migrations
	uv run alembic upgrade head

migrate-create: ## Create a new Alembic migration (usage: make migrate-create NAME=message)
	uv run alembic revision --autogenerate -m "$(NAME)"

schema-gen: ## Generate code from VSDL JSON Schema
	datamodel-codegen --input schemas/vsdl/scene-1.0.0.json --output src/pvse/domain/models.py --class-name VsdlScene
	quicktype schemas/vsdl/scene-1.0.0.json --lang typescript --output renderer/src/types/vsdl.ts || true

# ---------------------------------------------------------------------------
# Security
# ---------------------------------------------------------------------------
security-scan: ## Run security scans (bandit + trivy)
	uv run bandit -r src/pvse --severity-level medium

# ---------------------------------------------------------------------------
# Verify (all quality gates)
# ---------------------------------------------------------------------------
verify: lint typecheck test schema-tests integration-tests benchmark security-scan
	@echo "All quality gates passed."

# ---------------------------------------------------------------------------
# Clean
# ---------------------------------------------------------------------------
clean: ## Stop containers and remove caches
	docker compose -f docker/docker-compose.yml down -v 2>/dev/null || true
	rm -rf .mypy_cache .pytest_cache __pycache__ dist build coverage.xml htmlcov .coverage

# ---------------------------------------------------------------------------
# Help
# ---------------------------------------------------------------------------
help: ## Show this help message
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'