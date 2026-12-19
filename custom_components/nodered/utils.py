"""Helpers for node-red."""

from datetime import timedelta
from typing import Any

from awesomeversion import AwesomeVersion, AwesomeVersionException

from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.core import HomeAssistant
from homeassistant.helpers.json import JSONEncoder

from .const import CONTRIB_MIN_VERSION_NO_ECHO, CONTRIB_VERSION_DATA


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
