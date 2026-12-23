# Learning Label Studio

Private Label Studio workspace for pairwise RI response review and human quality labels.

## Deployment

- Main host port: `3222`.
- Label Studio data and PostgreSQL both use named Runtipi app-data paths.
- The bundled interactive model backend is available as `http://label-studio-ml:9090` inside the Runtipi app network.

## RI review workflow

- The **RI Response Quality Lab** compares two candidate answers, collects preference and separate quality ratings, and records candidate-specific issue categories.
- The connected model backend uses the scoped `rassy-utility` alias. Reviewers can ask RI for a third draft from the task screen.
- Synthetic seed tasks are included so the project can be used before any private dataset is imported.
- The Airflow export sends task IDs, model aliases, run IDs, categorical labels, and ratings to W&B. It omits prompts, answers, corrections, and reviewer notes.

## Connection

- RI OpenAI-compatible base URL: `http://192.168.1.162:8844/v1`.
- Label Studio and the model backend use the scoped `LABEL_STUDIO_RASSYINTELLIGENCE_API_KEY`.
- Keep the interface private to the LAN and rotate the app key independently from Airflow.
