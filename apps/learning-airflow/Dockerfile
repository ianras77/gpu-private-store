FROM apache/airflow:3.4.1-python3.12

ARG AIRFLOW_VERSION=3.4.1
ARG PYTHON_VERSION=3.12
USER airflow
RUN pip install --no-cache-dir \
  "apache-airflow-providers-fab==3.12.0" \
  --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-${AIRFLOW_VERSION}/constraints-${PYTHON_VERSION}.txt"
