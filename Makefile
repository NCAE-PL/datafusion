EDITABLE ?= yes

ifeq ($(EDITABLE), yes)
	PIP_INSTALL := pip install -U -e ".[dev]"
	DOCS_INSTALL := pip install -U -e ".[docs]"
else
	DOCS_INSTALL := pip install -U ".[docs]"
	PIP_INSTALL := pip install -U ".[dev]"
endif


ifeq ($(OS),Windows_NT)
    VENV_ACTIVATE := .venv\Scripts\activate
else
    VENV_ACTIVATE := .venv/bin/activate
endif

.PHONY: install clean build-airflow  build-database docs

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
	docker compose up --build -d --force-recreate postgres redis airflow-webserver \
	 airflow-scheduler airflow-worker airflow-triggerer airflow-init airflow-cli flower


build-database: install
	docker compose down db -v && docker compose up db -d
	sleep 4
	. $(VENV_ACTIVATE) && alembic upgrade head


docs:
	. $(VENV_ACTIVATE) && $(DOCS_INSTALL)
	sphinx-apidoc -o docs/source .
	spinx-build -b html docs/source docs/build


