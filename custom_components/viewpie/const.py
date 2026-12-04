"""
WallVision Home Assistant integration constants.
SPDX-License-Identifier: Apache-2.0
"""
from __future__ import annotations

from datetime import timedelta

DOMAIN = "viewpie"

CONF_HOST = "host"
CONF_PORT = "port"
CONF_API_KEY = "api_key"
CONF_RESTART_TOKEN = "restart_token"
DEFAULT_PORT = 8080
DEFAULT_NAME = "Viewpie"

API_STATUS = "/api/status"
API_PAUSE = "/api/pause"
API_RESUME = "/api/resume"
API_GRID = "/api/grid"
API_TV_SHOW = "/api/tv/show"
API_TV_RETURN = "/api/tv/return"
API_FULLSCREEN = "/api/fullscreen"
API_SETTINGS = "/api/settings"
API_PANELS = "/api/panels"
API_PANELS_ACTIVATE = "/api/panels/{panel_id}/activate"
API_CAMERAS = "/api/cameras"
API_RELOAD = "/api/reload"
API_RESTART = "/api/restart"
API_UPDATE_CHECK = "/api/update/check"
API_UPDATE_STATUS = "/api/update/status"
API_UPDATE_INSTALL = "/api/update/install"

PLATFORMS: list[str] = [
    "switch",
    "select",
    "number",
    "button",
    "sensor",
    "binary_sensor",
]

UPDATE_INTERVAL = timedelta(seconds=10)
REQUEST_TIMEOUT_SECONDS = 10

SERVICE_FULLSCREEN = "fullscreen"
SERVICE_SHOW_TV = "show_tv"
SERVICE_RETURN_TV = "return_tv"
SERVICE_SWITCH_PANEL = "switch_panel"
SERVICE_SET_SPACING = "set_spacing"

ATTR_CAMERA = "camera"
ATTR_DURATION = "duration"
ATTR_PANEL = "panel"
ATTR_SPACING = "spacing"
ATTR_ENTRY_ID = "entry_id"

OPTION_GRID = "Grid"
