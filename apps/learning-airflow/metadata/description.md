# Learning Airflow

Apache Airflow 3 workbench for scheduled pipelines and learning workflows.

## Deployment stance

- Internal-first service for DAG orchestration and scheduled workflows on the secondary node.
- Main host port: `3220`.
- The primary public edge remains `192.168.1.57`.

## Data notes

- DAGs live in `${APP_DATA_DIR}/app-data/learning-airflow/named/dags`.
- Logs live in `${APP_DATA_DIR}/app-data/learning-airflow/named/logs`.
- Metadata storage lives in `${APP_DATA_DIR}/app-data/learning-airflow/named/postgres`.

## Migration notes

- Source repo: `/data/repos/apps/learning`
- Original compose source: `/data/repos/apps/learning/docker-compose.yml`
- Split reason: the original `learning` folder bundled several separate products that should not ship as one fake app.

## RassyIntelligence notes

- API server, scheduler, DAG processor, and triggerer receive the same scoped RI connection.
- DAGs can call `http://192.168.1.162:8844/v1` with `AIRFLOW_RASSYINTELLIGENCE_API_KEY`.
- Defaults are `rassy-utility` for chat, `rassy-code` for coding, and `rassy-embed` for embeddings.
- The existing PostgreSQL metadata database is migrated by the Airflow 3 initialization service.
