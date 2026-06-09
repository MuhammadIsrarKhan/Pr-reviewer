.PHONY: install dev lint test run dry-run

install:
	python -m pip install --upgrade pip
	pip install .

dev:
	python -m pip install --upgrade pip
	pip install -e '.[dev]'

lint:
	ruff check src tests

test:
	pytest -q

run:
	pr-review-bot

dry-run:
	DRY_RUN=true pr-review-bot
