# Website Management gateway

This folder packages the platform's backend as a Compose stack. The gateway serves the Website Engine, the Identity module, and the A2A and MCP plugins. PostgreSQL holds one database for each of the two modules, and Redis holds sign-in state and one-time codes. The Workbench runs separately.

**Use this setup for local work only.** See [Before you expose this stack](#before-you-expose-this-stack) for what has to change first.

| Service | When it runs | Default host address | Container address |
|---|---|---|---|
| `gateway` | Default | `http://localhost:8000` | `http://gateway:8000` |
| `postgres` | Default | `localhost:5432` | `postgres:5432` |
| `redis` | Default | `localhost:6399` | `redis:6379` |
| `engine-migrate` | One-time job under `ops` | — | — |
| `omp` | Optional `omp` profile | `http://localhost:3310` | `http://omp:3310` |

## First start

You need:

- Docker with Compose v2 or later and BuildKit
- Python 3.10 or later
- SSH access to the private repositories in [requirements-silvaengine.txt](requirements-silvaengine.txt)

Run every command from `docker-website-management-gateway/`. The [Makefile](#make-shortcuts) has optional shortcuts.

### 1. Configure the build and source paths

Save a read-only SSH private key that can read all the listed repositories as `secrets/silvaengine_deploy_key`. The build uses it only while installing the private packages, and it does not stay in the image. Git ignores the file; keep it that way.

Generate the local configuration once. If `.env` already exists, skip this command.

```sh
python scripts/generate_env.py
```

**Then set `WM_SRC=..` in `.env`.** It names the folder that contains both Python projects, relative to the Compose file. The template's default, `../www/projects`, does not exist in a clean clone.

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

If your projects live elsewhere, keep `WM_SRC=${PROJECTS_FOLDER}` and set `PROJECTS_FOLDER` to the folder that contains both.

If a host port is busy, change `GATEWAY_HOST_PORT`, `POSTGRES_HOST_PORT`, `REDIS_HOST_PORT` or `OMP_PORT` in `.env`. Container addresses stay the same. Keep each assignment on its own line, without a trailing comment.

### 2. Build, start and migrate

```sh
python scripts/generate_env.py --force
docker compose config --quiet
docker compose build gateway
docker compose up -d
docker compose ps
docker compose --profile ops run --rm engine-migrate
```

The first command rewrites `.env` and the gateway settings together, so they agree. It keeps the secrets you already have.

On first start, PostgreSQL creates two databases, both owned by `POSTGRES_USER` (default `wme`):

| Database | Used by | How its tables are created |
|---|---|---|
| `wme` | Website Engine | Only by `engine-migrate`. Run it again whenever the Engine adds a migration. |
| `wmi` | Identity | At startup, together with the platform administrator role |

### 3. Verify startup

Open `http://localhost:8000/health`, using your host port if you changed it. You can also check from inside the container:

```sh
docker compose exec -T gateway curl -fsS http://localhost:8000/health
```

**A 200 from `/health` does not mean every module started.** Check the latest startup in `logs/gateway.log` as well:

| Log text | Meaning |
|---|---|
| `Config initialized`, once for each of the four modules in the [route guide](addons/README.md) | Ready |
| `Config.initialize() failed` | A module did not start. Fix this before continuing. |
| `auth_bridge 'identity' has no registered middleware` | Session checks are not active. **Stop; do not use the stack.** |

### 4. Create the first platform administrator

Choose a password with at least 12 characters, including an uppercase letter, a digit and a symbol. Replace the sample email and display name. The script reads the password from `WMI_ADMIN_PASSWORD`, so it never appears on a command line.

If an active platform administrator already exists, the script changes nothing and exits with code `1`.

In PowerShell 7:

```powershell
$env:WMI_ADMIN_PASSWORD = Read-Host "Admin password" -MaskInput
try {
    docker compose exec -e WMI_ADMIN_PASSWORD gateway python /app/identity/scripts/bootstrap_platform_admin.py --email admin@example.com --display-name "Platform Admin"
} finally {
    Remove-Item Env:WMI_ADMIN_PASSWORD
}
```

In Bash, where the parentheses keep the password out of your main shell:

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

The A2A plugin sends agent tasks to OMP by default (`A2A_AI_AGENT_TYPE=omp`). It needs either the bundled service or an external one. The rest of the stack works without it.

The bundled service builds from `../../docker-a2a-gateway/pi/`, so check out `docker-a2a-gateway` beside `continuumint` first. Then set your provider's credentials and model in `.env`.

> The agent can write to the folder mounted at `/workspace`, which is `./www` by default. To use another folder, set `OMP_WORKSPACE_FOLDER`. Do not point it at anything you cannot afford to have changed.

```sh
docker compose --profile omp up -d --build omp
docker compose --profile omp ps
```

**Use an external service.** Set `OMP_API_URL` to an address the gateway container can reach, and set `OMP_SECRET_KEY` to that service's key. The gateway sends the key in the `X-Secret-Key` header.

**Use an OpenAI-compatible provider.** Set `OMP_COMPAT_BASE_URL`, `OMP_COMPAT_API_KEY` and `OMP_COMPAT_MODEL` together. The model is the provider's own ID, such as `glm-5.3-flash`; Compose adds the `compat/` prefix. The sidecar writes `models.yml` on first start. If its volume already has that file, update it for the new provider before restarting.

**Add another provider variable.** The bundled sidecar receives only the variables listed under `omp.environment` in [docker-compose.yml](docker-compose.yml). Add yours there.

## Configuration and maintenance

| Change | Action |
|---|---|
| `.env` values | Run `python scripts/generate_env.py --force`, then `docker compose up -d --force-recreate`. Include `--profile omp` before `up` if using the sidecar. |
| Engine or Identity code, or [addon manifests](addons/README.md) | Run `docker compose restart gateway`. |
| Gateway scripts, Dockerfile or dependencies | Run `docker compose up -d --build gateway`. |
| Stop services and keep data | Run `docker compose --profile omp down`. |

### Settings and secrets

`generate_env.py` fills four secrets in `.env` and writes the gateway's settings to `env/settings.local.json`. Git ignores both files. With `--force`, it keeps existing secrets and fills only blank ones. It overwrites hand edits to `env/settings.local.json`, so change `.env` instead. Its warning about port `3199` concerns the separate Identity development server; you can ignore it here.

### Change the database password

PostgreSQL stores the password when it first creates its data volume, so editing `.env` alone locks the gateway out. Change the database role and `.env` together, regenerate the settings, then recreate the services.

### Make shortcuts

| Command | What it does |
|---|---|
| `make init` | Generates the configuration; `make init FORCE=1` regenerates it |
| `make build`, `make up`, `make down` | Builds, starts or stops the stack |
| `make ps`, `make logs`, `make health` | Shows containers, logs or the health status |
| `make migrate-engine` | Runs the Engine migrations |
| `make bootstrap-admin` | Creates the first administrator from `ADMIN_EMAIL`, `ADMIN_DISPLAY_NAME` and `WMI_ADMIN_PASSWORD` |
| `make clean` | **Deletes all data**: both databases, Redis and OMP volumes |

## Before you expose this stack

The default setup is built for one developer's machine. These gaps are open:

| Gap | Why it matters | What to do |
|---|---|---|
| Both modules connect as `POSTGRES_USER`, which the PostgreSQL image creates as a superuser | A superuser bypasses row security, so the database does not back up the Engine's tenant checks | Give each module a restricted role, and keep a separate role for migrations |
| Private packages install from each repository's `main` branch | Two builds of the same commit can differ | Pin each package to a commit in `requirements-silvaengine.txt` |
| PostgreSQL, Redis and OMP publish ports on every network interface | Other machines on the network may reach them | Remove the port mappings or bind them to `127.0.0.1` |
| `/health` reports on the gateway only | A failed module can go unnoticed | Add a check for each module |

The [delivery plan](../website_management_platform/docs/DEVELOPMENT_PLAN.md) tracks the platform's launch gates.

## Integration tests

> **Do not run these tests against a stack you want to keep.**
>
> - The Identity tests empty every Identity table, including accounts and roles. They accept a database named `wmi`, which is this stack's own name for it. To use a separate database, name it in `WMI_TEST_ALLOW_DATABASE`.
> - The Engine tests roll migrations back to `0005`, which drops the improvement and social tables and their data.

From the host, use `127.0.0.1` and the published ports in connection URLs. Set the variables in your shell before running pytest.

| Project | Required environment | Command from the project directory |
|---|---|---|
| `website_management_identity_engine` | `WMI_DATABASE_URL` for `wmi`, `WMI_REDIS_URL` for Redis database `0`, and `WMI_JWT_SECRET` from `JWT_SECRET` | `python -m pytest website_management_identity_engine/tests -q` |
| `website_management_engine` | `TEST_DATABASE_URL` for a disposable Engine database | `python -m pytest website_management_engine/tests -q` |

## Troubleshooting

| Symptom | Likely cause | Fix |
|---|---|---|
| The build fails while installing private packages | The deploy key is missing or cannot read a repository | Check `secrets/silvaengine_deploy_key` and its access |
| Compose reports that a mount source does not exist | `WM_SRC` is wrong, or the settings file was never generated | Set `WM_SRC=..` and run `python scripts/generate_env.py --force` |
| The gateway cannot connect to PostgreSQL after a password change | The stored password and `.env` differ | See [Change the database password](#change-the-database-password) |
| Engine requests fail on a new database | The migrations have not run | Run `docker compose --profile ops run --rm engine-migrate` |
| A2A tasks fail but everything else works | No OMP service is running | Start the `omp` profile or set `OMP_API_URL` |
| A manifest change has no effect | The merged file is written only at container start | Run `docker compose restart gateway` |

## Learn more

- [Routes and addon manifests](addons/README.md)
- [Development plan](docs/DEVELOPMENT_PLAN.md): design, session checks, configuration to watch and open work
- [Engine operations and certification](https://github.com/continuumint/website_management_engine/blob/master/docs/DEVELOPMENT_PLAN.md#consolidated-operations-and-certification): migrations, scheduled jobs and recovery
