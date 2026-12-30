# CareerPilot AI — final local MVP handoff (24 Dec 2026)

All twelve planned stages have their implementation in the repository. This
handoff covers stages 6–12 and final security hardening, following the Stage 5
handoff. It is a local-first MVP, not a claim of a deployed production service
or perfect model accuracy.

## Implemented and pushed

| Stage | Commit | Deliverable |
|---|---|---|
| 6 Job discovery | `e30a032` | Public Greenhouse/Ashby ATS boards, stable job IDs, transactional refresh, age/region/workplace filters and posting links |
| 7 AI matching | `b949f3b` | Confirmed skill coverage, optional pinned local multilingual semantic ranking, explainable gaps |
| 8 Learning | `713a897` | Curated free-to-read course/tutorial recommendations mapped to skills |
| 9 Agent & chatbot | `e24b887` | Bilingual typed intent routing, grounded job/match/course reads, optional local Ollama planner |
| 10 Automation | `007de4b` | Local n8n refresh workflow (optional) and operator-only endpoint |
| 11 Frontend | `96a192a` | React/TypeScript responsive bilingual UI and browser smoke |
| Preferred Make automation | `b1a2cd0` | Outgoing authenticated Make webhook, source filtering, validated results, no inbound public access; live Free-account activation later verified |
| 12 Deployment | `7f2012e` | Compose app profile, local Kubernetes resources, migration/model provision/refresh jobs, CI |
| Final features & security | `aae7e1e` | Google sign-in, nonce and rate protection, JWT hardening, bounded requests, dependency upgrades, Tailwind, query/junior/learning/profile UI enhancements |

All changes above are on main; commit messages describe the work, and the
commits were authored under the repository owner's GitHub identity. No API
key, real user CV, model weights, or account password was committed.

## Verified results

| Check | Result |
|---|---|
| Backend full regression (Python 3.12.16, dedicated PostgreSQL 16.2) | **1,269 passed, 0 skipped, 95.48% combined statement/branch coverage**; 95% gate passed. Real pinned multilingual E5 smoke included. |
| Coverage breakdown | 96.58% statements, 91.14% branches |
| Frontend | TypeScript compile and production Vite build successful, **4 Vitest tests passed** |
| Real asynchronous E2E | PostgreSQL 16.2 + Valkey 8.1.0 + Celery prefork + dispatcher + actual offline E5 multilingual synthetic CV analysis, profile persisted; passed |
| Real Chromium browser E2E | Registration/login, synthetic CV upload, real queued analysis, review/confirmation, northern job filters, matching, course recommendation, chat, Hebrew RTL, sign-out, no localStorage token; passed |
| Alembic | Full fresh migration to `318f2b03de44`; model/schema no-drift check passed |
| Compose | Official Docker Compose `--profile app config --quiet` passed |
| Kubernetes | kubeconform strict schema validation: **20/20 resources valid**, none skipped; no running cluster claimed |
| Public ATS | Live Greenhouse and Ashby endpoint smoke: 182 and 6 open listings respectively at verification time; exact counts vary |
| Security static scan | Bandit: **0 findings** over 4,641 server-code lines |
| Python dependency audit | 35 reported advisories in filelock/setuptools fixed by upgrading to 4.3.0/84.1.0; re-audit returned no known vulnerabilities for audited packages. CPU wheel torch 2.15.0+cpu was not found in PyPI audit, so base torch 2.15.0 was queried separately and had no reported vulnerabilities. pip check clean. |
| Frontend dependency audit | npm audit: **0 known vulnerabilities** (all dependency types) |
| Secrets and personal files | Scanned 291 historical Git blobs for common private keys, GitHub, Google OAuth, AWS and OpenAI key patterns; **0 matches**; no tracked PDF/DOCX/key/model-weight extension. Pattern scanning is not proof of absence of every secret. |
| GitHub Actions | Stage 12 [run 51447311127](https://github.com/shadi159/CareerPilot-AI/actions/runs/51447311127) succeeded. Final code [run 51449663996](https://github.com/shadi159/CareerPilot-AI/actions/runs/51449663996) completed successfully (backend and frontend). |

The Google tests verify cryptographic signing through Google's ID-token
verification library using generated RSA certificates, including invalid
signatures, wrong issuer/audience, expiration, replay, origin mismatch,
unverified e-mail, and password-account collision. JWT tampering, password
salt/hash behavior, brute force throttling, authorization, invalid uploads,
request limits, no-store, and SQL query escaping are tested. See
[SECURITY.md](SECURITY.md), which distinguishes hashing, signed JWTs and actual
encryption. No audit can certify the absence of all vulnerabilities.

## Start on the owner's Windows computer

1. Do not overwrite any unsaved local work. In the repository run
   `git status --short`, then `git pull --ff-only origin main` only if the
   checkout is clean (or save existing work first).
2. Verify the local `.env` contains the existing DB credentials and a
   strong random JWT secret. Do not commit it; new Google/Make settings are
   optional. See .env.example.
3. Follow the deployment instructions in [README.md](README.md):
   profile, provision the free pinned model, and start it. Open
   http://localhost:8080. Existing Stage 5 backend-only development commands
   still work.
4. The preferred Make workflow uses authenticated outbound HTTPS to Make,
   not a public callback into this computer. Follow
   [Make setup](automation/MAKE_SETUP.md) to configure the local webhook credentials. The owner's Free-account Make
   scenario was signed in, activated and tested. Direct local ATS sync works even without Make.
5. Set up the optional free Google Web OAuth client ID and exact origin
   as explained in [SECURITY.md](SECURITY.md). No paid APIs or client secret
   required. Actual sign-in must be tested against the configured client.

## Outstanding live verification / scope

- Make: the Free-account scenario was activated and verified with live Greenhouse/Ashby
  and unauthorized/invalid-payload tests, including the actual Python integration.
  The local Windows .env and scheduler are not yet configured. No Make subscription
  was purchased. The free-plan quota applies; direct sync stays free and available.
- Real Google account login is intentionally disabled until the user
  configures their own Google web OAuth client ID and authorized origin.
  The backend/SDK path and cryptographic verification were tested without
  collecting live Google credentials.
- Docker and Kubernetes configurations were validated, but a local Docker
  daemon/cluster was not available for image builds and live rollout.
  Reference runtime was Linux/Python 3.12/PostgreSQL 16.2; original Windows
  checkout and its PostgreSQL 17 container have not been altered.
- Optional Ollama planner was tested against a mocked local protocol;
  actual local qwen2.5:3b runtime needs installation/provisioning.
- The free course catalog is deliberately curated and not an exhaustive
  live search of every educational site. ATS coverage is limited to
  configured supported public boards; no premium job access or LinkedIn
  scraping. Match scores are heuristic, not proof of eligibility. OCR,
  arbitrary PDF layouts, advanced autonomous agent planning, persistent
  agent memory and automatic applications are outside this local MVP.
- Raw CV data in PostgreSQL is not application-layer encrypted; keep this
  on encrypted local storage and do not expose it publicly without a
  production security/operations review. PyMuPDF's existing free/open-source
  licensing is subject to its license terms; review distribution obligations
  before using the app commercially.

No paid service or purchase is necessary for the local workflow. User
authentication and integration configuration are deliberately not faked.

## Make live integration follow-up

See [verified activation and live checks](automation/MAKE_SETUP.md#verified-activation-24-dec-2026). No private webhook URL, API key or account identifier is committed.


## Local deployment and engineering update — 30 December 2026

### 1. Geographic job filtering

- Restricted job search and matching to the Israeli job market.
- Introduced shared geographic filtering for job listings,
  matching, and job-based learning recommendations.
- Added support for recognized Israeli cities and northern districts.
- Applied geographic filtering before matching candidate selection
  and ranking.
- Excluded international-only listings and remote listings without
  recognized Israeli location information.
- Added deterministic geographic intent detection to the career assistant.
- Preserved jobs with unknown publication dates when applying
  maximum-age filters.

Geographic filtering is based on recognized aliases and location
formats. It does not provide universal geocoding or independently
verify employment eligibility.

### 2. Automatic conversation language detection

- Added a dedicated chat language resolution module.
- Separated conversation response language from interface language.
- Supported Hebrew and English requests independently of the UI setting.
- Added heuristic handling of mixed Hebrew and English requests.
- Retained the interface language as a fallback for ambiguous inputs.
- Preserved the existing CV language detection pipeline.
- Added localized responses for unsupported job-search locations.

Language detection runs locally without paid external APIs.
Mixed-language and ambiguous requests remain subject to heuristic
limitations.

### 3. Frontend improvements

- Clarified that job search focuses on Israel.
- Updated English and Hebrew geographic search labels.
- Added localized empty-result messages after job searches.
- Preserved existing interface language settings and RTL support.

### 4. Docker networking and reliability

The Nginx reverse proxy was updated to use Docker's embedded
DNS resolver at 127.0.0.11, with a five-second cache validity
period and a five-second resolver timeout.

Dynamic upstream resolution allows Nginx to recover after
backend container IP changes without restarting the frontend.

Verification included:

- Successful frontend image rebuild.
- Successful Nginx configuration validation.
- Backend container recreation.
- Direct backend and reverse-proxy health checks.
- Isolated DNS recovery testing with two distinct backend IPs.
- HTTP 200 responses from both test backends.
- Preservation of the frontend container identity.
- Removal of all temporary DNS test containers and their network.
- Successful health checks after test environment cleanup.

The isolated test demonstrated recovery after an actual upstream
IP change. It did not establish zero-downtime availability.

### 5. Validation results

| Verification | Result |
| --- | --- |
| Latest backend regression | 1,571 passed, 1 skipped |
| Geographic intent unit tests | 32/32 passed |
| Chat language unit tests | 27/27 passed |
| Chat language API integration tests | 16/16 passed |
| Combined chat and geographic regression | 140/140 passed |
| Docker chat language verification | 5/5 passed |
| Manual bilingual chat verification | 14/14 passed |
| Nginx verification | 11/11 passed |
| Temporary environment cleanup | 10/10 passed |
| Python dependency consistency | Passed |
| Git whitespace validation | Passed |

These test groups overlap and must not be added together.
The latest regression does not represent a new coverage measurement.

### 6. Local infrastructure verification

The local Docker environment was verified with:

- PostgreSQL 17
- Valkey
- FastAPI backend
- React and TypeScript frontend
- Nginx reverse proxy
- Celery worker
- Transactional outbox dispatcher
- Alembic database migrations

The pinned multilingual E5 model was loaded successfully
inside Docker and produced finite, normalized 384-dimensional
embeddings for English and Hebrew sample inputs.

The configured public ATS synchronization returned 222 job
records during the local verification. Geographic filtering
identified 57 Israel-eligible records, including 19 northern
records, according to the supported location rules.

These counts represent a point-in-time catalog snapshot.

### 7. Outstanding verification and limitations

- The skipped E5 smoke test passed separately in Docker.
- Complete Ollama security, fallback, concurrency, and
  Docker integration verification.
- Complete remaining local application verification.
- Validate actual Google Sign-In after OAuth configuration.
- Complete production cloud architecture and security review.
- Deploy and validate the frontend and backend integration.
- Verify production networking, TLS, secrets, persistence,
  resource limits, and availability.

The current system remains a locally verified MVP.
Production cloud deployment has not yet been completed.
No paid AI API is required for the core local workflow.

## Bilingual intent routing improvements - 30 Dec 2026

### Objectives

Improve bilingual intent classification, prevent model-generated
filter changes, and avoid unnecessary local model inference.

### Implementation

- Expanded English matching intent patterns.
- Improved Hebrew CV update recognition.
- Added deterministic hybrid routing decisions.
- Moved geographic validation before optional model inference.
- Restricted model-derived decisions to supported intents.
- Preserved deterministic region, workplace, skill, and junior filters.
- Improved the bilingual Qwen system prompt.
- Added 58 automated regression cases.

### Model configuration

| Parameter | Value |
| --- | --- |
| Model | qwen2.5:3b |
| Runtime | Ollama 0.30.10 |
| Endpoint | Local loopback |
| Temperature | 0 |
| Context window | 2048 tokens |
| Maximum generated tokens | 128 |
| Request timeout | 20 seconds |
| Maximum accepted response | 65536 bytes |
| Streaming | Disabled |
| Default activation | Disabled |

### Validation results

| Verification | Result |
| --- | --- |
| Original direct LLM benchmark | 8/12 passed |
| Updated direct LLM benchmark | 20/20 passed |
| Updated hybrid benchmark | 16/16 passed |
| Targeted regression | 174/174 passed |
| Full backend regression | 1571 passed, 1 skipped |
| Full regression duration | 108.25 seconds |
| Dependency consistency | Passed |
| Git whitespace validation | Passed |

Benchmark datasets are not identical and partially overlap
with system prompt examples. The observed improvement does
not establish independent generalization accuracy.

The skipped E5 smoke test was executed successfully in a
separate Docker test run. Test groups overlap.

### Performance and hardware

| Metric | Observed value |
| --- | --- |
| GPU | NVIDIA GeForce GTX 1050 Ti |
| GPU offload | 100% |
| Model disk size | 1.9 GB |
| Loaded model size | 2.1 GB |
| Warm-up duration | 7.558 seconds |
| Direct average warm latency | 1.825 seconds |
| Direct maximum warm latency | 3.811 seconds |
| Hybrid average rules latency | 0.8 milliseconds |
| Hybrid average LLM latency | 1.605 seconds |
| Hybrid rules-only requests | 10/16 |
| Hybrid model requests | 6/16 |
| Avoided model calls | 62.5% |
| GPU memory snapshot | 2250/4096 MiB |
| GPU temperature snapshot | 77 C |
| Available system RAM snapshot | 6.52 GiB |
| Docker memory snapshot | 409.55 MiB |

Resource measurements are point-in-time snapshots, not peak
concurrent-load measurements.

### Outstanding work

- Validate adversarial English and Hebrew requests.
- Harden malformed model response handling.
- Verify fallback during actual model unavailability.
- Validate timeout and response-size protections.
- Test concurrent model requests and resource limits.
- Review deterministic routing of unsupported actions.
- Review model licensing before commercial deployment.
- Complete secure Docker-to-Ollama communication.
- Rebuild the backend image and repeat runtime verification.

The optional model remains disabled by default.
The system prompt is not an independent security boundary.
The updated routing was tested in the local Python environment;
the running Docker image has not yet been rebuilt with these changes.
