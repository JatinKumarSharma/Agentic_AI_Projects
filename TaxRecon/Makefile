UV ?= uv
NPM ?= npm

.PHONY: dev lint typecheck test eval build smoke frontend-install

dev:
	$(UV) run uvicorn taxrecon.main:app --host 127.0.0.1 --port 8000 --reload

lint:
	$(UV) run ruff check .
	$(UV) run ruff format --check .
	cd frontend && $(NPM) run lint

typecheck:
	$(UV) run mypy
	cd frontend && $(NPM) run typecheck

test:
	$(UV) run pytest tests/unit

eval:
	$(UV) run python -m evals.run_engine_eval --gate

build:
	cd frontend && $(NPM) run build
