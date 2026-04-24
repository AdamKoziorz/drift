.PHONY: api pipeline dbt-run dbt-test dbt-docs test install frontend

install:
	uv sync
	cd frontend && npm install

api:
	uv run uvicorn api.main:app --reload

pipeline:
	uv run python -m pipeline.flows.main

dbt-run:
	uv run dbt run --profiles-dir dbt --project-dir dbt

dbt-test:
	uv run dbt test --profiles-dir dbt --project-dir dbt

dbt-docs:
	uv run dbt docs generate --profiles-dir dbt --project-dir dbt
	uv run dbt docs serve --profiles-dir dbt --project-dir dbt

test:
	uv run pytest

frontend:
	cd frontend && npm run dev
