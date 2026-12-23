# Stage 11 — Web frontend

React + TypeScript + Vite, a responsive Hebrew/English interface with RTL,
registration/login and in-memory access tokens, CV upload and history,
asynchronous analysis status polling, individual skill review and profile
confirmation, job filters, matching results, course plans, and chat.
React renders external text as text, URLs must be HTTPS, and API calls are
same-origin. Login expires with the access token or page reload.

From frontend run `npm ci`, `npm run test`, `npm run build`, and `npm run dev`.
Vite proxies /api to the backend loopback port 8000. Start database, API,
Valkey, Celery and dispatcher as described in the README to exercise analysis.
The Google login path will be added and hardened during the final security pass.

Verification: TypeScript + production Vite build succeeded; four Vitest tests
passed. A real Chromium Playwright smoke test against local FastAPI and
PostgreSQL passed registration, login, northern job filtering, chatbot,
Hebrew RTL and logout with no localStorage token. To repeat with a disposable
development database: install Chromium using `npx playwright install chromium`,
start the backend and Vite, then `npm run smoke` (optional CHROMIUM_PATH).

Final enhancements: Tailwind is integrated alongside the responsive CSS;
profile summary can be edited, education/experience/projects displayed,
explicit junior and title/technology filters, optional local AI matching,
and Google Sign-In (when configured) are available.
