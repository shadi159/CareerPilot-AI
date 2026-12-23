# Preferred automation — Make

Make's cloud service cannot reach a loopback or private LAN app without a
connection mechanism; its official on-premise agent is an Enterprise feature
([documentation](https://help.make.com/on-premise-agent)). To stay local-first
without exposing CareerPilot or purchasing a plan, use an **outbound** Make
webhook request from the local application. Only public employer board names
leave the app. CVs, user accounts, JWTs and database credentials never go to Make.

In Make, create a scenario with:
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
by its owner. The integration is tested with synthetic webhook responses;
no real Make account credentials or scenario were available. The existing
n8n workflow remains an optional local alternative and direct ATS sync is
always available without a Make account.
