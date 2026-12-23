# CareerPilot-AI
An AI-powered career assistant that combines deep learning, NLP, intelligent automation, CV analysis, job matching, and personalized learning recommendations.

## Stage 5 — CV Parsing & NLP

The backend extracts text from PDF and DOCX, detects English, Hebrew and mixed
documents, preserves original evidence offsets, extracts explicit skills using a
versioned taxonomy, and generates conservative inferred skill suggestions with a
local multilingual transformer. Uploaded documents and original analysis results
are immutable; users review and edit a separate versioned profile.

### Local setup (Python 3.12, x64 CPU)

1. Copy `.env.example` to `.env` and set a strong JWT secret and a local database
   password. Never commit `.env`.
2. From the repository root run `docker compose up -d postgres valkey`.
3. From `backend` activate the Python 3.12 virtual environment, then run:
   `python -m pip install -r requirements-dev.txt`, `alembic upgrade head`,
   and `alembic check`.
4. Provision the selected public model **once** while online (weights only,
   not resume data):
   ```shell
   python -c "from huggingface_hub import snapshot_download; snapshot_download(repo_id='intfloat/multilingual-e5-small', revision='614241f622f53c4eeff9890bdc4f31cfecc418b3')"
   ```
   Set `HF_HUB_OFFLINE=1` and `HF_HUB_DISABLE_TELEMETRY=1` for runtime.
   In PowerShell: `$env:HF_HUB_OFFLINE='1'; $env:HF_HUB_DISABLE_TELEMETRY='1'`.
   The application only loads the pinned model from the local cache, with remote
   model code disabled. If weight loading fails for a semantic request, the
   analysis fails safely rather than pretending rules are model inference.
5. Run these commands in three separate terminal sessions from `backend`:
   ```shell
   uvicorn app.main:app --reload
   celery -A app.automation.celery_app:celery_app worker --pool=prefork --concurrency=1 --loglevel=INFO
   python -m app.automation.dispatcher
   ```
   Use Linux/WSL for the prefork worker (the reference runtime, which supports
   Celery worker time limits). Native Windows development can use
   `--pool=solo` for a local smoke test, but worker hard time limits are not
   guaranteed there. The independent dispatcher still marks stale database
   records as timed out. If using WSL, make sure its worker can access the
   PostgreSQL and Valkey addresses configured in its environment and provision
   weights in that worker's cache.

### Authenticated API

- `POST /api/v1/resumes/{resume_id}/analyses` — 202 Accepted, Location header;
  atomically records a pending analysis and an outbox message.
- `GET /api/v1/resumes/{resume_id}/analyses` — metadata-only history.
- `GET /api/v1/analyses/{analysis_id}` — status, safe errors, and completed result.
- `GET /api/v1/analyses/{analysis_id}/profile` — draft or reviewed profile.
- `PUT /api/v1/analyses/{analysis_id}/profile` — JSON `revision` and
  `profile_data`; mark amended skills as user-corrected or user-provided.
- `POST /api/v1/analyses/{analysis_id}/profile/confirm` — JSON `revision`;
  confirm/reject each skill first so no inferred skill is silently approved.
- `DELETE /api/v1/analyses/{analysis_id}/profile?revision=N` — restore the AI
  draft, deliberately preserving the original analysis.

Every endpoint requires an active authenticated owner; other users receive 404.
Conflicting active analyses, stale profile revisions, and invalid lifecycle
transitions return 409. Analysis data responses are marked no-store.

### Reliability and limits

Queue messages contain only the analysis UUID. PostgreSQL is authoritative;
the dispatcher claims outbox events using row locks, retries failed publication,
and recovers stale leases. Worker deliveries are idempotent. Pending records
expire after 30 minutes, processing after five minutes. A delayed worker cannot
replace a recovered result. Original file size is limited to 10 MiB, PDF page
count to 50, extracted text to 100,000 characters, analysis history to 10 per
resume, and structured results to 1 MiB / 500 skills.

Evidence is always from the original extracted text (with a PDF page when
available); DOCX has no reliable rendered page boundaries. Image-only and
encrypted documents are rejected, not OCR-ed. Arbitrary PDF layouts may produce
quality warnings; geometry is used only when a conservative reading-order
override preserves the same characters. Explicit and inferred skills are distinct;
similarity scores are not probabilities. The initial semantic taxonomy covers
six broad concepts and does not infer a specific language/framework from vague
descriptions. User edits never overwrite the original output.

### Verification

Run `pytest -q -W error --cov=app --cov-branch --cov-report=term-missing --cov-fail-under=95` against
the dedicated test database `careerpilot_test_db`. To explicitly include the
real local model smoke test, set `RUN_LOCAL_MODEL_TESTS=1` and offline cache
environment variables first. No personal CVs, raw training data, fonts or model
weights are included in Git. E5-small is MIT licensed; MiniLM is Apache-2.0 licensed. The synthetic bilingual model comparison is
documented in [backend/evaluation/SEMANTIC_BENCHMARK.md](backend/evaluation/SEMANTIC_BENCHMARK.md).

For a real broker/worker smoke, create a **disposable** database named
`careerpilot_stage5_smoke`, configure `POSTGRES_DB` accordingly in all sessions,
apply migrations, start a local Valkey and Celery worker, and run
`python -m evaluation.smoke_async` from backend. It uses a generated sample,
publishes a UUID-only task through the broker, waits for the completed bilingual
analysis and profile, then removes the synthetic user.

The PDF evaluation suite also runs against a user-supplied local manifest with
isolated splits, producing only anonymized document IDs and aggregate metrics.
From backend, set `PYTHONPATH=tests` (PowerShell: `$env:PYTHONPATH='tests'`) and run:

```shell
python -m evaluation.benchmark_pdf
python -m evaluation.run_dataset path/to/local/dataset --split held_out
```

Six generated reference cases include English, Hebrew, mixed, multi-column,
multi-page with a blank page, and an invalid document. The initial benchmark
reported 100% expected-status/error/warning agreement, 100% required phrase
recall, 0.625% mean character error rate and 0% word error rate. These are
small synthetic tests, not production-level accuracy guarantees.

See [Stage 5 technical handoff](STAGE5_HANDOFF.md) for the implementation
and verified test results before beginning the next stage.

## Stage 6 — Job Discovery

See [public ATS configuration and job catalog API](STAGE6_HANDOFF.md).

## Stage 7 — AI Matching Engine

See [matching scoring and API](STAGE7_HANDOFF.md).

## Stage 8 — Skill Gap & Courses

See [learning plan API and catalog](STAGE8_HANDOFF.md).

## Stage 9 — AI Agent & Chatbot

See [bilingual assistant API](STAGE9_HANDOFF.md).

## Stage 10 — n8n Automation

See [daily job refresh workflow](STAGE10_HANDOFF.md).

## Stage 11 — Web frontend

See [React dashboard setup](STAGE11_HANDOFF.md).

## Stage 12 — Deployment

See [local Compose and Kubernetes setup](STAGE12_HANDOFF.md). No paid service required.

## Final security and Google sign-in

See [security controls, local Google setup and verification](SECURITY.md).
Password storage uses Argon2id; SHA-256 is used where appropriate for integrity
and HMAC signatures, not as a fast substitute for password hashing.

See [final project handoff and verified results](FINAL_HANDOFF.md) for stage
commits, test results, local startup instructions and outstanding live checks.

### Expanded job discovery

The job dashboard includes free discovery links to LinkedIn, HireMeTech,
AllJobs and major employer career sites. Verified public listings can
be imported without paid APIs; see [expanded sources and course workflow](LEAD_SOURCES.md).
The existing public ATS / Make synchronization remains unchanged.

For the local resume parsing regression and synthetic QA procedure, see [CV validation](CV_VALIDATION.md).
