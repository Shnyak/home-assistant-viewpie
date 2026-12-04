"""
This file was generated with assistance from Qwen AI.

Related project: https://github.com/snoack/viewpie
SPDX-License-Identifier: Apache-2.0
"""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.select import SelectEntity
from homeassistant.helpers.restore_state import ExtraStoredData, RestoreEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api_client import WallVisionConnectionError
from .const import DOMAIN, OPTION_GRID
from .coordinator import WallVisionCoordinator
from .entity import WallVisionEntity

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up viewpie select entities."""
    coordinator: WallVisionCoordinator = hass.data[DOMAIN][entry.entry_id].coordinator
    async_add_entities(
        [
            WallVisionPanelSelect(coordinator),
            WallVisionFullscreenSelect(coordinator),
            WallVisionStartupPanelSelect(coordinator),
            WallVisionScreenBootModeSelect(coordinator),
        ]
    )


class _LastOption(ExtraStoredData):
    """Serializable extra restore-state data for select entities."""

    def __init__(self, option: str | None) -> None:
        """Initialize."""
        self.option = option

    def as_dict(self) -> dict[str, Any]:
        """Return a dict representation of this extra data."""
        return {"option": self.option}

    @classmethod
    def from_dict(cls, serialized: dict[str, Any]) -> "_LastOption":
        """Restore from a serialized dict."""
        return cls(serialized.get("option"))


class WallVisionSelectBase(WallVisionEntity, RestoreEntity, SelectEntity):
    """Common logic for viewpie select entities.

    ``options`` is a *cached property* in Home Assistant's select component,
    so it must be recomputed explicitly whenever new coordinator data arrives
    (e.g. panels or cameras were added/removed on the device). The last
    user-selected option is remembered via ``RestoreEntity`` so the select
    keeps a sensible state even while the device is temporarily unavailable.
    """

    def __init__(self, coordinator: WallVisionCoordinator) -> None:
        """Initialize the base select entity."""
        super().__init__(coordinator)
        self._base_unique_id = coordinator.entry.entry_id
        self._last_option: str | None = None

    # -- options handling ------------------------------------------------

    def _build_options(self) -> list[str]:
        """Return the current option list. Implemented by subclasses."""
        raise NotImplementedError

    @property
    def options(self) -> list[str]:  # type: ignore[override]
        """Return the set of selectable options (bypasses HA caching)."""
        return self._build_options()

    @property
    def state_attributes(self) -> dict[str, Any]:
        """Expose ``current_option`` explicitly.

        The stock select component puts ``options`` into *capability*
        attributes only and relies on the entity state for the selection.
        Because we override the cached ``options``/``current_option``
        properties with dynamic ones, we publish the current option as a
        regular state attribute as well so automations and UI templates can
        read it reliably.
        """
        attrs: dict[str, Any] = {}
        current = self.current_option
        if current is not None:
            attrs["current_option"] = current
        # Sanitized layout metadata enables the Lovelace editor to load panels.
        # Do not expose camera URLs or credentials through entity attributes.
        if isinstance(self, WallVisionPanelSelect):
            attrs["panel_details"] = self.status.get("panel_details", {})
        return attrs

    def _handle_coordinator_update(self) -> None:
        """Drop stale cached select properties on every poll."""
        self.__dict__.pop("options", None)
        self.__dict__.pop("current_option", None)
        super()._handle_coordinator_update()

    # -- state / restore -------------------------------------------------

    @property
    def current_option(self) -> str | None:
        """Return the currently selected option."""
        raise NotImplementedError

    async def async_added_to_hass(self) -> None:
        """Restore the last selected option when added to hass."""
        await super().async_added_to_hass()
        if (extra := await self.async_get_last_extra_data()) is not None:
            self._last_option = extra.as_dict().get("option")

    @property
    def extra_restore_state_data(self) -> _LastOption:
        """Return the option to persist for the next HA start."""
        return _LastOption(self.current_option)

    async def async_will_remove_from_hass(self) -> None:
        """Persist the current option before removal."""
        if self.available:
            self._last_option = self.current_option
        await super().async_will_remove_from_hass()

    # -- helpers ---------------------------------------------------------

    def _remembered_valid_option(self) -> str | None:
        """Return the restored option if it is still a valid choice."""
        if self._last_option and self._last_option in self.options:
            return self._last_option
        return None

    def _record_selection(self, option: str) -> None:
        """Remember the option chosen by the user."""
        self._last_option = option


class WallVisionPanelSelect(WallVisionSelectBase):
    """Select the active panel (scene)."""

    _attr_name = "Выбор панели"
    _attr_icon = "mdi:view-dashboard"

    def __init__(self, coordinator: WallVisionCoordinator) -> None:
        """Initialize the panel select."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{self._base_unique_id}_panel"

    def _build_options(self) -> list[str]:
        """Panel ids reported by the device."""
        return [str(p) for p in self.status.get("panels", [])]

    @property
    def current_option(self) -> str | None:
        """Currently active panel id."""
        # Fullscreen camera takes priority over the selected background panel.
        # Report no selected panel while the camera is the active output.
        if self.status.get("fullscreen_camera"):
            return None
        panel = self.status.get("active_panel")
        if panel is not None and str(panel) in self.options:
            return str(panel)
        return self._remembered_valid_option()

    async def async_select_option(self, option: str) -> None:
        """Activate the chosen panel."""
        try:
            await self.coordinator.async_activate_panel(option)
        except WallVisionConnectionError as err:
            raise HomeAssistantError(
                f"Failed to activate panel '{option}': {err}"
            ) from err
        self._record_selection(option)


class WallVisionFullscreenSelect(WallVisionSelectBase):
    """Select a camera to display full-screen, or return to grid."""

    _attr_name = "Полноэкранная камера"
    _attr_icon = "mdi:fullscreen"

    def __init__(self, coordinator: WallVisionCoordinator) -> None:
        """Initialize the fullscreen select."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{self._base_unique_id}_fullscreen"

    def _build_options(self) -> list[str]:
        """Grid plus all configured cameras."""
        cameras = [str(c) for c in self.status.get("cameras", [])]
        return [OPTION_GRID, *cameras]

    @property
    def current_option(self) -> str:
        """Currently shown camera, or Grid when none is fullscreened."""
        fullscreen = self.status.get("fullscreen_camera")
        if fullscreen is not None and str(fullscreen) in self.options:
            return str(fullscreen)
        return OPTION_GRID

    async def async_select_option(self, option: str) -> None:
        """Show the camera fullscreen or return to the grid."""
        try:
            if option == OPTION_GRID:
                await self.coordinator.async_grid()
            else:
                await self.coordinator.async_fullscreen(option)
        except WallVisionConnectionError as err:
            raise HomeAssistantError(
                f"Failed to switch view to '{option}': {err}"
            ) from err
        self._record_selection(option)


class WallVisionStartupPanelSelect(WallVisionSelectBase):
    """Choose the panel WallVision activates after its next process/system start."""

    _attr_name = "Стартовая панель"
    _attr_icon = "mdi:home-map-marker"

    def __init__(self, coordinator: WallVisionCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{self._base_unique_id}_startup_panel"

    @property
    def available(self) -> bool:
        """Only expose startup selection when the native backend supports it."""
        return (
            self.coordinator.last_update_success
            and "startup_panel" in (self.coordinator.data or {})
        )

    def _build_options(self) -> list[str]:
        return [str(panel) for panel in self.status.get("panels", [])]

    @property
    def current_option(self) -> str | None:
        panel = self.status.get("startup_panel")
        return str(panel) if panel is not None and str(panel) in self.options else None

    async def async_select_option(self, option: str) -> None:
        if option not in self.options:
            raise HomeAssistantError(f"Unknown startup panel: {option}")
        try:
            await self.coordinator.async_update_settings(startup_panel=option)
        except WallVisionConnectionError as err:
            raise HomeAssistantError(
                f"Failed to set startup panel '{option}': {err}"
            ) from err



class WallVisionScreenBootModeSelect(WallVisionSelectBase):
    """Choose how the physical display behaves after WallVision/system startup."""

    _attr_name = "Поведение экрана после подачи питания"
    _attr_icon = "mdi:power-settings"

    _OPTIONS = {
        "Всегда включать": "always_on",
        "Всегда выключать": "always_off",
        "Последнее состояние": "restore",
    }
    _LABELS = {value: label for label, value in _OPTIONS.items()}

    def __init__(self, coordinator: WallVisionCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{self._base_unique_id}_screen_boot_mode"

    @property
    def available(self) -> bool:
        return (
            self.coordinator.last_update_success
            and "screen_boot_mode" in (self.coordinator.data or {})
        )

    def _build_options(self) -> list[str]:
        return list(self._OPTIONS)

    @property
    def current_option(self) -> str | None:
        mode = self.status.get("screen_boot_mode", "restore")
        return self._LABELS.get(str(mode), self._LABELS["restore"])

    async def async_select_option(self, option: str) -> None:
        mode = self._OPTIONS.get(option)
        if mode is None:
            raise HomeAssistantError(f"Unknown screen power mode: {option}")
        try:
            await self.coordinator.async_update_settings(screen_boot_mode=mode)
        except WallVisionConnectionError as err:
            raise HomeAssistantError(
                f"Failed to update screen power mode: {err}"
            ) from err


# Legacy Python names retained for integrations that import these classes.
ViewpieSelectBase = WallVisionSelectBase
ViewpiePanelSelect = WallVisionPanelSelect
ViewpieFullscreenSelect = WallVisionFullscreenSelect
ViewpieStartupPanelSelect = WallVisionStartupPanelSelect
ViewpieScreenBootModeSelect = WallVisionScreenBootModeSelect
