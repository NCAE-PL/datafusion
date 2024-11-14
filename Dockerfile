FROM apache/airflow:2.10.1 as builder
USER root
RUN apt-get update
RUN apt-get install -y --no-install-recommends \
    libgdal-dev g++\
    && apt-get autoremove -yqq --purge \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

USER airflow

COPY --chown=airflow ./datafusion /tmp/datafusion/datafusion
COPY --chown=airflow pyproject.toml README.md alembic.ini logging.yml /tmp/datafusion/
COPY --chown=airflow ./airflow_input /tmp/datafusion

RUN pip install build \
    && cd /tmp/datafusion \
    && python -m build


FROM apache/airflow:2.10.1

COPY --from=builder /tmp/datafusion/dist/*.whl /opt/datafusion/
COPY --from=builder /tmp/datafusion/datafusion/airflow/dags/* /opt/airflow/dags/

COPY --from=builder /tmp/datafusion/alembic.ini /opt/datafusion
COPY --from=builder /tmp/datafusion/datafusion/alembic /opt/datafusion/datafusion/alembic

COPY --from=builder /tmp/datafusion/datafusion/sql_queries /opt/datafusion/datafusion/sql_queries

WORKDIR /opt/datafusion

USER root
RUN apt-get update
RUN apt-get install -y --no-install-recommends \
    libgdal-dev g++ \
    && apt-get autoremove -yqq --purge \
    && apt-get clean  \
    && rm -rf /var/lib/apt/lists/*
USER airflow
RUN pip install /opt/datafusion/*.whl
