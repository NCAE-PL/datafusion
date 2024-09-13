EDITABLE ?= no

ifeq ($(EDITABLE), yes)
	PIP_INSTALL := pip install -U -e .[dev]
else
	PIP_INSTALL := pip install -U .[dev]
endif


ifeq ($(OS),Windows_NT)
    VENV_ACTIVATE := .venv\Scripts\activate
else
    VENV_ACTIVATE := .venv/bin/activate
endif

.PHONY: install clean build-airflow  build-database

$(VENV_ACTIVATE): pyproject.toml .pre-commit-config.yaml
	python3.12 -m venv .venv
	. $(VENV_ACTIVATE) && pip install --upgrade pip \
		&& $(PIP_INSTALL)
	. $(VENV_ACTIVATE) && pre-commit install


install: $(VENV_ACTIVATE)

lint: install
	. $(VENV_ACTIVATE) && black . && pylama datafusion -l mccabe,pycodestyle,pyflakes,radon,mypy --async

clean:
	rm -rf .venv .mypy_cache .pytest_cache .tox
	find . | grep -E "(/__pycache__$$|\.pyc$|\.pyo$$)" | xargs rm -rf

build-airflow:
	docker compose -f docker-compose.yaml down -v --remove-orphans
	docker compose -f docker-compose.yaml up --build -d

build-database: install
	. $(VENV_ACTIVATE)
	docker compose -f postgres-docker-compose.yaml down -v --remove-orphans
	docker compose -f postgres-docker-compose.yaml up -d
	alembic upgrade head
