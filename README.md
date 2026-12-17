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
defaults to `../www/projects`. Changing `WM_SRC` alone leaves the optional
agent's writable workspace separate from the source mounts.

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
credentials and model your agent uses. **OMP can write to
`OMP_WORKSPACE_FOLDER`**, which defaults to `${PROJECTS_FOLDER}`. Choose a folder
that excludes private keys and gateway secrets.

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
