# CareerPilot AI — Security & Google sign-in

## Local-first threat model

CareerPilot stores personal resume and profile data in PostgreSQL on the local
machine; all resume text processing and model inference remain local. The
optional Make integration sends only an operator-configured **public board slug
and provider** to a Make scenario, never CV or account data. No paid cloud/API,
automatic job applications, or external data uploads are required.

### Authentication and cryptography

- Passwords use Argon2id with random salt and adaptive cost, not plain SHA-256.
  SHA-256 is a fast cryptographic hash and is unsuitable by itself for storing
  passwords ([OWASP password storage guidance](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)).
- Access JWTs are **signed, not encrypted**, using HMAC-SHA256 (HS256), with
  explicit issuer, audience, UUID subject, type, issued-at and expiry. No
  personal profile or CV content is embedded. JWTs minted before the issuer/
  audience change intentionally require re-login. UI tokens live in memory,
  not localStorage or browser cookies; sign-out drops the local token and
  short expiration limits its lifetime. Deactivation/deletion invalidates
  access at the next protected request.
- PostgreSQL-backed per-IP and per-login-identity rate limits guard password,
  registration and Google paths across API processes. HMAC-SHA256 protects
  the stored counter identity. Origin-bound Google nonce is single-use,
  expires after five minutes and is stored only as a SHA-256 digest.
- Google federated identity uses the verified stable subject (sub), never
  automatically merges an existing password account based merely on e-mail.
  Google-only accounts do not accept password sign-in.
- Protected records are scoped by owner, with independent authorization checks;
  unmatched owners receive 404. Requests are bounded, use parameterized
  SQLAlchemy queries and no credential logging. User/API responses use
  no-store, JSON validation redacts input, external text is rendered as
  React text and outgoing public URLs are validated. The frontend reverse
  proxy adds CSP and other response headers, and the app uses same-origin APIs.
- Raw resume files and extracted structured data are stored in PostgreSQL;
  this is **not application-layer at-rest encryption**. Use an encrypted
  local disk and encrypted backups for sensitive data. Do not expose the
  development database or API on the public Internet. HTTPS/TLS and
  production secret storage, backup and restore, monitoring and recovery,
  password reset/email verification and operational penetration testing
  are separate deployment requirements.

## Free Google sign-in setup

Create a Google OAuth **Web application** client in Google Auth Platform
using your own free Google account. Do not enable a paid API or billing.
Register only the actual local JS origin, e.g. http://localhost:8080
(Compose/Kubernetes port-forward) or http://localhost:5173 (Vite).
Use the same origin in the browser and the backend .env configuration:

    GOOGLE_CLIENT_ID=your_web_client_id.apps.googleusercontent.com
    GOOGLE_ALLOWED_ORIGIN=http://localhost:8080
    GOOGLE_COOKIE_SECURE=false

For HTTPS, set the exact HTTPS origin and GOOGLE_COOKIE_SECURE=true. No
OAuth client secret is needed for the Identity Services ID-token flow;
the backend verifies the signed credential via Google's official library.
The button is disabled when no client ID is configured. For a working
Google sign-in account choose a fresh Google-only identity; an existing
password account is intentionally not auto-linked. Consult Google's
[ID token verification](https://developers.google.com/identity/gsi/web/guides/verify-google-id-token)
and [JavaScript reference](https://developers.google.com/identity/gsi/web/reference/js-reference).

Actual Google-account sign-in requires your own valid client ID, approved
origins and personal authentication; automated tests cover the real RSA
verification library using synthetic certificates, wrong issuer, signature,
audience and expiry, nonce replay, wrong origin, collision and password
account isolation. No real credentials or keys are included.

## Repeatable checks

From backend use an isolated `careerpilot_test_db` as described in README.
If an older disposable test database was created using create_all before
the new migration, create a fresh **test-only** database; do not delete
your development database. Apply development migrations with
`alembic upgrade head && alembic check`. Run `python -m pip check`,
`pytest -q -W error --cov=app --cov-branch --cov-report=term-missing --cov-fail-under=95`.
Set the pinned model cache and RUN_LOCAL_MODEL_TESTS=1 to include real
offline inference. Frontend: npm ci, npm run test, npm run build,
npm audit. Browser smoke: see frontend/scripts/smoke.mjs.
Run open-source pip-audit and Bandit in a separate dev environment.
No audit is proof that every vulnerability has been eliminated.
