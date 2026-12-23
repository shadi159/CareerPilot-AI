# Resume validation case study

## Problem found and corrected

A single-column PDF can express hierarchy using horizontal indentation rather
than bullet characters. The previous project parser treated each short text
line as a separate project title. The corrected parser retains the original
line indentation from evidence offsets and groups indented body lines,
explicit bullets, action-oriented sentences and wrapped continuations under
the corresponding title. It preserves source offsets, page references and
per-project skill relationships. Ambiguous short unindented lines remain
separate titles. This avoids asserting a project structure that is not
supported by the source.

The taxonomy is extended to v1.2.0 with additional explicit web, mathematics,
and ML vocabulary, including Vite, IoT, KerasCV, sentiment analysis, graph
theory, linear algebra, clustering, feature selection, N-grams, Stable
Diffusion, mixed precision and XLA. KerasCV is represented distinctly rather
than silently renaming it Keras. A technical phrase such as `live
communication` is not treated as proof of interpersonal communication;
an explicit soft skill in the Skills section is still recognized.

## Reproduction with synthetic data only

The automated regression fixtures in `backend/tests/unit/test_rule_based_extractor.py`
cover indented PDF project headings, line wraps, unbulleted action sentences,
project-specific technologies, exact evidence/page offsets, and technical
versus interpersonal communication. The synthetic taxonomy fixture checks
all newly supported terms without storing any personal CV.

Example synthetic CV:

- Junior Backend Developer; B.Sc. Computer Science.
- Python, FastAPI, PostgreSQL, Docker, Git, Pytest, REST API.
- Inventory Tracker; built a service and wrote isolated tests.

Use a fresh local account, upload the CV, request processing, and wait for the
Celery worker/dispatcher to finish. Review and confirm the extracted skills,
then filter recent northern junior jobs and rank synthetic matches. An exact
seven-skill backend listing should score 100% in skills mode, while unrelated
listings should rank lower. Hybrid scores also include local semantic
similarity and are not hiring probabilities. Compare course recommendations
when a listing requires unconfirmed Make, webhooks, MCP or AI-agent skills.
The test should verify older listings and center-only on-site jobs are excluded
when a north-only 14-day filter is selected.

## Privacy

Personal resumes are not test fixtures and must not be committed, logged,
or sent to a hosted LLM or external job service. Use a disposable local
PostgreSQL database and synthetic login, with pinned offline E5 model weights.
Delete uploaded test resumes and the disposable data directory when finished.
Fetch public employer listings independently, without sending applicant data.
