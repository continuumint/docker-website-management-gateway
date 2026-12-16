# Gateway routes

Prefix each path with `/{endpoint_id}`. For the two Website Management
GraphQL routes, send the tenant ID in the `Part-Id` header.

| Manifest | Routes | Authentication |
|---|---|---|
| [Engine](website_management_engine.yaml) | `POST /website_management_graphql` | The identity bridge checks the session. The route requires a token. |
| [Identity](website_management_identity_engine.yaml) | `POST /identity_graphql` | The identity bridge decides which operations can run anonymously, including sign-in. |
| [A2A](a2a_protocol_plugin.yaml) | `/a2a`, `/a2a_core_graphql`, `/a2a_sse`, `/.well-known/agent-card.json` | The agent card is public. All other routes use the gateway's token check. |
| [MCP](mcp_protocol_plugin.yaml) | `/mcp`, `/mcp_daemon_graphql`, `/sse`, `/mcp_async_execute`, `/mcp_async/status/{task_id}`, `/admin/cache`, `/admin/cache/refresh`, `/mcp_info` | All routes use the gateway's token check. |

[The app factory](../scripts/gateway_app.py) registers `auth_bridge: identity`
for the engine and identity modules. Each manifest maps `database_url` to
its own setting through `config_overrides`. The engine uses
`{setting:wme_database_url}` and identity uses `{setting:wmi_database_url}`.

## Add or change a route

1. Make the package importable in the container. The gateway mounts the
   platform packages under `/app/modules` and installs the protocol plugins
   when it builds the image.
2. Add a `.yaml` or `.yml` file here with a module mapping or a list of
   mappings. To disable a file, prefix its name with `_` or rename it to
   `module.yaml.disabled`. A file named `module.disabled.yaml` still loads.
3. For manifest-only changes, run `docker compose restart gateway` from the
   [gateway directory](../README.md). Rebuild for new image dependencies
   or recreate the container for new mounts.
4. Check `docker compose logs gateway` for the loaded module names and
   `logs/gateway.log` for `Config initialized`. A module can fail while
   the gateway health check still passes.

At startup, [the merge script](../scripts/merge_addon_routes.py) loads the
files in filename order and writes `/app/data/_addons_generated.yaml`.
[routes.yaml](../routes.yaml) includes that generated list. Make changes in
the source manifests so they survive the next restart.
