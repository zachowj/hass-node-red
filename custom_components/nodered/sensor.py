"""Sensor platform for nodered."""

from datetime import UTC, date, datetime
import logging
from typing import Any

from dateutil import parser
import voluptuous as vol

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.const import CONF_STATE, CONF_UNIT_OF_MEASUREMENT, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_LAST_RESET, CONF_OPTIONS, CONF_SENSOR, CONF_STATE_CLASS
from .data import NodeRedConfigEntry
from .entity import (
    NodeRedEntity,
    Setting,
    async_setup_discovery,
    convert_options,
    known_class,
)
from .errors import InvalidSettingError
from .utils import contrib_supports_presence_available

# Read-only, and Node-RED pushes the state
PARALLEL_UPDATES = 0

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: NodeRedConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up sensor platform."""

    async_setup_discovery(hass, config_entry, NodeRedSensor, async_add_entities)


def _parse_last_reset(_entity: NodeRedEntity, last: str) -> datetime:
    """Parse last_reset."""
    try:
        return parser.parse(last)
    except (ValueError, TypeError, OverflowError) as err:
        raise InvalidSettingError("invalid_last_reset", value=last) from err


class NodeRedSensor(NodeRedEntity, SensorEntity):
    """Node-RED Sensor class."""

    component = CONF_SENSOR
    device_classes = SensorDeviceClass
    update_attrs = (
        *NodeRedEntity.update_attrs,
        "_attr_native_value",
    )
    settings = (
        *NodeRedEntity.settings,
        Setting(
            CONF_STATE_CLASS,
            "_attr_state_class",
            convert=lambda entity, value: known_class(
                entity, CONF_STATE_CLASS, SensorStateClass, value
            ),
        ),
        Setting(CONF_LAST_RESET, "_attr_last_reset", convert=_parse_last_reset),
        Setting(CONF_OPTIONS, "_attr_options", convert=convert_options),
        # Replaces the common entry: a sensor converts from its native unit
        Setting(CONF_UNIT_OF_MEASUREMENT, "_attr_native_unit_of_measurement"),
    )

    def __init__(
        self,
        hass: HomeAssistant,
        config: dict[str, Any],
        connection: ActiveConnection | None = None,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(hass, config, connection)
        # No reading yet: unavailable once presence-available applies
        if CONF_STATE not in config and contrib_supports_presence_available(
            hass, connection
        ):
            self._attr_available = False

    def convert_state(
        self, state: str | float | None
    ) -> datetime | date | float | int | str | bool | None:
        """Convert state if needed."""
        if state is None:
            return None

        if self.device_class in [
            SensorDeviceClass.TIMESTAMP,
            SensorDeviceClass.DATE,
        ]:
            # Accept numeric timestamps (seconds or milliseconds) as well as
            # ISO date strings. Numeric timestamps are often sent as integers
            # (ms since epoch) by Node-RED/JS environments.
            ts: float | None = None
            if isinstance(state, (int, float)):
                ts = float(state)
            elif isinstance(state, str):
                s = state.strip()
                # Accept numeric strings (ints or floats)
                if s.lstrip("-+").replace(".", "", 1).isdigit():
                    try:
                        ts = float(s)
                    except ValueError:
                        ts = None

            if ts is not None:
                # Heuristic: treat large numbers as milliseconds
                if ts > 1e11:
                    seconds = ts / 1000.0
                else:
                    seconds = ts
                try:
                    parsed = datetime.fromtimestamp(seconds, tz=UTC)
                except (OverflowError, OSError, ValueError) as err:
                    raise self._invalid_date(state) from err
                else:
                    if self.device_class == SensorDeviceClass.DATE:
                        return parsed.date()
                    return parsed

            # Fallback to ISO parsing for string states
            if not isinstance(state, str):
                raise self._invalid_date(state)
            try:
                parsed = parser.parse(state)
            except (ValueError, TypeError) as err:
                raise self._invalid_date(state) from err
            else:
                if self.device_class == SensorDeviceClass.DATE:
                    return parsed.date()
                return parsed

        return state

    def _invalid_date(self, state: str | float) -> vol.Invalid:
        """Return the error for a state that can't be parsed for the device class."""
        return vol.Invalid(
            f"'{state}' is not a valid {self.device_class}", path=[CONF_STATE]
        )

    def update_entity_state_attributes(self, msg: dict[str, Any]) -> None:
        """Update entity state attributes."""
        super().update_entity_state_attributes(msg)
        # Only update native value when a state key is present; this avoids
        # overwriting existing values when messages only include attributes.
        if CONF_STATE in msg:
            self._attr_native_value = self.convert_state(msg.get(CONF_STATE))

    def _fit_value(self) -> bool:
        """Show unknown if the reading doesn't fit the new settings.

        Node-RED is never sent value_change: a sensor's reading is only its own.
        """
        try:
            self.validate_state()
        except vol.Invalid as err:
            _LOGGER.debug(
                "Dropping the reading of %s until the next one: %s", self.entity_id, err
            )
            self._attr_native_value = None
        return False

    def _drop_unsupported_settings(self) -> None:
        """Clear a last_reset that the state_class doesn't allow."""
        # Home Assistant raises when writing the state of any other sensor with one
        if (
            getattr(self, "_attr_last_reset", None) is not None
            and self.state_class != SensorStateClass.TOTAL
        ):
            _LOGGER.warning(
                "Sensor %s (node ID: %s) provided last_reset but state_class is %s; "
                "ignoring last_reset",
                self._attr_name,
                self._node_id,
                self.state_class,
            )
            self._attr_last_reset = None

    def entity_category_mapper(self, category: str) -> None | EntityCategory:
        """Map Node-RED category to Home Assistant entity category."""
        if category == "config":
            _LOGGER.warning(
                # The name isn't set while settings are being checked
                "Sensor (node ID: %s) has category 'config' which is not supported",
                self._node_id,
            )
        if category == "diagnostic":
            return EntityCategory.DIAGNOSTIC
        return None
