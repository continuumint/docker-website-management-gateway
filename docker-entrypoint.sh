#!/bin/sh
# Runs once at container start, before supervisord and the gateway: merges the
# module files under ./addons/ into the single file that routes.yaml includes
# (see scripts/merge_addon_routes.py). A `command:` override in docker-compose
# would bypass this script and leave the gateway without modules.
set -e

/usr/local/bin/python /app/scripts/merge_addon_routes.py

exec /usr/bin/supervisord -c /etc/supervisor/conf.d/supervisord.conf
