"""Sensor platform for nodered."""

from typing import Any

from homeassistant.components.text import RestoreText, TextMode
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_TEXT, HA_MAX_STATE_LENGTH
from .data import NodeRedConfigEntry
from .entity import NodeRedInputEntity, async_setup_discovery

# Nothing polls, and actions only queue a message to Node-RED
PARALLEL_UPDATES = 0

CONF_MAX_LENGTH = "max_length"
CONF_MIN_LENGTH = "min_length"
CONF_MODE = "mode"
CONF_PATTERN = "pattern"
CONF_STATE = "state"

DEFAULT_MODE = "text"
DEFAULT_MAX_LENGTH = 100
DEFAULT_MIN_LENGTH = 0


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: NodeRedConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the text platform."""

    async_setup_discovery(hass, config_entry, NodeRedText, async_add_entities)


# RestoreText types its restore data more narrowly than the wrapper that adds the
# value version, which reads back the same through as_dict()
class NodeRedText(NodeRedInputEntity, RestoreText):  # type: ignore[misc]
    """Node-RED text class."""

    _attr_native_value = None
    component = CONF_TEXT
    update_attrs = (
        *NodeRedInputEntity.update_attrs,
        "_attr_native_value",
    )

    async def async_get_restored_value(self) -> str | None:
        """Return the text saved before Home Assistant restarted, if any."""
        if last_text_data := await self.async_get_last_text_data():
            return last_text_data.native_value
        return None

    def default_value(self) -> str:
        """Use empty text, like input_text."""
        return ""

    def accept_value(self, value: str) -> str:
        """Return the value, or raise vol.Invalid if the limits or pattern reject it."""
        previous = self._attr_native_value
        self._attr_native_value = value
        try:
            self.validate_state()
        finally:
            self._attr_native_value = previous
        return value

    async def async_set_value(self, value: str) -> None:
        """Set new value."""
        self.apply_value_from_ha(value)

    def value_from_node_red(self, state: Any) -> str:
        """Use the state as a string, since HA measures the value's length."""
        return str(state)

    def update_discovery_config(self, settings: dict[str, Any]) -> None:
        """Update the entity config."""
        super().update_discovery_config(settings)

        self._attr_native_min = self._config.get(CONF_MIN_LENGTH, DEFAULT_MIN_LENGTH)
        cfg_max = self._config.get(CONF_MAX_LENGTH, DEFAULT_MAX_LENGTH)
        if isinstance(cfg_max, int) and cfg_max >= 0:
            self._attr_native_max = min(cfg_max, HA_MAX_STATE_LENGTH)
        else:
            self._attr_native_max = DEFAULT_MAX_LENGTH
        self._attr_pattern = self._config.get(CONF_PATTERN, None)
        self._attr_mode = TextMode(self._config.get(CONF_MODE, DEFAULT_MODE))
