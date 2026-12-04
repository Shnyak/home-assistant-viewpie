"""
This file was generated with assistance from Qwen AI.

Related project: https://github.com/snoack/viewpie
SPDX-License-Identifier: Apache-2.0
"""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.number import NumberEntity, NumberMode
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
    """Set up viewpie number entities."""
    coordinator: WallVisionCoordinator = hass.data[DOMAIN][entry.entry_id].coordinator
    async_add_entities(
        [
            WallVisionSpacingNumber(coordinator),
            WallVisionHardwareDecoderLimitNumber(coordinator),
            WallVisionFullscreenTimeoutNumber(coordinator),
        ]
    )


class WallVisionNumberBase(WallVisionEntity, NumberEntity):
    """Common behaviour for setting-backed number entities."""

    _setting_key: str
    _min_value: float
    _max_value: float
    _step_value: float
    _default_value: float

    def __init__(self, coordinator: WallVisionCoordinator) -> None:
        """Initialize the number entity."""
        super().__init__(coordinator)
        self._attr_unique_id = (
            f"{coordinator.entry.entry_id}_{self._setting_key}"
        )
        self._attr_native_min_value = self._min_value
        self._attr_native_max_value = self._max_value
        self._attr_native_step = self._step_value
        self._attr_mode = NumberMode.SLIDER

    @property
    def native_value(self) -> float:
        """Current value from the device status/settings."""
        value = self.status.get(self._setting_key, self._default_value)
        try:
            return float(value)
        except (TypeError, ValueError):
            return self._default_value

    async def async_set_native_value(self, value: float) -> None:
        """Push the new value to the device settings."""
        try:
            await self.coordinator.async_update_settings(
                **{self._setting_key: int(value)}
            )
        except WallVisionConnectionError as err:
            raise HomeAssistantError(
                f"Failed to update {self._setting_key}: {err}"
            ) from err


class WallVisionSpacingNumber(WallVisionNumberBase):
    """Spacing (divider thickness) between camera tiles, in pixels."""

    _attr_name = "Зазор между камерами"
    _attr_icon = "mdi:grid"
    _attr_native_unit_of_measurement = "px"
    _setting_key = "spacing"
    _min_value = 0
    _max_value = 20
    _step_value = 1
    _default_value = 1


class WallVisionRotationIntervalNumber(WallVisionNumberBase):
    """Automatic camera rotation interval, in seconds."""

    _attr_name = "Rotation interval"
    _attr_icon = "mdi:rotate-3d-variant"
    _attr_native_unit_of_measurement = "s"
    _setting_key = "rotation_interval"
    _min_value = 5
    _max_value = 3600
    _step_value = 5
    _default_value = 20


class WallVisionFullscreenTimeoutNumber(WallVisionNumberBase):
    """Auto-return timeout of fullscreen mode, in seconds."""

    _attr_name = "Время показа на весь экран"
    _attr_icon = "mdi:timer-sand"
    _attr_native_unit_of_measurement = "s"
    _setting_key = "fullscreen_timeout"
    _min_value = 10
    _max_value = 3600
    _step_value = 10
    _default_value = 600


class WallVisionHardwareDecoderLimitNumber(WallVisionNumberBase):
    """Maximum number of simultaneous hardware-decoded camera streams."""

    _attr_name = "Лимит аппаратных декодеров"
    _attr_icon = "mdi:chip"
    _attr_native_unit_of_measurement = "камер"
    _setting_key = "hardware_decoder_limit"
    _min_value = 0
    _max_value = 16
    _step_value = 1
    _default_value = 6


# Legacy Python names retained for integrations that import these classes.
ViewpieNumberBase = WallVisionNumberBase
ViewpieSpacingNumber = WallVisionSpacingNumber
ViewpieRotationIntervalNumber = WallVisionRotationIntervalNumber
ViewpieFullscreenTimeoutNumber = WallVisionFullscreenTimeoutNumber
ViewpieHardwareDecoderLimitNumber = WallVisionHardwareDecoderLimitNumber
