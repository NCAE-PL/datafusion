FROM apache/airflow:2.10.1 as builder
USER root
RUN apt-get update
RUN apt-get install -y --no-install-recommends \
    libgdal-dev g++\
    && apt-get autoremove -yqq --purge \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*
USER airflow

COPY --chown=airflow ./datafusion /tmp/datafusion_src/
COPY --chown=airflow pyproject.toml README.md /tmp/datafusion_src/


RUN pip install build \
    && cd /tmp/datafusion_src \
    && python -m build .

FROM apache/airflow:2.10.1

COPY --from=builder /tmp/datafusion_src/dist/*.whl /opt/datafusion/

USER root
RUN apt-get update
RUN apt-get install -y --no-install-recommends \
    libgdal-dev g++ \
    && apt-get autoremove -yqq --purge \
    && apt-get clean  \
    && rm -rf /var/lib/apt/lists/*
USER airflow
RUN pip install /opt/datafusion/*.whl
COPY --chown=airflow:root airflow/dags/hello.py /opt/airflow/dags
