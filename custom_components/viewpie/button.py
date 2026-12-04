"""
This file was generated with assistance from Qwen AI.

Related project: https://github.com/snoack/viewpie
SPDX-License-Identifier: Apache-2.0
"""

from __future__ import annotations

import logging

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api_client import WallVisionConnectionError
from .const import CONF_RESTART_TOKEN, DOMAIN
from .coordinator import WallVisionCoordinator
from .entity import WallVisionEntity
from .update_utils import BOOTSTRAP_COMMAND, requires_bootstrap

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up WallVision button entities."""
    coordinator: WallVisionCoordinator = hass.data[DOMAIN][entry.entry_id].coordinator
    async_add_entities(
        [
            WallVisionGridButton(coordinator),
            WallVisionReloadButton(coordinator),
            WallVisionRestartButton(coordinator),
            WallVisionCheckUpdatesButton(coordinator),
            WallVisionInstallUpdateButton(coordinator),
        ]
    )


class WallVisionGridButton(WallVisionEntity, ButtonEntity):
    """Button to return the wall to grid layout."""

    _attr_name = "Return to grid"
    _attr_icon = "mdi:grid"

    def __init__(self, coordinator: WallVisionCoordinator) -> None:
        """Initialize the grid button."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_grid"

    async def async_press(self) -> None:
        """Press the button: switch back to grid view."""
        try:
            await self.coordinator.async_grid()
        except WallVisionConnectionError as err:
            raise HomeAssistantError(f"Failed to return to grid: {err}") from err


class WallVisionReloadButton(WallVisionEntity, ButtonEntity):
    """Button to reload the WallVision configuration on the device."""

    _attr_name = "Reload config"
    _attr_icon = "mdi:reload"

    def __init__(self, coordinator: WallVisionCoordinator) -> None:
        """Initialize the reload button."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_reload"

    async def async_press(self) -> None:
        """Press the button: ask WallVision to reload its config file."""
        try:
            await self.coordinator.async_reload_config()
        except WallVisionConnectionError as err:
            raise HomeAssistantError(
                f"Failed to reload WallVision config: {err}"
            ) from err


class WallVisionRestartButton(WallVisionEntity, ButtonEntity):
    """Safely request a Raspberry Pi reboot through the token-protected API."""

    _attr_name = "Перезагрузить Raspberry Pi"
    _attr_icon = "mdi:restart"

    def __init__(self, coordinator: WallVisionCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_restart_host"

    @property
    def _restart_token(self) -> str:
        return str(
            self.coordinator.entry.options.get(CONF_RESTART_TOKEN)
            or self.coordinator.entry.data.get(CONF_RESTART_TOKEN)
            or ""
        ).strip()

    @property
    def available(self) -> bool:
        return (
            self.coordinator.last_update_success
            and bool(self._restart_token)
            and bool(self.status.get("restart_available", False))
        )

    async def async_press(self) -> None:
        try:
            if not self._restart_token:
                raise HomeAssistantError("Сначала задайте токен перезагрузки в настройках интеграции WallVision")
            await self.coordinator.client.restart_host(self._restart_token)
        except WallVisionConnectionError as err:
            raise HomeAssistantError(f"Не удалось перезагрузить Raspberry Pi: {err}") from err


class WallVisionCheckUpdatesButton(WallVisionEntity, ButtonEntity):
    """Manually check GitHub for a compatible WallVision release."""

    _attr_name = "Проверить обновления WallVision"
    _attr_icon = "mdi:cloud-search"

    def __init__(self, coordinator: WallVisionCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_check_updates"

    async def async_press(self) -> None:
        try:
            await self.coordinator.async_check_update()
        except WallVisionConnectionError as err:
            raise HomeAssistantError(f"Не удалось проверить обновления WallVision: {err}") from err


class WallVisionInstallUpdateButton(WallVisionEntity, ButtonEntity):
    """Install the latest release after an explicit confirmation in the card."""

    _attr_name = "Установить обновление WallVision"
    _attr_icon = "mdi:package-down"

    def __init__(self, coordinator: WallVisionCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_install_update"

    @property
    def _restart_token(self) -> str:
        return str(
            self.coordinator.entry.options.get(CONF_RESTART_TOKEN)
            or self.coordinator.entry.data.get(CONF_RESTART_TOKEN)
            or ""
        ).strip()

    @property
    def available(self) -> bool:
        update_status = self.status.get("update_status") or {}
        installing = update_status.get("status") in ("starting", "running")
        return (
            self.coordinator.last_update_success
            and not installing
            and bool(self._restart_token)
            and bool(self.status.get("can_install", False))
            and not requires_bootstrap(self.status.get("installed_version") or self.status.get("software_version"))
        )

    async def async_press(self) -> None:
        try:
            update_status = self.status.get("update_status") or {}
            if update_status.get("status") in ("starting", "running"):
                raise HomeAssistantError("Идёт установка обновления WallVision")
            if not self._restart_token:
                raise HomeAssistantError("Сначала укажите токен WallVision в настройках интеграции")
            installed_version = self.status.get("installed_version") or self.status.get("software_version")
            if requires_bootstrap(installed_version):
                raise HomeAssistantError(
                    "Для первого перехода со старого установщика запустите на Raspberry Pi по SSH: "
                    + BOOTSTRAP_COMMAND
                )
            await self.coordinator.async_install_update(self._restart_token)
        except WallVisionConnectionError as err:
            raise HomeAssistantError(f"Не удалось запустить обновление WallVision: {err}") from err


# Legacy Python names retained for integrations that import these classes.
ViewpieGridButton = WallVisionGridButton
ViewpieReloadButton = WallVisionReloadButton
ViewpieRestartButton = WallVisionRestartButton
ViewpieCheckUpdatesButton = WallVisionCheckUpdatesButton
ViewpieInstallUpdateButton = WallVisionInstallUpdateButton
