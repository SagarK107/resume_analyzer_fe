# Run from the project root. Each command names its folder, so it also works from cmd and PowerShell.
BACKEND = uv --directory backend run
FRONTEND = npm --prefix frontend run

.PHONY: help up down migrate lint lint-backend lint-frontend format test test-backend test-frontend eval types

help:
	@echo "up        start Postgres and Redis"
	@echo "down      stop them (data is kept)"
	@echo "migrate   apply database migrations"
	@echo "lint      ruff, mypy, eslint, tsc"
	@echo "format    auto-fix lint and formatting in the backend"
	@echo "test      backend and frontend tests"

up:
	docker compose up -d --wait

down:
	docker compose stop

migrate:
	$(BACKEND) alembic upgrade head

lint: lint-backend lint-frontend

lint-backend:
	$(BACKEND) ruff check .
	$(BACKEND) ruff format --check .
	$(BACKEND) mypy .

lint-frontend:
	$(FRONTEND) lint
	$(FRONTEND) typecheck

format:
	$(BACKEND) ruff check --fix .
	$(BACKEND) ruff format .

test: test-backend test-frontend

# Needs `make up` and `make migrate`: some tests use the real database.
test-backend:
	$(BACKEND) alembic check
	$(BACKEND) pytest

test-frontend:
	@echo "No frontend tests yet: add a test runner first."

eval:
	@echo "Not implemented yet: needs the pipeline and a labelled gold set." && exit 1

types:
	@echo "Not implemented yet: added when the frontend calls the API." && exit 1
