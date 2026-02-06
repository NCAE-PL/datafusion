SHELL := /bin/bash

# Configuration
PYTHON := python3
VENV_DIR := .venv
VENV_ACTIVATE := $(VENV_DIR)/bin/activate
PYPROJECT := pyproject.toml
PRE_COMMIT := .pre-commit-config.yaml
DOCS_DIR := docs
DOCS_SOURCE := $(DOCS_DIR)/source
DOCS_BUILD := $(DOCS_DIR)/build

# System dependencies
OGR2OGR := ogr2ogr
GDALINFO := gdalinfo

# Check for required system tools
check-tools:
	@echo "Checking for required system tools..."
	@if ! command -v $(OGR2OGR) && ! command -v $(GDALINFO); then \
		echo "Error: ogr2ogr and gdalinfo are required but not found in PATH"; \
		echo "Please install GDAL (https://gdal.org/) and ensure ogr2ogr is available"; \
		exit 1; \
	fi
	@echo "Required tools found: ogr2ogr, gdalinfo"

# Check for uv
UV := $(shell command -v uv 2>/dev/null)

# Editable install flag
EDITABLE ?= yes

# Venv creation and sync commands based on available tool
ifeq ($(UV),)
	# Fallback to pip if uv is not available
	VENV_CREATE := $(PYTHON) -m venv $(VENV_DIR)
	VENV_UPGRADE := . $(VENV_ACTIVATE) && pip install --upgrade pip
	PIP_INSTALL := pip install "."
	PIP_INSTALL_DEV := pip install ".[dev]"
	DOCS_INSTALL := pip install ".[docs]"
	ifeq ($(EDITABLE), yes)
		PIP_INSTALL := pip install -e "."
		PIP_INSTALL_DEV := pip install -e ".[dev]"
		DOCS_INSTALL := pip install -e ".[docs]"		
	endif
else
	# Use uv for venv creation and sync
	VENV_CREATE := uv venv $(VENV_DIR)
	VENV_UPGRADE := . $(VENV_ACTIVATE) && uv pip install --upgrade pip
	PIP_INSTALL := uv sync
	PIP_INSTALL_DEV := uv sync --extra dev --extra docs
	DOCS_INSTALL := uv sync --extra docs
endif


# Phony targets
.PHONY: help check-tools install install-dev lint clean build-airflow build-database docs test sync

# Default target
.DEFAULT_GOAL := help

# Help target
help:
	@echo "Available targets:"
	@echo "  help         - Show this help message"
	@echo "  check-tools  - Verify required system tools are available"
	@echo "  install      - Create venv and install dependencies"
	@echo "  install-dev  - Install dev dependencies and pre-commit hooks"
	@echo "  sync         - Sync dependencies using uv (if available)"
	@echo "  lint         - Run code formatting and linting"
	@echo "  clean        - Remove temporary files and venv"
	@echo "  build-airflow- Build and start Airflow services"
	@echo "  build-database- Build and migrate database"
	@echo "  docs         - Build documentation"
	@echo "  test         - Run tests"
	@echo ""
	@if [ -z "$(UV)" ]; then \
		echo "uv not found - using pip for installations"; \
	else \
		echo "uv found at $(UV) - using uv for faster installations"; \
	fi

# Virtual environment
$(VENV_ACTIVATE): $(PYPROJECT) $(PRE_COMMIT)
	@echo "Creating virtual environment..."
	$(VENV_CREATE)
	@echo "Upgrading pip..."
	$(VENV_UPGRADE)
	@echo "Installing main dependencies..."
	. $(VENV_ACTIVATE) && $(PIP_INSTALL)

# Install targets
install: check-tools $(VENV_ACTIVATE)
	@echo "Dependencies installed successfully."

install-dev: check-tools $(VENV_ACTIVATE)
	@echo "Installing development dependencies..."
	. $(VENV_ACTIVATE) && $(PIP_INSTALL_DEV)
	@echo "Installing pre-commit hooks..."
	. $(VENV_ACTIVATE) && pre-commit install
	@echo "Development environment ready."

# Sync dependencies using uv (if available)
sync: check-tools $(VENV_ACTIVATE)
	@echo "Syncing dependencies with uv..."
	. $(VENV_ACTIVATE) && $(PIP_INSTALL)
	@echo "Dependencies synced successfully."

# Linting
lint: install-dev
	@echo "Running ruff formatter and linter..."
	. $(VENV_ACTIVATE) && ruff check .
	. $(VENV_ACTIVATE) && ruff format --check .
	@echo "Linting completed."

# Testing
test: install-dev
	@echo "Running tests..."
	. $(VENV_ACTIVATE) && pytest -v --cov=datafusion --cov-report=term-missing
	@echo "Tests completed."

# Cleanup
clean:
	@echo "Cleaning up..."
	@rm -rf $(VENV_DIR) .mypy_cache .pytest_cache .tox __pycache__
	@find . -type d -name __pycache__ -exec rm -rf {} +
	@find . -type f -name "*.pyc" -delete
	@find . -type f -name "*.pyo" -delete
	@find . -type f -name "*.pyd" -delete
	@echo "Cleanup completed."

# Airflow
build-airflow:
	@echo "Building Airflow services..."
	@docker compose up --build -d postgres airflow-webserver \
		airflow-scheduler airflow-triggerer airflow-init airflow-cli
	@echo "Airflow services started."

# Database
build-database: install
	@echo "Building database..."
	@docker compose down db -v
	@docker compose up -d db
	@echo "Waiting for database to be ready..."
	@sleep 4
	@echo "Running database migrations..."
	. $(VENV_ACTIVATE) && alembic upgrade head
	@echo "Database ready."

# Documentation
docs: $(VENV_ACTIVATE)
	@echo "Installing documentation dependencies..."
	. $(VENV_ACTIVATE) && $(DOCS_INSTALL)
	@echo "Generating API documentation..."
	@mkdir -p $(DOCS_SOURCE) $(DOCS_BUILD)
	sphinx-apidoc -o $(DOCS_SOURCE) .
	@echo "Building HTML documentation..."
	sphinx-build -b html $(DOCS_SOURCE) $(DOCS_BUILD)
	@echo "Documentation built successfully."
	@echo "Documentation available at: file://$(abspath $(DOCS_BUILD))/index.html"

