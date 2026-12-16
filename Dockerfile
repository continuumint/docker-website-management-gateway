# =============================================================================
# Website Management gateway — image
# =============================================================================
# A slim Python 3.12 image that runs the SilvaEngine gateway under supervisor
# with the engine and the identity module as its two modules. The framework
# packages are pip-installed from a private repo over SSH (see "Private
# repositories" below); the two modules are mounted at runtime.
#
# The gateway settings come from the JSON file scripts/gateway_app.py loads
# (SETTING_JSON_FILE), not from environment variables alone.
# =============================================================================

FROM python:3.12-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# ── System deps ─────────────────────────────────────────────────────────────
RUN apt-get update && apt-get install -y --no-install-recommends \
    supervisor \
    curl \
    git \
    openssh-client \
    && rm -rf /var/lib/apt/lists/*

# ── Private repositories ─────────────────────────────────────────────────────
# Drop a deploy key with read access to the ideabosque org into
# ./secrets/silvaengine_deploy_key before building (see README). The COPY
# below fails when the key is absent, surfacing the missing file as a clear
# build error. ssh-keyscan trusts github.com so pip can clone over SSH.
COPY secrets/silvaengine_deploy_key /root/.ssh/id_ed25519
RUN chmod 600 /root/.ssh/id_ed25519 && \
    ssh-keyscan github.com >> /root/.ssh/known_hosts

# ── Python dependencies ─────────────────────────────────────────────────────
# requirements.txt: third-party PyPI deps (this stack, no framework).
# requirements-silvaengine.txt: framework packages installed --no-deps
# (their metadata declares packages unavailable on PyPI).
COPY requirements.txt requirements-silvaengine.txt ./
RUN pip install --no-cache-dir -r requirements.txt
RUN pip install --no-cache-dir --no-deps -r requirements-silvaengine.txt

# ── Deployment-owned app factory and route merge ─────────────────────────────
COPY scripts/__init__.py scripts/json_settings.py scripts/gateway_app.py scripts/merge_addon_routes.py /app/scripts/
COPY routes.yaml /app/routes.yaml

# ── Supervisor ───────────────────────────────────────────────────────────────
RUN mkdir -p /var/log/supervisor
COPY supervisord.conf /etc/supervisor/conf.d/supervisord.conf

# ── Non-root user for the gateway process (supervisord runs as root) ─────────
RUN useradd -m -u 1000 gateway && \
    mkdir -p /app/data && \
    chown -R gateway:gateway /app

EXPOSE 8000

# Default route manifest is the loader baked above; docker-compose.yml mounts
# the host copy over it.
ENV GATEWAY_ROUTES_CONFIG_PATH=/app/routes.yaml

# Entrypoint runs the addon merge step, then execs supervisord.
COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN chmod +x /usr/local/bin/docker-entrypoint.sh

CMD ["/usr/local/bin/docker-entrypoint.sh"]
