# CareerPilot AI

**A local-first, AI-powered career assistant for resume analysis, explainable job matching, and personalized skill development.**

[![CareerPilot CI](https://github.com/shadi159/CareerPilot-AI/actions/workflows/ci.yml/badge.svg)](https://github.com/shadi159/CareerPilot-AI/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-TypeScript-61DAFB?logo=react&logoColor=black)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-316192?logo=postgresql&logoColor=white)

CareerPilot combines natural language processing, multilingual deep learning, a job catalog, and automation to turn a CV into an actionable career-development plan. It identifies skills with supporting evidence, allows the user to review and correct the profile, ranks open positions, and recommends learning resources for the gaps.

The system supports **English and Hebrew**, including a right-to-left interface. Its core workflow runs locally without paid AI APIs.

## Features

| Capability | What it does |
| --- | --- |
| CV upload and analysis | Parses PDF and DOCX, detects English/Hebrew/mixed-language documents, and extracts education, projects, experience, skills, and available contact details. |
| Hybrid NLP and deep learning | Combines explicit skill extraction using taxonomy v1.2.0 with conservative suggestions from the pinned multilingual E5 transformer. Evidence is retained; suggestions require human review. |
| Profile review | Keeps the original analysis immutable while providing an editable, revisioned professional profile. |
| Job discovery | Automatically synchronizes seven configured public Greenhouse/Ashby boards. A directory of 16 discovery sources includes LinkedIn, HireMeTech, AllJobs, NVIDIA, Google, Microsoft, and other major employers. |
| Explainable matching | Filters active catalog entries by location, northern Israel, workplace, posting age, junior title, and technology/title keywords; ranks results by confirmed skills or optional local AI similarity. |
| Learning recommendations | Identifies unconfirmed skill mentions in a selected job and maps them to curated, free-to-read courses, tutorials, Make Academy, AI Agents, and MCP resources. A standalone searchable course catalog is available. |
| Bilingual career assistant | Uses grounded, typed queries against the job catalog, profile matches, and course resources. Optional local Ollama planning is available. |
| Automation | Scheduled job refresh through direct public APIs, the preferred authenticated Make workflow, or optional local n8n. |
| Security and privacy | Argon2id password hashing, signed JWTs, rate limits, upload restrictions, ownership checks, no-store analysis responses, and optional Google Sign-In. |
| Geographic job filtering | Restricts job discovery and matching to the Israeli job market, with support for Northern Israel and recognized Israeli cities. |
| Automatic chat language detection | Detects Hebrew and English independently of the interface language, supports mixed-language requests, and uses the interface language as a fallback for ambiguous messages. |
| Geographic chat validation | Identifies supported job-search locations and rejects unsupported international locations in the detected conversation language. |

## Architecture

```mermaid
flowchart TD
    U["React + TypeScript UI"] --> A["FastAPI REST API"]
    A --> DB[("PostgreSQL")]
    A --> O["Transactional outbox"]
    O --> D["Dispatcher"]
    D --> Q["Valkey broker"]
    Q --> W["Celery worker"]
    W --> P["PDF / DOCX parsing + NLP"]
    P --> E["Offline multilingual E5"]
    W --> DB
    S["Public ATS / Make / n8n"] --> J["Validated job refresh"]
    L["Verified employer leads"] --> J
    J --> DB
    A --> M["Skill matching + course recommendations"]
    M --> DB
    U --> C["Bilingual career assistant"]
    C --> A
```

CV inference and matching use local data. Broker messages contain only the analysis UUID; CV contents, JWTs, passwords, and account data are not sent to Make or external AI services.

### Technology stack

- **Frontend:** React, TypeScript, Vite, Tailwind CSS, responsive English/Hebrew interface
- **Backend:** Python 3.12, FastAPI, SQLAlchemy, Pydantic, Alembic
- **NLP / ML:** PyMuPDF, python-docx, language detection, PyTorch, sentence-transformers, multilingual E5-small
- **Storage / background processing:** PostgreSQL, Valkey, Celery, transactional outbox
- **Automation:** Make (preferred), Greenhouse and Ashby APIs, optional n8n
- **Quality / deployment:** pytest, Vitest, Playwright, GitHub Actions, Docker Compose, local Kubernetes manifests

## Getting started

**Requirements:** Git, Docker Engine / Docker Desktop with Compose, and an x64 CPU environment. For native development, Python 3.12 and Node.js 22 are also required. No paid AI API key is needed.

### Option A — Full local application with Docker Compose

Clone the repository and create a private environment file:

```bash
git clone https://github.com/shadi159/CareerPilot-AI.git
cd CareerPilot-AI
cp .env.example .env
```

In PowerShell, use `Copy-Item .env.example .env` instead of `cp`. Edit `.env` and choose a strong, unique database password and JWT secret (at least 32 random bytes). Never commit this file.

Build and provision the pinned public embedding model once:

```bash
docker compose --profile app build
docker compose --profile app run --rm -e HF_HUB_OFFLINE=0 backend python -c "from huggingface_hub import snapshot_download; snapshot_download(repo_id='intfloat/multilingual-e5-small', revision='614241f622f53c4eeff9890bdc4f31cfecc418b3')"
docker compose --profile app up -d
```

Open **[http://localhost:8080](http://localhost:8080)**. The API is available at [http://localhost:8000/docs](http://localhost:8000/docs).

For the browser smoke test, install Chromium with
`npx playwright install chromium`, start the disposable
backend and Vite, and run `npm run smoke`.
See [CV validation](CV_VALIDATION.md) and the
[semantic benchmark](backend/evaluation/SEMANTIC_BENCHMARK.md)
for reproducibility. Personal CVs, credentials, and model
weights are not included in Git.


**Docker networking and resilience**

The Nginx reverse proxy uses Docker's embedded DNS resolver
(`127.0.0.11`) with a five-second DNS cache validity period.
Backend addresses are resolved dynamically, allowing the frontend
to recover after backend container IP changes without restarting Nginx.

This behavior was verified in an isolated Docker network using two
backend containers with different IP addresses. The same frontend
container successfully communicated with both backends.

This mechanism supports recovery after address changes but does not
guarantee zero downtime during container replacement.

### Option B — Native development

From the repository root, create and configure `.env` as above and start the databases:

```bash
docker compose up -d postgres valkey
```

From `backend`, create and activate a Python 3.12 virtual environment, then:

```bash
python -m pip install -r requirements-dev.txt
python -m alembic upgrade head
python -m alembic check
python -c "from huggingface_hub import snapshot_download; snapshot_download(repo_id='intfloat/multilingual-e5-small', revision='614241f622f53c4eeff9890bdc4f31cfecc418b3')"
```

After provisioning, set `HF_HUB_OFFLINE=1` and `HF_HUB_DISABLE_TELEMETRY=1` in the backend/worker environment. For PowerShell:

```powershell
$env:HF_HUB_OFFLINE='1'
$env:HF_HUB_DISABLE_TELEMETRY='1'
```

Start the following in **three separate terminals** from `backend`, with the same environment and activated virtual environment:

```bash
uvicorn app.main:app --reload
```

```bash
celery -A app.automation.celery_app:celery_app worker --pool=prefork --concurrency=1 --loglevel=INFO
```

```bash
python -m app.automation.dispatcher
```

Linux/WSL2 is the reference worker runtime. On native Windows, `--pool=solo` can be used for local smoke testing, but Celery hard time limits are not guaranteed. If using WSL, ensure its worker can reach the configured PostgreSQL/Valkey services and that the model is cached in that environment.

In a fourth terminal, from `frontend`:

```bash
npm ci
npm run dev
```

Open the local URL printed by Vite, typically [http://localhost:5173](http://localhost:5173).

## Job discovery and automation

From `backend`, refresh the configured public boards directly:

```bash
python -m app.jobs.sync job_boards.example.json
```

Or, after configuring the Make scenario and private webhook credentials:

```bash
python -m app.jobs.sync job_boards.example.json --via-make
```

With the Compose application profile, the equivalent command from the root is:

```bash
docker compose --profile app run --rm backend python -m app.jobs.sync job_boards.example.json
```

Add `--via-make` if using Make. Make Free was activated and tested against two live ATS endpoints; its free-plan credit limits apply. Direct sync does not require a Make account. Scheduling is configured on the local host.


### Geographic scope

CareerPilot AI currently focuses on the Israeli job market.

- Job listings and matching results are restricted to recognized Israeli locations.
- Northern Israel filtering supports recognized northern cities and districts.
- International-only listings and remote positions without verified Israeli location information are excluded from search results.
- Geographic restrictions are applied before matching candidate selection and ranking.
- The chatbot rejects unsupported international job-search locations.

Geographic classification uses deterministic location aliases and
database filters rather than an external geocoding API.
Coverage is limited to supported location formats and aliases.

### Additional job sources

The dashboard's 16 source links provide discovery through employer career pages and job sites. They are **not** an assertion that all such websites provide unrestricted, free APIs or are automatically scraped. Verified public employer postings can be imported from these sources:

```bash
python -m app.jobs.import_leads verified-leads.json --validate-only
python -m app.jobs.import_leads verified-leads.json
```

The importer requires an official posting URL. A verified
publication date is optional when the original date is
unavailable. Unknown publication dates are stored as NULL
and remain eligible when a maximum job age filter is applied.
Known publication dates must not be in the future.

The importer preserves stable identity and the earliest known
publication date, avoiding treating imports as newly posted
jobs. See [source coverage and the lead JSON format](LEAD_SOURCES.md).
The system does not bypass premium access or submit
applications automatically.

## Matching methodology

1. Upload a CV and wait for the asynchronous analysis.
2. Review and confirm or reject the extracted skill evidence.
3. Filter the active job catalog, then rank the bounded candidate set.
4. Open a job's learning plan to explore unconfirmed skill mentions.

In skills mode, the match score is the fraction of recognizable job skill mentions confirmed in the profile. In hybrid mode, the score combines **80% skill coverage** and **20% clipped cosine similarity** using the local multilingual E5 model. Unknown coverage is not fabricated. Skills in a job description are not always mandatory requirements, and similarity scores are **not hiring probabilities or proof of eligibility**.

## Validation


Latest local verification: 30 December 2026.

Historical validation from 24 December 2026
([commit 9907c58](https://github.com/shadi159/CareerPilot-AI/commit/9907c58))
is retained below for comparison.

| Test | Result |
| --- | --- |
| Latest backend regression (30 Dec 2026) | **1,571 passed, 1 skipped** |
| Historical regression including actual offline E5 model | **1,292 passed, 0 skipped** |
| Geographic intent unit tests | **32/32 passed** |
| Chat language unit tests | **27/27 passed** |
| Chat language API integration tests | **16/16 passed** |
| Combined chat and geographic regression | **140/140 passed** |
| Docker chat language verification | **5/5 passed** |
| Manual bilingual chat verification | **14/14 passed** |
| Nginx configuration and DNS recovery verification | **11/11 passed** |
| Local Docker runtime | PostgreSQL 17, Valkey, FastAPI, Celery, dispatcher and Nginx verified |
| Frontend | **4 Vitest tests passed**, TypeScript and production Vite build successful |
| Real localhost E2E | Browser-based login, CV upload, queued analysis, review, matching, learning recommendations, logout; passed |
| Resume QA | Two private PDF resumes and a synthetic DOCX validated; project grouping, descriptions, and skill taxonomy improved |
| Public ATS | All **7** configured boards verified; **224** live entries returned at the time of testing |
| GitHub Actions | [Backend and frontend CI passed](https://github.com/shadi159/CareerPilot-AI/actions/runs/51457318316) |


The latest backend regression contains one skipped local-model test.
The actual offline E5 model was verified in an earlier regression
and separately loaded successfully inside the current Docker environment.

The test groups above overlap and should not be added together.
The latest regression is not a new code coverage measurement.


The previous full-project coverage baseline was 95.48% combined statement/branch coverage; see [final handoff](FINAL_HANDOFF.md) for that historical measurement and security verification. The latest regression count above is not a new coverage measurement.

Run the tests using a dedicated disposable PostgreSQL database named `careerpilot_test_db`, with credentials set in the environment:

```bash
cd backend
python -m pytest -q -W error
```

Set `RUN_LOCAL_MODEL_TESTS=1` with the pinned weights cached and offline runtime configured to include the real model smoke test. For coverage, use:

```bash
python -m pytest -q -W error --cov=app --cov-branch --cov-report=term-missing
```

From `frontend`:

```bash
npm ci
npm run test
npm run build
```

For the browser smoke test, install Chromium with
`npx playwright install chromium`, start the disposable
backend and Vite, and run `npm run smoke`.
See [CV validation](CV_VALIDATION.md) and the
[semantic benchmark](backend/evaluation/SEMANTIC_BENCHMARK.md)
for reproducibility. Personal CVs, credentials, and model
weights are not included in Git.

## Bilingual hybrid AI routing

CareerPilot AI combines deterministic intent recognition with
an optional local Qwen 2.5 3B model through Ollama.

- Supports English and Hebrew career requests.
- Uses deterministic rules for recognized intents and greetings.
- Uses the optional LLM for unresolved, nontrivial requests.
- Validates supported geographic requests before model inference.
- Derives search filters from deterministic rules.
- Validates model output against a typed Pydantic schema.
- Falls back to deterministic routing on handled model failures.
- Requires no paid external AI API.

### Local AI verification (30 Dec 2026)

| Verification | Result |
| --- | --- |
| Direct Qwen bilingual benchmark | 20/20 passed |
| Hybrid routing benchmark | 16/16 passed |
| English classification | 10/10 passed |
| Hebrew classification | 10/10 passed |
| Targeted automated regression | 174/174 passed |
| Full backend regression | 1,571 passed, 1 skipped |
| Average direct warm LLM latency | 1.825 seconds |
| Average hybrid rules latency | 0.8 milliseconds |
| Average hybrid LLM latency | 1.605 seconds |
| LLM calls avoided in hybrid benchmark | 62.5% |

The benchmark used a local NVIDIA GTX 1050 Ti with 4 GiB VRAM.
Results describe the tested scenarios, not general model accuracy.
Some benchmark inputs overlap with system prompt examples.

The optional LLM remains disabled by default.
Further adversarial testing, fallback hardening, concurrency
testing, and Docker-to-Ollama integration remain outstanding.

## Security and scope

- Passwords are stored with **Argon2id**; SHA-256 is used for integrity and HMAC signatures, not as a fast substitute for password hashing.
- Google Sign-In is optional. Configure a free Web OAuth client ID and authorized local origin as documented in [SECURITY.md](SECURITY.md). Cryptographic and adversarial token tests passed; actual account sign-in still requires local client configuration.
- Keep CVs on encrypted local storage. Raw resume contents in PostgreSQL are not application-layer encrypted. Do not expose the local service publicly without TLS, secret management, backups, and a production security review.
- The local MVP does not claim perfect CV extraction, OCR of image-only documents, unrestricted web scraping, exhaustive course search, autonomous applications, or a production cloud deployment. Optional certificates, compute, and third-party services may have separate terms.
- Geographic filtering and chat language detection run locally without paid external APIs.
- Chat language detection supports Hebrew and English, with heuristic handling of mixed or ambiguous messages.
- Geographic filtering does not independently verify work authorization, hiring eligibility, or every possible location format.
- Dynamic Nginx DNS resolution has been verified locally in Docker; production cloud networking and availability require separate validation.

## Project structure

```text
CareerPilot-AI/
├── backend/          API, database, NLP, ML, jobs, agent, migrations and tests
├── frontend/         React / TypeScript dashboard and frontend tests
├── automation/       Make setup and optional n8n workflow
├── deployment/       Local Kubernetes manifests
├── .github/          GitHub Actions CI
├── docker-compose.yml
├── .env.example
└── README.md
```

## Technical documentation

| Topic | Documentation |
| --- | --- |
| CV parsing, evidence, asynchronous processing, reliability | [CV validation and regression case study](CV_VALIDATION.md) |
| Public job discovery and verified employer lead imports | [Job sources and learning resources](LEAD_SOURCES.md) |
| Explainable AI matching | Skills-based and semantic job matching |
| Skill gaps and learning resources | Personalized learning recommendations |
| Bilingual agent and optional local LLM | Hebrew and English career assistance |
| Automation | [Make setup](automation/MAKE_SETUP.md) |
| UI and frontend | React, TypeScript, Vite, and Tailwind CSS |
| Local deployment | Docker Compose and Kubernetes |
| Security, Google configuration, verification | [Security](SECURITY.md), [Final MVP handoff](FINAL_HANDOFF.md) |

---

Developed by [Shadi Alkeesh](https://github.com/shadi159).
