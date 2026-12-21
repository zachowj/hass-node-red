"""Binary sensor platform for nodered."""

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.components.lock import LockState
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.const import CONF_STATE, STATE_HOME, STATE_OPEN
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_BINARY_SENSOR
from .data import NodeRedConfigEntry
from .entity import NodeRedEntity, async_setup_discovery
from .utils import contrib_supports_presence_available, parse_on_state

# Read-only, and Node-RED pushes the state
PARALLEL_UPDATES = 0

# States that mean on for a binary sensor, as well as Home Assistant's booleans
EXTRA_ON_STATES = (STATE_OPEN, STATE_HOME, LockState.UNLOCKED)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: NodeRedConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up sensor platform."""

    async_setup_discovery(hass, config_entry, NodeRedBinarySensor, async_add_entities)


class NodeRedBinarySensor(NodeRedEntity, BinarySensorEntity):
    """Node-RED binary-sensor class."""

    component = CONF_BINARY_SENSOR
    device_classes = BinarySensorDeviceClass
    update_attrs = (
        *NodeRedEntity.update_attrs,
        "_attr_is_on",
    )

    def __init__(
        self,
        hass: HomeAssistant,
        config: dict[str, Any],
        connection: ActiveConnection | None = None,
    ) -> None:
        """Initialize the binary sensor."""
        super().__init__(hass, config, connection)
        if CONF_STATE in config:
            self._attr_is_on = _parse_state(config[CONF_STATE])
        else:
            self._attr_is_on = None
            # No reading yet: unavailable once presence-available applies
            if contrib_supports_presence_available(hass, connection):
                self._attr_available = False

    def update_entity_state_attributes(self, msg: dict[str, Any]) -> None:
        """Update entity state attributes."""
        super().update_entity_state_attributes(msg)
        if CONF_STATE in msg:
            self._attr_is_on = _parse_state(msg[CONF_STATE])


def _parse_state(value: Any) -> bool | None:
    """Return whether a state from Node-RED means on, or None for no state."""
    if isinstance(value, str) and value.lower().strip() in EXTRA_ON_STATES:
        return True
    return parse_on_state(value)
