# Stage 10 — n8n Automation

Import automation/job-refresh.n8n.json in a local self-hosted n8n instance.
It is inactive by default. Generate an independent random token
(`python -c "import secrets; print(secrets.token_hex(32))"`) and place it only
in the backend .env file as AUTOMATION_TOKEN. Set up an n8n Header Auth
credential with header name X-Automation-Token and that value; select it on
the HTTP request node. For a host-local backend use the supplied loopback
URL; for a private Compose network use the internal backend service name.
Schedule runs once per day at 08:00 Israel time; activate only after a manual
successful execution. See [n8n documentation](https://docs.n8n.io/).

The endpoint is disabled without a secret, accepts no user-supplied board
URLs, loads at most 20 operator-configured boards, and uses a PostgreSQL
advisory lock to prevent overlapping operator refreshes. Each failed board
preserves its prior catalog; partial failures return an HTTP 502 so the
workflow is visibly failed. The workflow stores no secret, CV, or user data.
Only catalog counts/statuses are returned. It does not apply to jobs or
send external messages. n8n import structure and API are tested; a manual
run in the user's n8n instance needs its local setup and credential.

**Updated preference:** Make is preferred. See [Make setup and outbound data
flow](automation/MAKE_SETUP.md). n8n remains optional for local-only scheduling.
