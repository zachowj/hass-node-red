"""Sensor platform for nodered."""

from datetime import time
from typing import Any

from dateutil import parser
import voluptuous as vol

from homeassistant.components.time import TimeEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ICON, CONF_STATE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity
from homeassistant.util import dt as dt_util

from .const import CONF_CONFIG, CONF_TIME, TIME_ICON
from .entity import NodeRedInputEntity, async_setup_discovery


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the time platform."""

    async_setup_discovery(hass, config_entry, NodeRedTime, async_add_entities)


def _convert_string_to_time(value: str) -> time:
    """Convert string to time."""
    try:
        return parser.parse(value).time()
    except (ValueError, TypeError, OverflowError) as err:
        raise vol.Invalid(f"'{value}' is not a valid time", path=[CONF_STATE]) from err


class NodeRedTime(NodeRedInputEntity, TimeEntity, RestoreEntity):
    """Node-RED time class."""

    _attr_native_value = None
    component = CONF_TIME
    update_attrs = (
        *NodeRedInputEntity.update_attrs,
        "_attr_native_value",
    )

    async def async_get_restored_value(self) -> time | None:
        """Return the time saved before Home Assistant restarted, if any."""
        if (value := await self.async_get_saved_value()) is not None:
            return value
        # Saved before the value was saved with its version
        if last_state := await self.async_get_last_state():
            return dt_util.parse_time(last_state.state)
        return None

    def default_value(self) -> time:
        """Use midnight, like input_datetime."""
        return time(0, 0)

    async def async_set_value(self, value: time) -> None:
        """Set new value."""
        self.apply_value_from_ha(value)

    def value_to_node_red(self, value: time) -> str:
        """Send the time as an ISO string."""
        return value.isoformat()

    def value_from_node_red(self, state: Any) -> time:
        """Parse the state as a time."""
        return _convert_string_to_time(state)

    def update_discovery_config(self, msg: dict[str, Any]) -> None:
        """Update the entity config."""
        super().update_discovery_config(msg)

        self._attr_icon = msg[CONF_CONFIG].get(CONF_ICON, TIME_ICON)
