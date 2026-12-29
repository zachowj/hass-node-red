"""Sensor platform for nodered."""

import re
from typing import Any

from homeassistant.components.text import RestoreText, TextMode
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_TEXT, HA_MAX_STATE_LENGTH
from .data import NodeRedConfigEntry
from .entity import (
    NodeRedEntity,
    NodeRedInputEntity,
    Setting,
    async_setup_discovery,
    convert_setting,
    number_setting,
)
from .errors import InvalidSettingError
from .values import InputValue, value_only

# Nothing polls, and actions only queue a message to Node-RED
PARALLEL_UPDATES = 0

CONF_MAX_LENGTH = "max_length"
CONF_MIN_LENGTH = "min_length"
CONF_MODE = "mode"
CONF_PATTERN = "pattern"
CONF_STATE = "state"

DEFAULT_MAX_LENGTH = 100
DEFAULT_MIN_LENGTH = 0


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: NodeRedConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the text platform."""

    async_setup_discovery(hass, config_entry, NodeRedText, async_add_entities)


def _convert_max_length(_entity: NodeRedEntity, value: Any) -> int:
    """Cap the length at what Home Assistant can hold."""
    if isinstance(value, int) and value >= 0:
        return min(value, HA_MAX_STATE_LENGTH)
    return DEFAULT_MAX_LENGTH


def _convert_pattern(_entity: NodeRedEntity, value: Any) -> Any:
    """Compile the pattern now, as writing the state with a bad one raises."""
    try:
        re.compile(value)
    except (re.error, TypeError, OverflowError) as err:
        raise InvalidSettingError("invalid_pattern", pattern=value, error=err) from err
    return value


def _convert_mode(_entity: NodeRedEntity, value: Any) -> TextMode:
    return convert_setting(CONF_MODE, TextMode, value)


# RestoreText types its restore data more narrowly than the wrapper that adds the
# value version, which reads back the same through as_dict()
class NodeRedText(NodeRedInputEntity, RestoreText):  # type: ignore[misc]
    """Node-RED text class."""

    _attr_native_value: str | None = None
    component = CONF_TEXT

    def _accept_text(self, value: str) -> str:
        """Return the value, or raise vol.Invalid if the limits or pattern reject it."""
        previous = self._attr_native_value
        self._attr_native_value = value
        try:
            self.validate_state()
        finally:
            self._attr_native_value = previous
        return value

    values = (
        *NodeRedInputEntity.values,
        # A string, since HA measures the value's length
        InputValue(
            CONF_STATE,
            "_attr_native_value",
            value_only(str),
            accept=_accept_text,
            # Like input_text
            default=lambda _entity: "",
        ),
    )
    settings = (
        *NodeRedInputEntity.settings,
        number_setting(CONF_MIN_LENGTH, "_attr_native_min", DEFAULT_MIN_LENGTH),
        Setting(
            CONF_MAX_LENGTH,
            "_attr_native_max",
            DEFAULT_MAX_LENGTH,
            convert=_convert_max_length,
        ),
        Setting(CONF_PATTERN, "_attr_pattern", convert=_convert_pattern),
        Setting(CONF_MODE, "_attr_mode", TextMode.TEXT, convert=_convert_mode),
    )

    def _check_settings(self, values: dict[str, Any]) -> None:
        """Check the lengths against each other."""
        self._check_range(values, CONF_MIN_LENGTH, CONF_MAX_LENGTH)

    async def async_get_restored_value(self) -> str | None:
        """Return the text saved before Home Assistant restarted, if any."""
        if last_text_data := await self.async_get_last_text_data():
            return last_text_data.native_value
        return None

    async def async_set_value(self, value: str) -> None:
        """Set new value."""
        self.apply_value_from_ha(value)
