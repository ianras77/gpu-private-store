FROM apache/airflow:3.4.1-python3.12

COPY constraints-3.4.1-python3.12.txt /tmp/airflow-constraints.txt
COPY dags/ /opt/airflow/packaged-dags/
USER airflow
RUN pip install --no-cache-dir \
  "apache-airflow-providers-fab==3.12.0" \
  "wandb==0.32.0" \
  --constraint /tmp/airflow-constraints.txt
