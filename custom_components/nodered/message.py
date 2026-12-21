"""Where settings and values sit in a websocket message from Node-RED."""

from typing import Any

from homeassistant.const import CONF_STATE

from .const import CONF_ATTRIBUTES, CONF_AVAILABLE, CONF_CONFIG, CONF_VERSION

_VALUE_KEYS = (CONF_STATE, CONF_VERSION, CONF_ATTRIBUTES, CONF_AVAILABLE)


def split_message(
    msg: dict[str, Any],
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """Return the message's settings, if it has any, and its values."""
    values = {key: msg[key] for key in _VALUE_KEYS if key in msg}
    return msg.get(CONF_CONFIG), values
