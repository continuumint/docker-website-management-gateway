#!/usr/bin/env python3
"""Create .env and env/settings.local.json for this deployment.

.env is rendered from .env.example. The four secrets (POSTGRES_PASSWORD,
REDIS_PASSWORD, JWT_SECRET and WMS_SESSION_KEY) get random values; every other
variable keeps its template value. env/settings.local.json, the file the
gateway reads, is then written from the values in .env, so the two files
cannot disagree. Both files are ignored by git.

An existing .env is refused without --force. With --force the secrets already
in .env are kept and only blank ones get a fresh value: PostgreSQL stores
POSTGRES_PASSWORD in its data directory on first start, so a new password
would lock the gateway out. No secret is printed.

Usage:
    python scripts/generate_env.py
    python scripts/generate_env.py --force
"""
from __future__ import annotations

import argparse
import base64
import json
import re
import secrets
import sys
from pathlib import Path
from urllib.parse import quote_plus

ROOT = Path(__file__).resolve().parents[1]
ENV_PATH = ROOT / ".env"
TEMPLATE_PATH = ROOT / ".env.example"
SETTINGS_PATH = ROOT / "env" / "settings.local.json"

# Service names of docker-compose.yml: the gateway reaches both databases and
# Redis through them, and the generated settings file names those addresses.
POSTGRES_HOST = "postgres"
REDIS_HOST = "redis"
POSTGRES_PORT = 5432
REDIS_PORT = 6379
DEFAULT_POSTGRES_USER = "wme"
ENGINE_DATABASE = "wme"
IDENTITY_DATABASE = "wmi"

# 32 random bytes as hex: long enough for the signing key (at least 32 bytes),
# and hex never needs escaping inside a URL. The workbench seals its session
# cookie with the base64 form (plan section 11.2).
GENERATED = {
    "POSTGRES_PASSWORD": lambda: secrets.token_hex(32),
    "REDIS_PASSWORD": lambda: secrets.token_hex(32),
    "JWT_SECRET": lambda: secrets.token_hex(32),
    "WMS_SESSION_KEY": lambda: base64.b64encode(secrets.token_bytes(32)).decode(),
}

#: The identity project's local harness port. The dev server default is 3199;
#: the generator warns when it fills that default so the host knows the value
#: is a guess the identity module will read it.
WMI_GATEWAY_HOST_PORT_DEFAULT = "3199"
WMI_GATEWAY_HOST_PORT_WARNING = (
    "WARNING: using default WMI_GATEWAY_HOST_PORT=3199. "
    "Set WMI_GATEWAY_HOST_PORT in .env to change."
)

JWT_CONFIG = {
    "algorithm": "HS256",
    "access_token_ttl_minutes": 60,
    "issuer": "website-management",
    "audience": "website-management-graphql",
}

VAR_LINE_RE = re.compile(r"^([A-Z][A-Z0-9_]*)=(.*)$")
COMMENTED_VAR_LINE_RE = re.compile(r"^#\s*([A-Z][A-Z0-9_]*)=(.*)$")


def parse_env(text: str) -> dict[str, str]:
    """Parse VAR=value lines; comments and blank lines are skipped."""
    values: dict[str, str] = {}
    for line in text.splitlines():
        match = VAR_LINE_RE.match(line)
        if match:
            values[match.group(1)] = match.group(2)
    return values


def render_env(template: str, existing: dict[str, str]) -> tuple[str, int]:
    """Render .env from the template, keeping every value already set in .env."""
    fresh = 0
    values: dict[str, str] = {}
    for var in GENERATED:
        kept = existing.get(var, "").strip()
        if kept:
            values[var] = kept
        else:
            values[var] = GENERATED[var]()
            fresh += 1

    # Non-secret default that is filled in when the user did not set it.
    # A warning is printed when the default is used so the host knows the
    # value was a guess, not a deliberate choice.
    default_port_warn = False
    wmi_port = existing.get("WMI_GATEWAY_HOST_PORT", "").strip()
    if wmi_port:
        wmi_port_value = wmi_port
    else:
        wmi_port_value = WMI_GATEWAY_HOST_PORT_DEFAULT
        default_port_warn = True

    lines: list[str] = []
    seen: set[str] = set()
    for line in template.splitlines():
        match = VAR_LINE_RE.match(line)
        commented = COMMENTED_VAR_LINE_RE.match(line)
        if match:
            var = match.group(1)
            seen.add(var)
            if var == "WMI_GATEWAY_HOST_PORT":
                lines.append(f"{var}={wmi_port_value}")
            else:
                value = values.get(var) or existing.get(var, "") or match.group(2)
                lines.append(f"{var}={value}")
        elif commented and commented.group(1) in GENERATED:
            # A secret is commented out in the template so a hand copy cannot
            # run with it blank; the generated file carries it uncommented.
            var = commented.group(1)
            seen.add(var)
            lines.append(f"{var}={values[var]}")
        else:
            lines.append(line)

    # Ensure the port line exists in the rendered file even if the template
    # omitted it (the template ships it uncommented, but this keeps the
    # generator robust to template edits).
    if "WMI_GATEWAY_HOST_PORT" not in seen:
        lines.append(f"WMI_GATEWAY_HOST_PORT={wmi_port_value}")

    kept_extra = [var for var in existing if var not in seen]
    if kept_extra:
        lines.append("# Variables kept from the earlier .env")
        lines.extend(f"{var}={existing[var]}" for var in kept_extra)
    lines.append("")
    return "\n".join(lines), fresh, default_port_warn


def build_settings(env: dict[str, str]) -> dict:
    """The gateway setting the mounted JSON holds (see env/settings.example.json)."""
    user = env.get("POSTGRES_USER", "").strip() or DEFAULT_POSTGRES_USER
    password = quote_plus(env["POSTGRES_PASSWORD"], safe="")
    redis_password = env["REDIS_PASSWORD"]
    # The identity module's postgres_connection_settings rejects the explicit
    # "+psycopg2" scheme; SQLAlchemy 2.0 with psycopg2-binary installed uses
    # psycopg2 by default for "postgresql://".
    base = f"postgresql://{user}:{password}@{POSTGRES_HOST}:{POSTGRES_PORT}"
    return {
        "db_backend": "postgresql",
        "wme_database_url": f"{base}/{ENGINE_DATABASE}",
        "wmi_database_url": f"{base}/{IDENTITY_DATABASE}",
        "jwt_secret": env["JWT_SECRET"],
        "jwt_config": dict(JWT_CONFIG),
        # The A2A protocol plugin reads this key (with or without the A2A_
        # prefix) from the setting dict. Default to "omp" when the operator
        # left the .env line blank, matching the docker-banyanos-gateway choice.
        "a2a_ai_agent_type": (env.get("A2A_AI_AGENT_TYPE", "").strip() or "omp"),
        "redis": {
            "host": REDIS_HOST,
            "port": REDIS_PORT,
            "db": 0,
            "password": redis_password,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Create .env and env/settings.local.json")
    parser.add_argument(
        "--force",
        action="store_true",
        help="rewrite an existing .env, keeping the secrets it already holds",
    )
    args = parser.parse_args()

    if not TEMPLATE_PATH.exists():
        print(f"ERROR: {TEMPLATE_PATH} not found", file=sys.stderr)
        return 1
    if ENV_PATH.exists() and not args.force:
        print(
            f"ERROR: {ENV_PATH} already exists. Pass --force to rewrite it; "
            "the secrets it holds are kept.",
            file=sys.stderr,
        )
        return 1

    existing = parse_env(ENV_PATH.read_text(encoding="utf-8")) if ENV_PATH.exists() else {}
    rendered, fresh, port_warn = render_env(TEMPLATE_PATH.read_text(encoding="utf-8"), existing)
    env = parse_env(rendered)
    missing = [var for var in GENERATED if not env.get(var)]
    if missing:
        print(f"ERROR: {', '.join(missing)} is still blank", file=sys.stderr)
        return 1

    ENV_PATH.write_text(rendered, encoding="utf-8", newline="\n")
    SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS_PATH.write_text(
        json.dumps(build_settings(env), indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    if port_warn:
        print(WMI_GATEWAY_HOST_PORT_WARNING)
    print(
        f"wrote {ENV_PATH.name} ({fresh} secret(s) generated, {len(GENERATED) - fresh} kept) "
        f"and {SETTINGS_PATH.relative_to(ROOT).as_posix()}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
