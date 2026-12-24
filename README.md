# Website Management gateway

The SilvaEngine gateway serves the Website Management engine, identity module,
and A2A and MCP plugins. PostgreSQL hosts two databases on one server. Redis
stores sign-in state and one-time codes. Run the workbench separately.

| Service | When it runs | Default host address | Container address |
|---|---|---|---|
| `gateway` | Default | `http://localhost:8000` | `http://gateway:8000` |
| `postgres` | Default | `localhost:5432` | `postgres:5432` |
| `redis` | Default | `localhost:6399` | `redis:6379` |
| `engine-migrate` | One-time job under `ops` | — | — |
| `omp` | Optional `omp` profile | `http://localhost:3310` | `http://omp:3310` |

## First start

Run the commands from `docker-website-management-gateway/`. You need Docker
with Compose v2 or later and BuildKit, Python 3.10 or later, and SSH access
to the private repositories in [requirements-silvaengine.txt](requirements-silvaengine.txt).
The [Makefile](Makefile) provides optional shortcuts.

### 1. Configure the build and source paths

Place a read-only SSH private key authorized for all the listed repositories
at `secrets/silvaengine_deploy_key`. The build downloads public packages
from PyPI and clones private packages over SSH from GitHub. Compose mounts the key only
during the private dependency installation. Keep the key out of Git.

Generate the local configuration once. If `.env` already exists, skip this
command and review the paths before regenerating the settings.

```sh
python scripts/generate_env.py
```

**For this repository, set `WM_SRC=..` in `.env`.** The gateway expects the
parent of both projects, relative to the Compose file.

```text
continuumint/
├── docker-website-management-gateway/
├── website_management_engine/
│   ├── migration/
│   └── website_management_engine/
└── website_management_identity_engine/
    ├── scripts/bootstrap_platform_admin.py
    └── website_management_identity_engine/
```

For a shared workspace, keep `WM_SRC=${PROJECTS_FOLDER}` and set
`PROJECTS_FOLDER` to the directory containing both projects. The template
defaults to `../www/projects`. The optional agent uses the gateway's `www/`
directory as its writable workspace.

If any host ports are busy, change `GATEWAY_HOST_PORT`, `POSTGRES_HOST_PORT`,
`REDIS_HOST_PORT` or `OMP_PORT` in `.env`. Container addresses stay the same.
Keep each assignment on its own line without inline comments.

### 2. Build, start and migrate

```sh
python scripts/generate_env.py --force
docker compose config --quiet
docker compose build gateway
docker compose up -d
docker compose ps
docker compose --profile ops run --rm engine-migrate
```

On first startup, PostgreSQL creates `wme` for the engine and `wmi` for
identity. Both use the `POSTGRES_USER` role, which defaults to `wme`.
Identity initializes its tables and seeds the platform role at startup.
Run `engine-migrate` again whenever the engine adds Alembic revisions.

### 3. Verify startup

Open `http://localhost:8000/health` using the configured host port, or check
the gateway from inside the container.

```sh
docker compose exec -T gateway curl -fsS http://localhost:8000/health
```

**Check `logs/gateway.log` even if `/health` returns 200.** The gateway can
continue serving requests when a module fails to initialize. In the latest
startup logs, look for `Config initialized` for each of the four modules in
the [route guide](addons/README.md). Investigate `Config.initialize() failed`
or `auth_bridge 'identity' has no registered middleware` before proceeding.

### 4. Create the first platform administrator

Use a password with at least 12 characters, an uppercase letter, a digit and
a symbol. Replace the sample email and display name. The bootstrap script
reads `WMI_ADMIN_PASSWORD` from the environment and exits with code `1`
without changing data if an active platform administrator already exists.

In PowerShell 7, run the following commands.

```powershell
$env:WMI_ADMIN_PASSWORD = Read-Host "Admin password" -MaskInput
try {
    docker compose exec -e WMI_ADMIN_PASSWORD gateway python /app/identity/scripts/bootstrap_platform_admin.py --email admin@example.com --display-name "Platform Admin"
} finally {
    Remove-Item Env:WMI_ADMIN_PASSWORD
}
```

In Bash, use a subshell to limit the password's lifetime.

```bash
(
  read -rsp 'Admin password: ' WMI_ADMIN_PASSWORD
  printf '\n'
  export WMI_ADMIN_PASSWORD
  docker compose exec -e WMI_ADMIN_PASSWORD gateway \
    python /app/identity/scripts/bootstrap_platform_admin.py \
    --email admin@example.com --display-name "Platform Admin"
)
```

## Run the optional OMP agent

The A2A plugin selects OMP by default (`A2A_AI_AGENT_TYPE=omp`). To process
agent tasks, start the `omp` profile or configure an external OMP service.

The bundled service builds from `../../docker-a2a-gateway/pi/`. Check out
`docker-a2a-gateway` beside `continuumint` and configure the provider
credentials and model your agent uses. Compose mounts `./www` at `/workspace`
inside the sidecar. OMP can write to this directory. Set
`OMP_WORKSPACE_FOLDER` in `.env` to use a different host directory.

```sh
docker compose --profile omp up -d --build omp
docker compose --profile omp ps
```

The gateway calls `http://omp:3310` with `OMP_SECRET_KEY` in the `X-Secret-Key`
header. Compose passes that key to the sidecar as `OMP_SIDECAR_SECRET_KEY`.
For an external service, set `OMP_API_URL` to an address reachable from
the gateway container and match `OMP_SECRET_KEY` to that service. The bundled
sidecar receives only the variables listed under `omp.environment` in
[docker-compose.yml](docker-compose.yml). Add any extra provider variables
there explicitly.

For an OpenAI-compatible provider, set `OMP_COMPAT_BASE_URL`,
`OMP_COMPAT_API_KEY` and `OMP_COMPAT_MODEL` in `.env`. Set the model to its
provider ID, such as `glm-5.3-flash`. Compose derives `compat/<model-id>`
for both A2A requests and the sidecar default. The sidecar creates
`models.yml` on first start. If its agent volume already contains that file,
update it to match the new provider before restarting the sidecar.

## Configuration and maintenance

| Change | Action |
|---|---|
| `.env` values | Run `python scripts/generate_env.py --force`, then `docker compose up -d --force-recreate`. Include `--profile omp` before `up` if using the sidecar. |
| Mounted module code or [addon manifests](addons/README.md) | Run `docker compose restart gateway`. |
| Gateway scripts, Dockerfile or dependencies | Run `docker compose up -d --build gateway`. |
| Stop services and keep data | Run `docker compose --profile omp down`. |

The generator creates four secrets in `.env` and writes the gateway settings
to `env/settings.local.json`. Both files are ignored by Git. `--force` keeps
existing nonempty secrets and fills blank ones. The warning about port `3199`
refers to the separate identity development server.

PostgreSQL sets the role password when it initializes the data volume.
Changing `.env` alone leaves the stored password unchanged. To rotate it,
update the database role and `.env` together, then regenerate the settings
and recreate the services. **`make clean` deletes the project's named
volumes**, including the databases, Redis state and OMP data.

## Integration tests

**Use disposable databases and Redis for tests.** The identity fixtures
truncate tables, including user accounts and role assignments. From the host,
use the published ports and `127.0.0.1` in connection URLs. Export the
variables in your test shell before running pytest.

| Project | Required environment | Command from the project directory |
|---|---|---|
| `website_management_identity_engine` | `WMI_DATABASE_URL` for `wmi`, `WMI_REDIS_URL` for Redis database `0`, and `WMI_JWT_SECRET` from `JWT_SECRET` | `python -m pytest website_management_identity_engine/tests -q` |
| `website_management_engine` | `TEST_DATABASE_URL` for the migrated `wme` database | `python -m pytest website_management_engine/tests -q` |
## Development plan reference

This repository has no `DEVELOPMENT_PLAN.md`; this README is the deployment
plan. The subsections below map the deployment to the per-project plans under
`docs/DEVELOPMENT_PLAN.md` in the sibling repositories.

### Architecture position

The gateway is the only service the workbench and the public site reach. It
hosts four modules through the SilvaEngine manifest loader, runs two
PostgreSQL databases (`wme` for the engine, `wmi` for identity) and one Redis
for sign-in state. Each module declares its own routes in a manifest under
[addons/](addons/); the engine and identity routes trust only the session
bridge shipped inside the identity project
(`website_management_identity_engine.gateway_bridge:IdentityAuthorizerBridge`,
registered in [scripts/gateway_app.py](scripts/gateway_app.py)).

| Concern | Where it lives here | Where the owning project plans it |
|---|---|---|
| Route manifest loading | [routes.yaml](routes.yaml) → [scripts/merge_addon_routes.py](scripts/merge_addon_routes.py) → `/app/data/_addons_generated.yaml` | Each module's `…/docs/DEVELOPMENT_PLAN.md` §"Architecture" |
| App factory, settings load, bridge registration | [scripts/gateway_app.py](scripts/gateway_app.py), [scripts/json_settings.py](scripts/json_settings.py) | `website_management_identity_engine/docs/DEVELOPMENT_PLAN.md` §7 (token checking), §9 (settings) |
| Two databases on one PostgreSQL server | `postgres/init/`, [docker-compose.yml](docker-compose.yml) `wme`/`wmi` | Engine §4 (persistence), identity §5 (tables) |
| OMP agent sidecar (optional `omp` profile) | `omp` service, [docker-compose.yml](docker-compose.yml) | `website_management_agent_system/docs/DEVELOPMENT_PLAN.md` |
| Workbench — runs separately, never in this Compose stack | Not in this repository | `website_management_workbench/docs/DEVELOPMENT_PLAN.md` |

### Plan sections that reference this deployment

| Project plan | Section | What it asks of this deployment |
|---|---|---|
| `website_management_identity_engine/docs/DEVELOPMENT_PLAN.md` | §13 Owner steps before live use (step 1) | Follow [this README](README.md); confirm `IdentityAuthorizerBridge` is registered for both the identity and engine routes in [addons/](addons/); stop on signature-only fallback. Cross-links: the identity manifest, the engine manifest |
| `website_management_identity_engine/docs/DEVELOPMENT_PLAN.md` | §11.1 (Engine changes) — gated by phase X-1 | The engine must trust the gateway-injected principal and refuse signed-out sessions through the same identity bridge. X-1 completes when the engine suite passes with `auth_bridge: identity` active on `/website_management_graphql` (see the phase table in identity §8) |
| `website_management_identity_engine/docs/DEVELOPMENT_PLAN.md` | §11.2 (Workbench sign-in) — gated by phase X-2 | The workbench reaches this gateway at `WMS_IDENTITY_URL` and `WMS_ENGINE_URL` (env names changed from the earlier single `WMS_GATEWAY_URL`) |
| `website_management_identity_engine/docs/DEVELOPMENT_PLAN.md` | §11.3 (Workbench admin screens) — gated by phase X-3 | Administration mutations go through `/…/identity_graphql` and `/…/website_management_graphql` with `Part-Id` set |
| `website_management_identity_engine/docs/DEVELOPMENT_PLAN.md` | §12 Verification, scenario X-4 | Repeat the gateway token/revocation scenarios on this stack before live use |
| `website_management_engine/docs/DEVELOPMENT_PLAN.md` | §3 Architecture, §10 Operations | Engine plans its own gateway registration (`wme`, `website_management_graphql`) — this repository is the deployment that hosts it |
| `website_management_workbench/docs/DEVELOPMENT_PLAN.md` | §3 Stack (§3 request architecture), §12 Validation | Workbench is the signed-in consumer of the two module routes; no direct link back to this README |

`website_management_identity_engine/docs/DEVELOPMENT_PLAN.md` §11.2/X-2 and
§11.3/X-3 are the two sections the workbench plan inherits from its
sign-in/admin work; the workbench plan itself does not link to this README.

### Addon manifests in `addons/`

Each `.yaml` under [addons/](addons/) is a SilvaEngine module manifest. The
entrypoint merges them in filename order at container start
([docker-entrypoint.sh](docker-entrypoint.sh) →
[scripts/merge_addon_routes.py](scripts/merge_addon_routes.py)); a container
restart is enough for manifest-only edits
([addons/README.md](addons/README.md)).

| Manifest | Module / transport | Routes declared | Authorization |
|---|---|---|---|
| [addons/website_management_engine.yaml](addons/website_management_engine.yaml) | `website_management_engine`, `graphql` | `POST /{endpoint_id}/website_management_graphql` | `auth_bridge: identity`; the engine trusts the claims the bridge injects |
| [addons/website_management_identity_engine.yaml](addons/website_management_identity_engine.yaml) | `website_management_identity_engine`, `graphql` | `POST /{endpoint_id}/identity_graphql` | `auth_bridge: identity`; `auth: false` so anonymous sign-in passes; `initialize_tables: true` re-seeds on start |
| [addons/a2a_protocol_plugin.yaml](addons/a2a_protocol_plugin.yaml) | `a2a_protocol_plugin`, `hybrid` | `/a2a` (JSON-RPC), `/a2a_core_graphql`, `/a2a_sse` (GET + POST), `/.well-known/agent-card.json` | Agent card is public; every other route uses the gateway's token check; starts the A2A scheduler via `on_startup` |
| [addons/mcp_protocol_plugin.yaml](addons/mcp_protocol_plugin.yaml) | `mcp_protocol_plugin`, `hybrid` | `/mcp` (JSON-RPC), `/mcp_daemon_graphql`, `/sse` (GET + POST), `/mcp_async_execute`, `/mcp_async/status/{task_id}`, `/admin/cache`, `/admin/cache/refresh`, `/mcp_info` | All routes use the gateway's token check; explicit `exception_handlers` map daemon errors to 400/401/429/500 |

The two Website Management manifests also declare
`config_overrides: database_url` mapped to the shared settings keys
`wme_database_url` and `wmi_database_url` so the modules never see each
other's database.

### Configuration drifts to watch

| Moving part | Current value | What breaks if it drifts |
|---|---|---|
| [supervisord.conf](supervisord.conf) `PYTHONPATH` order | `/usr/local/lib/python3.12:/usr/local/lib/python3.12/site-packages:/app/modules` — framework paths listed before the modules dir. This is set inside the `environment=` line of `[program:website-management-gateway]`, which **overrides** the simpler `PYTHONPATH=/app/modules` that [docker-compose.yml](docker-compose.yml) passes to the container | Dropping the `site-packages` segment makes the pip-installed `silvaengine_gateway` unreachable; dropping `/app/modules` hides the two mounted module packages; replacing the supervisord line with only the compose value leaves the same final state, but only because the compose value still lists `/app/modules` |
| `A2A_AI_AGENT_TYPE` default | `.env.example` says `omp`; [scripts/generate_env.py](scripts/generate_env.py) falls back to `"omp"` when the variable is blank, so the generated `env/settings.local.json` still gets `a2a_ai_agent_type: "omp"` | Editing only the manifest comment or `.env.example` does not change the effective default — the generator is the single source. An external agent is configured by writing a non-empty value, not by removing this one |
| `env/settings.local.json` | Regenerated by [scripts/generate_env.py](scripts/generate_env.py) (4 secrets + the settings shape in [env/settings.example.json](env/settings.example.json)); `--force` preserves existing nonempty secrets | Hand-edited values survive until the next `--force`; both this file and `.env` are ignored by Git ([.gitignore](.gitignore)), so a fresh clone has neither |
| [docker-compose.yml](docker-compose.yml) `engine-migrate` `PYTHONPATH` | `/app/eng-src` (the bind-mounted engine project root, with the migration package as `working_dir`) | Setting this to the gateway's own `/app/modules` breaks Alembic because the migration tree is not under `/app/modules` |
| `WM_SRC` vs `PROJECTS_FOLDER` in `.env` | [scripts/generate_env.py](scripts/generate_env.py) and `.env.example` set `WM_SRC=${PROJECTS_FOLDER}`; compose falls back `WM_SRC → PROJECTS_FOLDER → ../www/projects` | Removing `WM_SRC` from `.env` while `PROJECTS_FOLDER` is also unset silently mounts `../www/projects`, which does not exist in this repository layout |
| The OMP sidecar build context | `../../docker-a2a-gateway/pi/` in [docker-compose.yml](docker-compose.yml) — a sibling repository outside `continuumint` | Renaming or moving `docker-a2a-gateway` breaks the `omp` profile build; the sidecar is optional and the gateway works without it |
| `secrets/silvaengine_deploy_key` | Required (`required=true`) by the Docker BuildKit mount that installs [requirements-silvaengine.txt](requirements-silvaengine.txt) | The image build fails without it; rotated keys need a rebuild (the key is mounted only during `pip install`) |
| Identity `initialize_tables: true` | Declared in [addons/website_management_identity_engine.yaml](addons/website_management_identity_engine.yaml) | Flipping it to `false` leaves a fresh `wmi` database without tables or the seeded platform role; the statements are idempotent so leaving it on is safe |

The engine module's Alembic revisions are *not* applied at startup — run
`docker compose --profile ops run --rm engine-migrate` after pulling a new
image (see "Build, start and migrate" above).
