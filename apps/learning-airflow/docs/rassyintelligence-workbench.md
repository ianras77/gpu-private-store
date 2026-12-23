# RassyIntelligence model workbench

This setup gives Airflow, W&B, and Label Studio distinct jobs:

- **Airflow** runs repeatable model checks and moves review labels between tools.
- **W&B** tracks model and run metrics across RI lanes.
- **Label Studio** holds the review material and lets you compare answers or rate retrieval and speech results.

## First run

Open Airflow at `http://<runtipi-host>:3220` and run these DAGs in order:

1. `ri_labelstudio_register_chat_assistants` connects the six chat assistants to the RI Response Quality Lab.
2. `ri_all_model_quality_suite` runs a synthetic baseline across the configured RI model catalog. It records content-free metrics in the W&B project configured by `AIRFLOW_WANDB_ENTITY` and `AIRFLOW_WANDB_PROJECT`, then imports review tasks into the response, retrieval, and speech projects.

The sweep tests `rassy-intelligence`, `rassy-code`, `rassy-fast`, `rassy-utility`, `rassy-work`, `rassy-auto`, `rassy-embed`, `rassy-rerank`, `rassy-stt`, and `rassy-tts`. The six chat lanes each receive three fixed synthetic cases. Embedding and reranking get a shared evidence query and three synthetic documents. TTS creates a short private WAV sample and STT transcribes it for a content-free word error rate.

## Human review loop

In Label Studio at `http://<runtipi-host>:3222`:

- **RI Response Quality Lab** shows each response pair with visible model aliases. Choose a preferred answer, rate helpfulness and factuality separately, mark issue categories, and optionally ask any of the six RI chat assistants for a draft.
- **RI Retrieval and Ranking Lab** shows the query, candidate documents, and embedding/reranker scores. Mark relevant documents and the preferred order.
- **RI Speech Quality Lab** plays the generated audio and shows the reference and transcribed text. Rate naturalness and intelligibility and mark transcription issues.

The suite registers a project-scoped, read-only local storage connection for the mounted RI audio folder before it imports speech tasks, so generated WAV files can play in the browser.

After completing reviews, trigger `ri_export_all_model_reviews_to_wandb`. It writes task and run IDs, model aliases, categorical labels, and ratings to a W&B review table. The export excludes prompt and answer text, transcripts, corrections, notes, and audio.

## W&B organization

Each all-model run is grouped by a unique suite ID and uses the `ri-all-model-quality-suite` job type. The `model_sweep/measurements` table has one row per capability check and records status, latency, token counts, output size, result counts, scores, route metadata, request ID, and audio size. Compare runs by model alias, capability, success rate, latency, and review outcomes.

The default local project is `ri-workbench/ri-quality-lab`. W&B is reachable from the Runtipi host at port `3226`; from Airflow, the configured internal URL is `http://wandb:8080`.

Airflow uses its dedicated `AIRFLOW_WANDB_API_KEY` for both scheduled runs and the standard W&B SDK environment, so W&B client commands in Airflow use the same scoped account as the workbench DAGs.

## RI credential boundaries

- Airflow has a dedicated key for all ten model aliases and their chat, catalog, embedding, reranking, transcription, and speech routes. It has no corpus retrieval scope.
- Label Studio assistants use a separate key scoped to the six chat aliases and the chat endpoint.
- Rotate these keys independently through their private Runtipi app settings and the matching RI app-key configuration.

## Storage and privacy

Label Studio, PostgreSQL, Airflow, and W&B state remain in their named Runtipi app-data directories. Generated audio is written to Airflow's named `ri-media` app-data folder and mounted read-only in Label Studio. W&B receives only content-free metrics and review labels; the actual prompts and answers needed for assessment stay in Label Studio.

The included cases are synthetic smoke and comparison cases. Add a reviewed, representative evaluation set before using the metrics to make release or production quality claims.
