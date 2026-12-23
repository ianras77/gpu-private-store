# RassyIntelligence learning stack

This guide describes how the learning apps work together on the secondary Runtipi node.

## RassyIntelligence connection

- Base URL: `http://192.168.1.162:8844/v1`
- Langflow, Label Studio, and Airflow use separate application API keys.
- Default aliases: `rassy-fast` for interactive chat, `rassy-utility` for annotation and general workflow tasks, `rassy-code` for code tasks, and `rassy-embed` for embeddings.
- Keys are scoped to only the aliases and endpoint groups each app uses. Rotate them independently.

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

## Data and access

- App databases, authored projects, uploads, and logs remain under their named Runtipi app-data paths.
- Syncthing's shared content remains at `/media/data`; Tika and pipeline tools should read only selected files from there.
- No file is sent to RI automatically. Retrieval ingestion requires an approved corpus and source grant in RI.
- Keep the web interfaces private to the LAN unless a deliberate route and authentication policy are configured.
- W&B Local requires its own license and API key. MLflow and W&B credentials are separate from RI credentials.

## Label Studio model setup

The bundled Label Studio model backend is available inside the app network at `http://label-studio-ml:9090`. For a text project, add a `TextArea` named `prompt` to the labeling configuration, then open **Settings > Model**, connect that backend, and enable interactive preannotations. The model will run only when an annotator requests a response or a configured prediction action runs.
