"""
This file was generated with assistance from Qwen AI.

Related project: https://github.com/snoack/viewpie
SPDX-License-Identifier: Apache-2.0
"""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTemperature, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import slugify
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import WallVisionCoordinator
from .entity import WallVisionEntity
from .update_utils import BOOTSTRAP_COMMAND, requires_bootstrap

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up WallVision sensor entities."""
    coordinator: WallVisionCoordinator = hass.data[DOMAIN][entry.entry_id].coordinator
    cameras = coordinator.data.get("cameras", []) if coordinator.data else []
    async_add_entities(
        [
            WallVisionCpuTempSensor(coordinator),
            WallVisionCpuLoadSensor(coordinator),
            WallVisionLoadAverageSensor(coordinator),
            WallVisionActiveStreamsSensor(coordinator),
            WallVisionUptimeSensor(coordinator),
            WallVisionActivePanelSensor(coordinator),
            WallVisionSoftwareVersionSensor(coordinator),
            WallVisionSoftwareBuildDateSensor(coordinator),
            WallVisionLatestVersionSensor(coordinator),
            WallVisionUpdateAvailableSensor(coordinator),
            WallVisionUpdateJournalSensor(coordinator),
            WallVisionDecoderStatusSensor(coordinator),
            WallVisionHardwareDecoderCountSensor(coordinator),
            WallVisionSoftwareDecoderCountSensor(coordinator),
            WallVisionUnknownDecoderCountSensor(coordinator),
            *[
                WallVisionCameraDecoderSensor(coordinator, camera)
                for camera in cameras
                if isinstance(camera, str) and camera
            ],
        ]
    )


class WallVisionSensorBase(WallVisionEntity, SensorEntity):
    """Base sensor reading a single key from the status payload."""

    _key: str
    _default: Any = None

    def __init__(self, coordinator: WallVisionCoordinator) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_{self._key}"

    @property
    def native_value(self) -> Any:
        """Return the current value from the polled status data."""
        if not self.coordinator.last_update_success:
            return None
        return self.status.get(self._key, self._default)


class WallVisionCpuTempSensor(WallVisionSensorBase):
    """CPU temperature of the Raspberry Pi running WallVision."""

    _attr_name = "CPU temperature"
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
    _key = "cpu_temp_c"


class WallVisionCpuLoadSensor(WallVisionSensorBase):
    """CPU busy percentage on the Raspberry Pi."""

    _attr_name = "CPU usage"
    _attr_icon = "mdi:cpu-64-bit"
    _attr_native_unit_of_measurement = "%"
    _attr_suggested_display_precision = 1
    _attr_state_class = SensorStateClass.MEASUREMENT
    _key = "cpu_load_percent"


class WallVisionLoadAverageSensor(WallVisionSensorBase):
    """One-minute Linux load average."""

    _attr_name = "Load average (1m)"
    _attr_icon = "mdi:chart-line"
    _attr_suggested_display_precision = 2
    _attr_state_class = SensorStateClass.MEASUREMENT
    _key = "load_average_1m"


class WallVisionActiveStreamsSensor(WallVisionSensorBase):
    """Number of streams currently decoding frames."""

    _attr_name = "Active streams"
    _attr_icon = "mdi:video"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _key = "active_streams"
    _default = 0

    @property
    def native_value(self) -> int | None:
        if not self.coordinator.last_update_success:
            return None
        entries = _decoder_entries(self.coordinator)
        if entries:
            # In persistent-pool mode this counts every warmed camera that is
            # actually decoding, not just cameras visible in the selected panel.
            return sum(item.get("state") == "active" for item in entries)
        return self.status.get(self._key, self._default)


class WallVisionUptimeSensor(WallVisionSensorBase):
    """Device uptime in seconds."""

    _attr_name = "Uptime"
    _attr_icon = "mdi:timer"
    _attr_device_class = SensorDeviceClass.DURATION
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTime.SECONDS
    _key = "uptime_seconds"
    _default = 0


class WallVisionActivePanelSensor(WallVisionSensorBase):
    """Name of the currently active panel/scene."""

    _attr_name = "Active panel"
    _attr_icon = "mdi:view-dashboard"
    _key = "active_panel_name"


class WallVisionSoftwareVersionSensor(WallVisionSensorBase):
    """Installed WallVision software version reported by the device API."""

    _attr_name = "Software version"
    _attr_icon = "mdi:package-variant"
    _key = "software_version"


class WallVisionSoftwareBuildDateSensor(WallVisionSensorBase):
    """Source build date of the installed WallVision binary, not install time."""

    _attr_name = "Software build date"
    _attr_icon = "mdi:calendar-check"
    _key = "software_build_date"


def _decoder_entries(coordinator: WallVisionCoordinator) -> list[dict[str, Any]]:
    """Return validated per-camera decoder telemetry from WallVision."""
    status = (coordinator.data or {}).get("decoder_status", [])
    if not isinstance(status, list):
        return []
    return [
        item for item in status
        if isinstance(item, dict) and isinstance(item.get("camera"), str)
    ]


def _decoder_counts(coordinator: WallVisionCoordinator) -> dict[str, int]:
    """Count cameras currently producing frames through each decoder path."""
    entries = _decoder_entries(coordinator)
    active = [item for item in entries if item.get("state") == "active"]
    unresolved = [
        item for item in entries
        if item.get("state") != "paused"
        and (
            item.get("state") != "active"
            or item.get("mode") not in ("hardware", "software")
        )
    ]
    return {
        "hardware": sum(item.get("mode") == "hardware" for item in active),
        "software": sum(item.get("mode") == "software" for item in active),
        "unknown": len(unresolved),
    }


class WallVisionDecoderStatusSensor(WallVisionEntity, SensorEntity):
    """Summary of actual decoder paths, with details for every camera."""

    _attr_name = "Decoder status"
    _attr_icon = "mdi:chip"

    def __init__(self, coordinator: WallVisionCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_decoder_status"

    @property
    def native_value(self) -> str:
        counts = _decoder_counts(self.coordinator)
        total = sum(counts.values())
        if total == 0:
            return "No active decoder data"
        return (
            f"{counts['hardware']} hardware / "
            f"{counts['software']} software / "
            f"{counts['unknown']} unknown"
        )

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        counts = _decoder_counts(self.coordinator)
        cameras = {}
        for item in _decoder_entries(self.coordinator):
            camera = item["camera"]
            cameras[camera] = {
                "decoder": item.get("decoder"),
                "mode": item.get("mode"),
                "state": item.get("state", "unknown"),
                "fallback_reason": item.get("fallback_reason"),
            }
        return {
            "hardware_count": counts["hardware"],
            "software_count": counts["software"],
            "unknown_count": counts["unknown"],
            "cameras": cameras,
            "viewpie_entry_id": self.coordinator.entry.entry_id,
        }


class WallVisionDecoderCountSensor(WallVisionEntity, SensorEntity):
    """Base class for live hardware/software decoder counts."""

    _attr_state_class = SensorStateClass.MEASUREMENT
    _mode: str

    def __init__(self, coordinator: WallVisionCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_decoder_{self._mode}"

    @property
    def native_value(self) -> int:
        return _decoder_counts(self.coordinator)[self._mode]


class WallVisionHardwareDecoderCountSensor(WallVisionDecoderCountSensor):
    _attr_name = "Hardware decoders"
    _attr_icon = "mdi:chip"
    _mode = "hardware"


class WallVisionSoftwareDecoderCountSensor(WallVisionDecoderCountSensor):
    _attr_name = "Software decoders"
    _attr_icon = "mdi:cpu-64-bit"
    _mode = "software"


class WallVisionUnknownDecoderCountSensor(WallVisionDecoderCountSensor):
    _attr_name = "Unknown decoder status"
    _attr_icon = "mdi:help-circle-outline"
    _mode = "unknown"


class WallVisionCameraDecoderSensor(WallVisionEntity, SensorEntity):
    """Actual decoder and runtime state for one configured camera."""

    _attr_icon = "mdi:video-wireless"

    def __init__(self, coordinator: WallVisionCoordinator, camera: str) -> None:
        super().__init__(coordinator)
        self._camera = camera
        self._attr_name = f"{camera} decoder"
        self._attr_unique_id = (
            f"{coordinator.entry.entry_id}_camera_decoder_{slugify(camera)}"
        )

    def _camera_status(self) -> dict[str, Any]:
        for item in _decoder_entries(self.coordinator):
            if item["camera"] == self._camera:
                return item
        return {"camera": self._camera, "state": "unknown"}

    @property
    def native_value(self) -> str:
        status = self._camera_status()
        mode = status.get("mode") or "unknown"
        state = status.get("state") or "unknown"
        return f"{mode} ({state})"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        status = self._camera_status()
        return {
            "camera": self._camera,
            "decoder": status.get("decoder"),
            "mode": status.get("mode"),
            "state": status.get("state", "unknown"),
            "fallback_reason": status.get("fallback_reason"),
            "viewpie_entry_id": self.coordinator.entry.entry_id,
        }


class WallVisionLatestVersionSensor(WallVisionSensorBase):
    """Latest compatible release discovered by an explicit update check."""

    _attr_name = "Latest version"
    _attr_icon = "mdi:cloud-download"
    _key = "latest_version"
    _default = "Не проверено"


class WallVisionUpdateAvailableSensor(WallVisionSensorBase):
    """Whether a newer compatible release is available."""

    _attr_name = "Update available"
    _attr_icon = "mdi:update"
    _key = "update_available"

    @property
    def native_value(self) -> str:
        if self.status.get("update_check_status") == "error":
            return "Ошибка проверки"
        if not self.coordinator.last_update_success:
            return "Неизвестно"
        if "update_available" not in self.status:
            return "Не проверено"
        return "Да" if self.status.get("update_available") else "Нет"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        installed_version = self.status.get("installed_version") or self.status.get("software_version")
        bootstrap_required = bool(
            self.status.get("update_available") and requires_bootstrap(installed_version)
        )
        return {
            "latest_version": self.status.get("latest_version"),
            "installed_version": installed_version,
            "bootstrap_required": bootstrap_required,
            "bootstrap_command": BOOTSTRAP_COMMAND if bootstrap_required else None,
            "architecture": self.status.get("architecture"),
            "can_install": bool(self.status.get("can_install", False)) and not bootstrap_required,
            "manual_check_required": bool(self.status.get("manual_check_required", False)),
            "package_available": bool(self.status.get("package_available", False)),
            "checksum_available": bool(self.status.get("checksum_available", False)),
            "release_url": self.status.get("release_url"),
            "release_notes": self.status.get("release_notes"),
            "checked_at": self.status.get("update_checked_at"),
            "check_message": self.status.get("update_check_message"),
            "viewpie_entry_id": self.coordinator.entry.entry_id,
        }


class WallVisionUpdateJournalSensor(WallVisionEntity, SensorEntity):
    """Current update phase and copyable diagnostic journal."""

    _attr_name = "Update process"
    _attr_icon = "mdi:console"

    def __init__(self, coordinator: WallVisionCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_update_journal"

    @property
    def _update(self) -> dict[str, Any]:
        value = (self.coordinator.data or {}).get("update_status", {})
        return value if isinstance(value, dict) else {}

    @property
    def native_value(self) -> str:
        status = str(self._update.get("status") or "unknown")
        phase = str(self._update.get("phase") or "unknown")
        return f"{status}: {phase}"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        update = self._update
        return {
            "status": update.get("status"),
            "phase": update.get("phase"),
            "message": update.get("message"),
            "error": update.get("error"),
            "version": update.get("version"),
            "architecture": update.get("architecture"),
            "started_at": update.get("started_at"),
            "updated_at": update.get("updated_at"),
            "finished_at": update.get("finished_at"),
            "exit_code": update.get("exit_code"),
            "progress_percent": update.get("progress_percent"),
            "downloaded_bytes": update.get("downloaded_bytes"),
            "total_bytes": update.get("total_bytes"),
            "log": update.get("log", ""),
            "viewpie_entry_id": self.coordinator.entry.entry_id,
        }


# Legacy Python names retained for integrations that import these classes.
ViewpieSensorBase = WallVisionSensorBase
ViewpieCpuTempSensor = WallVisionCpuTempSensor
ViewpieCpuLoadSensor = WallVisionCpuLoadSensor
ViewpieLoadAverageSensor = WallVisionLoadAverageSensor
ViewpieActiveStreamsSensor = WallVisionActiveStreamsSensor
ViewpieUptimeSensor = WallVisionUptimeSensor
ViewpieActivePanelSensor = WallVisionActivePanelSensor
ViewpieSoftwareVersionSensor = WallVisionSoftwareVersionSensor
ViewpieSoftwareBuildDateSensor = WallVisionSoftwareBuildDateSensor
ViewpieDecoderStatusSensor = WallVisionDecoderStatusSensor
ViewpieDecoderCountSensor = WallVisionDecoderCountSensor
ViewpieHardwareDecoderCountSensor = WallVisionHardwareDecoderCountSensor
ViewpieSoftwareDecoderCountSensor = WallVisionSoftwareDecoderCountSensor
ViewpieUnknownDecoderCountSensor = WallVisionUnknownDecoderCountSensor
ViewpieCameraDecoderSensor = WallVisionCameraDecoderSensor
ViewpieLatestVersionSensor = WallVisionLatestVersionSensor
ViewpieUpdateAvailableSensor = WallVisionUpdateAvailableSensor
ViewpieUpdateJournalSensor = WallVisionUpdateJournalSensor
