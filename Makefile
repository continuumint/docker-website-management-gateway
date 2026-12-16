# Website Management gateway
#
# make does NOT read .env: export the variables a target needs (GATEWAY_HOST_PORT,
# ADMIN_EMAIL, ADMIN_DISPLAY_NAME, WMI_ADMIN_PASSWORD) in the environment when
# they differ from the defaults below.
GATEWAY_HOST_PORT ?= 8000
ADMIN_EMAIL ?=
ADMIN_DISPLAY_NAME ?=

.PHONY: init build up down logs ps health migrate-engine bootstrap-admin \
        workbench-up clean

# Write .env and env/settings.local.json from .env.example with random secrets.
# FORCE=1 rewrites an existing .env, keeping the secrets it already holds.
init:
	python scripts/generate_env.py $(if $(FORCE),--force)

# Build the gateway image
build:
	docker compose build

# Start the gateway, PostgreSQL and Redis in the background
up:
	docker compose up -d

# Stop and remove the containers (the volumes stay)
down:
	docker compose down

# Follow the container logs (the gateway's own log is logs/gateway.log)
logs:
	docker compose logs -f

# Container status
ps:
	docker compose ps

# Print the HTTP status of the gateway's /health (200 when it is up)
health:
	curl -s -o /dev/null -w '%{http_code}\n' http://localhost:$(GATEWAY_HOST_PORT)/health

# Run the engine's Alembic migrations to head against the engine database
migrate-engine:
	docker compose --profile ops run --rm engine-migrate

# Create the first platform admin. The password comes from WMI_ADMIN_PASSWORD in
# the environment and reaches the container without appearing on a command line.
bootstrap-admin:
	@test -n "$(ADMIN_EMAIL)" || { echo "set ADMIN_EMAIL in the environment"; exit 1; }
	@test -n "$(ADMIN_DISPLAY_NAME)" || { echo "set ADMIN_DISPLAY_NAME in the environment"; exit 1; }
	@test -n "$(WMI_ADMIN_PASSWORD)" || { echo "set WMI_ADMIN_PASSWORD in the environment"; exit 1; }
	@docker compose exec -e WMI_ADMIN_PASSWORD gateway \
		python /app/identity/scripts/bootstrap_platform_admin.py \
		--email "$(ADMIN_EMAIL)" --display-name "$(ADMIN_DISPLAY_NAME)"

# Build and start the workbench on port 3000 (compose profile workbench)
workbench-up:
	docker compose --profile workbench up -d --build workbench

# Stop everything, including the optional services, and drop the volumes
clean:
	docker compose --profile ops --profile workbench down -v
	docker image prune -f
