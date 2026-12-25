# Gateway routes

Each file in this folder registers one module with the gateway. Every path below starts with `/{endpoint_id}`. For the Engine and Identity routes, send the tenant ID in the `Part-Id` header.

## Website Management

| Manifest | Route | Session check |
|---|---|---|
| [Engine](website_management_engine.yaml) | `POST /website_management_graphql` | Identity bridge; a token is required |
| [Identity](website_management_identity_engine.yaml) | `POST /identity_graphql` | Identity bridge; it allows listed operations, such as sign-in, without a token |

[The app factory](../scripts/gateway_app.py) registers the bridge that `auth_bridge: identity` refers to. Each manifest also points `database_url` at its own setting, so neither module receives the other's database address:

| Module | Setting |
|---|---|
| Engine | `{setting:wme_database_url}` |
| Identity | `{setting:wmi_database_url}` |

## A2A plugin

The agent card is public. Every other route uses the gateway's token check. Agent tasks also need an [OMP service](../README.md#run-the-optional-omp-agent).

| Route | Purpose |
|---|---|
| `POST /a2a` | JSON-RPC requests |
| `POST /a2a_core_graphql` | Agents, tasks, messages and settings |
| `GET /a2a_sse` | Task event stream |
| `POST /a2a_sse` | JSON-RPC message, also pushed to connected streams |
| `GET /.well-known/agent-card.json` | Public agent description |

## MCP plugin

Every route uses the gateway's token check.

| Route | Purpose |
|---|---|
| `POST /mcp` | JSON-RPC requests |
| `POST /mcp_daemon_graphql` | Functions, modules and settings |
| `GET /sse` | Event stream |
| `POST /sse` | JSON-RPC message, also pushed to connected streams |
| `POST /mcp_async_execute` | Start a background tool run |
| `GET /mcp_async/status/{task_id}` | Check a background run |
| `POST /admin/cache/refresh` | Refresh the cache |
| `DELETE /admin/cache` | Clear the cache for a partition |
| `GET /mcp_info` | Endpoint information |

A listed route shows only that the manifest declares it. It does not prove that a complete workflow behind it works.

## Add or change a route

1. **Make the package importable.** The two platform packages are mounted under `/app/modules`. The plugins are installed when the image is built.
2. **Add a `.yaml` or `.yml` file here** with one module or a list of modules.
3. **Apply the change.** For a manifest edit, run `docker compose restart gateway` from the [gateway folder](../README.md). Rebuild the image for a new dependency, and recreate the container for a new mount.
4. **Check that it loaded.** Look for the module's name in `docker compose logs gateway` and for `Config initialized` in `logs/gateway.log`. The health check can pass even when a module failed.

To disable a file, start its name with `_` or rename it to `module.yaml.disabled`. A file named `module.disabled.yaml` still loads.

At startup, [the merge script](../scripts/merge_addon_routes.py) combines these files in filename order into `/app/data/_addons_generated.yaml`, which [routes.yaml](../routes.yaml) includes. Edit the files here, not the generated one: it is rewritten at every start.
