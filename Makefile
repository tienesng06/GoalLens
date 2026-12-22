.DEFAULT_GOAL := help
.PHONY: help setup up down migrate extract load lint format test

help: ## Show available commands
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "%-10s %s\n", $$1, $$2}'

.env:
	cp .env.example .env

setup: .env ## Install dependencies and git hooks
	uv sync --locked
	uv run pre-commit install

up: .env ## Start PostgreSQL and wait until it is healthy
	docker compose up -d --wait db

down: ## Stop PostgreSQL (data is kept)
	docker compose down

migrate: .env ## Apply database migrations
	uv run alembic upgrade head

extract: .env ## Download the scope's StatsBomb files at the pinned commit
	uv run goallens extract

load: .env ## Load landed files into the raw layer
	uv run goallens load

lint: ## Check style and formatting
	uv run ruff check .
	uv run ruff format --check .

format: ## Fix style and formatting
	uv run ruff check --fix .
	uv run ruff format .

test: .env ## Run all tests (needs `make up`)
	uv run pytest
