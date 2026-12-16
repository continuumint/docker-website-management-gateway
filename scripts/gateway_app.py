"""Configure SilvaEngine for Website Management.

Register the identity bridge before the gateway resolves the route manifest.
Load the gateway defaults, merge the mounted JSON settings and apply the
gateway's environment overrides last.
"""

import logging
import os
import sys

from .json_settings import load_json_settings

#: The ``auth_bridge`` label the module files under addons/ use, and the
#: middleware the gateway resolves it to.
IDENTITY_BRIDGE = "identity"
IDENTITY_BRIDGE_MIDDLEWARE = (
    "website_management_identity_engine.gateway_bridge:IdentityAuthorizerBridge"
)


def register_identity_bridge() -> None:
    from silvaengine_gateway import app as gateway_app

    gateway_app._AUTH_BRIDGES[IDENTITY_BRIDGE] = {
        "middleware": IDENTITY_BRIDGE_MIDDLEWARE,
    }


def build_setting():
    from silvaengine_gateway import setting_builder as builder

    record = load_json_settings(os.environ["SETTING_JSON_FILE"])
    setting = {
        key: builder._resolve_setting(key, entry or {})
        for key, entry in builder._load_setting_spec().items()
    }
    setting.update(record)
    setting = builder._apply_env_overrides(setting)

    builder.GatewayConfig.initialize(logging.getLogger("silvaengine_gateway"), setting)
    setting["internal_mcp"] = builder._build_internal_mcp_config()
    functs = {}
    for module in builder.load_route_manifest(builder.GatewayConfig):
        if not module.config_class:
            continue
        target = {
            "module_name": module.package,
            "class_name": builder._module_invoker_class_name(module),
        }
        for route in module.routes:
            if route.handler_type == "graphql" and route.dispatch:
                functs[route.path.rstrip("/").rsplit("/", 1)[-1]] = dict(target)
    setting["functs_on_local"] = functs
    return setting


def create_app_from_env():
    from dotenv import load_dotenv
    from silvaengine_gateway.app import create_app

    load_dotenv()
    logging.basicConfig(
        stream=sys.stdout,
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )
    register_identity_bridge()
    return create_app(build_setting())
