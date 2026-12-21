"""Sensor platform for nodered."""

import logging
from typing import Any

import voluptuous as vol

from homeassistant.components.number import RestoreNumber
from homeassistant.components.number.const import (
    DEFAULT_MAX_VALUE,
    DEFAULT_MIN_VALUE,
    DEFAULT_STEP,
    NumberMode,
)
from homeassistant.const import CONF_UNIT_OF_MEASUREMENT
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_NUMBER
from .data import NodeRedConfigEntry
from .entity import NodeRedInputEntity, Setting, async_setup_discovery

# Nothing polls, and actions only queue a message to Node-RED
PARALLEL_UPDATES = 0

_LOGGER = logging.getLogger(__name__)

CONF_MIN_VALUE = "min_value"
CONF_MAX_VALUE = "max_value"
CONF_STEP_VALUE = "step_value"
CONF_MODE = "mode"


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: NodeRedConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the number platform."""

    async_setup_discovery(hass, config_entry, NodeRedNumber, async_add_entities)


# RestoreNumber types its restore data more narrowly than the wrapper that adds the
# value version, which reads back the same through as_dict()
class NodeRedNumber(NodeRedInputEntity, RestoreNumber):  # type: ignore[misc]
    """Node-RED number class."""

    _attr_native_value = None
    component = CONF_NUMBER
    update_attrs = (
        *NodeRedInputEntity.update_attrs,
        "_attr_native_value",
    )
    settings = (
        *NodeRedInputEntity.settings,
        Setting(CONF_MIN_VALUE, "_attr_native_min_value", DEFAULT_MIN_VALUE),
        Setting(CONF_MAX_VALUE, "_attr_native_max_value", DEFAULT_MAX_VALUE),
        Setting(CONF_STEP_VALUE, "_attr_native_step", DEFAULT_STEP),
        Setting(CONF_MODE, "_attr_mode", NumberMode.AUTO),
        # Replaces the common entry: a number converts from its native unit
        Setting(CONF_UNIT_OF_MEASUREMENT, "_attr_native_unit_of_measurement"),
    )

    async def async_set_native_value(self, value: float) -> None:
        """Set new value."""
        self.apply_value_from_ha(value)

    def value_from_node_red(self, state: Any) -> float:
        """Parse a string state, since HA's unit conversion needs a number."""
        if isinstance(state, (int, float)):
            return state
        return float(vol.Coerce(float)(state))

    def accept_value(self, value: float) -> float:
        """Return the value moved inside the limits."""
        return max(self._attr_native_min_value, min(value, self._attr_native_max_value))

    def _fit_value(self) -> None:
        """Move the value inside new limits, and tell Node-RED if it moved."""
        if (value := self._attr_native_value) is None:
            return
        if (clamped := self.accept_value(value)) != value:
            self._attr_native_value = clamped
            self.send_value_change(clamped)

    async def async_get_restored_value(self) -> float | None:
        """Return the number saved before Home Assistant restarted, if any.

        The saved number is kept while the entity is unavailable, so it's used
        whatever the last state was.
        """
        if last_number_data := await self.async_get_last_number_data():
            return last_number_data.native_value
        return None

    def default_value(self) -> float:
        """Use the minimum, like input_number."""
        return self.native_min_value
