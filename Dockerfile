FROM docker.nexus.services.idea.edu.pl/python:3.12-slim as builder
USER root
RUN apt-get update
RUN apt-get install -y --no-install-recommends \
    gdal-bin g++ libgdal-dev \
    && apt-get autoremove -yqq --purge \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

COPY --chown=airflow ./datafusion /tmp/datafusion_src/
COPY --chown=airflow pyproject.toml README.md /tmp/datafusion_src/


RUN pip install build \
    && cd /tmp/datafusion_src \
    && python -m build .

FROM docker.nexus.services.idea.edu.pl/python:3.12-slim

COPY --from=builder /tmp/datafusion_src/dist/*.whl /opt/datafusion/

USER root
RUN apt-get update
RUN apt-get install -y --no-install-recommends \
    gdal-bin g++ libgdal-dev \
    && apt-get autoremove -yqq --purge \
    && apt-get clean  \
    && rm -rf /var/lib/apt/lists/*

ARG USER=default
ENV HOME /home/$USER
RUN adduser --disabled-password --gecos "" $USER \
        && mkdir /etc/sudoers.d \
        && echo "$USER ALL=(ALL) NOPASSWD: ALL" > /etc/sudoers.d/$USER \
        && chmod 0440 /etc/sudoers.d/$USER

USER $USER

RUN pip install /opt/datafusion/*.whl
#COPY --chown=airflow:root airflow/dags/hello.py /opt/airflow/dags
