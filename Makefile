.DEFAULT_GOAL := help
.PHONY: help setup up down airflow-up airflow-down migrate extract load transform score marts pipeline train dbt-docs app lint format test test-dags

help: ## Show available commands
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "%-12s %s\n", $$1, $$2}'

.env:
	cp .env.example .env

setup: .env ## Install dependencies and git hooks
	uv sync --locked
	uv run pre-commit install

up: .env ## Start PostgreSQL and wait until it is healthy
	docker compose up -d --wait db

down: ## Stop PostgreSQL and Airflow (data is kept)
	docker compose --profile airflow down

airflow-up: .env ## Build the image from the last commit and start Airflow on http://localhost:8081
	@for name in AIRFLOW_DB_PASSWORD AIRFLOW_JWT_SECRET AIRFLOW_API_SECRET; do \
		grep -q "^$$name=." .env || printf '\n%s=%s\n' $$name $$(openssl rand -hex 32) >> .env; \
	done
	@git diff --quiet HEAD || echo "Uncommitted changes are not in the image."
	@# git archive makes files writable by their group by default, and tasks run in the root group.
	git -c tar.umask=0022 archive HEAD | docker build --tag goallens-airflow \
		--label goallens.commit=$$(git rev-parse HEAD) --file docker/airflow/Dockerfile -
	mkdir -p data models
	docker compose --profile airflow up --detach --wait
	@echo "User: admin. Password: docker compose logs airflow-apiserver | grep Password"

airflow-down: ## Stop Airflow only (its history is kept)
	docker compose --profile airflow stop airflow-apiserver airflow-scheduler airflow-dag-processor airflow-db

migrate: .env ## Apply database migrations
	uv run alembic upgrade head

extract: .env ## Download the scope's StatsBomb files at the pinned commit
	uv run goallens extract

load: .env ## Load landed files into the raw layer
	uv run goallens load

transform: .env ## Build and test staging, core and features; record results in meta.dq_results
	uv run goallens transform

score: .env ## Score every shot with the active model (after transform)
	uv run goallens score

marts: .env ## Build and test the marts (after score)
	uv run goallens marts

pipeline: ## Extract, load, transform, score and marts, stopping at the first failure
	$(MAKE) extract
	$(MAKE) load
	$(MAKE) transform
	$(MAKE) score
	$(MAKE) marts

train: .env ## Train a model and register it, inactive
	uv run goallens train

dbt-docs: .env ## Generate the dbt docs and serve them on http://localhost:8080
	cd dbt/goallens && uv run --env-file ../../.env dbt docs generate --profiles-dir .
	cd dbt/goallens && uv run --env-file ../../.env dbt docs serve --profiles-dir . --host 127.0.0.1

app: .env ## Open the dashboard on http://localhost:8501
	uv run streamlit run app/streamlit_app.py

lint: ## Check style and formatting
	uv run ruff check .
	uv run ruff format --check .

format: ## Fix style and formatting
	uv run ruff check --fix .
	uv run ruff format .

test: .env ## Run the unit and integration tests (needs `make up`)
	uv run pytest

# Airflow pins other versions than uv.lock, so it gets a temporary environment.
AIRFLOW_VERSION = 3.4.1
test-dags: ## Check the DAGs with a real Airflow (no database needed)
	AIRFLOW_HOME=$$(mktemp -d) uvx --python 3.12 --with apache-airflow==$(AIRFLOW_VERSION) \
		--constraints https://raw.githubusercontent.com/apache/airflow/constraints-$(AIRFLOW_VERSION)/constraints-3.12.txt \
		pytest tests/dags
