# Learning Airflow

Apache Airflow 3 workbench for manually triggered RI checks and review pipelines.

## Deployment

- Main host port: `3220`.
- DAGs, logs, and metadata live in named Runtipi app-data paths.
- The API server, scheduler, DAG processor, and triggerer receive the app-scoped RI connection.

## Ready workflows

- `ri_quality_workbench_smoke` sends one bounded `rassy-utility` request and records status, latency, token counts, and model alias in W&B Local and MLflow.
- `labelstudio_review_labels_to_wandb` exports completed categorical human labels and ratings into a W&B Table.
- Both DAGs are manual by default. Prompt, response, correction, and review-note text are not logged by the supplied workflows.
- The W&B and Label Studio service URLs and scoped credentials come from private Runtipi app settings.

## RI connection

- Default API base URL: `http://192.168.1.162:8844/v1`.
- Chat, code, and embedding aliases are configured separately so each workflow can use the smallest suitable lane.
