# Addon modules (drop-in)

One `*.yaml` file per gateway module. At container start `scripts/merge_addon_routes.py`
merges every file in this folder into `data/_addons_generated.yaml`, which
`../routes.yaml` includes, so adding a module means adding a file here and
restarting the gateway: no image rebuild and no change to `routes.yaml`.

```bash
docker compose restart gateway
```

## Files

| File | Module | Route |
|---|---|---|
| `website_management_engine.yaml` | The engine (`website_management_engine`) | `POST /{endpoint_id}/website_management_graphql` |
| `website_management_identity_engine.yaml` | The identity module (`website_management_identity_engine`) | `POST /{endpoint_id}/identity_graphql` |

Both files set `auth_bridge: identity`. `scripts/gateway_app.py` registers that
label in the gateway before the application is built; without the entry the
gateway logs `auth_bridge 'identity' has no registered middleware` and the
modules fall back to the gateway's signature-only token check.

Each file's `config_overrides` maps `database_url` to its own key of the shared
settings file (`wme_database_url` for the engine, `wmi_database_url` for the
identity module). A `{setting:KEY}` value is resolved by the gateway against
the settings dictionary at start.

## Rules for file names

- `*.yaml` and `*.yml` are loaded; files starting with `_`, ending in
  `.example`, `.disabled` or `.bak`, are not.
- The module's package must be importable in the container: its source folder
  is mounted and listed on `PYTHONPATH` in `docker-compose.yml`.

## A module that fails to initialize

The gateway logs `Module '<name>': Config.initialize() failed: ...` as a
warning and continues serving the other modules, so a healthy gateway does not
prove a module started. Look for `Module '<name>': Config initialized` in
`logs/gateway.log`.
