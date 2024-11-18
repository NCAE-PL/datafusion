FROM docker.nexus.services.idea.edu.pl/datafusion/airflow:latest AS builder

ENV PROJECT_DIR=${AIRFLOW_USER_HOME_DIR}/datafusion/

RUN mkdir -p ${PROJECT_DIR} && chown -R airflow:root ${PROJECT_DIR}
COPY --chown=airflow:root pyproject.toml README.md alembic.ini logging.yml ${PROJECT_DIR}
COPY --chown=airflow:root ./datafusion/  ${PROJECT_DIR}/datafusion/
WORKDIR ${PROJECT_DIR}

USER airflow
RUN \
    pip install build && \
    python -m build

FROM docker.nexus.services.idea.edu.pl/datafusion/airflow:latest

ENV PROJECT_DIR=${AIRFLOW_USER_HOME_DIR}/datafusion/
COPY --from=builder --chown=airflow:root ${PROJECT_DIR}/dist/*.whl ${PROJECT_DIR}
COPY --from=builder --chown=airflow:root ${PROJECT_DIR}/alembic.ini  ${PROJECT_DIR}
COPY --from=builder --chown=airflow:root ${PROJECT_DIR}/datafusion/alembic/ ${PROJECT_DIR}/datafusion/alembic/
COPY --from=builder --chown=airflow:root ${PROJECT_DIR}/datafusion/airflow ${PROJECT_DIR}datafusion/airflow
COPY --from=builder --chown=airflow:root ${PROJECT_DIR}/datafusion/sql_queries/ ${PROJECT_DIR}datafusion/sql_queries/
COPY --from=builder --chown=airflow:root ${PROJECT_DIR}/datafusion/airflow/dags/ ${AIRFLOW_HOME}/dags/

WORKDIR $AIRFLOW_USER_HOME_DIR

USER airflow
RUN pip install --no-cache-dir ${PROJECT_DIR}/*.whl \
    && rm ${PROJECT_DIR}/*.whl
