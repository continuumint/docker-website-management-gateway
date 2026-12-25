# Docker gateway — development plan

> **Status:** accepted 2026-12-24 (ADR 0002). The gateway is treated as a project for the docs hierarchy. Operational runbook lives in [README.md](../README.md).

**Date:** 2026-12-24
**Source of truth for cross-project state:** [`PLATFORM_STATUS.md`](../../PLATFORM_STATUS.md).
**Glossary:** [`docs/glossary.md`](../../docs/glossary.md).
**Decisions:** [`docs/adrs/`](../../docs/adrs/).

## 1. Architecture position

The docker gateway is the deployment story AND the auth-bridge story. It terminates HTTP, routes to the engine, identity, and protocol plugins, and turns a bearer token into a principal the engine and identity modules can trust.

It is not its own code project — it consumes `silvaengine_gateway`, `silvaengine_daemon`, `mcp_protocol_plugin`, `a2a_protocol_plugin` from `requirements-silvaengine.txt`. It composes those into the platform's HTTP surface.

## 2. Services in compose

| Service | Profile | What it serves |
|---|---|---|
| `gateway` | (default) | the SilvaEngine HTTP gateway with auth bridge |
| `postgres` | (default) | shared database for engine + identity (two databases: `wme`, `wmi`) |
| `redis` | (default) | identity session and one-time code store |
| `engine-migrate` | `ops` | runs Alembic migrations on `postgres` |
| `omp` | `omp` | OMP sidecar for A2A agent |

## 3. Routes

The gateway accepts three shapes:

| Route | Source | Auth bridge |
|---|---|---|
| `/health` | gateway built-in | none |
| `/{endpoint_id}/<module_name>_graphql` | addon YAML | identity |
| `/verify` (added by the identity harness) | identity harness | bearer |

The endpoint id comes from the addon YAML's `routes[].path` placeholder.

## 4. Addons

The gateway reads `addons/*.yaml` at boot. Each addon names its package, transport, routes, and optional `auth_bridge`. The five addons currently served:

- `website_management_engine.yaml` — engine, transport `graphql`, `auth_bridge: identity`.
- `website_management_identity_engine.yaml` — identity, transport `graphql`, `auth_bridge: identity` (no-op).
- `mcp_protocol_plugin.yaml` — MCP protocol, 9 routes.
- `a2a_protocol_plugin.yaml` — A2A protocol, 5 routes, A2A agent type `omp` by default.
- `omp_bridge.yaml` — added in commit `f3a3a1f`, has placeholder.

A sixth addon, an OMP agent bridge, was discussed but not landed.

## 5. Auth bridge

The gateway has one named auth bridge today: `identity`. It is registered in `scripts/gateway_app.py` as:

```python
identity = {
    "middleware": "website_management_identity_engine.gateway_bridge:IdentityAuthorizerBridge",
}
```

The bridge calls `PermAuthorizer.verify_permission(event, None)`. The bridge is loaded by `importlib.import_module` so the addon files reference it by name, not by import.

## 6. Configuration

The gateway reads `env/settings.local.json` at boot. Compose injects `WMI_*`, `OMP_*`, `ENGINE_*`, `WMS_*` environment variables. The `.env` file at the project root carries the secrets.

A long-standing drift to watch: the compose `.env` regenerates secrets on every `docker compose up`. `env/settings.local.json` is mounted read-only from the host. They must agree, otherwise the gateway refuses to start.

## 7. Dependencies

The gateway pins eleven framework packages in `requirements-silvaengine.txt`:

- `silvaengine_constants`, `silvaengine_utility`, `silvaengine_dynamodb_base`, `silvaengine_definitions`
- `silvaengine_connections`, `silvaengine_base`, `silvaengine_gateway`, `silvaengine_daemon`
- `mcp_http_client`, `mcp_protocol_plugin`, `a2a_protocol_plugin`

Plus three PyPI deps in `requirements.txt`:

- `mcp>=2.0,<3.0`
- `aiohttp>=3.9`
- `a2a-sdk[http-server]>=1.0.0,<2`

## 8. A2A agent integration

The `omp` profile adds an OMP sidecar. The sidecar speaks `oh-my-pi` over HTTP+SSE. The A2A plugin is the gateway's reverse proxy for that conversation. Operators can override `A2A_AI_AGENT_TYPE` to point at a different agent backend.

A commented `a2a-gateway` service block in `compose.yml` exists for a future A2A agent bridge. It belongs in the gateway plan, not in an operations doc.

## 9. Open confirmations

- **GW-C1** sign-in/session. Open.
- **GW-C4** CORS+cookies. Open. The workbench and the gateway talk server-to-server today; CORS becomes real when a third-party frontend attaches.
- **GW-C6** A2A route contract. Open. The A2A plugin exposes 5 routes but the OMP sidecar's contract is not pinned.
- **GW-C7** schema snapshot. Open. The identity module exports a snapshot file; the workbench has no matching check.

## 10. Evidence

Each confirmation has a row in §9. Each row's gate is the live harness proof for that seam.

| Confirmation | Proof |
|---|---|
| GW-C1 | workbench Edge run, sign-in / sign-out flow |
| GW-C4 | workbench Edge run, browser cross-origin post refused |
| GW-C6 | OMP sidecar reachable on `http://127.0.0.1:3310/health` |
| GW-C7 | `website_management_identity_engine/tests/test_schema_snapshot.py` |
