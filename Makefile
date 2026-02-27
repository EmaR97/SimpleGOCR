.PHONY: help install dev-install test test-unit test-integration lint format clean start stop restart logs shell venv

# Default target
help:
	@echo "Available commands:"
	@echo "  make install          - Install production dependencies"
	@echo "  make dev-install      - Install development dependencies"
	@echo "  make build            - Build distribution packages"
	@echo "  make test             - Run all tests"
	@echo "  make test-unit        - Run unit tests only"
	@echo "  make test-integration - Run integration tests only"
	@echo "  make lint             - Run linter (flake8)"
	@echo "  make format           - Format code with black"
	@echo "  make clean            - Clean up cache files and directories"
	@echo "  make venv             - Create virtual environment"

# Installation
install:
	. .venv/bin/activate &&  python -m pip install --upgrade pip
	. .venv/bin/activate && pip install -r requirements/base.txt

dev-install: install
	. .venv/bin/activate && pip install -r requirements/dev.txt

# Testing
test:
	. .venv/bin/activate && PYTHONPATH=src python -m pytest tests/ -v

test-unit:
	. .venv/bin/activate && PYTHONPATH=src python -m pytest tests/unit/ -v

test-integration:
	. .venv/bin/activate && PYTHONPATH=src python -m pytest tests/integration/ -v

start:
	./scripts/start.sh

stop:
	./scripts/stop.sh

restart:
	./scripts/restart.sh
# Code quality
lint:
	. .venv/bin/activate && PYTHONPATH=src flake8 src/ tests/
	@echo "✅ Linting passed"

format:
	. .venv/bin/activate && PYTHONPATH=src black src/ tests/
	@echo "✅ Code formatted"

venv:
	python3 -m venv .venv
	@echo "Virtual environment created. Activate with: source .venv/bin/activate"

# Cleanup
clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	find . -type f -name "*.pyo" -delete
	find . -type f -name "*.pyd" -delete
	find . -type f -name ".coverage" -delete
	find . -type d -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name ".mypy_cache" -exec rm -rf {} + 2>/dev/null || true
	@echo "✅ Cleaned up cache files"

# Build
build: test
	. .venv/bin/activate && python -m build
	@echo "✅ Build complete! Check dist/ directory"