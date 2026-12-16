# Website Management gateway

Runs the Website Management platform in Docker: one SilvaEngine gateway that
hosts the engine (`website_management_engine`) and the identity module
(`website_management_identity_engine`), a PostgreSQL 16 instance with their two
databases and a Redis 7 instance.

| Service | Compose profile | Container port | Host port (default) |
|---|---|---|---|
| `gateway` | always | 8000 | 8000 |
| `postgres` | always | 5432 | 5432 |
| `redis` | always | 6379 | 6399 |
| `engine-migrate` | `ops` | none | none |

The workbench runs on the host (dev server) or in a separate deployment,
not in this compose.

The gateway also serves the A2A and MCP protocols, just as the banyanos
gateway does. `a2a_protocol_plugin` and `mcp_protocol_plugin` are installed
from `requirements-silvaengine.txt`; their routes are registered by
`addons/a2a_protocol_plugin.yaml` and `addons/mcp_protocol_plugin.yaml`.
The A2A plugin sends tasks to OMP by default (`A2A_AI_AGENT_TYPE=omp` in
`.env`); set `OMP_API_URL` and `OMP_SECRET_KEY` there.

The OMP agent itself runs as a sidecar service under the `omp` compose
profile (`docker compose --profile omp up -d`). The sidecar image is built
from `docker-a2a-gateway/pi/` with `AGENT_DIALECT=omp`; the gateway reaches
it at `http://omp:3310`. `OMP_SECRET_KEY` is shared between the gateway and
the sidecar (the sidecar authenticates requests with it as `X-Secret-Key`).

The gateway image installs the SilvaEngine framework packages over SSH from
the private `ideabosque` GitHub org (see "Private repositories" below) and the
third-party dependencies from PyPI. The two modules are mounted read-only into
the container under `/app/modules` and listed on `PYTHONPATH`. The two module
files under `addons/` register the routes.

## Order of use

Requirements: Docker with Compose v2, Python 3 (for `scripts/generate_env.py`),
a deploy key for `ideabosque` (see below), and `make` (every target below is a
plain command when `make` is not available; run them from this folder).

1. **Drop a deploy key.** Without it the image build fails at COPY
   `secrets/silvaengine_deploy_key` (see "Private repositories").
2. **Generate the local files.** Creates `.env` (four random secrets and the
   ports) and `env/settings.local.json` (the gateway settings, written from the
   same values). Neither is committed.

   ```bash
   make init            # python scripts/generate_env.py
   ```

3. **Build the gateway image.**

   ```bash
   make build           # docker compose build
   ```

4. **Start the gateway, PostgreSQL and Redis.**

   ```bash
   make up              # docker compose up -d
   make health          # prints 200 when the gateway answers
   ```

5. **Migrate the engine database.** The engine creates its schema with Alembic;
   run this once after the first start and again after an engine change.

   ```bash
   make migrate-engine  # docker compose --profile ops run --rm engine-migrate
   ```

6. **Create the first platform admin.** The password is read from the
   environment and never appears on a command line.

   ```bash
   ADMIN_EMAIL=admin@example.com ADMIN_DISPLAY_NAME="Platform Admin" \
     WMI_ADMIN_PASSWORD='<12+ characters with an upper-case letter, a digit and a symbol>' \
     make bootstrap-admin
   ```

## Private repositories

The SilvaEngine framework packages live in the private
`ideabosque` GitHub org. The gateway image installs them from
`requirements-silvaengine.txt` over SSH, in this form:

```
git+ssh://git@github.com/ideabosque/<package>.git@main#egg=<package>
```

The Dockerfile `COPY`s `secrets/silvaengine_deploy_key` into the image at
`/root/.ssh/id_ed25519` (mode `600`) and runs `ssh-keyscan github.com >>
/root/.ssh/known_hosts` so `pip install` can clone. The key is never checked
into the repo; `secrets/` is listed in both `.gitignore` and `.dockerignore`
(the deploy key file itself is allowed through the dockerignore so the build
context still contains it).

To create a key and let it build:

```bash
mkdir -p secrets
ssh-keygen -t ed25519 -N '' -f secrets/silvaengine_deploy_key -C 'silvaengine-deploy'
# add secrets/silvaengine_deploy_key.pub to the ideabosque GitHub org with
# read access to every repository requirements-silvaengine.txt names
```

The build fails with a clear error when `secrets/silvaengine_deploy_key` is
missing: the COPY step cannot find the source. The image build also needs
network access to `github.com`.

## Addresses from the host

| Service | Address | Notes |
|---|---|---|
| Gateway | `http://localhost:8000` | `GET /health` is public. Identity route: `POST /{endpoint_id}/identity_graphql`; engine route: `POST /{endpoint_id}/website_management_graphql`. Both take the tenant's id in the `Part-Id` header. |
| PostgreSQL | `localhost:5432` | Role `wme` (password from `.env`); databases `wme` (engine) and `wmi` (identity module) |
| Redis | `localhost:6399` | Password from `.env`; append-only persistence in the `redis-data` volume |

Change a host port in `.env` (`GATEWAY_HOST_PORT`, `POSTGRES_HOST_PORT`,
`REDIS_HOST_PORT`) and recreate the containers.

## Workspace

Both website management projects sit under one workspace folder, exposed as
`WM_SRC` (a single SRC variable) and reachable as
`${WORKSPACE}/website_management_engine` and
`${WORKSPACE}/website_management_identity_engine`. The default is
`../www/projects`, matching the banyanos workspace layout. Override either
variable in `.env` to move the workspace.

## Settings and secrets

`scripts/gateway_app.py` is the application the gateway process runs. It loads
`env/settings.local.json` (named by `SETTING_JSON_FILE`), overlays it on the
gateway's own settings, registers the identity module's authorizer bridge in
the gateway's `_AUTH_BRIDGES` under `identity`, and returns the application
from `create_app`. The gateway gives the same settings dictionary to every
module's `Config.initialize` and to the bridge.

Each module file under `addons/` sets `config_overrides.database_url` to
`{setting:wme_database_url}` or `{setting:wmi_database_url}`, so each module
receives only its own database address. `env/settings.example.json` shows the
shape of the settings file; the real file is generated.

The three secrets live only in the two generated files: the PostgreSQL
password, the Redis password and the signing key (`JWT_SECRET`, at least 32
bytes). `scripts/generate_env.py` prints none of them. After editing
`.env`, run `make init FORCE=1`: the secrets already in `.env` are kept
(PostgreSQL keeps the first password in its data directory) and the settings
file is rewritten.

The generator also fills `WMI_GATEWAY_HOST_PORT` with `3199` and prints a
warning when it does. The identity module's local harness listens on that
port when started against this stack; set the variable explicitly to silence
the warning.

To rotate a secret, stop the stack (`make down`), remove the volumes
(`make clean`), edit or regenerate `.env` and start again.

## Checks

- `logs/gateway.log` (mounted from `./logs`) must hold
  `Module 'website_management_engine': Config initialized` and
  `Module 'website_management_identity_engine': Config initialized`, and no
  `Config.initialize() failed` line. A healthy gateway does not prove a module
  started: the gateway logs a failed module as a warning and continues.
- The identity module creates its eleven tables and seeds the platform role at
  every start (`initialize_tables: true`); the engine's tables come from step 5.
- The framework packages are in site-packages, not on `PYTHONPATH`:

  ```
  docker run --rm website-management-gateway:local \
      python -c "import silvaengine_gateway, silvaengine_utility, \
      silvaengine_connections, silvaengine_definitions, silvaengine_base, \
      silvaengine_daemon; print('ok')"
  ```

  prints `ok`. The image's `PYTHONPATH` is empty; docker-compose.yml adds
  `/app/modules` at runtime so the two mounted module folders resolve by
  package name.

## Tests against these containers

The identity module's tests read three variables; with the values from `.env`
they run against this stack (the database is emptied by the tests):

```bash
WMI_DATABASE_URL=postgresql://wme:<POSTGRES_PASSWORD>@127.0.0.1:5432/wmi
WMI_JWT_SECRET=<JWT_SECRET> WMI_REDIS_URL=redis://:<REDIS_PASSWORD>@127.0.0.1:6399/0
python -m pytest website_management_identity_engine/tests -q      # from the identity folder
```

The engine's PostgreSQL tests take `TEST_DATABASE_URL` after the migration ran.

## Folders

| Path | Purpose |
|---|---|
| `addons/` | The two module files (see `addons/README.md`) |
| `env/` | `settings.example.json`; `settings.local.json` is generated |
| `postgres/init/` | Creates the databases `wme` and `wmi` on first start |
| `scripts/` | `generate_env.py`, `gateway_app.py`, `json_settings.py`, `merge_addon_routes.py` |
| `secrets/` | The deploy key for the private framework repositories (gitignored) |
| `logs/` | Supervisor and gateway logs |
