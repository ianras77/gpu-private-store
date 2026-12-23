# Learning Airflow

Apache Airflow 3 workbench for manually triggered RI checks and review pipelines.

## Deployment

- Main host port: `3220`.
- DAGs, logs, and metadata live in named Runtipi app-data paths.
- The API server, scheduler, DAG processor, and triggerer receive the app-scoped RI connection.

## Ready workflows

- `ri_quality_workbench_smoke` sends one bounded `rassy-utility` request and records status, latency, token counts, and model alias in W&B Local and MLflow.
- `labelstudio_review_labels_to_wandb` exports completed categorical human labels and ratings into a W&B Table.
- `ri_all_model_quality_suite` runs the six chat routes plus embeddings, reranking, TTS, and an STT round trip; it writes content-free metrics to W&B and creates review tasks in three Label Studio projects.
- `ri_labelstudio_register_chat_assistants` keeps six interactive RI chat assistants connected to the response review project.
- `ri_export_all_model_reviews_to_wandb` exports categorical labels and ratings from the chat, retrieval, and speech projects.
- All RI review and evaluation DAGs are manual by default. The all-model sweep runs six chat routes plus embedding, reranking, speech generation, and transcription checks.
- The W&B sweep stores only run identifiers, model aliases, status, timing, token counts, vector/ranking measures, audio size, and transcript error rate. It does not store prompt, response, transcript, or audio content.
- Label Studio stores the content needed for human review. Its export DAG sends only task/run identifiers, model aliases, categories, and ratings to W&B.
- The W&B and Label Studio service URLs and scoped credentials come from private Runtipi app settings. Generated speech samples use Airflow's named persistent `ri-media` folder, shared read-only with Label Studio.

## RI connection

- Default API base URL: `http://192.168.1.162:8844/v1`.
- The all-model workbench uses a dedicated key scoped to chat, catalog, embedding, rerank, and voice endpoints. It has no RI corpus retrieval permissions.
