# Stage 5 — CV Parsing & NLP: technical handoff

## Scope and starting point

Continue from the saved project history and Git baseline
[`afb01c4`](https://github.com/shadi159/CareerPilot-AI/commit/afb01c430eed5d30bfbe3176b95d6de502c76382).
The previous checkpoint was PDF evaluation, specifically 5.6.4.8.6
(Phrase Matching Utility Tests). Stage 4 upload/authentication functionality
and the existing PostgreSQL migration are retained. This handoff covers
**Stage 5 only**; no job matching, recommendations, chatbot, frontend or
later-stage development is included.

## Completed implementation

| Area | What changed |
|---|---|
| PDF extraction & evaluation | Cross-page phrase protection, Unicode boundaries, ground-truth/metadata validation, synthetic fixtures replacing a private document, manifest and split validation, CER/WER/recall/order/warning metrics, safe dataset CLI, conservative two-column reading order and rotation/encoding warnings. |
| DOCX | Bounded byte extraction, paragraphs, tables (merged-cell deduplication), headers and footers, invalid and empty document errors; no unreliable page estimates. |
| Language & normalization | English/Hebrew/mixed classification using Lingua, unsupported-document handling, grapheme-aware NFKC/casefold with reversible original-text offsets, bilingual section headings. |
| Rule-based extraction | Versioned 12-category skill taxonomy, explicit alias matching, normalized name deduplication, contact/URL filtering for skills, personal information, explicit job titles, education, experience, projects, languages, certifications, original date precision and evidence tied to records. Unknown fields remain null/empty. |
| Local deep learning | Tested multilingual MiniLM and E5-small using local CPU embeddings. Selected pinned E5-small, conservative similarity/margin thresholds, explicit/inferred separation and null confidence when not calibrated. The model is local-only, not an online API. Rule-only documents are identified accurately; missing weights and inference failures have separate safe error codes. |
| Hybrid and persistence | Validated Pydantic JSON contract, section/page/offset evidence checks, immutable source file, immutable completed analysis with versions, results and a separate editable draft profile. |
| Asynchronous API | JWT owner checks; 202 analysis creation with transactional outbox; analysis history and detail; one active analysis per resume; ten-analysis limit. |
| Celery / Valkey | JSON messages with only analysis UUID, dedicated dispatcher, row-locked claims, idempotent worker, retry backoff, lease recovery and cleanup. Pinned Celery and compatible Redis protocol dependency; local Valkey in Docker Compose. |
| Human review | GET/PUT/confirm/restore profile endpoints, optimistic revision checking, user-provided/user-corrected skills, explicit confirm/reject, immutable original AI result. |
| Recovery | Safe failure messages, stale pending/processing timeouts, duplicate/late worker protection, inactive-user handling, outbox cleanup. |
| Tests | Regression, synthetic multilingual extraction, ground truth, schemas, NLP, actual offline model, real PostgreSQL integration, API ownership, dispatcher and recovery tests. Real Valkey + Celery prefork E2E verified. |

### Local model decision

The initial synthetic semantic benchmark had 10 development and 18 held-out
phrases. E5-small (`intfloat/multilingual-e5-small`, pinned revision
`614241f622f53c4eeff9890bdc4f31cfecc418b3`) scored precision 1.00, recall
0.75, F1 0.857 on the held-out comparison (9 TP, 0 FP, 3 FN). MiniLM scored
precision 1.00, recall 0.667, F1 0.80. E5 threshold 0.90 and margin 0.04 were
selected. Both are free local models; E5 MIT license and MiniLM Apache-2.0.
These are small synthetic evaluations, not calibrated accuracy claims.

The PDF reference benchmark used six generated cases: English, Hebrew, mixed,
two-column, multi-page with empty page, and invalid PDF. Mean CER 0.625%, WER
0%, required phrase recall 100%, expected status/warning/error agreement 100%,
annotated reading order agreement 100%. See
[`backend/evaluation/SEMANTIC_BENCHMARK.md`](backend/evaluation/SEMANTIC_BENCHMARK.md)
and scripts in `backend/tests/evaluation/`.

### Operating instructions

See [README](README.md) for local setup, PostgreSQL/Valkey, model cache,
API routes, worker and dispatcher commands. Before starting a new phase:

1. Pull `main` and verify the working tree is clean; preserve any local changes.
2. Install the pinned dependencies in the Python 3.12 environment.
3. Start PostgreSQL and Valkey, apply migrations and verify no schema drift.
4. Provision the E5 model weights once, run offline afterward.
5. Start FastAPI, the Celery worker and dispatcher. Use Linux/WSL prefork for
   hard worker time limits; Windows solo is a local smoke-test fallback only.
6. Run the existing test suite with `--cov-fail-under=95`; use the actual local
   model smoke flag and a dedicated test database. The new API can now be
   consumed by later stages, but none of those stages has been started.

### Limits and privacy

No real CV, private PDF, font file, embedding, credential or model weights are
committed. OCR for image-only scans, arbitrary PDF visual reading order, and
unsupported languages were intentionally excluded from the initial scope.
Unknown extracted information is not invented; profiles should be reviewed
before downstream matching. The semantic benchmark covers only six broad
concepts and should be expanded with appropriately licensed, independently
annotated data before drawing broader production conclusions. Infrastructure
verification used PostgreSQL 16.2 and Valkey 8.1.0 on Linux with Celery prefork;
the Docker Compose PostgreSQL 17 configuration and the user's own Windows
machine have not been directly executed here.

## Verified test results

- **1,198 passed**, no failures or skips, 97.11 seconds, using Python 3.12.16,
  with warnings treated as errors and the real E5 smoke enabled.
- Combined statement/branch coverage **96.19%**, exceeding the 95% project
  requirement (1,982 statements, 55 missed; 512 branches, 38 partial).
- The ground-truth validation suite reached 100% coverage in its targeted
  statement/branch run before the later expansion of the overall backend.
- Fresh isolated PostgreSQL migration: `alembic upgrade head` passed and
  `alembic check` returned “No new upgrade operations detected.”
- Real broker smoke, run twice: upload generated bilingual DOCX → authenticated
  API request → persistent outbox → actual Valkey broker → actual Celery
  prefork worker → pinned local E5 analysis → persisted profile. Passed.
- All current changes were pushed incrementally; the final Git documentation
  commit records this handoff. The user's local Windows checkout was not
  changed or verified.

## Incremental Git commits

Each row is an independently published commit on main, in chronological order.
- [`df4302c`](https://github.com/shadi159/CareerPilot-AI/commit/df4302cd227901bd5ae0342736e61558091cccc9) — fix: prevent cross-page phrase matches
- [`bba0da7`](https://github.com/shadi159/CareerPilot-AI/commit/bba0da7d8e8b8398afec9f64f8759be0eede0081) — test: cover Unicode phrase matching and page boundaries
- [`35f94b6`](https://github.com/shadi159/CareerPilot-AI/commit/35f94b6594ca091fa92a95a1020d921df2605af3) — test: verify document ground truth invariants and coverage
- [`ecddcbe`](https://github.com/shadi159/CareerPilot-AI/commit/ecddcbebde41dc4a034199fd8af9ee2bda715e0d) — test: generate multilingual PDF fixture without private files
- [`f2c892a`](https://github.com/shadi159/CareerPilot-AI/commit/f2c892a4446ab24bb3b4a2bb6eb8940a556dd793) — feat: validate and load isolated PDF evaluation datasets
- [`7234f5d`](https://github.com/shadi159/CareerPilot-AI/commit/7234f5ded7e8eb2a64073349d7237c829df02059) — feat: evaluate PDF extraction accuracy and phrase preservation
- [`757f1e9`](https://github.com/shadi159/CareerPilot-AI/commit/757f1e9174b5af5381f6a31daf3b8c44fcb83485) — feat: reconstruct PDF column reading order and report quality warnings
- [`6b5332a`](https://github.com/shadi159/CareerPilot-AI/commit/6b5332a1661967391b770362be1e9d9edb103871) — feat: extract DOCX text securely in document order
- [`5412d21`](https://github.com/shadi159/CareerPilot-AI/commit/5412d21f83eeea1fef9b7872ba724c4b3a5d467b) — feat: classify Hebrew English mixed and unsupported resume languages
- [`b2b5af4`](https://github.com/shadi159/CareerPilot-AI/commit/b2b5af4a5682603c263393442a2ab30847c2ab67) — feat: normalize Unicode text with stable evidence offsets
- [`e885b5c`](https://github.com/shadi159/CareerPilot-AI/commit/e885b5c0194103ca8387e83b3066470165081caa) — feat: detect bilingual resume sections with original text spans
- [`7d0108c`](https://github.com/shadi159/CareerPilot-AI/commit/7d0108caedd2c7e52e464ffe09eeff78bd16ad39) — feat: add versioned bilingual skill taxonomy
- [`41b574c`](https://github.com/shadi159/CareerPilot-AI/commit/41b574c8a13aee0382dab0b35f2877dbb0a15ca6) — feat: define validated resume analysis JSON contracts
- [`8a1f071`](https://github.com/shadi159/CareerPilot-AI/commit/8a1f0718be2ee8890f76c657fca5f06eae8ddb26) — feat: extract evidence-backed resume fields and explicit skills
- [`8d330e0`](https://github.com/shadi159/CareerPilot-AI/commit/8d330e058b83eb7bf9d9d74c55d4b25837b08d25) — feat: benchmark and implement offline bilingual semantic skill inference
- [`a602915`](https://github.com/shadi159/CareerPilot-AI/commit/a602915c8ad275435f4dd22ce804470d540cae97) — feat: compose evidence-validated hybrid CV analysis
- [`0cba1b8`](https://github.com/shadi159/CareerPilot-AI/commit/0cba1b877bed795b8b3c72f34dea1c3e2e8ac23f) — feat: persist immutable analysis results with transactional requests
- [`b8e7632`](https://github.com/shadi159/CareerPilot-AI/commit/b8e7632cec9a7b7fcfba7aa9491fa30372d9015a) — feat: expose authenticated asynchronous analysis endpoints
- [`8b3923e`](https://github.com/shadi159/CareerPilot-AI/commit/8b3923ea544fa6e02e4f5bef8e74d88cd83ff86b) — feat: dispatch analysis jobs reliably through Celery and Valkey
- [`afab8bb`](https://github.com/shadi159/CareerPilot-AI/commit/afab8bb71f45ac8dcecec31d50a3156c5495e5a7) — feat: support human review versioned profile edits and restore
- [`e362216`](https://github.com/shadi159/CareerPilot-AI/commit/e362216d847a1521cf73147da99d2831db36749d) — feat: recover expired analyses and clean transactional outbox
- [`cc2ce9c`](https://github.com/shadi159/CareerPilot-AI/commit/cc2ce9cf2d14111101130bdd59b0e9ccf10f832a) — test: verify real offline model and Valkey worker end to end
- [`ebae0e5`](https://github.com/shadi159/CareerPilot-AI/commit/ebae0e561c5d9e539de2ea00282f283a32801879) — fix: distinguish local model failures and rule-only analysis metadata
- [`90eded8`](https://github.com/shadi159/CareerPilot-AI/commit/90eded8a0f7cd9705b5cfe90e6287d85f465d4f6) — test: expand extraction lifecycle dispatcher and error coverage
- [`01c1120`](https://github.com/shadi159/CareerPilot-AI/commit/01c112095a782f01bbba636dc81e986d34661519) — feat: preserve date precision and associate skills with resume records
- [`01b97db`](https://github.com/shadi159/CareerPilot-AI/commit/01b97db36225e0110b5367a86a1f7dc94157c7db) — feat: run privacy-preserving PDF dataset and synthetic benchmarks
