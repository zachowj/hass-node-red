"""Helpers for node-red."""

from datetime import timedelta
from typing import Any

from awesomeversion import AwesomeVersion, AwesomeVersionException
import voluptuous as vol

from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv, device_registry as dr
from homeassistant.helpers.json import JSONEncoder

from .const import CONTRIB_MIN_VERSION_NO_ECHO, CONTRIB_VERSION_DATA, DOMAIN


def parse_on_state(value: Any) -> bool | None:
    """Return whether a state from Node-RED means on, or None for no state.

    Uses Home Assistant's boolean values; anything else is off.
    """
    if value is None:
        return None
    try:
        return cv.boolean(value)
    except vol.Invalid:
        return False


def contrib_announced_version(
    hass: HomeAssistant, connection: ActiveConnection | None
) -> bool:
    """Return True when contrib on this connection announced its package version."""
    return id(connection) in hass.data.get(CONTRIB_VERSION_DATA, {})


def contrib_supports_presence_available(
    hass: HomeAssistant, connection: ActiveConnection | None
) -> bool:
    """Whether presence-available semantics apply to this connection's messages."""
    return contrib_announced_version(hass, connection)


def contrib_version_at_least(
    hass: HomeAssistant, connection: ActiveConnection | None, version: str
) -> bool:
    """Whether contrib on this connection announced at least this version.

    A version that wasn't announced or can't be compared counts as older.
    """
    announced = hass.data.get(CONTRIB_VERSION_DATA, {}).get(id(connection))
    if announced is None:
        return False
    try:
        return AwesomeVersion(announced) >= version
    except AwesomeVersionException:
        return False


def contrib_echoes_value_change(
    hass: HomeAssistant, connection: ActiveConnection | None
) -> bool:
    """Whether contrib on this connection sends value_change back as an update."""
    return not contrib_version_at_least(hass, connection, CONTRIB_MIN_VERSION_NO_ECHO)


class NodeRedJSONEncoder(JSONEncoder):
    """JSONEncoder that supports timedelta objects and falls back to the Home Assistant Encoder."""

    def default(self, o: Any) -> Any:
        """Convert timedelta objects.

        Hand other objects to the Home Assistant JSONEncoder.
        """
        if isinstance(o, timedelta):
            return o.total_seconds()

        return JSONEncoder.default(self, o)


@callback
def async_get_device(
    hass: HomeAssistant, device_registry: dr.DeviceRegistry, node_id: str
) -> dr.DeviceEntry | None:
    """Return the Node-RED config entry's device for the node id."""
    identifier = (DOMAIN, node_id)
    # Home Assistant before 2026.8 has no async_get_device_by_identifier
    if not hasattr(device_registry, "async_get_device_by_identifier"):
        return device_registry.async_get_device({identifier})
    for entry in hass.config_entries.async_entries(DOMAIN):
        device = device_registry.async_get_device_by_identifier(
            identifier, entry.entry_id
        )
        if device is not None:
            return device
    return None
