"""RI quality smoke checks and privacy-conscious Label Studio review export."""

from __future__ import annotations

import os
import time
from datetime import datetime, timezone
from typing import Any

import requests
import wandb
from airflow.decorators import dag, task


def _required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Airflow setting {name} is required for this workflow")
    return value


def _log_mlflow(metrics: dict[str, float], model: str, ok: bool) -> str:
    """Log a compact run through the MLflow REST API, without sending prompt text."""
    base = _required("MLFLOW_TRACKING_URI").rstrip("/")
    auth_user = os.environ.get("MLFLOW_TRACKING_USERNAME", "")
    auth_password = os.environ.get("MLFLOW_TRACKING_PASSWORD", "")
    auth = (auth_user, auth_password) if auth_user else None
    experiment_name = os.environ.get("AIRFLOW_MLFLOW_EXPERIMENT_NAME", "Rassy Airflow")

    response = requests.get(
        f"{base}/api/2.0/mlflow/experiments/get-by-name",
        params={"experiment_name": experiment_name},
        auth=auth,
        timeout=30,
    )
    if response.status_code == 404:
        response = requests.post(
            f"{base}/api/2.0/mlflow/experiments/create",
            json={"name": experiment_name},
            auth=auth,
            timeout=30,
        )
        response.raise_for_status()
        experiment_id = response.json()["experiment_id"]
    else:
        response.raise_for_status()
        experiment_id = response.json()["experiment"]["experiment_id"]

    now_ms = int(time.time() * 1000)
    created = requests.post(
        f"{base}/api/2.0/mlflow/runs/create",
        json={
            "experiment_id": experiment_id,
            "start_time": now_ms,
            "run_name": "ri-quality-smoke",
            "tags": [
                {"key": "model_alias", "value": model},
                {"key": "source", "value": "airflow-ri-quality-workbench"},
                {"key": "request_succeeded", "value": str(ok).lower()},
            ],
        },
        auth=auth,
        timeout=30,
    )
    created.raise_for_status()
    run_id = created.json()["run"]["info"]["run_id"]
    batch = {
        "run_id": run_id,
        "metrics": [
            {"key": key, "value": value, "timestamp": now_ms, "step": 0}
            for key, value in metrics.items()
        ],
        "params": [{"key": "model_alias", "value": model}],
        "tags": [],
    }
    logged = requests.post(
        f"{base}/api/2.0/mlflow/runs/log-batch",
        json=batch,
        auth=auth,
        timeout=30,
    )
    logged.raise_for_status()
    requests.post(
        f"{base}/api/2.0/mlflow/runs/update",
        json={"run_id": run_id, "status": "FINISHED", "end_time": int(time.time() * 1000)},
        auth=auth,
        timeout=30,
    ).raise_for_status()
    return run_id


@dag(
    dag_id="ri_quality_workbench_smoke",
    description="Manually verify RI chat and record safe metrics in W&B and MLflow.",
    schedule=None,
    start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
    catchup=False,
    max_active_runs=1,
    tags=["rassyintelligence", "quality", "wandb", "mlflow"],
    doc_md="""
    # RI quality workbench smoke

    Trigger this DAG after changing an RI alias or client settings. It sends one
    bounded `rassy-utility` request and logs only status, latency, token counts,
    and model alias to W&B Local and MLflow. Prompt and response text are not logged.
    """,
)
def ri_quality_workbench_smoke():
    @task
    def call_ri() -> dict[str, Any]:
        base = _required("RASSYINTELLIGENCE_BASE_URL").rstrip("/")
        key = _required("RASSYINTELLIGENCE_API_KEY")
        model = os.environ.get("RASSYINTELLIGENCE_CHAT_MODEL", "rassy-utility")
        started = time.perf_counter()
        response = requests.post(
            f"{base}/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json={
                "model": model,
                "messages": [{"role": "user", "content": "Reply with exactly OK."}],
                "max_tokens": 256,
                "temperature": 0,
            },
            timeout=120,
        )
        elapsed = time.perf_counter() - started
        response.raise_for_status()
        payload = response.json()
        answer = payload.get("choices", [{}])[0].get("message", {}).get("content", "").strip()
        if answer.upper() != "OK":
            raise RuntimeError("RI smoke request returned an unexpected response")
        usage = payload.get("usage") or {}
        return {
            "model": model,
            "latency_seconds": elapsed,
            "prompt_tokens": int(usage.get("prompt_tokens", 0)),
            "completion_tokens": int(usage.get("completion_tokens", 0)),
            "http_status": float(response.status_code),
            "request_succeeded": 1.0,
        }

    @task
    def record_run(result: dict[str, Any]) -> dict[str, str]:
        model = str(result["model"])
        metrics = {
            "ri/request_succeeded": float(result["request_succeeded"]),
            "ri/latency_seconds": float(result["latency_seconds"]),
            "ri/prompt_tokens": float(result["prompt_tokens"]),
            "ri/completion_tokens": float(result["completion_tokens"]),
            "ri/http_status": float(result["http_status"]),
        }
        entity = _required("WANDB_ENTITY")
        project = _required("WANDB_PROJECT")
        os.environ["WANDB_API_KEY"] = _required("AIRFLOW_WANDB_API_KEY")
        run = wandb.init(
            entity=entity,
            project=project,
            job_type="ri-quality-smoke",
            config={"model_alias": model, "source": "airflow-ri-quality-workbench"},
            settings=wandb.Settings(quiet=True),
        )
        run.log(metrics)
        wandb_url = run.url or ""
        run.finish()
        mlflow_run_id = _log_mlflow(metrics, model, bool(result["request_succeeded"]))
        return {"wandb_url": wandb_url, "mlflow_run_id": mlflow_run_id}

    record_run(call_ri())


@dag(
    dag_id="labelstudio_review_labels_to_wandb",
    description="Export completed categorical human labels to a W&B comparison table.",
    schedule=None,
    start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
    catchup=False,
    max_active_runs=1,
    tags=["label-studio", "human-review", "wandb"],
    doc_md="""
    # Label Studio to W&B review export

    Trigger this DAG manually after reviewers finish annotations. It refreshes the
    configured Label Studio access token and exports completed categorical labels
    (preference, quality ratings, and issue categories) to W&B. Prompt, response,
    correction, and reviewer note text are intentionally omitted from the artifact.
    """,
)
def labelstudio_review_labels_to_wandb():
    @task
    def export_review_labels() -> dict[str, Any]:
        base = _required("AIRFLOW_LABEL_STUDIO_API_URL").rstrip("/")
        pat = _required("AIRFLOW_LABEL_STUDIO_API_TOKEN")
        project_id = _required("AIRFLOW_LABEL_STUDIO_PROJECT_ID")
        token_response = requests.post(
            f"{base}/api/token/refresh/", json={"refresh": pat}, timeout=30
        )
        token_response.raise_for_status()
        access = token_response.json()["access"]
        headers = {"Authorization": f"Bearer {access}"}
        tasks: list[dict[str, Any]] = []
        page = 1
        while True:
            response = requests.get(
                f"{base}/api/tasks/",
                params={"project": project_id, "page": page, "page_size": 100},
                headers=headers,
                timeout=45,
            )
            response.raise_for_status()
            payload = response.json()
            if isinstance(payload, list):
                tasks.extend(payload)
                break
            page_tasks = payload.get("tasks", payload.get("results", []))
            tasks.extend(page_tasks)
            total = payload.get("total")
            next_page = bool(payload.get("next")) or (
                len(page_tasks) == 100 and (total is None or len(tasks) < int(total))
            )
            if not next_page:
                break
            page += 1

        rows: list[list[Any]] = []
        for task_data in tasks:
            # Label Studio's task collection omits full annotation payloads. Fetch
            # detail only for labeled tasks so large projects avoid one request per
            # unanswered item while retaining the actual categorical annotations.
            if not task_data.get("annotations") and int(task_data.get("total_annotations", 0)):
                detail = requests.get(
                    f"{base}/api/tasks/{task_data['id']}", headers=headers, timeout=45
                )
                detail.raise_for_status()
                task_data = detail.json()
            for annotation in task_data.get("annotations", []):
                if annotation.get("was_cancelled") or not annotation.get("result"):
                    continue
                values: dict[str, Any] = {}
                for item in annotation["result"]:
                    name = item.get("from_name")
                    value = item.get("value") or {}
                    if name == "preferred":
                        values[name] = (value.get("choices") or [""])[0]
                    elif name in {"helpfulness_a", "factuality_a", "helpfulness_b", "factuality_b"}:
                        values[name] = (value.get("rating") or [None])[0]
                    elif name in {"issues_a", "issues_b"}:
                        values[name] = ",".join(sorted(value.get("choices") or []))
                data = task_data.get("data") or {}
                rows.append(
                    [
                        task_data.get("id"),
                        str(data.get("model_alias", ""))[:80],
                        str(data.get("run_id", ""))[:80],
                        values.get("preferred", ""),
                        values.get("helpfulness_a"),
                        values.get("factuality_a"),
                        values.get("helpfulness_b"),
                        values.get("factuality_b"),
                        values.get("issues_a", ""),
                        values.get("issues_b", ""),
                    ]
                )

        os.environ["WANDB_API_KEY"] = _required("AIRFLOW_WANDB_API_KEY")
        run = wandb.init(
            entity=_required("WANDB_ENTITY"),
            project=_required("WANDB_PROJECT"),
            job_type="labelstudio-review-export",
            config={"labelstudio_project_id": project_id, "privacy": "categorical labels only"},
            settings=wandb.Settings(quiet=True),
        )
        table = wandb.Table(
            columns=[
                "task_id",
                "model_alias",
                "run_id",
                "preferred",
                "helpfulness_a",
                "factuality_a",
                "helpfulness_b",
                "factuality_b",
                "issues_a",
                "issues_b",
            ],
            data=rows,
        )
        run.log({"human_review/labels": table, "human_review/completed_annotations": len(rows)})
        url = run.url or ""
        run.finish()
        return {"exported_annotations": len(rows), "wandb_url": url}

    export_review_labels()


ri_quality_workbench_smoke()
labelstudio_review_labels_to_wandb()
