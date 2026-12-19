"""Helpers for node-red."""

from datetime import timedelta
import logging
from typing import Any

from awesomeversion import AwesomeVersion, AwesomeVersionException

from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.json import JSONEncoder

from .const import (
    CONTRIB_MIN_VERSION_NO_ECHO,
    CONTRIB_VERSION_DATA,
    DOMAIN,
    LOST_SERVERS_DATA,
    SERVER_CONNECTIONS_DATA,
)
from .discovery import async_server_has_entities

_LOGGER = logging.getLogger(__name__)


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


@callback
def _log_server_lost(hass: HomeAssistant, server_id: str) -> None:
    """Log once that a server with entities is gone, unless HA is stopping."""
    lost: set[str] = hass.data.setdefault(LOST_SERVERS_DATA, set())
    if (
        hass.is_stopping
        or server_id in lost
        or not async_server_has_entities(hass, server_id)
    ):
        return
    lost.add(server_id)
    _LOGGER.info("Lost connection to Node-RED server %s", server_id)


@callback
def async_track_server(
    hass: HomeAssistant, connection: ActiveConnection, server_id: str
) -> None:
    """Remember that a Node-RED server uses this connection, until it closes.

    Kept in hass.data like the contrib versions, as the connection outlives a
    reload of the config entry.
    """
    key = (DOMAIN, server_id)
    if key in connection.subscriptions:
        return

    servers: dict[str, list[int]] = hass.data.setdefault(SERVER_CONNECTIONS_DATA, {})
    connection_id = id(connection)
    servers.setdefault(server_id, []).append(connection_id)

    @callback
    def untrack() -> None:
        servers[server_id].remove(connection_id)
        if not servers[server_id]:
            del servers[server_id]
            _log_server_lost(hass, server_id)

    connection.subscriptions[key] = untrack


@callback
def async_log_server_reconnected(hass: HomeAssistant, server_id: str) -> None:
    """Log that a Node-RED server is back, if its loss was logged."""
    lost: set[str] = hass.data.get(LOST_SERVERS_DATA, set())
    if server_id in lost:
        lost.remove(server_id)
        _LOGGER.info("Reconnected to Node-RED server %s", server_id)


@callback
def async_server_contrib_versions(hass: HomeAssistant) -> dict[str, list[str | None]]:
    """Return the contrib version on each open connection, by server.

    The version is None for a connection that hasn't announced one.
    """
    servers: dict[str, list[int]] = hass.data.get(SERVER_CONNECTIONS_DATA, {})
    versions: dict[int, str] = hass.data.get(CONTRIB_VERSION_DATA, {})
    return {
        server_id: [versions.get(connection_id) for connection_id in connection_ids]
        for server_id, connection_ids in servers.items()
    }


class NodeRedJSONEncoder(JSONEncoder):
    """JSONEncoder that supports timedelta objects and falls back to the Home Assistant Encoder."""

    def default(self, o: Any) -> Any:
        """Convert timedelta objects.

        Hand other objects to the Home Assistant JSONEncoder.
        """
        if isinstance(o, timedelta):
            return o.total_seconds()

        return JSONEncoder.default(self, o)
