.PHONY: test lint format typecheck check clean

test:
	uv run pytest -m "not e2e"

lint:
	uv run ruff check .

format:
	uv run ruff format .

typecheck:
	uv run ty check .

check: lint typecheck test

clean:
	rm -rf .pytest_cache .ruff_cache htmlcov .coverage src/__pycache__ __pycache__
	find . -type d -name __pycache__ -exec rm -rf {} +
