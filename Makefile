.PHONY: up down test test-live seed eval migrate generate-data

up:
	docker compose up -d postgres qdrant
	uv run alembic upgrade head
	uv run python -m scripts.seed_qdrant_knowledge_base

up-all:
	docker compose up --build -d

down:
	docker compose down

test:
	uv run pytest -m "not live_llm"

test-live:
	uv run pytest -m "live_llm"

seed:
	uv run python -m scripts.seed_qdrant_knowledge_base

generate-data:
	uv run python -m scripts.generate_synthetic_submissions

eval:
	uv run python -m scripts.run_langsmith_eval

migrate:
	uv run alembic upgrade head
