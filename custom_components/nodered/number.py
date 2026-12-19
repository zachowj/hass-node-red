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
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_UNIT_OF_MEASUREMENT
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_CONFIG, CONF_NUMBER
from .entity import NodeRedInputEntity, async_setup_discovery

# Nothing polls, and actions only queue a message to Node-RED
PARALLEL_UPDATES = 0

_LOGGER = logging.getLogger(__name__)

CONF_MIN_VALUE = "min_value"
CONF_MAX_VALUE = "max_value"
CONF_STEP_VALUE = "step_value"
CONF_MODE = "mode"


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the number platform."""

    async_setup_discovery(hass, config_entry, NodeRedNumber, async_add_entities)


# RestoreNumber types its restore data more narrowly than the wrapper that adds the
# value version, which reads back the same through as_dict()
class NodeRedNumber(NodeRedInputEntity, RestoreNumber):  # type: ignore[misc]
    """Node-RED number class."""

    _attr_native_min_value = DEFAULT_MIN_VALUE
    _attr_native_max_value = DEFAULT_MAX_VALUE
    _attr_native_step = DEFAULT_STEP
    _attr_native_value = None
    _attr_mode = NumberMode.AUTO
    component = CONF_NUMBER
    update_attrs = (
        *NodeRedInputEntity.update_attrs,
        "_attr_native_value",
    )

    def __init__(
        self,
        hass: HomeAssistant,
        config: dict[str, Any],
        connection: ActiveConnection,
    ) -> None:
        """Initialize the number."""
        super().__init__(hass, config, connection)

        self._attr_native_min_value = self._config.get(
            CONF_MIN_VALUE, DEFAULT_MIN_VALUE
        )
        self._attr_native_max_value = self._config.get(
            CONF_MAX_VALUE, DEFAULT_MAX_VALUE
        )
        self._attr_native_step = self._config.get(CONF_STEP_VALUE, DEFAULT_STEP)
        self._attr_mode = self._config.get(CONF_MODE, NumberMode.AUTO)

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

    def _clamp_value(self) -> bool:
        """Move the value inside the limits, and return whether it changed."""
        if (value := self._attr_native_value) is None:
            return False
        clamped = self.accept_value(value)
        if clamped == value:
            return False
        self._attr_native_value = clamped
        return True

    @callback
    def _clamp_value_and_notify(self) -> bool:
        """Clamp the value after a limit change, and tell Node-RED if it moved."""
        if not self._clamp_value():
            return False
        self.send_value_change(self._attr_native_value)
        return True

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

    def update_config(self, msg: dict[str, Any]) -> None:
        """Update entity config. A null setting goes back to its default."""
        super().update_config(msg)
        config = msg.get(CONF_CONFIG, {})

        for key, attr, default in (
            (CONF_MIN_VALUE, "_attr_native_min_value", DEFAULT_MIN_VALUE),
            (CONF_MAX_VALUE, "_attr_native_max_value", DEFAULT_MAX_VALUE),
            (CONF_STEP_VALUE, "_attr_native_step", DEFAULT_STEP),
            (CONF_MODE, "_attr_mode", NumberMode.AUTO),
            (
                CONF_UNIT_OF_MEASUREMENT,
                "_attr_native_unit_of_measurement",
                None,
            ),
        ):
            if key in config:
                value = config[key]
                if value is None:
                    setattr(self, attr, default)
                elif value != "":  # not a truthiness check, 0 is a valid limit
                    setattr(self, attr, value)
        self._clamp_value_and_notify()

    @callback
    def handle_discovery_update(
        self, msg: dict[str, Any], connection: ActiveConnection
    ) -> None:
        """Apply re-discovery, then clamp the value to the new limits."""
        super().handle_discovery_update(msg, connection)
        # Clamp after the base class switches to the new connection
        if self._clamp_value_and_notify():
            self.async_write_ha_state()

    def update_discovery_config(self, msg: dict[str, Any]) -> None:
        """Update the entity config."""
        super().update_discovery_config(msg)

        self._attr_native_min_value = self._config.get(
            CONF_MIN_VALUE, DEFAULT_MIN_VALUE
        )
        self._attr_native_max_value = self._config.get(
            CONF_MAX_VALUE, DEFAULT_MAX_VALUE
        )
        self._attr_native_step = self._config.get(CONF_STEP_VALUE, DEFAULT_STEP)
        self._attr_mode = self._config.get(CONF_MODE, NumberMode.AUTO)
        self._attr_native_unit_of_measurement = self._config.get(
            CONF_UNIT_OF_MEASUREMENT
        )
