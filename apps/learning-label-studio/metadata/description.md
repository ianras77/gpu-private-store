# Learning Label Studio

Private Label Studio workspace for RI chat comparison, retrieval relevance, and speech quality review.

## Deployment

- Main host port: `3222`.
- Label Studio data and PostgreSQL both use named Runtipi app-data paths.
- Generated RI speech samples are served from Airflow's named persistent `ri-media` folder, mounted read-only.
- Six interactive chat assistants are available inside the Runtipi app network.
- All six use deterministic sampling and a 512-token output cap supported by each RI lane.

## RI review workflow

- The **RI Response Quality Lab** compares model answers, collects preference and separate quality ratings, and records candidate-specific issue categories.
- Interactive assistants cover `rassy-utility`, `rassy-fast`, `rassy-intelligence`, `rassy-code`, `rassy-work`, and `rassy-auto`.
- The **RI Retrieval and Ranking Lab** collects document relevance and preferred result order for `rassy-embed` and `rassy-rerank` outputs.
- The **RI Speech Quality Lab** collects audio naturalness and intelligibility ratings and checks `rassy-stt` transcripts against `rassy-tts` reference audio.
- Synthetic seed tasks are included so the project can be used before any private dataset is imported.
- Airflow exports task IDs, model aliases, run IDs, categorical labels, and ratings to W&B. It omits prompts, answers, corrections, transcripts, review notes, and audio.

## Connection

- RI OpenAI-compatible base URL: `http://192.168.1.162:8844/v1`.
- Label Studio assistants use the chat-only `LABEL_STUDIO_RASSYINTELLIGENCE_API_KEY` scope.
- Keep the interface private to the LAN and rotate the app key independently from Airflow.
