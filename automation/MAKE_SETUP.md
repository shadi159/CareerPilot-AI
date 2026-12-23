# Preferred automation — Make

Make's cloud service cannot reach a loopback or private LAN app without a
connection mechanism; its official on-premise agent is an Enterprise feature
([documentation](https://help.make.com/on-premise-agent)). To stay local-first
without exposing CareerPilot or purchasing a plan, use an **outbound** Make
webhook request from the local application. Only public employer board names
leave the app. CVs, user accounts, JWTs and database credentials never go to Make.

One manual setup design in Make is the following (the verified live scenario below implements the same fixed-source validation with one HTTP node):
1. Webhooks → Custom webhook. Add a randomly generated API key in webhook
   settings; copy its HTTPS URL into local MAKE_WEBHOOK_URL, and the key
   into MAKE_WEBHOOK_KEY. Do not commit either. Send a sample from the CLI
   to let Make detect the request structure: provider and slug.
2. Router with two exclusive filters: provider equals greenhouse OR ashby,
   slug matches ^[A-Za-z0-9_-]{1,100}$. Use a fallback route that responds
   HTTP 400 to unsupported input.
3. For Greenhouse use HTTP → Make a request, GET
   https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true
   with the validated slug mapped into the path. For Ashby use GET
   https://api.ashbyhq.com/posting-api/job-board/{slug}. Parse JSON, and
   do not continue on HTTP errors. Do not map an arbitrary input URL.
4. For each route create JSON with provider, slug and payload (the HTTP
   response JSON object). Use Webhooks → Webhook response, status 200,
   Content-Type application/json and the serialized JSON body. For errors
   return non-200; never return an empty success on upstream failure.
5. Activate the webhook scenario. In backend run:
   `python -m app.jobs.sync job_boards.example.json --via-make`.
   Run that command daily using Windows Task Scheduler or a local cron
   job (see deployment instructions). The local caller validates the response
   and performs the database upsert; no inbound port or remote DB access.

This uses two or more Make modules per board per run, and counts against
the current plan's credit limits; check [Make pricing](https://www.make.com/pricing)
before adding many boards. A Make account/scenario has to be configured
by its owner. The integration was first tested with synthetic webhook responses. See the live activation record below for the subsequent real-account verification. The existing
n8n workflow remains an optional local alternative and direct ATS sync is
always available without a Make account.

## Verified activation (24 Dec 2026)

The CareerPilot AI — Public Job Discovery scenario was configured in a Free
Make account and activated in **Immediately as data arrives** mode. The live
scenario has three connected modules: Custom webhook with API-key authentication
and strict two-field request schema, HTTP GET behind an allowlist filter,
and Webhook response (JSON). The HTTP URL is computed from one of two fixed
HTTPS destinations using the validated provider and board slug; redirects and
cookie sharing are disabled, and HTTP failures are treated as errors.
No user resume, e-mail, JWT, or other personal data is sent to Make.

Live checks: authorized Greenhouse Astera Labs returned HTTP 200 and 182
validated postings; authorized Ashby Huskeys returned HTTP 200 and 6 validated
postings. Both were verified a second time by the actual Python
`fetch_through_make` integration. Unauthenticated requests returned HTTP 401.
Unsupported provider and unsafe slug requests returned a generic Make
acknowledgment **without any jobs envelope**, which the Python client rejects;
an unexpected extra field was rejected with HTTP 400 by the strict schema.
Counts are time-sensitive; this is a real integration smoke test, not an
exhaustive ATS test. No paid plan or billing was enabled. The scenario runs
only when the local program sends a request.

Configure the webhook URL and API key in the local .env (not this public
repository). Use credentials from the owner's Make dashboard or rotate the
webhook key if needed. Local Windows scheduling remains a host configuration
step, and direct ATS sync continues to be available without Make.
