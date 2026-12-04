"""
This file was generated with assistance from Qwen AI.

Related project: https://github.com/snoack/viewpie
SPDX-License-Identifier: Apache-2.0
"""

from __future__ import annotations

import json
import logging
from functools import partial
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import aiohttp
from aiohttp import web

import voluptuous as vol
from homeassistant.components.http import HomeAssistantView
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv

from .api_client import WallVisionApiClient as _WallVisionApiClient, WallVisionConnectionError
from .const import (
    ATTR_CAMERA,
    ATTR_DURATION,
    ATTR_ENTRY_ID,
    ATTR_PANEL,
    ATTR_SPACING,
    CONF_API_KEY,
    CONF_HOST,
    CONF_PORT,
    CONF_RESTART_TOKEN,
    DEFAULT_PORT,
    DOMAIN,
    PLATFORMS,
    SERVICE_FULLSCREEN,
    SERVICE_SHOW_TV,
    SERVICE_RETURN_TV,
    SERVICE_SET_SPACING,
    SERVICE_SWITCH_PANEL,
)
from .coordinator import WallVisionCoordinator

_LOGGER = logging.getLogger(__name__)


class WallVisionCameraSnapshotView(HomeAssistantView):
    """Authenticated Home Assistant proxy for one-shot camera JPEG snapshots."""

    url = "/api/viewpie/cameras/{camera}/snapshot"
    name = "api:viewpie:camera_snapshot"
    requires_auth = True

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    async def get(self, request: web.Request, camera: str) -> web.Response:
        """Return a persisted preview, or refresh and persist it on explicit request."""
        import hashlib

        runtimes = self.hass.data.get(DOMAIN, {})
        entry_id = request.query.get("entry_id")
        if entry_id:
            runtime = runtimes.get(entry_id)
            if runtime is None:
                return web.Response(status=404, text="WallVision device not found")
        elif len(runtimes) == 1:
            entry_id, runtime = next(iter(runtimes.items()))
        elif not runtimes:
            return web.Response(status=503, text="WallVision integration is not loaded")
        else:
            return web.Response(status=409, text="Specify entry_id for the WallVision device")

        safe_entry = hashlib.sha256(str(entry_id).encode("utf-8")).hexdigest()[:20]
        safe_camera = hashlib.sha256(str(camera).encode("utf-8")).hexdigest()
        preview_path = Path(self.hass.config.path(
            ".storage", "viewpie_previews", safe_entry, safe_camera + ".jpg"
        ))
        refresh = request.query.get("refresh") == "1"

        if refresh:
            try:
                image = await runtime.client.get_camera_snapshot(camera)
            except WallVisionConnectionError as error:
                _LOGGER.warning("Camera preview refresh failed for %s: %s", camera, error)
                return web.Response(status=502, text=str(error))
            try:
                await self.hass.async_add_executor_job(
                    partial(preview_path.parent.mkdir, parents=True, exist_ok=True)
                )
                temporary_path = preview_path.with_suffix(".jpg.tmp")
                await self.hass.async_add_executor_job(temporary_path.write_bytes, image)
                await self.hass.async_add_executor_job(temporary_path.replace, preview_path)
            except OSError as error:
                _LOGGER.exception("Could not persist WallVision preview for %s", camera)
                return web.Response(status=500, text=f"Could not save preview: {error}")
        else:
            try:
                image = await self.hass.async_add_executor_job(preview_path.read_bytes)
            except FileNotFoundError:
                return web.Response(status=404, text="Preview is not stored yet; refresh previews first")
            except OSError as error:
                _LOGGER.exception("Could not read stored WallVision preview for %s", camera)
                return web.Response(status=500, text=f"Could not read preview: {error}")

        return web.Response(
            body=image,
            content_type="image/jpeg",
            headers={"Cache-Control": "no-store"},
        )

class WallVisionIntegrationReleaseView(HomeAssistantView):
    """Authenticated proxy for the latest stable integration release metadata."""

    url = "/api/viewpie/integration/latest-release"
    name = "api:viewpie:integration_latest_release"
    requires_auth = True

    async def get(self, request: web.Request) -> web.Response:
        timeout = aiohttp.ClientTimeout(total=10)
        try:
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(
                    "https://api.github.com/repos/Shnyak/wallvision-home-assistant-integration/releases/latest",
                    headers={
                        "Accept": "application/vnd.github+json",
                        "User-Agent": "WallVision-Home-Assistant-Integration",
                    },
                ) as response:
                    if response.status != 200:
                        return web.Response(status=502, text=f"GitHub API HTTP {response.status}")
                    payload = await response.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError, ValueError) as error:
            _LOGGER.warning("Could not check the latest WallVision integration release: %s", error)
            return web.Response(status=502, text=f"GitHub release check failed: {error}")
        return web.json_response({
            "tag_name": str(payload.get("tag_name") or ""),
            "html_url": str(payload.get("html_url") or ""),
        })


async def async_setup(hass: HomeAssistant, config: dict[str, Any]) -> bool:
    """Serve and register the bundled WallVision Lovelace cards."""
    integration_dir = Path(__file__).parent
    www = integration_dir / "www"
    try:
        version = json.loads((integration_dir / "manifest.json").read_text(encoding="utf-8")).get("version", "0")
    except (OSError, ValueError):
        version = "0"
    cards = (
        ("wallvision-card-editor.js", "/wallvision/wallvision-card-editor.js", "card configuration editor"),
        ("wallvision-layout-editor.js", "/wallvision/wallvision-layout-editor.js", "layout editor"),
        ("wallvision-camera-manager.js", "/wallvision/wallvision-camera-manager.js", "camera manager"),
        ("wallvision-view-selector.js", "/wallvision/wallvision-view-selector.js", "view selector"),
        ("wallvision-system-manager.js", "/wallvision/wallvision-system-manager.js", "system manager"),
    )
    legacy_cards = (
        ("viewpie-card-editor.js", "/viewpie/viewpie-card-editor.js", "legacy card configuration editor"),
        ("viewpie-layout-editor.js", "/viewpie/viewpie-layout-editor.js", "legacy layout editor"),
        ("viewpie-camera-manager.js", "/viewpie/viewpie-camera-manager.js", "legacy camera manager"),
        ("viewpie-view-selector.js", "/viewpie/viewpie-view-selector.js", "legacy view selector"),
        ("viewpie-system-manager.js", "/viewpie/viewpie-system-manager.js", "legacy system manager"),
    )
    if hass.http is None:
        _LOGGER.debug("Skipping WallVision Lovelace cards: HTTP is unavailable")
        return True

    hass.http.register_view(WallVisionCameraSnapshotView(hass))
    hass.http.register_view(WallVisionIntegrationReleaseView())

    static_paths = []
    for filename, url_path, label in cards:
        file_path = www / filename
        if not file_path.is_file():
            _LOGGER.warning("WallVision %s file is missing: %s", label, file_path)
            continue
        static_paths.append((file_path, url_path, label))

    legacy_static_paths = []
    for filename, url_path, label in legacy_cards:
        file_path = www / filename
        if file_path.is_file():
            legacy_static_paths.append((file_path, url_path, label))

    if hasattr(hass.http, "async_register_static_paths"):
        from homeassistant.components.http import StaticPathConfig
        await hass.http.async_register_static_paths([
            StaticPathConfig(url_path=url, path=str(path), cache_headers=False)
            for path, url, _ in (*static_paths, *legacy_static_paths)
        ])
    else:
        for path, url, _ in (*static_paths, *legacy_static_paths):
            hass.http.register_static_path(url, str(path), cache_headers=False)

    lovelace = hass.data.get("lovelace")
    resources = getattr(lovelace, "resources", None)
    if resources is None:
        _LOGGER.debug("Lovelace resource collection is unavailable; card files are served but not auto-registered")
        return True
    if not hasattr(resources, "async_create_item"):
        _LOGGER.warning("WallVision cards are served, but Lovelace is in YAML mode. Add their resources manually.")
        return True

    try:
        existing = resources.async_items()
        for _, url, label in static_paths:
            versioned_url = f"{url}?v={version}"
            current = next(
                (item for item in existing if item.get("url", "").split("?", 1)[0] == url),
                None,
            )
            if current is None:
                await resources.async_create_item({"res_type": "module", "url": versioned_url})
                _LOGGER.info("Registered WallVision Lovelace %s resource: %s", label, versioned_url)
            elif current.get("url") != versioned_url:
                await resources.async_update_item(current["id"], {"url": versioned_url})
                _LOGGER.info("Updated WallVision Lovelace %s resource URL to %s", label, versioned_url)
    except (HomeAssistantError, ValueError, TypeError, AttributeError):
        _LOGGER.exception("Could not automatically register WallVision Lovelace card resources")
    return True
WallVisionApiClient = _WallVisionApiClient


class WallVisionRuntimeData:
    """Runtime data stored per config entry."""

    def __init__(self, client: _WallVisionApiClient, coordinator: WallVisionCoordinator):
        self.client = client
        self.coordinator = coordinator


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Update the display title without changing the persistent legacy domain."""
    if entry.version < 2:
        host = str(entry.data.get(CONF_HOST, "")).strip()
        if entry.title.startswith("Viewpie ("):
            title = f"WallVision ({host})" if host else "WallVision"
        else:
            title = entry.title
        hass.config_entries.async_update_entry(entry, title=title, version=2)
        _LOGGER.info("Migrated WallVision config entry %s without changing its domain", entry.entry_id)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up WallVision from a config entry."""
    host: str = entry.data[CONF_HOST]
    port: int = entry.data.get(CONF_PORT, DEFAULT_PORT)
    api_key = _api_token_for_entry(entry)
    if not api_key:
        _LOGGER.warning(
            "No WallVision service token is configured; enter it in integration options before enabling API-wide authentication"
        )

    import custom_components.viewpie as vp

    client = vp.WallVisionApiClient(host, port, api_key)
    runtime: WallVisionRuntimeData | None = None
    try:
        await client.async_init()
        coordinator = WallVisionCoordinator(hass, client, entry)
        await coordinator.async_config_entry_first_refresh()

        # Platforms read their coordinator from hass.data during setup.
        # Register runtime data BEFORE forwarding platforms; the old order
        # caused every platform setup to fail with KeyError and left the
        # configured device with no entities.
        runtime = WallVisionRuntimeData(client, coordinator)
        entry.runtime_data = runtime
        hass.data.setdefault(DOMAIN, {})[entry.entry_id] = runtime

        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
        if (coordinator.data or {}).get("update_status", {}).get("status") == "running":
            coordinator.async_start_update_journal_polling()
        coordinator.async_start_update_checks()
        _register_services(hass)
    except Exception:
        if runtime is not None:
            runtime.coordinator.async_stop_update_journal_polling()
            runtime.coordinator.async_stop_update_checks()
            hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
        await client.async_close()
        raise
    entry.async_on_unload(entry.add_update_listener(async_update_token))
    _LOGGER.info("WallVision integration set up for %s:%s", host, port)
    return True


def _api_token_for_entry(entry: ConfigEntry) -> str | None:
    """Resolve the single token shared by the complete API and restart action."""
    return (
        entry.options.get(CONF_RESTART_TOKEN)
        or entry.data.get(CONF_RESTART_TOKEN)
        or entry.data.get(CONF_API_KEY)
        or None
    )


async def async_update_token(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Refresh the API client's Bearer token when integration options change."""
    runtime: WallVisionRuntimeData | None = hass.data.get(DOMAIN, {}).get(entry.entry_id)
    if runtime is not None:
        runtime.client.set_api_key(_api_token_for_entry(entry))


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        runtime: WallVisionRuntimeData | None = hass.data[DOMAIN].pop(entry.entry_id, None)
        if runtime is not None:
            runtime.coordinator.async_stop_update_journal_polling()
            runtime.coordinator.async_stop_update_checks()
            await runtime.client.async_close()
    if not hass.data.get(DOMAIN):
        for service in (
            SERVICE_FULLSCREEN, SERVICE_SWITCH_PANEL, SERVICE_SET_SPACING,
            "manage_camera", "test_camera", "get_camera", "manage_panel", "reorder_panels", "apply_config",
        ):
            if hass.services.has_service(DOMAIN, service):
                hass.services.async_remove(DOMAIN, service)
    return unload_ok


def _iter_coordinators(hass: HomeAssistant, call: ServiceCall, *, management: bool = False):
    """Return selected coordinators; never fan out mutations across devices."""
    runtimes = list(hass.data.get(DOMAIN, {}).values())
    entry_id = call.data.get(ATTR_ENTRY_ID)
    if entry_id is not None:
        selected = [runtime.coordinator for runtime in runtimes if runtime.coordinator.entry.entry_id == entry_id]
        if not selected:
            raise HomeAssistantError(f"No loaded WallVision config entry matches entry_id {entry_id!r}")
        return iter(selected)
    if management and len(runtimes) > 1:
        raise HomeAssistantError("entry_id is required for camera/panel management when multiple WallVision devices are configured")
    return iter(runtime.coordinator for runtime in runtimes)


def _register_services(hass: HomeAssistant) -> None:
    """Register WallVision control and management services once."""
    if hass.services.has_service(DOMAIN, SERVICE_FULLSCREEN):
        return

    async def refresh(coordinator: WallVisionCoordinator) -> None:
        await coordinator.async_request_refresh()

    async def handle_fullscreen(call: ServiceCall) -> None:
        for coordinator in _iter_coordinators(hass, call):
            await coordinator.async_fullscreen(
                call.data[ATTR_CAMERA], call.data.get(ATTR_DURATION)
            )

    async def handle_show_tv(call: ServiceCall) -> None:
        coordinators = list(_iter_coordinators(hass, call, management=True))
        if len(coordinators) != 1:
            raise HomeAssistantError("Select exactly one WallVision device with entry_id")
        try:
            await coordinators[0].client.show_tv()
        except WallVisionConnectionError as error:
            raise HomeAssistantError(f"Could not switch TV to WallVision: {error}") from error

    async def handle_return_tv(call: ServiceCall) -> None:
        coordinators = list(_iter_coordinators(hass, call, management=True))
        if len(coordinators) != 1:
            raise HomeAssistantError("Select exactly one WallVision device with entry_id")
        try:
            await coordinators[0].client.return_tv()
        except WallVisionConnectionError as error:
            raise HomeAssistantError(f"Could not restore the previous TV input: {error}") from error

    async def handle_switch_panel(call: ServiceCall) -> None:
        for coordinator in _iter_coordinators(hass, call):
            await coordinator.async_activate_panel(call.data[ATTR_PANEL])

    async def handle_reorder_panels(call: ServiceCall) -> None:
        order = [str(panel).strip() for panel in call.data["order"]]
        if not order or any(not panel for panel in order):
            raise HomeAssistantError("order must contain non-empty panel IDs")
        if len(order) != len(set(order)):
            raise HomeAssistantError("order must not contain duplicate panel IDs")
        for coordinator in _iter_coordinators(hass, call, management=True):
            current = await coordinator.client.get_panels()
            expected = {
                str(item.get("id") if isinstance(item, dict) else item)
                for item in current
            }
            if set(order) != expected:
                raise HomeAssistantError(
                    "order must contain every configured panel exactly once"
                )
            await coordinator.async_reorder_panels(order)

    async def handle_set_spacing(call: ServiceCall) -> None:
        for coordinator in _iter_coordinators(hass, call):
            await coordinator.async_update_settings(spacing=int(call.data[ATTR_SPACING]))

    async def handle_apply_config(call: ServiceCall) -> None:
        """Submit a complete YAML candidate to the authenticated Pi apply bridge."""
        bridge_url = call.data["bridge_url"].strip().rstrip("/")
        token = call.data["bridge_token"].strip()
        candidate = call.data["config_yaml"]
        parsed = urlparse(bridge_url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc or parsed.query or parsed.fragment:
            raise HomeAssistantError("bridge_url must be an absolute HTTP(S) base URL without query or fragment")
        hostname = (parsed.hostname or "").lower()
        is_loopback = hostname in ("localhost", "127.0.0.1", "::1")
        if parsed.scheme != "https" and not is_loopback:
            raise HomeAssistantError("HTTPS is required for a non-loopback apply bridge URL")
        if not token:
            raise HomeAssistantError("bridge_token must not be empty")
        if not candidate.strip():
            raise HomeAssistantError("config_yaml must not be empty")
        if len(candidate.encode("utf-8")) > 1024 * 1024:
            raise HomeAssistantError("config_yaml exceeds the 1 MiB limit")
        timeout = aiohttp.ClientTimeout(total=180)
        try:
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.post(
                    bridge_url + "/apply",
                    data=candidate.encode("utf-8"),
                    headers={
                        "Authorization": f"Bearer {token}",
                        "Content-Type": "application/yaml",
                    },
                ) as response:
                    payload = await response.json(content_type=None)
                    result = payload if isinstance(payload, dict) else {"output": str(payload)}
                    status = str(result.get("status", "ERROR"))
                    message = str(result.get("output") or result.get("message") or status)
                    if response.status == 200 and status == "OK":
                        _LOGGER.warning("Transactional WallVision config apply succeeded; %s", message)
                        return
                    if status == "ROLLED_BACK":
                        raise HomeAssistantError(
                            "WallVision rejected the new configuration and restored the previous YAML. " + message
                        )
                    raise HomeAssistantError(
                        f"Transactional WallVision apply failed ({status}, HTTP {response.status}). {message}"
                    )
        except HomeAssistantError:
            raise
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise HomeAssistantError(f"Could not reach the transactional apply bridge: {err}") from err

    async def handle_manage_camera(call: ServiceCall) -> None:
        operation = call.data["operation"]
        name = call.data["name"].strip()
        if not name:
            raise HomeAssistantError("Camera name must not be empty")
        if operation in ("create", "update"):
            url = call.data.get("url", "").strip()
            if not url:
                raise HomeAssistantError("url is required for camera create/update")
        else:
            url = ""
        fullscreen_url = call.data.get("fullscreen_url")
        decoder = call.data.get("decoder", "auto")
        if decoder not in ("auto", "hardware", "software"):
            raise HomeAssistantError("decoder must be auto, hardware, or software")
        for coordinator in _iter_coordinators(hass, call, management=True):
            client = coordinator.client
            changed_panels: list[tuple[str, dict[str, Any]]] = []
            if operation == "create":
                await client.create_camera(name, url, fullscreen_url, decoder)
            elif operation == "update":
                await client.update_camera(name, url, fullscreen_url, decoder)
            else:
                # Clear every viewport using this camera before asking WallVision
                # to delete it. Keep originals for best-effort rollback.
                try:
                    for item in await client.get_panels():
                        panel_id = str(item.get("id") if isinstance(item, dict) else item)
                        if not panel_id:
                            continue
                        response = await client.get_panel(panel_id)
                        original = response.get("panel", response) if isinstance(response, dict) else {}
                        if not isinstance(original, dict):
                            continue
                        rows = [row.strip().split() for row in str(original.get("layout", "")).splitlines() if row.strip()]
                        viewports = original.get("viewports", [])
                        if not rows or not isinstance(viewports, list):
                            continue
                        removed_slots, kept_viewports = set(), []
                        for viewport in viewports:
                            feeds = viewport.get("feeds", []) if isinstance(viewport, dict) else []
                            uses_camera = any(
                                feed == name or (
                                    isinstance(feed, dict)
                                    and str(feed.get("name") or feed.get("id") or "") == name
                                )
                                for feed in feeds
                            )
                            if uses_camera:
                                removed_slots.add(str(viewport.get("slot", "")))
                            else:
                                kept_viewports.append(viewport)
                        if not removed_slots:
                            continue
                        updated = dict(original)
                        updated["layout"] = "\n".join(
                            " ".join("." if slot in removed_slots else slot for slot in row)
                            for row in rows
                        )
                        updated["viewports"] = kept_viewports
                        await client.update_panel(panel_id, updated)
                        changed_panels.append((panel_id, original))
                    await client.delete_camera(name)
                except Exception as err:
                    for panel_id, original in reversed(changed_panels):
                        try:
                            await client.update_panel(panel_id, original)
                        except Exception:
                            _LOGGER.exception("Could not roll back panel %s after camera deletion failure", panel_id)
                    raise HomeAssistantError(
                        f"Could not delete camera '{name}'. Panel changes were rolled back where possible: {err}"
                    ) from err
            # Camera update/delete endpoints already trigger a renderer
            # reload when their configuration changes. A second explicit
            # reload here would restart all decoder sessions twice.
            await refresh(coordinator)

    async def handle_get_camera(call: ServiceCall) -> dict[str, Any]:
        name = call.data["name"].strip()
        coordinator = next(_iter_coordinators(hass, call, management=True))
        for camera in await coordinator.client.get_cameras():
            if isinstance(camera, dict) and str(camera.get("name", "")) == name:
                # RTSP credentials are returned only to an explicit UI request,
                # never stored in entity state or attributes.
                return {
                    "name": name,
                    "url": str(camera.get("url") or ""),
                    "fullscreen_url": str(camera.get("fullscreen_url") or ""),
                    "decoder": str(camera.get("decoder") or "auto"),
                }
        raise HomeAssistantError(f"Camera '{name}' was not found")

    async def handle_test_camera(call: ServiceCall) -> dict[str, Any]:
        coordinator = next(_iter_coordinators(hass, call, management=True))
        result = await coordinator.client.test_camera(call.data["name"])
        _LOGGER.info(
            "RTSP test for camera %s: ok=%s latency_ms=%s error=%s",
            call.data["name"], result.get("ok"), result.get("latency_ms"),
            "<details omitted>" if result.get("error") else None,
        )
        await refresh(coordinator)
        return result

    async def handle_manage_panel(call: ServiceCall) -> None:
        operation = call.data["operation"]
        panel_id = call.data["panel_id"].strip()
        if not panel_id:
            raise HomeAssistantError("panel_id must not be empty")
        panel = {
            key: call.data[key]
            for key in ("name", "layout", "viewports")
            if key in call.data
        }
        if operation in ("create", "update"):
            missing = [key for key in ("name", "layout", "viewports") if key not in panel]
            if missing:
                raise HomeAssistantError(f"{operation} panel requires: " + ", ".join(missing))
            if not str(panel["name"]).strip() or not str(panel["layout"]).strip():
                raise HomeAssistantError("Panel name and layout must not be empty")
            if not isinstance(panel["viewports"], list):
                raise HomeAssistantError("viewports must be a list")
        for coordinator in _iter_coordinators(hass, call, management=True):
            client = coordinator.client
            # WallVision may fall back to its first panel after Reload config.
            # Preserve the active panel across edits whenever it still exists.
            previous_active_panel = None
            if operation == "update":
                try:
                    status = await client.get_status()
                    previous_active_panel = status.get("active_panel")
                except Exception as err:
                    _LOGGER.warning(
                        "Could not read active panel before updating '%s': %s",
                        panel_id, err,
                    )
            if operation == "create":
                await client.create_panel(panel_id, panel)
            elif operation == "update":
                await client.update_panel(panel_id, panel)
            else:
                await client.delete_panel(panel_id)
            try:
                await coordinator.async_reload_config()
            except Exception as err:
                raise HomeAssistantError(
                    f"Panel '{panel_id}' was saved, but WallVision Reload config failed: {err}"
                ) from err
            if operation == "update" and previous_active_panel:
                try:
                    available_panels = {
                        str(item.get("id") if isinstance(item, dict) else item)
                        for item in await client.get_panels()
                    }
                    if str(previous_active_panel) in available_panels:
                        await client.activate_panel(str(previous_active_panel))
                        await refresh(coordinator)
                except Exception as err:
                    _LOGGER.warning(
                        "Panel '%s' was saved, but restoring active panel '%s' failed: %s",
                        panel_id, previous_active_panel, err,
                    )

    hass.services.async_register(
        DOMAIN, SERVICE_FULLSCREEN, handle_fullscreen,
        schema=vol.Schema({
            vol.Required(ATTR_CAMERA): cv.string,
            vol.Optional(ATTR_DURATION): vol.All(vol.Coerce(int), vol.Range(min=10, max=3600)),
            vol.Optional(ATTR_ENTRY_ID): cv.string,
        }),
    )
    hass.services.async_register(
        DOMAIN, SERVICE_SHOW_TV, handle_show_tv,
        schema=vol.Schema({vol.Optional(ATTR_ENTRY_ID): cv.string}),
    )
    hass.services.async_register(
        DOMAIN, SERVICE_RETURN_TV, handle_return_tv,
        schema=vol.Schema({vol.Optional(ATTR_ENTRY_ID): cv.string}),
    )
    hass.services.async_register(
        DOMAIN, SERVICE_SWITCH_PANEL, handle_switch_panel,
        schema=vol.Schema({
            vol.Required(ATTR_PANEL): cv.string,
            vol.Optional(ATTR_ENTRY_ID): cv.string,
        }),
    )
    hass.services.async_register(
        DOMAIN, "reorder_panels", handle_reorder_panels,
        schema=vol.Schema({
            vol.Required("order"): [cv.string],
            vol.Optional(ATTR_ENTRY_ID): cv.string,
        }),
    )
    hass.services.async_register(
        DOMAIN, SERVICE_SET_SPACING, handle_set_spacing,
        schema=vol.Schema({
            vol.Required(ATTR_SPACING): vol.All(vol.Coerce(int), vol.Range(min=0, max=20)),
            vol.Optional(ATTR_ENTRY_ID): cv.string,
        }),
    )

    hass.services.async_register(
        DOMAIN, "apply_config", handle_apply_config,
        schema=vol.Schema({
            vol.Required("bridge_url"): vol.All(cv.string, vol.Length(min=1, max=2048)),
            vol.Required("bridge_token"): vol.All(cv.string, vol.Length(min=1, max=512)),
            vol.Required("config_yaml"): vol.All(cv.string, vol.Length(min=1, max=1048576)),
        }),
    )
    hass.services.async_register(
        DOMAIN, "manage_camera", handle_manage_camera,
        schema=vol.Schema({
            vol.Required("operation"): vol.In(["create", "update", "delete"]),
            vol.Required("name"): cv.string,
            vol.Optional("url"): cv.string,
            vol.Optional("fullscreen_url"): cv.string,
            vol.Optional("decoder", default="auto"): vol.In(["auto", "hardware", "software"]),
            vol.Optional(ATTR_ENTRY_ID): cv.string,
        }),
    )
    hass.services.async_register(
        DOMAIN, "test_camera", handle_test_camera,
        schema=vol.Schema({
            vol.Required("name"): cv.string,
            vol.Optional(ATTR_ENTRY_ID): cv.string,
        }),
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN, "get_camera", handle_get_camera,
        schema=vol.Schema({
            vol.Required("name"): cv.string,
            vol.Optional(ATTR_ENTRY_ID): cv.string,
        }),
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN, "manage_panel", handle_manage_panel,
        schema=vol.Schema({
            vol.Required("operation"): vol.In(["create", "update", "delete"]),
            vol.Required("panel_id"): cv.string,
            vol.Optional("name"): cv.string,
            vol.Optional("layout"): cv.string,
            vol.Optional("viewports"): list,
            vol.Optional(ATTR_ENTRY_ID): cv.string,
        }),
    )
    _LOGGER.debug("Registered WallVision control and camera/panel management services")


# Legacy Python names retained for integrations that import these classes.
ViewpieCameraSnapshotView = WallVisionCameraSnapshotView
ViewpieIntegrationReleaseView = WallVisionIntegrationReleaseView
ViewpieRuntimeData = WallVisionRuntimeData
ViewpieApiClient = _WallVisionApiClient
