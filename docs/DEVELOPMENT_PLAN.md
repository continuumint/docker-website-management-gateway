# Docker gateway development plan

**Status:** runs locally; not approved for public use · **Updated:** 2026-12-24

This plan explains how the gateway is put together, what can go wrong when it changes and what is still open. For setup and daily operation, use the [README](../README.md). For platform status and shared terms, use the [delivery plan](../../website_management_platform/docs/DEVELOPMENT_PLAN.md).

## 1. What this project is

The gateway is a deployment wrapper. It takes HTTP requests, checks the caller's session and passes the request to the right module with a verified identity attached.

It holds no business logic. The gateway framework and the A2A and MCP plugins are installed as packages. The Engine and Identity code is mounted from the sibling projects. What lives here is the wiring: Compose, the image, the route manifests and a small app factory.

The Workbench is not part of the stack. It runs on its own and calls the gateway from its server, so an operator's browser never talks to the gateway directly.

## 2. Services

| Service | Profile | Purpose |
|---|---|---|
| `gateway` | Default | HTTP gateway with session checks |
| `postgres` | Default | One server with two databases: `wme` for the Engine and `wmi` for Identity |
| `redis` | Default | Sign-in state and one-time codes |
| `engine-migrate` | `ops` | Runs the Engine's Alembic migrations once, then exits |
| `omp` | `omp` | Optional agent service for the A2A plugin |

## 3. How a request is handled

1. The container starts. [docker-entrypoint.sh](../docker-entrypoint.sh) runs the [merge script](../scripts/merge_addon_routes.py), which combines the files in `addons/` into one generated manifest.
2. `supervisord` starts uvicorn as the unprivileged `gateway` user. The [app factory](../scripts/gateway_app.py) registers the identity bridge, loads `env/settings.local.json` and builds the app.
3. A request arrives at `/{endpoint_id}/<route>`, with the tenant in the `Part-Id` header. Together they form the partition key `{endpoint_id}#{Part-Id}`.
4. For the Engine and Identity routes, the bridge verifies the session before the module runs. The module trusts only what the bridge attaches.

`/health` is public and has no endpoint prefix.

### Modules

| Manifest | Transport | Route entries | Session check |
|---|---|---|---|
| [website_management_engine.yaml](../addons/website_management_engine.yaml) | `graphql` | 1 | Identity bridge; a token is required |
| [website_management_identity_engine.yaml](../addons/website_management_identity_engine.yaml) | `graphql` | 1 | Identity bridge; it lets listed operations, such as sign-in, run without a token |
| [a2a_protocol_plugin.yaml](../addons/a2a_protocol_plugin.yaml) | `hybrid` | 5 | Gateway token check; the agent card is public |
| [mcp_protocol_plugin.yaml](../addons/mcp_protocol_plugin.yaml) | `hybrid` | 9 | Gateway token check on every route |

The [route guide](../addons/README.md) lists each path and method.

`POST /verify` is **not** a gateway route. It belongs to Identity's separate development server.

## 4. The identity bridge

[gateway_app.py](../scripts/gateway_app.py) registers one bridge, named `identity`:

```python
gateway_app._AUTH_BRIDGES["identity"] = {
    "middleware": "website_management_identity_engine.gateway_bridge:IdentityAuthorizerBridge",
}
```

Manifests refer to it by name with `auth_bridge: identity`. The bridge calls Identity's token checker, which reads the account, session, role and membership from the database on every request. Signing out therefore takes effect on the next request.

If the log says the bridge has no registered middleware, stop. Requests are not getting that check.

The registration uses a private attribute of the gateway framework, so a framework update can break it. Test sign-in and sign-out after every rebuild.

## 5. Configuration to watch

| Setting | Current state | What breaks if it changes |
|---|---|---|
| `.env` and `env/settings.local.json` | Both written by [generate_env.py](../scripts/generate_env.py). Starting Compose does not regenerate either one. | Editing one without the other leaves the gateway with a wrong password or signing key. |
| `WM_SRC` | Must be `..` in this repository. Falls back to `PROJECTS_FOLDER`, then `../www/projects`. | The mounts fail, because the fallback folder does not exist in a clean clone. |
| `PYTHONPATH` in [supervisord.conf](../supervisord.conf) | Lists the framework paths, then `/app/modules`. It overrides the value in Compose. | Without `/app/modules`, the two mounted modules cannot be imported. |
| `PYTHONPATH` for `engine-migrate` | `/app/eng-src`, the mounted Engine project | The migration files are not under `/app/modules`, so Alembic fails with the gateway's value. |
| `initialize_tables: true` in the Identity manifest | Creates missing tables and the platform role at each start; safe to repeat | With `false`, a new `wmi` database has no tables or role. |
| `config_overrides.database_url` | Maps each module to its own database setting | A wrong mapping points a module at the other module's database. |
| `A2A_AI_AGENT_TYPE` | `omp`; a blank value also becomes `omp` | Set a different value to use another agent. Clearing it has no effect. |
| OMP build folder | `../../docker-a2a-gateway/pi`, outside this repository | Moving it breaks only the `omp` profile. |
| `command:` for `gateway` in Compose | Not set | Setting it skips the entrypoint, and the gateway starts with no modules. |

## 6. Dependencies

[requirements-silvaengine.txt](../requirements-silvaengine.txt) installs eleven private packages over SSH:

- **Framework:** `silvaengine_constants`, `silvaengine_utility`, `silvaengine_dynamodb_base`, `silvaengine_definitions`, `silvaengine_connections`, `silvaengine_base`, `silvaengine_gateway`, `silvaengine_daemon`
- **Protocols:** `mcp_http_client`, `mcp_protocol_plugin`, `a2a_protocol_plugin`

**They are not pinned.** Each one installs from its `main` branch, so a rebuild can pick up new code. [requirements.txt](../requirements.txt) gives version ranges for most public packages, and the images use version tags, not digests.

## 7. Open work

| Item | Why | Done when |
|---|---|---|
| Restricted database roles | Both modules connect as `POSTGRES_USER`. The PostgreSQL image creates it as a superuser, which bypasses row security. | Each module has a role that is not a superuser, table owner or `BYPASSRLS`. Migrations use another role. A two-tenant test passes. |
| Pinned private packages | Builds are not repeatable. | Every private package names a commit. |
| Readiness per module | `/health` can return 200 when a module failed to start. | A check fails when any of the four modules is not initialized. |
| Published ports | PostgreSQL, Redis and OMP are reachable from other machines by default. | The deployed stack publishes only what it needs. |

### Gateway confirmations

The [platform table](../../website_management_platform/docs/DEVELOPMENT_PLAN.md#gateway-confirmations) holds the status of GW-C1 to GW-C7. These four need work in this project:

| ID | What to prove here |
|---|---|
| GW-C1 | Sign-in, expiry and sign-out through the deployed gateway |
| GW-C4 | Cookie and origin settings for the public address. Browser access rules matter only if a browser client ever calls the gateway directly. |
| GW-C6 | An authenticated, tenant-scoped A2A request with streaming, timeout and cancellation. The contract with the OMP service is not pinned. A healthy OMP container alone does not prove this. |
| GW-C7 | The deployed Engine and Identity schemas match the pinned snapshots |

## 8. What other plans expect from this stack

| Plan | Expectation |
|---|---|
| [Identity](../../website_management_identity_engine/docs/DEVELOPMENT_PLAN.md) §7, §9, §13 | The bridge is active on both GraphQL routes, and the signing key matches |
| [Identity](../../website_management_identity_engine/docs/DEVELOPMENT_PLAN.md) §10, package X-4 | An Identity token reaches the Engine, and a token from another issuer is refused |
| [Engine](../../website_management_engine/docs/DEVELOPMENT_PLAN.md) §3, §10 | The Engine is served at `website_management_graphql` and trusts only verified context |
| [Workbench](../../website_management_workbench/docs/DEVELOPMENT_PLAN.md) §3 | Both routes are reachable from the Workbench server at `WMS_IDENTITY_URL` and `WMS_ENGINE_URL` |
