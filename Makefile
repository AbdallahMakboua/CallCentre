.DEFAULT_GOAL := help

COMPOSE_FILE := infra/docker/docker-compose.yml

.PHONY: help install dev test lint format docker-up docker-down migrate seed

## help: Print all targets with descriptions
help:
	@echo "AI-Powered IT ServiceDesk — Available Make Targets"
	@echo "===================================================="
	@grep -E '^## ' $(MAKEFILE_LIST) | sed 's/## /  /' | column -t -s ':'

## install: Install backend (pip install -e "[dev]") and frontend (npm install) dependencies
install:
	cd backend && pip install -e ".[dev]"
	cd frontend && npm install

## dev: Run docker compose with all services (foreground)
dev:
	docker compose -f $(COMPOSE_FILE) up

## test: Run backend pytest + frontend vitest
test:
	cd backend && python -m pytest tests/ -v
	cd frontend && npm run test

## lint: Run ruff + black --check + mypy (backend), eslint (frontend)
lint:
	cd backend && ruff check app/ tests/
	cd backend && black --check app/ tests/
	cd backend && mypy app/
	cd frontend && npm run lint

## format: Run black + ruff --fix (backend), prettier (frontend)
format:
	cd backend && black app/ tests/
	cd backend && ruff check --fix app/ tests/
	cd frontend && npm run format

## docker-up: Start all services in detached mode
docker-up:
	docker compose -f $(COMPOSE_FILE) up -d

## docker-down: Stop and remove all services
docker-down:
	docker compose -f $(COMPOSE_FILE) down

## migrate: Run alembic database migrations
migrate:
	cd backend && alembic upgrade head

## seed: Run database seeding script
seed:
	cd backend && python scripts/seed.py
