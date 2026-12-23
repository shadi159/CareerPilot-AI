# Stage 12 — Local deployment & Kubernetes

No cloud instance, paid service, registered domain or public tunnel is required.
Docker Compose retains the original database-only setup and adds an opt-in
application profile: copy .env.example to .env; choose a strong unique
POSTGRES_PASSWORD and JWT_SECRET_KEY (at least 32 random bytes). Then run
`docker compose --profile app build`. Provision the pinned local model once:

    docker compose --profile app run --rm -e HF_HUB_OFFLINE=0 backend python -c "from huggingface_hub import snapshot_download; snapshot_download(repo_id='intfloat/multilingual-e5-small', revision='614241f622f53c4eeff9890bdc4f31cfecc418b3')"

Run `docker compose --profile app up -d` and open http://127.0.0.1:8080.
The migration container precedes the backend, worker and dispatcher.
API and datastores are bound to loopback on the host; the unprivileged
frontend reverse proxy serves same-origin APIs with security headers.
No CVs, models, secrets, node_modules or virtual environments in image context.
The initial reference is Linux x64 CPU. Docker Desktop personal use or
Docker Engine in local WSL2 are no-cost options.

To refresh using Make, configure the outgoing webhook locally per
[Make setup](automation/MAKE_SETUP.md), then run:
`docker compose --profile app run --rm backend python -m app.jobs.sync job_boards.example.json --via-make`.
Use the same command without --via-make for free direct sync. Optional
local n8n workflow is still supported.

## Local Kubernetes (single-node kind/minikube/Docker Desktop)
Build and load both local images, careerpilot-backend:local and
careerpilot-frontend:local, into the local cluster. Apply storage.yml first:

    kubectl apply -f deployment/k8s/storage.yml
    kubectl -n careerpilot create secret generic careerpilot-secrets --from-env-file=/path/to/local-k8s-secrets.env
    kubectl -n careerpilot rollout status deploy/postgres
    kubectl -n careerpilot rollout status deploy/valkey
    kubectl apply -f deployment/k8s/migration.yml
    kubectl -n careerpilot wait --for=condition=complete job/careerpilot-migration --timeout=180s
    kubectl apply -f deployment/k8s/model-provision.yml
    kubectl -n careerpilot wait --for=condition=complete job/careerpilot-model-provision --timeout=600s
    kubectl apply -f deployment/k8s/app.yml
    kubectl apply -f deployment/k8s/job-refresh.yml
    kubectl -n careerpilot port-forward svc/frontend 8080:8080

The local secrets file needs POSTGRES_PASSWORD and JWT_SECRET_KEY only
(optional Make or Google configuration can be added). Never commit that file.
For Make, add --via-make to the CronJob command and store the webhook URL and
key only in the Secret. CronJob defaults to direct free sync; it uses Israel
time and disallows concurrent runs. Datastore NetworkPolicies require a CNI
that implements them. Single-node development, not a production HA security
configuration: do not expose publicly without TLS, secret management, backups,
resource testing and operational review. Model provision job downloads only
public weights, runtime model loading uses offline cache. To re-run a completed
migration job for a new release, delete that specific completed job first
and reapply the manifest, without deleting persistent volumes.

CI config runs backend migrations/regression tests and frontend build/tests
on public GitHub Actions runners (no paid runner). No production deployment
is triggered. Deployment configuration is statically tested; Docker and
Kubernetes runtime are not available on this test cloud computer, so live
container builds and Kubernetes rollout need verification in a local cluster.
