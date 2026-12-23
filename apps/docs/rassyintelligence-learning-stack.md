# RassyIntelligence learning stack

This guide describes how the learning apps work together on the secondary Runtipi node.

## Start here

The workbench is ready for a short, repeatable loop: run a bounded RI check, compare real answers in Label Studio, then review trends and completed labels in W&B.

1. Open [Airflow](http://192.168.1.162:3220) and trigger `ri_quality_workbench_smoke`. It asks `rassy-utility` for one deterministic answer and records status, latency, token counts, and model alias in W&B Local and MLflow.
2. Open [Label Studio](http://192.168.1.162:3222) and use the **RI Response Quality Lab** project. Four synthetic examples are included so the full review loop is ready without uploading private data.
3. In Label Studio, compare candidates A and B, rate helpfulness and factuality, select issue categories, and optionally ask the connected RI model for a third draft.
4. After completing reviews, trigger `labelstudio_review_labels_to_wandb` in Airflow. It writes categorical labels and ratings to a W&B Table. It leaves prompts, answers, corrections, and reviewer notes out of that export. The first export is expected to contain zero annotations until someone completes the seed tasks.
5. Open the [W&B RI quality project](http://192.168.1.162:3226/ri-workbench/ri-quality-lab) to compare runs and review label-export tables. The initial project includes a verified RI smoke run and a small synthetic seed table.

The W&B owner login and generated password are stored in `/data/runtipi/backups/gpu-private-store/learning-wandb/owner-credentials.txt` with owner-only permissions. Airflow uses a separate W&B API key with only the permissions needed to log runs.

The Airflow owner login and generated password are stored in `/data/runtipi/user-config/gpu-private-store/learning-airflow/owner-credentials.txt` with owner-only permissions. The Label Studio owner login and generated password are stored in `/data/runtipi/backups/gpu-private-store/learning-label-studio/owner-credentials.txt` with owner-only permissions.

## RassyIntelligence connection

- Base URL: `http://192.168.1.162:8844/v1`
- Langflow, Label Studio, and Airflow use separate application API keys.
- Default aliases: `rassy-fast` for interactive chat, `rassy-utility` for annotation and general workflow tasks, `rassy-code` for code tasks, and `rassy-embed` for embeddings.
- Keys are scoped to only the aliases and endpoint groups each app uses. Rotate them independently.

| Client | Allowed model aliases | Suggested use |
| --- | --- | --- |
| Langflow | `rassy-fast`, `rassy-utility`, `rassy-intelligence`, `rassy-code`, `rassy-embed` | Visual flows, chat, code, and embeddings |
| Label Studio | `rassy-utility` | Interactive annotation assistance |
| Airflow | `rassy-utility`, `rassy-code`, `rassy-embed` | Scheduled pipeline tasks |

All three clients use the same RI base URL with separate app-scoped keys. Their catalog and a small chat request were verified from inside the running containers.

## App roles

| App | Role in the workflow | RI connection |
| --- | --- | --- |
| Langflow | Build and run visual model workflows | Direct, with its own scoped key |
| Label Studio | Review and annotate datasets with model assistance | Direct through its bundled LLM backend and its own scoped key |
| Airflow | Schedule pipelines and call models from DAGs | Direct, with its own scoped key |
| MLflow | Track experiments, metrics, and model artifacts | Workflows report results here; the server does not call RI |
| W&B Local | Experiment dashboard for runs and comparisons | Workflows report results here; the server does not call RI |
| RustFS object storage | S3-compatible location for workflow artifacts | Configure clients with the S3 endpoint and app credentials; MinIO objects are mirrored over S3 during cutover |
| Tika | Extract text and metadata from documents | A pipeline can call its internal Tika endpoint before a separately approved ingest |
| Syncthing | Sync user files into shared `/media/data` | No automatic ingest; pipelines choose and review sources |
| Qdrant | Optional vector store for isolated experiments | Separate from RI's managed retrieval store |
| Beszel | Monitor this host and its containers | Reports to the existing Beszel Hub |

## Ports

| App | Local port |
| --- | ---: |
| Airflow | 3220 |
| MLflow | 3221 |
| Label Studio | 3222 |
| Qdrant | 3223 |
| RustFS console / S3 API | 3224 / 3225 |
| W&B Local | 3226 |
| Langflow | 7860 |
| Tika | 8088 through Runtipi routing |
| Syncthing | 3230 |

## Workflow service endpoints

- RustFS S3 API: `http://minio:9000` from the shared Runtipi app network; `http://192.168.1.162:3225` from LAN clients. The current buckets are `books`, `mlflow`, and `vector-ingest`.
- MLflow tracking: `http://mlflow:5000` from workflow containers; `http://192.168.1.162:3221` from the LAN. The server uses Basic Auth and stores artifacts in the RustFS `mlflow` bucket.
- Airflow tracking access uses the separate MLflow user `rassy_airflow`, with `EDIT` on the dedicated `Rassy Airflow` experiment; the MLflow admin account is not shared with Airflow.
- Tika extraction: `http://tika:9998` from workflow containers; `http://192.168.1.162:8088` from the LAN.
- Qdrant: `http://192.168.1.162:3223` from Langflow or Airflow containers. It is a separate Compose stack, has no Runtipi app row, and currently has no collections.

## W&B and Label Studio workbench

### W&B Local

- Entity: `ri-workbench`
- Project: `ri-quality-lab`
- Main run groups: `ri-quality-smoke` and `labelstudio-review-export`
- The Airflow smoke workflow writes only operational metrics and the RI model alias. It does not log user prompts or generated answer text.
- To explore the project, use the run table to filter by job type, open a run to inspect metric history and configuration, and compare multiple runs after changing one RI setting at a time.
- The W&B API key used by Airflow is stored only in Airflow's private `app.env`. Create a separate key for any new client rather than reusing the Airflow key.

### Label Studio

The **RI Response Quality Lab** project uses a pairwise review form. Reviewers choose A, B, Tie, or Both poor; score helpfulness and factuality for each candidate; mark candidate-specific issue types; and can write a corrected answer or private review note. The **Ask RI for a third draft** box uses the bundled model backend at `http://label-studio-ml:9090` with the `rassy-utility` alias. Treat model suggestions as drafts and make the human label the source of truth.

Airflow uses a Label Studio personal access token stored in its private app settings. Before each export, the DAG exchanges it for a short-lived access token and then reads the project API.

For a useful first pass, review the four synthetic seed tasks and record why one candidate is better. Then add an explicitly approved dataset through the Label Studio project import screen. Keep source material and personal data out of W&B exports unless you deliberately change the Airflow export policy.

The Airflow export includes the task ID, RI model alias, run ID, preference, ratings, and issue categories. It does not include the source prompt, context, candidate answers, corrections, or reviewer notes.

## Use the remaining apps

| App | A practical next use |
| --- | --- |
| Langflow | Build a visual flow against `rassy-fast` or `rassy-utility`; keep each flow's RI key scoped to the aliases it needs. |
| Airflow | Run the two manual workbench DAGs, then add only reviewed, repeatable operations as additional DAGs. |
| MLflow | Compare run metrics and parameters under the `Rassy Airflow` experiment; use its artifact links for files stored in RustFS. |
| RustFS | Store versioned workflow artifacts in the existing `mlflow` bucket. Keep credentials in each client's private app settings. |
| Syncthing | Sync source files into the shared Runtipi media area, then select the exact files to process. |
| Tika | Extract text and metadata from an approved file before a human checks it. Extraction does not grant RI permission to ingest it. |
| Qdrant | Use only for isolated vector experiments. RI production retrieval remains in RI's managed store. |
| Beszel | Watch this node and its container health while running larger annotation or workflow batches. |

## Data and access

- App databases, authored projects, uploads, and logs remain under their named Runtipi app-data paths.
- Syncthing's shared content remains at `/media/data`; Tika and pipeline tools should read only selected files from there.
- No file is sent to RI automatically. Retrieval ingestion requires an approved corpus and source grant in RI.
- Keep the web interfaces private to the LAN unless a deliberate route and authentication policy are configured.
- W&B Local requires its own license and API key. MLflow and W&B credentials are separate from RI credentials.
- Airflow and Label Studio secrets are stored in owner-only Runtipi app settings. Do not paste API keys into task data, project notes, or W&B run configuration.
- Back up Label Studio's PostgreSQL data and W&B's named volumes before database or server upgrades. The app data and password backup files remain private to the host owner.
