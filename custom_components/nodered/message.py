"""Where settings and values sit in a websocket message from Node-RED."""

from typing import Any

import voluptuous as vol

from homeassistant.const import CONF_STATE

from .const import (
    CONF_ATTRIBUTES,
    CONF_AVAILABLE,
    CONF_CONFIG,
    CONF_VALUES,
    CONF_VERSION,
)

_VALUE_KEYS = (CONF_STATE, CONF_VERSION, CONF_ATTRIBUTES, CONF_AVAILABLE)

# What a message can put at the root or in ``values``
VALUES_SCHEMA: dict[Any, Any] = {
    vol.Optional(CONF_STATE): vol.Any(bool, str, int, float, None),
    vol.Optional(CONF_ATTRIBUTES): dict,
}


def unpack_values(msg: dict[str, Any]) -> None:
    """Move what is in ``values`` to the root, which the rest reads.

    Raises vol.Invalid for a message that uses both places.
    """
    if CONF_VALUES not in msg:
        return
    if any(marker.schema in msg for marker in VALUES_SCHEMA):
        error = "Send state and attributes in values or at the root, not both"
        raise vol.Invalid(error, path=[CONF_VALUES])
    msg.update(msg.pop(CONF_VALUES))


def split_message(
    msg: dict[str, Any],
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """Return the message's settings, if it has any, and its values."""
    values = {key: msg[key] for key in _VALUE_KEYS if key in msg}
    return msg.get(CONF_CONFIG), values
