# ============================================================
# AI Career Copilot — Makefile
# ============================================================
# Usage: make <target>
# ============================================================

.PHONY: help dev prod down build logs \
        api-shell db-shell redis-shell \
        migrate migrate-create \
        test test-api test-web \
        lint lint-api lint-web \
        format clean

COMPOSE      := docker compose
COMPOSE_DEV  := $(COMPOSE) -f docker-compose.yml -f docker-compose.override.yml

# ── Default ──────────────────────────────────────────────────
help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'

# ── Environment ───────────────────────────────────────────────
.env:
	@echo "⚠  No .env found. Copying from .env.example..."
	cp .env.example .env
	@echo "✅  .env created. Edit it with real values before running."

# ── Dev ───────────────────────────────────────────────────────
dev: .env ## Start all services in development mode (hot reload)
	$(COMPOSE_DEV) up --build

dev-d: .env ## Start all services in background (dev)
	$(COMPOSE_DEV) up --build -d

# ── Prod ─────────────────────────────────────────────────────
prod: .env ## Start all services in production mode
	$(COMPOSE) up --build -d

# ── Stop ─────────────────────────────────────────────────────
down: ## Stop and remove containers
	$(COMPOSE) down

down-v: ## Stop and remove containers + volumes (DESTRUCTIVE)
	$(COMPOSE) down -v

# ── Build ────────────────────────────────────────────────────
build: ## Rebuild all images
	$(COMPOSE_DEV) build --no-cache

# ── Logs ─────────────────────────────────────────────────────
logs: ## Tail logs from all services
	$(COMPOSE_DEV) logs -f

logs-api: ## Tail API logs
	$(COMPOSE_DEV) logs -f api

logs-worker: ## Tail Celery worker logs
	$(COMPOSE_DEV) logs -f celery-worker

# ── Shells ───────────────────────────────────────────────────
api-shell: ## Open shell in API container
	$(COMPOSE_DEV) exec api /bin/bash

db-shell: ## Open psql in postgres container
	$(COMPOSE_DEV) exec postgres psql -U $${POSTGRES_USER:-copilot} -d $${POSTGRES_DB:-copilot_db}

redis-shell: ## Open redis-cli in redis container
	$(COMPOSE_DEV) exec redis redis-cli

# ── Migrations ───────────────────────────────────────────────
migrate: ## Run Alembic migrations (upgrade head)
	$(COMPOSE_DEV) exec api alembic upgrade head

migrate-create: ## Create a new migration — usage: make migrate-create MSG="add users table"
	$(COMPOSE_DEV) exec api alembic revision --autogenerate -m "$(MSG)"

migrate-down: ## Downgrade last migration
	$(COMPOSE_DEV) exec api alembic downgrade -1

# ── Testing ──────────────────────────────────────────────────
test: test-api test-web ## Run all tests

test-api: ## Run backend tests
	$(COMPOSE_DEV) exec api pytest tests/ -v --tb=short --cov=app --cov-report=term-missing

test-web: ## Run frontend tests
	$(COMPOSE_DEV) exec web npm test -- --passWithNoTests

# ── Linting ──────────────────────────────────────────────────
lint: lint-api lint-web ## Run all linters

lint-api: ## Lint backend (ruff + mypy)
	$(COMPOSE_DEV) exec api ruff check app/ tests/
	$(COMPOSE_DEV) exec api mypy app/

lint-web: ## Lint frontend (eslint + tsc)
	$(COMPOSE_DEV) exec web npm run lint
	$(COMPOSE_DEV) exec web npx tsc --noEmit

# ── Formatting ───────────────────────────────────────────────
format: ## Format backend code (ruff + black)
	$(COMPOSE_DEV) exec api ruff format app/ tests/
	$(COMPOSE_DEV) exec api ruff check --fix app/ tests/

# ── Clean ────────────────────────────────────────────────────
clean: ## Remove Python cache files
	find ./apps/api -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find ./apps/api -name "*.pyc" -delete 2>/dev/null || true
	find ./apps/web -name ".next" -exec rm -rf {} + 2>/dev/null || true

# ── Install (local dev without docker) ───────────────────────
install-api: ## Install API deps locally (needs Python 3.12+)
	cd apps/api && pip install -r requirements-dev.txt

install-web: ## Install web deps locally
	cd apps/web && npm install
