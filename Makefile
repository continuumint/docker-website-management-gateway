# Website Management gateway
#
# Export the admin credentials in the shell before running bootstrap-admin.

.PHONY: init build up down logs ps health migrate-engine bootstrap-admin clean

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
	docker compose --profile omp down

# Follow the container logs (the gateway's own log is logs/gateway.log)
logs:
	docker compose logs -f

# Container status
ps:
	docker compose ps

# Print the HTTP status of the gateway's /health (200 when it is up)
health:
	docker compose exec -T gateway curl -fsS -o /dev/null -w '%{http_code}\n' http://localhost:8000/health

# Run the engine's Alembic migrations to head against the engine database
migrate-engine:
	docker compose --profile ops run --rm engine-migrate

# Create the first platform admin. The password comes from WMI_ADMIN_PASSWORD in
# the environment and reaches the container without appearing on a command line.
bootstrap-admin:
	@test -n "$$ADMIN_EMAIL" || { echo "set ADMIN_EMAIL in the environment"; exit 1; }
	@test -n "$$ADMIN_DISPLAY_NAME" || { echo "set ADMIN_DISPLAY_NAME in the environment"; exit 1; }
	@test -n "$$WMI_ADMIN_PASSWORD" || { echo "set WMI_ADMIN_PASSWORD in the environment"; exit 1; }
	@docker compose exec -e WMI_ADMIN_PASSWORD gateway \
		python /app/identity/scripts/bootstrap_platform_admin.py \
		--email "$$ADMIN_EMAIL" --display-name "$$ADMIN_DISPLAY_NAME"

# Stop everything, including the optional services, and drop the volumes
clean:
	docker compose --profile ops --profile omp down -v
