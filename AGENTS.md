# AGENTS.md: `docker-website-management-gateway`

Rules for people and coding agents changing this project. [CODING_STANDARDS.md](CODING_STANDARDS.md) is the shared baseline; this file adds what is specific to the gateway.

| Read | For |
|---|---|
| [README](README.md) | Setup, operation and troubleshooting |
| [Development plan](docs/DEVELOPMENT_PLAN.md) | Design, configuration to watch and open work |
| [Route guide](addons/README.md) | Every route and how to add one |
| [Platform plan](https://github.com/continuumint/website_management_platform/blob/main/docs/DEVELOPMENT_PLAN.md) | Cross-project status and launch gates |

## What this project is

A deployment wrapper: one gateway image and a Compose stack with PostgreSQL and Redis. The image installs the SilvaEngine gateway and its A2A and MCP plugins. The Engine and Identity packages are mounted from the sibling folders at run time.

**No business logic belongs here.** Change module behavior in the project that owns it, and plugin behavior in the plugin's own repository.

## Layout

```text
docker-website-management-gateway/
  docker-compose.yml              services, profiles, mounts and volumes
  Dockerfile                      gateway image
  docker-entrypoint.sh            merges the addon manifests, then starts supervisord
  supervisord.conf                runs uvicorn as the unprivileged gateway user
  routes.yaml                     includes the merged manifest
  addons/                         one manifest per module
  scripts/
    generate_env.py               writes .env and env/settings.local.json
    gateway_app.py                app factory; registers the identity bridge
    json_settings.py              settings loader
    merge_addon_routes.py         merges addons/ at container start
    e2e_browser.html              browser page for end-to-end checks
  postgres/init/                  creates the second database on first start
  env/settings.example.json       shape of the generated settings
  secrets/                        deploy key; ignored by Git
  requirements.txt                public packages
  requirements-silvaengine.txt    private packages
```

| Profile | Adds |
|---|---|
| Default | `gateway`, `postgres`, `redis` |
| `ops` | `engine-migrate`, a one-time job |
| `omp` | `omp`, the optional agent service |

## Rules you must not break

1. **Keep the identity bridge on both GraphQL routes.** Never let them fall back to a check that validates only a token's signature: it would accept signed-out sessions.
2. **Never commit secrets.** `.env`, `env/*.local.json` and `secrets/` are ignored by Git. `.env.example` is the only tracked environment file, and it holds no credentials.
3. **Generate settings with the script.** `.env` and `env/settings.local.json` must agree, so do not edit the second one by hand.
4. **Keep existing secrets when regenerating.** PostgreSQL stores its password on first start; a new one locks the gateway out.
5. **Keep the default stack independent of OMP.** The gateway must start and serve both modules with no optional profile.
6. **Run Engine migrations through `engine-migrate`.** The gateway's startup does not migrate the Engine's database, and it should not start to.
7. **Browsers do not call the gateway.** The Workbench calls it from its server. Do not loosen cross-origin rules to work around that.
8. **Leave the entrypoint in place.** A `command:` override on the gateway service skips the manifest merge and starts it with no modules.
9. **Run the gateway process as `gateway`, not root.** Only `supervisord` runs as root.

## Known gaps

The code does not meet these goals yet. Do not describe them as done, and do not make them worse.

- Both modules connect as a PostgreSQL superuser, which bypasses row security.
- The private packages install from `main` instead of a pinned commit.
- `/health` does not report a module that failed to start.

The [plan](docs/DEVELOPMENT_PLAN.md#7-open-work) says what closes each one.

## Check a change

There is no test target. After a change:

1. Run `docker compose config --quiet`.
2. Start the stack and confirm that `docker compose ps` shows every service healthy.
3. Find `Config initialized` for all four modules in `logs/gateway.log`.
4. Sign in through the Workbench, open a screen, sign out and confirm that the session no longer works.

If you add a scripted check, make it assert a result. A check that passes because it tested nothing is worse than none.

`make clean` deletes every volume, including both databases. Do not run it on a stack whose data matters.

## When you change something

| Change | Also update |
|---|---|
| An environment variable | `.env.example`, and the README if operators set it |
| A profile or service | The tables in the README, the plan and this file |
| A route or manifest | The [route guide](addons/README.md) |
| A setting's shape | `generate_env.py` and `env/settings.example.json` |
| Anything that affects first start | Repeat [First start](README.md#first-start) on a clean clone |

- Give long-running services a restart policy and a health check.
- Use named volumes for data that must survive `docker compose down`.
- Keep the Workbench's variable names: `WMS_IDENTITY_URL`, `WMS_ENGINE_URL` and `WMS_SESSION_KEY`.
- Stage files by name; never use `git add -A`.
