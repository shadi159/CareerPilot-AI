# Stage 9 — AI Agent & Chatbot

Authenticated POST /api/v1/chat takes a message, language (`en` or `he`), optional
analysis_id, job_id and max_age_days. It routes to the job catalog, reviewed
profile matching, or selected-job learning plan. Results are typed data grounded
in the local database and curated catalog, not invented model results or job
applications. The bilingual rule planner works offline by default. To add an
optional local LLM planner, install Ollama, disable its cloud capabilities
(see [local FAQ](https://docs.ollama.com/faq)), provision the local model
`ollama pull qwen2.5:3b`, and set LOCAL_CHAT_MODEL_ENABLED=true.
The model gets only the supplied message, returns a strict read-only plan,
and cannot call arbitrary tools/URLs, read user data, or authorize actions.
The [generate endpoint](https://docs.ollama.com/api/generate) is fixed to
127.0.0.1:11434 and redirects/proxies are disabled. Unavailable or malformed
model responses fall back to rules and report that method. No secrets or
CV contents are sent to the planner. This is a narrow career assistant,
not an unrestricted general-purpose chatbot. Local model planning has
mock-based protocol tests; real Ollama execution needs a separately installed
local runtime/model.

Final enhancements: the planner respects explicit junior and recognized
technology terms, returns curated resources for topic-specific course
requests, and guides users to review a newly uploaded CV without silently
changing their data.
