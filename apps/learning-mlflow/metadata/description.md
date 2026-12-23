# Learning MLflow

MLflow from the old `learning` bundle, split into its own Runtipi app.

## Deployment stance

- Internal-first tracking server for experiments and artifact management on the secondary node.
- Main host port: `3221`.
- The primary public edge remains `192.168.1.57`.

## Data notes

- Artifact root lives in `${APP_DATA_DIR}/app-data/learning-mlflow/named/mlflow`.
- Metadata storage lives in `${APP_DATA_DIR}/app-data/learning-mlflow/named/postgres`.
- This package builds from its local `mlflow` directory and generates the MLflow auth config at container startup.

## Migration notes

- Original source repo: `/data/repos/apps/learning`
- Original compose source: `/data/repos/apps/learning/docker-compose.yml`
- The tracked `mlflow` build files were restored from the repo history so the split package can build faithfully.

## Workflow notes

- MLflow is an experiment and artifact tracker. Workflows that call RassyIntelligence can log their parameters, metrics, and artifacts here.
- It does not call RI itself and does not need an RI API key.
- Its local artifact directory remains persistent under `${APP_DATA_DIR}/app-data/learning-mlflow/named/mlflow`.
- Before startup, the package runs the required MLflow tracking database schema upgrade. The Runtipi backup must finish first.
- New experiments use MLflow's proxied artifact endpoint backed by the persistent `/mlflow` directory.
