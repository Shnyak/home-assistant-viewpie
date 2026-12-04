"""
This file was generated with assistance from Qwen AI.

Related project: https://github.com/snoack/viewpie
SPDX-License-Identifier: Apache-2.0
"""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api_client import WallVisionConnectionError
from .const import DOMAIN
from .coordinator import WallVisionCoordinator
from .entity import WallVisionEntity

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up WallVision switch entities."""
    coordinator: WallVisionCoordinator = hass.data[DOMAIN][entry.entry_id].coordinator
    async_add_entities(
        [
            WallVisionPauseSwitch(coordinator),
            WallVisionPauseOffScreenSwitch(coordinator),
            WallVisionDebugOverlaySwitch(coordinator),
        ]
    )


class WallVisionPauseSwitch(WallVisionEntity, SwitchEntity):
    """Switch the camera wall screen off / on."""

    _attr_name = "Экран"
    _attr_icon = "mdi:pause-circle"

    def __init__(self, coordinator: WallVisionCoordinator) -> None:
        """Initialize the pause switch."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_pause"

    @property
    def is_on(self) -> bool:
        """Return True when the camera wall screen is on."""
        return not bool(self.status.get("paused", False))

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn the camera wall screen on."""
        try:
            await self.coordinator.async_resume()
        except WallVisionConnectionError as err:
            raise HomeAssistantError(f"Failed to resume WallVision: {err}") from err

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn the camera wall screen off."""
        try:
            await self.coordinator.async_pause()
        except WallVisionConnectionError as err:
            raise HomeAssistantError(f"Failed to pause WallVision: {err}") from err
class WallVisionDebugOverlaySwitch(WallVisionEntity, SwitchEntity):
    """Enable or disable the readable diagnostics overlay on the camera wall."""

    _attr_name = "Диагностическая информация"
    _attr_icon = "mdi:monitor-eye"

    def __init__(self, coordinator: WallVisionCoordinator) -> None:
        """Initialize the debug overlay switch."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_debug_overlay"

    @property
    def available(self) -> bool:
        """Expose the switch only when the backend reports this setting."""
        return self.coordinator.last_update_success and "debug_overlay" in (
            self.coordinator.data or {}
        )

    @property
    def is_on(self) -> bool:
        """Return whether the diagnostics overlay is enabled."""
        return bool(self.status.get("debug_overlay", False))

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Enable diagnostics on the native renderer."""
        try:
            await self.coordinator.async_update_settings(debug_overlay=True)
        except WallVisionConnectionError as err:
            raise HomeAssistantError(
                f"Failed to enable WallVision diagnostics: {err}"
            ) from err

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Disable diagnostics on the native renderer."""
        try:
            await self.coordinator.async_update_settings(debug_overlay=False)
        except WallVisionConnectionError as err:
            raise HomeAssistantError(
                f"Failed to disable WallVision diagnostics: {err}"
            ) from err


class WallVisionPauseOffScreenSwitch(WallVisionEntity, SwitchEntity):
    """Switch for auto-pause when the screen is off (settings-backed)."""

    _attr_name = "Авто пауза видео"
    _attr_icon = "mdi:monitor-off"

    def __init__(self, coordinator: WallVisionCoordinator) -> None:
        """Initialize the setting switch."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_pause_off_screen"

    @property
    def available(self) -> bool:
        """Available only while we have data containing the setting."""
        return self.coordinator.last_update_success and "pause_off_screen" in (
            self.coordinator.data or {}
        )

    @property
    def is_on(self) -> bool:
        """Return True when auto-pause is enabled."""
        return bool(self.status.get("pause_off_screen", True))

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Enable auto-pause on screen off."""
        try:
            await self.coordinator.async_update_settings(pause_off_screen=True)
        except WallVisionConnectionError as err:
            raise HomeAssistantError(
                f"Failed to update WallVision settings: {err}"
            ) from err

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Disable auto-pause on screen off."""
        try:
            await self.coordinator.async_update_settings(pause_off_screen=False)
        except WallVisionConnectionError as err:
            raise HomeAssistantError(
                f"Failed to update viewpie settings: {err}"
            ) from err


# Legacy Python names retained for integrations that import these classes.
ViewpiePauseSwitch = WallVisionPauseSwitch
ViewpieDebugOverlaySwitch = WallVisionDebugOverlaySwitch
ViewpiePauseOffScreenSwitch = WallVisionPauseOffScreenSwitch
