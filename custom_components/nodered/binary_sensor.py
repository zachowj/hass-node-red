"""Binary sensor platform for nodered."""

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.components.lock import LockState
from homeassistant.const import CONF_STATE, STATE_HOME, STATE_OPEN
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_BINARY_SENSOR
from .data import NodeRedConfigEntry
from .entity import NodeRedEntity, async_setup_discovery
from .utils import parse_on_state
from .values import Value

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
    values = (
        *NodeRedEntity.values,
        Value(
            CONF_STATE,
            "_attr_is_on",
            lambda _entity, value: _parse_state(value),
        ),
    )
    unavailable_until_read = True


def _parse_state(value: Any) -> bool | None:
    """Return whether a state from Node-RED means on, or None for no state."""
    if isinstance(value, str) and value.lower().strip() in EXTRA_ON_STATES:
        return True
    return parse_on_state(value)
