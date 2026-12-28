# Phase 0 pins and restore plan

This file holds the Phase 0 pin record and the restore plan. It
lives in the gateway repository because the gateway owns the
deployment surface.

## Pins (current local stack on 2026-12-28)

| Component | Tag | Image ID | Repo digest (when published) |
|---|---|---|---|
| Gateway | `website-management-gateway:local` | `sha256:c84a0a7608baa50aa989272ff18310d028fd8f4d876a5ba15d80a19feef80cdd` | not published |
| Postgres | `postgres:16` | `sha256:ca0bd484cb98bf4b24eb1010e73fb3fcbd6714d240fbc1a10eea5b7dbecb641d` | `postgres@sha256:ca0bd484cb98bf4b24eb1010e73fb3fcbd6714d240fbc1a10eea5b7dbecb641d` |
| Redis | `redis:7` | `sha256:4fa24486b8bcca8eec45ee0eb166edc674795e53a2b53d1a9ef263eecebaac85` | `redis@sha256:4fa24486b8bcca8eec45ee0eb166edc674795e53a2b53d1a9ef263eecebaac85` |
| Python (gateway base) | `python:3.12-slim` | n/a | `python@sha256:df5f432ededef71dda688441d1e57f631b2427541ac6cce5cf65da41745d3f76` |
| omp | `docker-website-management-gateway-omp:latest` | `sha256:fb6b098b557d21ff09a1da706b28d82ed91195a23541453ddb5320fea6c070f7` | not published |

## Project commits that the pins record

| Repository | Commit |
|---|---|
| `website_management_engine` | `250fea9` |
| `website_management_agent_system` | `31dad87` |
| `website_management_identity_engine` | `5bfeaae` |
| `website_management_workbench` | `19ea63f` |
| `website_management_platform` | `9c8314d` |

## Private packages

The gateway Dockerfile installs private packages over SSH from each
repository's `main` branch. None are pinned by commit. Phase 1 task
T1-01 changes the install to pin by commit and digest.

## Restore targets

| Target | What is restored | Source |
|---|---|---|
| Postgres database | `pg_dump` to a separate empty database | `docs/DEVELOPMENT_PLAN.md` "Restore and offboarding" |
| Identity tables | run `website_management_identity_engine/scripts/purge_expired_records.py` against the restored database | `website_management_identity_engine/scripts/purge_expired_records.py` |
| Engine migrations | `docker compose run --rm ops alembic upgrade head` | `docker-website-management-gateway/docker-compose.yml:130-148` |
| Marketing partition | restore independently of the Engine; reconcile receipt keys | the Marketing repository, not this one |

## Restore test

No automated restore script exists yet. The Phase 1 plan names an
isolated restore test against a disposable database. Phase 0
records the procedure in this file so the run can be reproduced
by hand.

## CI identity

The gateway uses a Docker `secrets:` block that mounts
`./secrets/silvaengine_deploy_key` into the gateway container. The
key is a private SSH deploy key. The Phase 0 record names its
existence; it does not store or print the key.

## Disposable resources

| Resource | When it is created | Who creates it | Who cleans it up |
|---|---|---|---|
| `wme_test` (PostgreSQL) | Disposable certification run | The operator | The operator |
| `wmi` test database | Identity certification run | The operator | The operator |
| Docker stack volumes | `docker compose up` | The operator | `docker compose down -v` |
| Agent simulator | `cargo build --offline --locked` | The build | n/a (binary, not a resource) |

## Known gaps that Phase 1 owns

| Gap | Owner task |
|---|---|
| Image pins move from tags to digests in compose | T1-01 |
| Migration role separate from the runtime role | T1-01 |
| Foreign-token rejection through the deployed gateway | T1-02 |
| Two-tenant isolation under restricted roles | T1-02 |
| Restore script and a measured restore run | Phase 1 |
