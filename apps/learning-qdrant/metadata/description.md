# Learning Qdrant

Qdrant from the old `learning` bundle, split into its own Runtipi app.

## Deployment stance

- Internal-first vector database on the secondary node.
- Main host port: `3223`.
- This package is intended for API clients and other apps rather than a primary browser UI.

## Data notes

- Vector storage lives in `${APP_DATA_DIR}/app-data/learning-qdrant/named/storage`.

## Migration notes

- Source repo: `/data/repos/apps/learning`
- Original compose source: `/data/repos/apps/learning/docker-compose.yml`
- Split out so vector storage can be managed independently from the other learning tools.

## RassyIntelligence notes

- This optional Qdrant instance is for isolated datasets and experiments; RassyIntelligence manages its own retrieval store.
- Do not point RI at this database without an explicit corpus and source grant.
- RI model clients call `http://192.168.1.162:8844/v1`.
