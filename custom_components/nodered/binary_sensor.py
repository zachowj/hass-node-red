"""Binary sensor platform for nodered."""

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_STATE, STATE_HOME, STATE_ON, STATE_OPEN
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_BINARY_SENSOR
from .entity import NodeRedEntity, async_setup_discovery
from .utils import contrib_supports_presence_available

try:
    from homeassistant.components.lock.const import LockState

    STATE_UNLOCKED: str = LockState.UNLOCKED
except ImportError:
    # Fallback for older Home Assistant versions
    STATE_UNLOCKED = "unlocked"

# Read-only, and Node-RED pushes the state
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up sensor platform."""

    async_setup_discovery(hass, config_entry, NodeRedBinarySensor, async_add_entities)


class NodeRedBinarySensor(NodeRedEntity, BinarySensorEntity):
    """Node-RED binary-sensor class."""

    on_states = (
        "1",
        "true",
        "yes",
        "enable",
        STATE_ON,
        STATE_OPEN,
        STATE_HOME,
        STATE_UNLOCKED,
    )
    component = CONF_BINARY_SENSOR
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
            self._attr_is_on = self._evaluate_sensor_state(config[CONF_STATE])
        else:
            self._attr_is_on = None
            # No reading yet: unavailable once presence-available applies
            if contrib_supports_presence_available(hass, connection):
                self._attr_available = False

    def update_entity_state_attributes(self, msg: dict[str, Any]) -> None:
        """Update entity state attributes."""
        super().update_entity_state_attributes(msg)
        if CONF_STATE in msg:
            self._attr_is_on = self._evaluate_sensor_state(msg[CONF_STATE])

    def _evaluate_sensor_state(self, value: Any) -> Any:
        """Parse state."""
        if value is None:
            return None
        if isinstance(value, bool):
            return value
        if isinstance(value, str):
            value = value.lower().strip()
            if value in NodeRedBinarySensor.on_states:
                return True
        elif isinstance(value, (int, float)):
            return value != 0

        return False
