"""
This file was generated with assistance from Qwen AI.

Related project: https://github.com/snoack/viewpie
SPDX-License-Identifier: Apache-2.0
"""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.config_entries import ConfigEntry
from homeassistant.data_entry_flow import FlowResult

# Imported via the package ``__init__`` so that patching the module-level
# attribute ``custom_components.viewpie.WallVisionApiClient`` takes effect for
# the config flow as well (single lookup point for the whole integration).
from . import WallVisionApiClient
from .const import (
    CONF_API_KEY,
    CONF_RESTART_TOKEN,
    CONF_HOST,
    CONF_PORT,
    DEFAULT_PORT,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_HOST): str,
        vol.Optional(CONF_PORT, default=DEFAULT_PORT): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=65535)
        ),
        vol.Optional(CONF_API_KEY, default=""): str,
        vol.Optional(CONF_RESTART_TOKEN, default=""): str,
    }
)


async def validate_input(
    host: str, port: int, api_key: str | None
) -> dict[str, Any]:
    """Validate the user input by connecting to the device.

    The client is looked up through the module attribute at call time so
    that tests (and other integrations) can patch
    ``custom_components.viewpie.WallVisionApiClient`` and have the config
    flow use the patched class as well.

    Raises :class:`WallVisionConnectionError` when the device is unreachable.
    """
    # Resolve through the package attribute at call time so patches apply.
    import custom_components.viewpie as vp

    client = vp.WallVisionApiClient(host, port, api_key or None)
    await client.async_init()
    try:
        status = await client.get_status()
        return status if isinstance(status, dict) else {}
    finally:
        await client.async_close()


class WallVisionConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for WallVision."""

    VERSION = 2

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the initial step: host / port / API key."""
        errors: dict[str, str] = {}

        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            port = user_input.get(CONF_PORT, DEFAULT_PORT)
            api_key = (user_input.get(CONF_API_KEY) or "").strip() or None
            restart_token = (user_input.get(CONF_RESTART_TOKEN) or "").strip()
            auth_token = restart_token or api_key

            # Enforce uniqueness per host:port.
            await self.async_set_unique_id(f"{host}:{port}")
            self._abort_if_unique_id_configured()

            try:
                if not auth_token:
                    errors["base"] = "missing_api_token"
                else:
                    await validate_input(host, port, auth_token)
            except Exception:  # noqa: BLE001 - map any failure to UI error
                _LOGGER.exception(
                    "Could not connect to WallVision at %s:%s", host, port
                )
                errors["base"] = "cannot_connect"
            else:
                if auth_token:
                    return self.async_create_entry(
                        title=f"WallVision ({host})",
                        data={
                            CONF_HOST: host,
                            CONF_PORT: port,
                            # The API and restart endpoints share the same service token.
                            CONF_API_KEY: auth_token,
                            CONF_RESTART_TOKEN: auth_token,
                        },
                    )

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_DATA_SCHEMA,
            errors=errors,
        )

    
    @staticmethod
    def async_get_options_flow(config_entry: ConfigEntry):
        return WallVisionOptionsFlow()


class WallVisionOptionsFlow(config_entries.OptionsFlow):
    """Configure the shared service token used by all API requests and restart."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)
        current = self.config_entry.options.get(
            CONF_RESTART_TOKEN,
            self.config_entry.data.get(CONF_RESTART_TOKEN, ""),
        )
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema({
                vol.Optional(CONF_RESTART_TOKEN, default=current): str,
            }),
        )



# Legacy Python names retained for integrations that import these classes.
ViewpieConfigFlow = WallVisionConfigFlow
ViewpieOptionsFlow = WallVisionOptionsFlow
