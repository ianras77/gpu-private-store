"""Full RI model exercise, content-free W&B metrics, and Label Studio review setup."""

from __future__ import annotations

import math
import os
import time
import uuid
import wave
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests
import wandb
from airflow.decorators import dag, task


CHAT_MODELS = [
    "rassy-utility",
    "rassy-fast",
    "rassy-intelligence",
    "rassy-code",
    "rassy-work",
    "rassy-auto",
]

CHAT_CASES = [
    {
        "case_id": "ops-health-v1",
        "prompt": "A service health endpoint returns 200. What does that establish, and what should an operator still verify?",
        "context": "A health endpoint is a bounded liveness or readiness signal. It does not by itself prove that every model, data path, backup, or user workflow works.",
    },
    {
        "case_id": "model-routing-v1",
        "prompt": "Choose an RI model lane for a short routine summary, then explain the choice in one sentence.",
        "context": "RI has Utility for routine everyday answers, Fast for low-latency chat, Intelligence for complex reasoning, Code for software work, and Work for general reasoning and reranking support. Auto is an adaptive chat router.",
    },
    {
        "case_id": "evidence-review-v1",
        "prompt": "A teammate claims a new model is better after one successful answer. Give a concise evidence plan.",
        "context": "A useful comparison fixes the same prompts and settings, repeats across representative cases, records latency and failures, and uses blind human review for quality. One successful answer is not a quality comparison.",
    },
]

MEASUREMENT_COLUMNS = [
    "suite_id", "case_id", "model_alias", "capability", "ok", "http_status",
    "latency_seconds", "input_tokens", "output_tokens", "output_chars", "result_count",
    "score", "route_or_interfaces", "request_id", "media_bytes", "error_kind",
]


def required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Airflow setting {name} is required for this workflow")
    return value


def word_error_rate(reference: str, hypothesis: str) -> float:
    expected = reference.lower().split()
    actual = hypothesis.lower().split()
    if not expected:
        return 0.0 if not actual else 1.0
    previous = list(range(len(actual) + 1))
    for row, word in enumerate(expected, start=1):
        current = [row]
        for column, observed in enumerate(actual, start=1):
            current.append(min(current[-1] + 1, previous[column] + 1,
                               previous[column - 1] + (word != observed)))
        previous = current
    return min(1.0, previous[-1] / len(expected))


@dag(
    dag_id="ri_all_model_quality_suite",
    description="Exercise every RI model route and prepare content-free W&B metrics plus Label Studio reviews.",
    schedule=None,
    start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
    catchup=False,
    max_active_runs=1,
    tags=["rassyintelligence", "all-models", "label-studio", "wandb"],
    doc_md="""
    # RI all-model quality suite

    A manual run checks all six chat routes, the embedding and reranking APIs,
    then generates one short TTS sample and sends it through STT. W&B records
    aliases, capability metadata, status, timing, token counts, vector/ranking
    measures, audio size, and transcript error rate. It never records prompts,
    answers, transcripts, or audio.

    Synthetic chat comparisons, a retrieval relevance task, and a speech review
    task are added to Label Studio. Audio samples live in Airflow's named
    persistent `ri-media` app-data folder and are mounted read-only in Label Studio.
    """,
)
def ri_all_model_quality_suite():
    @task
    def run_suite() -> dict[str, Any]:
        base = required("RASSYINTELLIGENCE_BASE_URL").rstrip("/")
        auth = {"Authorization": f"Bearer {required('RASSYINTELLIGENCE_API_KEY')}"}
        suite_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid.uuid4().hex[:8]
        measurements: list[list[Any]] = []
        chat_outputs: dict[str, dict[str, str]] = {alias: {} for alias in CHAT_MODELS}
        succeeded = 0
        operations = 0

        catalog_response = requests.get(f"{base}/models", headers=auth, timeout=30)
        catalog_response.raise_for_status()
        catalog = catalog_response.json().get("data", [])
        catalog_ids = {item.get("id") for item in catalog}
        required_aliases = set(CHAT_MODELS) | {"rassy-embed", "rassy-rerank", "rassy-stt", "rassy-tts"}
        if required_aliases - catalog_ids:
            raise RuntimeError("RI scoped catalog is missing one or more configured workbench model aliases")

        os.environ["WANDB_API_KEY"] = required("AIRFLOW_WANDB_API_KEY")
        run = wandb.init(
            entity=required("WANDB_ENTITY"),
            project=required("WANDB_PROJECT"),
            job_type="ri-all-model-quality-suite",
            group=suite_id,
            config={
                "suite_id": suite_id,
                "model_aliases": sorted(required_aliases),
                "chat_case_count": len(CHAT_CASES),
                "privacy": "content-free metrics; no prompts, answers, transcripts, or audio",
            },
            settings=wandb.Settings(quiet=True),
        )

        def record(
            alias: str, capability: str, case_id: str, started: float, status: int, ok: bool,
            input_tokens: int = 0, output_tokens: int = 0, output_chars: int = 0,
            result_count: int = 0, score: float | None = None, route: str = "",
            request_id: str = "", media_bytes: int = 0, error_kind: str = "",
        ) -> None:
            nonlocal succeeded, operations
            measurements.append([
                suite_id, case_id, alias, capability, ok, status, time.perf_counter() - started,
                input_tokens, output_tokens, output_chars, result_count, score, route[:80],
                request_id[:80], media_bytes, error_kind[:80],
            ])
            operations += 1
            succeeded += int(ok)

        for alias in sorted(required_aliases):
            started, status = time.perf_counter(), 0
            try:
                response = requests.get(f"{base}/models/{alias}/capabilities", headers=auth, timeout=30)
                status = response.status_code
                response.raise_for_status()
                capabilities = response.json()
                interfaces = capabilities.get("interfaces") or {}
                available = ",".join(sorted(str(name) for name, enabled in interfaces.items() if enabled))
                record(alias, "catalog", "capabilities", started, status, True, route=available)
            except requests.RequestException as exc:
                record(alias, "catalog", "capabilities", started, status, False,
                       error_kind=type(exc).__name__)

        for case in CHAT_CASES:
            prompt = f"{case['prompt']}\n\nContext:\n{case['context']}"
            for alias in CHAT_MODELS:
                started, status = time.perf_counter(), 0
                try:
                    response = requests.post(
                        f"{base}/chat/completions",
                        headers=auth,
                        json={
                            "model": alias,
                            "messages": [
                                {"role": "system", "content": "Be concise and use the supplied context."},
                                {"role": "user", "content": prompt},
                            ],
                            "max_tokens": 512,
                            "temperature": 0,
                            **({"reasoning_effort": "low"} if alias in {"rassy-intelligence", "rassy-code"} else {}),
                        },
                        timeout=(10, 1200),
                    )
                    status = response.status_code
                    response.raise_for_status()
                    payload = response.json()
                    answer = str(payload.get("choices", [{}])[0].get("message", {}).get("content", "")).strip()
                    if not answer:
                        raise ValueError("empty_completion")
                    chat_outputs[alias][case["case_id"]] = answer
                    usage = payload.get("usage") or {}
                    record(
                        alias, "chat", case["case_id"], started, status, True,
                        input_tokens=int(usage.get("prompt_tokens", 0)),
                        output_tokens=int(usage.get("completion_tokens", 0)),
                        output_chars=len(answer), route=response.headers.get("X-Rassy-Route", alias),
                        request_id=response.headers.get("X-Rassy-Request-ID", ""),
                    )
                except (requests.RequestException, ValueError, KeyError, IndexError) as exc:
                    record(alias, "chat", case["case_id"], started, status, False,
                           route=alias, error_kind=type(exc).__name__)

        retrieval_task: dict[str, Any] | None = None
        query = "What does a readiness check prove, and what should a model evaluation still measure?"
        documents = [
            "A readiness check proves a bounded service path is available. A model comparison still measures outcomes across fixed prompts, failures, latency, and human-rated quality.",
            "Text-to-speech converts input text into generated audio and is reviewed for naturalness and intelligibility.",
            "Speech recognition converts an audio recording into a transcript that can be checked against a reference.",
        ]
        embedding_started, embedding_status = time.perf_counter(), 0
        try:
            query_response = requests.post(
                f"{base}/embeddings", headers=auth,
                json={"model": "rassy-embed", "input": [query], "input_type": "query"}, timeout=(10, 300),
            )
            embedding_status = query_response.status_code
            query_response.raise_for_status()
            query_vector = query_response.json()["data"][0]["embedding"]
            documents_response = requests.post(
                f"{base}/embeddings", headers=auth,
                json={"model": "rassy-embed", "input": documents, "input_type": "document"}, timeout=(10, 300),
            )
            embedding_status = documents_response.status_code
            documents_response.raise_for_status()
            document_vectors = [item["embedding"] for item in documents_response.json()["data"]]

            def cosine(left: list[float], right: list[float]) -> float:
                dot = sum(a * b for a, b in zip(left, right))
                norm = math.sqrt(sum(a * a for a in left) * sum(b * b for b in right))
                return dot / norm if norm else 0.0

            embedding_scores = [cosine(query_vector, vector) for vector in document_vectors]
            margin = embedding_scores[0] - max(embedding_scores[1:])
            record("rassy-embed", "embeddings", "readiness-evidence-v1", embedding_started,
                   embedding_status, True, output_chars=len(query_vector),
                   result_count=len(query_vector), score=margin)
            retrieval_task = {
                "data": {
                    "query": query,
                    "document_1": documents[0], "document_2": documents[1], "document_3": documents[2],
                    "score_1": f"Embedding cosine {embedding_scores[0]:.4f}",
                    "score_2": f"Embedding cosine {embedding_scores[1]:.4f}",
                    "score_3": f"Embedding cosine {embedding_scores[2]:.4f}",
                    "model_alias": "rassy-embed", "run_id": run.id,
                    "suite_id": suite_id, "case_id": "readiness-evidence-v1",
                }
            }
        except (requests.RequestException, ValueError, KeyError, IndexError, ZeroDivisionError) as exc:
            record("rassy-embed", "embeddings", "readiness-evidence-v1", embedding_started,
                   embedding_status, False, error_kind=type(exc).__name__)

        rerank_started, rerank_status = time.perf_counter(), 0
        try:
            response = requests.post(
                f"{base}/rerank", headers=auth,
                json={"model": "rassy-rerank", "query": query, "documents": documents, "top_n": 3},
                timeout=(10, 300),
            )
            rerank_status = response.status_code
            response.raise_for_status()
            results = response.json().get("results", [])
            rerank_scores = {int(item["index"]): float(item["relevance_score"]) for item in results}
            top_index = int(results[0]["index"]) if results else -1
            for index in range(3):
                if retrieval_task:
                    retrieval_task["data"][f"score_{index + 1}"] += f" · Rerank {rerank_scores.get(index, 0.0):.4f}"
            record("rassy-rerank", "rerank", "readiness-evidence-v1", rerank_started,
                   rerank_status, bool(results), result_count=len(results), score=float(top_index),
                   route=f"top_index={top_index}")
        except (requests.RequestException, ValueError, KeyError, IndexError, TypeError) as exc:
            record("rassy-rerank", "rerank", "readiness-evidence-v1", rerank_started,
                   rerank_status, False, error_kind=type(exc).__name__)

        speech_task: dict[str, Any] | None = None
        reference = "A readiness check is useful, but model quality needs repeatable human review."
        tts_started, tts_status, media_bytes = time.perf_counter(), 0, 0
        try:
            response = requests.post(
                f"{base}/audio/speech", headers={**auth, "Content-Type": "application/json"},
                json={"model": "rassy-tts", "input": reference, "voice": "aiden", "response_format": "wav"},
                timeout=(10, 600),
            )
            tts_status = response.status_code
            response.raise_for_status()
            media_dir = Path(os.environ.get("AIRFLOW_RI_MEDIA_DIR", "/opt/airflow/ri-media"))
            media_dir.mkdir(parents=True, exist_ok=True)
            filename = f"{suite_id}-rassy-tts.wav"
            audio_path = media_dir / filename
            audio_path.write_bytes(response.content)
            with wave.open(str(audio_path), "rb") as audio:
                duration_ms = int(1000 * audio.getnframes() / max(audio.getframerate(), 1))
            media_bytes = audio_path.stat().st_size
            record("rassy-tts", "speech", "speech-roundtrip-v1", tts_started, tts_status,
                   media_bytes > 44, output_chars=len(reference), result_count=duration_ms,
                   route=response.headers.get("content-type", ""), media_bytes=media_bytes)

            stt_started, stt_status = time.perf_counter(), 0
            try:
                with audio_path.open("rb") as audio_file:
                    stt_response = requests.post(
                        f"{base}/audio/transcriptions", headers=auth,
                        data={"model": "rassy-stt", "response_format": "json"},
                        files={"file": (filename, audio_file, "audio/wav")}, timeout=(10, 600),
                    )
                stt_status = stt_response.status_code
                stt_response.raise_for_status()
                transcript = str(stt_response.json().get("text", "")).strip()
                record("rassy-stt", "transcriptions", "speech-roundtrip-v1", stt_started,
                       stt_status, bool(transcript), output_chars=len(transcript),
                       score=word_error_rate(reference, transcript),
                       route=stt_response.headers.get("X-Rassy-Route", "rassy-stt"))
                speech_task = {
                    "data": {
                        "audio": f"/data/local-files/?d=ri-media/{filename}",
                        "model_alias": "rassy-tts + rassy-stt",
                        "reference_text": reference,
                        "transcription_text": transcript,
                        "run_id": run.id, "suite_id": suite_id,
                        "case_id": "speech-roundtrip-v1",
                    }
                }
            except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
                record("rassy-stt", "transcriptions", "speech-roundtrip-v1", stt_started,
                       stt_status, False, error_kind=type(exc).__name__)
        except (requests.RequestException, OSError, wave.Error, ValueError) as exc:
            record("rassy-tts", "speech", "speech-roundtrip-v1", tts_started, tts_status,
                   False, media_bytes=media_bytes, error_kind=type(exc).__name__)

        chat_tasks: list[dict[str, Any]] = []
        baseline = "rassy-utility"
        for case in CHAT_CASES:
            baseline_answer = chat_outputs.get(baseline, {}).get(case["case_id"])
            if not baseline_answer:
                continue
            for alias in CHAT_MODELS:
                if alias == baseline:
                    continue
                candidate = chat_outputs.get(alias, {}).get(case["case_id"])
                if candidate:
                    chat_tasks.append({"data": {
                        "prompt": case["prompt"], "context": case["context"],
                        "text": f"{case['prompt']}\n\nContext:\n{case['context']}",
                        "response_a": baseline_answer, "response_b": candidate,
                        "model_alias": alias, "model_alias_a": baseline, "model_alias_b": alias,
                        "run_id": run.id, "suite_id": suite_id, "case_id": case["case_id"],
                    }})

        label_studio_base = required("AIRFLOW_LABEL_STUDIO_API_URL").rstrip("/")
        refresh = requests.post(
            f"{label_studio_base}/api/token/refresh/",
            json={"refresh": required("AIRFLOW_LABEL_STUDIO_API_TOKEN")}, timeout=30,
        )
        refresh.raise_for_status()
        ls_headers = {"Authorization": f"Bearer {refresh.json()['access']}"}

        def ensure_speech_media_storage(project_id: str) -> None:
            """Register the mounted RI audio folder for project-scoped file access."""
            storage_url = f"{label_studio_base}/api/storages/localfiles/"
            response = requests.get(
                storage_url, headers=ls_headers, params={"project": project_id}, timeout=30,
            )
            response.raise_for_status()
            storages = response.json()
            if isinstance(storages, dict):
                storages = storages.get("results", [])
            target_path = "/label-studio/ri-media"
            if any(
                str(item.get("path", "")).rstrip("/") == target_path
                and str(item.get("project")) == str(project_id)
                for item in storages
            ):
                return

            created = requests.post(
                storage_url,
                headers=ls_headers,
                json={
                    "project": int(project_id),
                    "title": "RI Speech Samples",
                    "path": target_path,
                    "regex_filter": r".*\.wav$",
                    "use_blob_urls": False,
                    "synchronizable": False,
                },
                timeout=30,
            )
            created.raise_for_status()

        def import_tasks(project_setting: str, tasks: list[dict[str, Any]]) -> int:
            if not tasks:
                return 0
            project_id = required(project_setting)
            response = requests.post(
                f"{label_studio_base}/api/projects/{project_id}/import",
                params={"return_task_ids": "true"}, headers=ls_headers, json=tasks, timeout=90,
            )
            response.raise_for_status()
            return int(response.json().get("task_count", len(tasks)))

        chat_imported = import_tasks("AIRFLOW_LABEL_STUDIO_PROJECT_ID", chat_tasks)
        retrieval_imported = import_tasks(
            "AIRFLOW_LABEL_STUDIO_RETRIEVAL_PROJECT_ID", [retrieval_task] if retrieval_task else []
        )
        if speech_task:
            ensure_speech_media_storage(required("AIRFLOW_LABEL_STUDIO_SPEECH_PROJECT_ID"))
        speech_imported = import_tasks(
            "AIRFLOW_LABEL_STUDIO_SPEECH_PROJECT_ID", [speech_task] if speech_task else []
        )

        table = wandb.Table(columns=MEASUREMENT_COLUMNS, data=measurements)
        run.log({
            "model_sweep/measurements": table,
            "model_sweep/operations": operations,
            "model_sweep/successful_operations": succeeded,
            "model_sweep/success_rate": succeeded / max(operations, 1),
            "labelstudio/chat_review_tasks": chat_imported,
            "labelstudio/retrieval_review_tasks": retrieval_imported,
            "labelstudio/speech_review_tasks": speech_imported,
        })
        wandb_url = run.url or ""
        run.finish()
        return {
            "suite_id": suite_id, "catalog_models": len(catalog_ids),
            "measured_operations": operations, "successful_operations": succeeded,
            "chat_review_tasks": chat_imported, "retrieval_review_tasks": retrieval_imported,
            "speech_review_tasks": speech_imported, "wandb_url": wandb_url,
        }

    run_suite()


@dag(
    dag_id="ri_labelstudio_register_chat_assistants",
    description="Register an interactive Label Studio assistant for each RI chat route.",
    schedule=None,
    start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
    catchup=False,
    max_active_runs=1,
    tags=["rassyintelligence", "label-studio", "interactive-models"],
    doc_md="""
    # Label Studio RI chat assistants

    Register one interactive Label Studio backend for Utility, Fast,
    Intelligence, Code, Work, and the adaptive Auto router. The backends share
    a chat-only Label Studio RI key; each one is pinned to a single alias.
    """,
)
def ri_labelstudio_register_chat_assistants():
    @task
    def register_assistants() -> dict[str, Any]:
        base = required("AIRFLOW_LABEL_STUDIO_API_URL").rstrip("/")
        refresh = requests.post(
            f"{base}/api/token/refresh/",
            json={"refresh": required("AIRFLOW_LABEL_STUDIO_API_TOKEN")}, timeout=30,
        )
        refresh.raise_for_status()
        headers = {"Authorization": f"Bearer {refresh.json()['access']}"}
        project_id = int(required("AIRFLOW_LABEL_STUDIO_PROJECT_ID"))
        urls = {
            "rassy-utility": "http://label-studio-ml:9090",
            "rassy-intelligence": "http://label-studio-ml-intelligence:9090",
            "rassy-code": "http://label-studio-ml-code:9090",
            "rassy-fast": "http://label-studio-ml-fast:9090",
            "rassy-work": "http://label-studio-ml-work:9090",
            "rassy-auto": "http://label-studio-ml-auto:9090",
        }
        response = requests.get(
            f"{base}/api/ml/", params={"project": project_id}, headers=headers, timeout=30
        )
        response.raise_for_status()
        by_url = {item.get("url"): item for item in response.json()}
        registered = []
        for alias, url in urls.items():
            health = requests.get(f"{url}/health", timeout=10)
            health.raise_for_status()
            payload = {
                "project": project_id,
                "url": url,
                "title": f"RI · {alias} assistant",
                "description": f"Interactive draft assistance using the scoped RassyIntelligence {alias} chat route.",
                "is_interactive": True,
                "auto_update": False,
                "timeout": 1200,
            }
            existing = by_url.get(url)
            if existing:
                saved = requests.patch(
                    f"{base}/api/ml/{existing['id']}", headers=headers, json=payload, timeout=30
                )
                saved.raise_for_status()
                model_id = existing["id"]
            else:
                saved = requests.post(f"{base}/api/ml/", headers=headers, json=payload, timeout=45)
                saved.raise_for_status()
                model_id = saved.json()["id"]
            registered.append({"alias": alias, "model_id": model_id, "state": "registered"})
        return {"project_id": project_id, "assistants": registered}

    register_assistants()


@dag(
    dag_id="ri_export_all_model_reviews_to_wandb",
    description="Export categorical review labels from the RI chat, retrieval, and speech projects to W&B.",
    schedule=None,
    start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
    catchup=False,
    max_active_runs=1,
    tags=["label-studio", "human-review", "wandb", "all-models"],
    doc_md="""
    # Export all RI model review labels

    Run after completing tasks in the chat, retrieval, or speech projects. The
    W&B Table contains task/run identifiers, model aliases, categorical choices,
    quality ratings, and numeric relevance labels. It omits source text, answers,
    transcripts, corrections, review notes, and audio.
    """,
)
def ri_export_all_model_reviews_to_wandb():
    @task
    def export_labels() -> dict[str, Any]:
        base = required("AIRFLOW_LABEL_STUDIO_API_URL").rstrip("/")
        refresh = requests.post(
            f"{base}/api/token/refresh/",
            json={"refresh": required("AIRFLOW_LABEL_STUDIO_API_TOKEN")}, timeout=30,
        )
        refresh.raise_for_status()
        headers = {"Authorization": f"Bearer {refresh.json()['access']}"}
        projects = [
            ("chat", os.environ.get("AIRFLOW_LABEL_STUDIO_PROJECT_ID", "").strip()),
            ("retrieval", os.environ.get("AIRFLOW_LABEL_STUDIO_RETRIEVAL_PROJECT_ID", "").strip()),
            ("speech", os.environ.get("AIRFLOW_LABEL_STUDIO_SPEECH_PROJECT_ID", "").strip()),
        ]
        rows: list[list[Any]] = []
        project_counts: dict[str, int] = {}
        for kind, project_id in projects:
            if not project_id:
                continue
            tasks: list[dict[str, Any]] = []
            page = 1
            while True:
                response = requests.get(
                    f"{base}/api/tasks/",
                    params={"project": project_id, "page": page, "page_size": 100},
                    headers=headers, timeout=45,
                )
                response.raise_for_status()
                payload = response.json()
                if isinstance(payload, list):
                    tasks.extend(payload)
                    break
                page_tasks = payload.get("tasks", payload.get("results", []))
                tasks.extend(page_tasks)
                total = payload.get("total")
                if not (payload.get("next") or (len(page_tasks) == 100 and (total is None or len(tasks) < int(total)))):
                    break
                page += 1

            completed_before = len(rows)
            for task_data in tasks:
                if not task_data.get("annotations") and int(task_data.get("total_annotations", 0)):
                    detail = requests.get(
                        f"{base}/api/tasks/{task_data['id']}", headers=headers, timeout=45
                    )
                    detail.raise_for_status()
                    task_data = detail.json()
                data = task_data.get("data") or {}
                for annotation in task_data.get("annotations", []):
                    if annotation.get("was_cancelled") or not annotation.get("result"):
                        continue
                    values: dict[str, Any] = {}
                    for item in annotation["result"]:
                        name = item.get("from_name", "")
                        value = item.get("value") or {}
                        if "choices" in value:
                            selected = value.get("choices") or []
                            values[name] = ",".join(sorted(str(v) for v in selected))
                        elif "rating" in value:
                            ratings = value.get("rating") or []
                            values[name] = ratings[0] if ratings else None
                    rows.append([
                        kind,
                        task_data.get("id"),
                        str(data.get("model_alias", ""))[:80],
                        str(data.get("model_alias_a", ""))[:80],
                        str(data.get("model_alias_b", ""))[:80],
                        str(data.get("run_id", ""))[:80],
                        str(data.get("suite_id", ""))[:80],
                        values.get("preferred", ""),
                        values.get("helpfulness_a"),
                        values.get("factuality_a"),
                        values.get("helpfulness_b"),
                        values.get("factuality_b"),
                        values.get("issues_a", ""),
                        values.get("issues_b", ""),
                        values.get("relevance_1", ""),
                        values.get("relevance_2", ""),
                        values.get("relevance_3", ""),
                        values.get("preferred_document", ""),
                        values.get("naturalness"),
                        values.get("intelligibility"),
                        values.get("audio_usable", ""),
                        values.get("transcript_accurate", ""),
                    ])
            project_counts[kind] = len(rows) - completed_before

        os.environ["WANDB_API_KEY"] = required("AIRFLOW_WANDB_API_KEY")
        run = wandb.init(
            entity=required("WANDB_ENTITY"),
            project=required("WANDB_PROJECT"),
            job_type="labelstudio-all-model-review-export",
            config={
                "labelstudio_projects": {name: project_id for name, project_id in projects if project_id},
                "privacy": "categorical labels and ratings only",
            },
            settings=wandb.Settings(quiet=True),
        )
        table = wandb.Table(
            columns=[
                "project_kind", "task_id", "model_alias", "model_alias_a", "model_alias_b",
                "run_id", "suite_id", "preferred", "helpfulness_a", "factuality_a",
                "helpfulness_b", "factuality_b", "issues_a", "issues_b", "relevance_1",
                "relevance_2", "relevance_3", "preferred_document", "naturalness",
                "intelligibility", "audio_usable", "transcript_accurate",
            ],
            data=rows,
        )
        run.log({"human_review/all_model_labels": table, "human_review/completed_annotations": len(rows)})
        url = run.url or ""
        run.finish()
        return {"exported_annotations": len(rows), "project_counts": project_counts, "wandb_url": url}

    export_labels()


ri_all_model_quality_suite()
ri_labelstudio_register_chat_assistants()
ri_export_all_model_reviews_to_wandb()
