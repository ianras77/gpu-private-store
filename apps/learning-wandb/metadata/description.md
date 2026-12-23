# Learning W&B

Private Weights & Biases Local dashboard for RI experiments, operational checks, and human review results.

## Deployment

- Main host port: `3226`.
- Persistent W&B server data is stored in named Runtipi app-data volumes.
- W&B does not call RI; individual workflow clients use their own scoped RI keys and report results here.

## RI quality workbench

- The starter entity is `ri-workbench` and the starter project is `ri-quality-lab`.
- Airflow logs bounded health and performance metrics to this project.
- Completed Label Studio reviews can be exported as a categorical-label Table, with task text omitted by default.
- Use a distinct W&B API key for each automated client. Airflow's key stays in its private app settings.
