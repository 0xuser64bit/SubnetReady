.PHONY: install format format-check lint typecheck test build check clean

UV ?= uv

install:
	$(UV) sync --all-groups

format:
	$(UV) run ruff format src tests

format-check:
	$(UV) run ruff format --check src tests

lint:
	$(UV) run ruff check src tests

typecheck:
	$(UV) run mypy

test:
	$(UV) run pytest

build:
	$(UV) build

check: format-check lint typecheck test build

clean:
	rm -rf dist build .pytest_cache .mypy_cache .ruff_cache .coverage htmlcov
	find src tests -type d -name __pycache__ -prune -exec rm -rf {} +
