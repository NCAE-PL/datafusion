FROM apache/airflow:2.10.1
USER root
RUN apt-get update
RUN apt-get install -y --no-install-recommends \
    libgdal-dev \
    && apt-get autoremove -yqq --purge \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*
USER airflow

COPY --chown=airflow:root airflow/dags/hello.py /opt/airflow/dags
