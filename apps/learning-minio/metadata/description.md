# Learning Object Storage

RustFS provides the stack's local S3-compatible object storage for experiment artifacts and workflow outputs. It keeps the existing app-data directory and exposes its S3 API on port 3225 and web console on port 3224.

## Deployment stance

- Internal-first object storage on the secondary node.
- Console host port: `3224`.
- S3 API host port: `3225`.
- The primary public edge remains `192.168.1.57`.

## Data notes

- RustFS object data lives in `${APP_DATA_DIR}/app-data/learning-minio/named/rustfs-data`.
- The previous MinIO store remains in `${APP_DATA_DIR}/app-data/learning-minio/named/data` as the migration source and is preserved after cutover.

## Migration notes

- Source repo: `/data/repos/apps/learning`
- Original compose source: `/data/repos/apps/learning/docker-compose.yml`
- Split out so object storage can be managed and backed up independently from the rest of the learning stack.

## RassyIntelligence notes

- Object storage does not call the model gateway directly.
- Workflow and experiment clients can use the S3 API endpoint at port 3225 for artifacts, exports, and evaluation assets.
- Keep credentials in `app.env` or Runtipi user config; do not bake them into the appstore package.

## Migration notes

- The official MinIO community Docker image is no longer published, so this package now uses RustFS.
- MinIO objects are copied through the S3 API into a fresh RustFS store; current RustFS releases must not be pointed at the MinIO data directory.
- Take a Runtipi backup before updating, verify bucket and object counts after the copy, then keep the MinIO source directory until client checks pass.
