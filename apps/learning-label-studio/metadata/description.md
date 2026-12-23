# Learning Label Studio

Label Studio from the old `learning` bundle, split into its own Runtipi app.

## Deployment stance

- Internal-first data-labeling workspace on the secondary node.
- Main host port: `3222`.
- The primary public edge remains `192.168.1.57`.

## Data notes

- Label project data lives in `${APP_DATA_DIR}/app-data/learning-label-studio/named/data`.
- Postgres storage lives in `${APP_DATA_DIR}/app-data/learning-label-studio/named/postgres`.

## Migration notes

- Source repo: `/data/repos/apps/learning`
- Original compose source: `/data/repos/apps/learning/docker-compose.yml`
- Host and CSRF URLs are intentionally left override-friendly through `user-config`.

## RassyIntelligence notes

- Label Studio receives the RassyIntelligence OpenAI-compatible API for assisted annotation workflows.
- The bundled LLM backend uses the scoped `LABEL_STUDIO_RASSYINTELLIGENCE_API_KEY` and model alias `rassy-utility`.
- The default gateway URL is `http://192.168.1.162:8844/v1`.
- In a project, add a text labeling configuration with a `TextArea` named `prompt`, then add the model URL `http://label-studio-ml:9090` under Settings > Model and enable interactive preannotations.
