# AGENTS.md — `docker-website-management-gateway`
> Shared baseline: see [CODING_STANDARDS.md](CODING_STANDARDS.md). This repo is a **deployment wrapper**, not application code; the cross-project rules apply with the deployment-specific overrides in this file.

Guidance for AI coding agents and developers. The [README](README.md) is authoritative for the gateway image's purpose, profiles, and how it composes with the SilvaEngine gateway, `a2a_protocol_plugin`, and the optional agent backends (Hermes, OpenClaw, goose, pi, omp). This package has no `docs/`; deployment and operations notes live in the README and in the [Engine operations runbook](../website_management_engine/docs/OPERATIONS_RUNBOOK.md). Architecture v5 lives in [`project_drafts/multi_tenant_website_management/multi-tenant-website-management-architecture.md`](../project_drafts/multi_tenant_website_management/multi-tenant-website-management-architecture.md). Companion packages are the [Engine](../website_management_engine/docs/DEVELOPMENT_PLAN.md), the [Agent](../website_management_agent_system/docs/DEVELOPMENT_PLAN.md), the [Workbench](../website_management_workbench/docs/DEVELOPMENT_PLAN.md), and the [Identity engine](../website_management_identity_engine/docs/DEVELOPMENT_PLAN.md).

## What this repo is

A container image and a `docker compose` stack that runs the **SilvaEngine Gateway** with the **`a2a_protocol_plugin`** module registered, exposing the native Agent-to-Agent (A2A) protocol surface (JSON-RPC 2.0, GraphQL, SSE, Agent Card) and bridging A2A tasks to the website-management stack. The image consolidates what were previously separate gateways (`docker-a2a-hermes-agent-gateway`, `docker-a2a-openclaw-gateway`) and adds the website-management integrations.

**This repo contains no application code.** It pins versions, wires `supervisord` to start the gateway + plugin + optional backends, and ships a compose topology. Every change to gateway or plugin behaviour belongs upstream.

## Setup

```bash
docker compose build
docker compose --profile <profile> up -d
```

Profiles:
- `postgres` (default) — bundled PostgreSQL backend. State persists to the `postgres_data` volume.
- `hermes` — enables the Hermes Agent sibling (Nous Research, HTTP + SSE).
- `openclaw` — enables the OpenClaw sibling (Node.js + Python, HTTP + SSE).
- `goose` — enables goose (ACP over HTTP + SSE at `/acp`).
- `pi` — enables the pi sidecar driving `pi --mode rpc` over stdin/stdout JSONL (HTTP + SSE).
- `omp` — enables the omp sidecar in its `omp` dialect against the same sidecar.

External instances may be substituted by pointing `HERMES_API_URL`, `OPENCLAW_API_URL`, `GOOSE_API_URL`, `PI_API_URL`, `OMP_API_URL` at them.

## Testing

```bash
make test          # whatever the Makefile wires today; check the file before adding targets
make smoke         # if present
```

The gateway's own smoke and live tests (`test_hermes_chatbot.py`, `test_hermes_gateway_live.py`, `test_hermes_hello*.py`, etc., in adjacent gateway repos) live alongside the gateway source they exercise; this repo's role is to ensure the container boots, the gateway responds, and the profiles compose cleanly.

Add new smoke targets with a concrete assertion, not a print. A smoke that returns 0 because nothing was checked is a regression waiting to happen.

## Layout

```text
docker-website-management-gateway/
  Dockerfile                 # gateway image + plugin registration; supervisord entrypoint
  docker-entrypoint.sh       # first-boot init (config rendering, DB migrations)
  supervisord.conf           # process tree: gateway + plugin + optional backends
  docker-compose.yml         # services, profiles, volumes, networks
  routes.yaml                # gateway routing rules
  Makefile                   # smoke / build / lint convenience
  requirements.txt           # gateway runtime deps (frozen)
  requirements-silvaengine.txt  # silvaengine-specific pin
  gateway.database.env         # placeholder for production DB envs (NEVER commit secrets)
  gateway.database.env.example # template
  README.md
```

## Non-negotiable invariants

1. **No application code lives here.** This repo pins versions, wires processes, and ships a compose topology. Any logic that can live in the engine / agent / workbench / identity engine / `a2a_protocol_plugin` must live there.
2. **Pin the gateway and plugin versions.** Every compose service uses a fixed image tag (or a local build with a pinned Dockerfile), not `:latest`. A drift in `a2a_protocol_plugin` is a contract change; mirror the engine's `schema_snapshot.graphql` discipline by tagging the plugin SHA in the README.
3. **Secrets are not committed.** `gateway.database.env` (and any per-service `.env`) must never contain real credentials. `gateway.database.env.example` is the only committable env file; production credentials come from the deployment's secret store.
4. **State persists to the bundled PostgreSQL volume.** DynamoDB is not supported by this image. Migration runs on first boot via `docker-entrypoint.sh`; data lives on the named `postgres_data` volume so stop/start survives by default. Removing the container (`docker rm`) starts empty and re-runs migrations.
5. **Profiles are independent and composable.** Any combination of `hermes`, `openclaw`, `goose`, `pi`, `omp` must work; the gateway must boot with zero optional profiles enabled. A profile that hard-depends on another is a bug.
6. **The gateway image is the same whichever backends you use.** Backend-specific images (`docker-a2a-hermes-agent-gateway`, `docker-a2a-openclaw-gateway`) are deprecated; consolidate here.
7. **The browser never reaches the gateway.** All workbench calls are server-side; the workbench middleware enforces this. The gateway's CORS policy reflects that — do not loosen it.
8. **`supervisord` orchestrates.** Do not introduce `docker exec`-based orchestration. The process tree is the contract; rebuilding it changes the boot semantics.

## Implementation rules

**Dockerfile.**
- Pin base images by digest, not tag, in any production build context.
- Layer order: OS packages → Python deps → gateway source → plugin registration → entrypoint. Maximize cache hits; minimize the rebuild surface.
- Run as a non-root user where the upstream gateway supports it. `supervisord` configuration must reflect the same UID.

**Compose.**
- Every service declares `restart: unless-stopped` and explicit `healthcheck` (or a documented reason for omitting one).
- Profiles are mutually inclusive — enabling one must not silently disable another. Document the matrix in the README.
- Volumes are named, not anonymous, so they survive `docker compose down`.
- Networks are explicit; no default-bridge leakage between profiles that share a host.

**Supervisord.**
- `supervisord.conf` is the single source of process layout. New processes are added here, not as ad-hoc `command:` overrides in compose.
- Failures of one process must not silently take down the gateway; use `autorestart` with bounded backoff and a clear exit-code policy.

**Environment.**
- Document every env var in `gateway.database.env.example`. New env vars ship with their example file updated and a one-line note in the README.
- `WMS_GATEWAY_URL`, `WMS_ENGINE_URL`, `WMS_IDENTITY_URL`, `WMS_TEST_EMAIL`, `WMS_TEST_PASSWORD`, and friends follow the workbench naming. Do not rename across packages.

## Working conventions

- Follow `CODING_STANDARDS.md` for lint, format and CI; this file does not duplicate those rules.
- Stage files by name; never `git add -A`.
- Update the README profiles matrix whenever a profile is added, removed, or composed with another. The README is the deployment contract for this image.
- A change to `Dockerfile` or `docker-entrypoint.sh` must be reproducible from a clean clone with `docker compose build && docker compose up -d` and nothing else.
- When the engine's schema snapshot moves, document the plugin bump that follows it in the README's "Versions" table. The workbench re-mirrors against the same SHA.
