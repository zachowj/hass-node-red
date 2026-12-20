"""Tests for Node-RED time entity."""

from datetime import time as dt_time
from typing import Any

import pytest
import voluptuous as vol

from custom_components.nodered.const import (
    CONF_CONFIG,
    CONF_NODE_ID,
    CONF_SERVER_ID,
    CONF_TIME,
)
from custom_components.nodered.entity import NodeRedBidirectionalEntity
from custom_components.nodered.time import NodeRedTime, _convert_string_to_time
from homeassistant.const import CONF_ICON, CONF_ID, CONF_STATE
from homeassistant.core import HomeAssistant
from tests.helpers import FakeConnection, add_entry_with_data


def test_convert_string_to_time_various() -> None:
    """Valid strings should convert appropriately."""
    assert _convert_string_to_time("12:34:56") == dt_time(12, 34, 56)
    # Full datetime string with date/time zone should still extract time (tz stripped)
    assert _convert_string_to_time("2023-08-01T09:10:11Z") == dt_time(9, 10, 11)
    # Time string with offset should also return naive time with same clock time
    assert _convert_string_to_time("2023-08-01T09:10:11+02:00") == dt_time(9, 10, 11)


def test_convert_string_with_milliseconds_and_spaces() -> None:
    """Time strings with milliseconds and surrounding whitespace should parse."""
    assert _convert_string_to_time(" 09:10:11.123 ") == dt_time(9, 10, 11, 123000)


def test_convert_string_with_microseconds() -> None:
    """Time strings with microseconds should parse correctly."""
    assert _convert_string_to_time("09:10:11.123456") == dt_time(9, 10, 11, 123456)


@pytest.mark.parametrize(
    "value",
    [
        pytest.param("not-a-time", id="invalid_string"),
        pytest.param(12345, id="number"),
    ],
)
def test_convert_string_to_time_rejects_invalid(value: Any) -> None:
    """A value that can't be parsed as a time is rejected."""
    with pytest.raises(vol.Invalid, match="is not a valid time"):
        _convert_string_to_time(value)


def test_node_red_time_update_state_and_discovery(
    hass: HomeAssistant, fake_connection: FakeConnection
) -> None:
    """Updating entity state and discovery config sets attributes correctly."""
    add_entry_with_data(hass)
    config: dict[str, Any] = {
        CONF_ID: "mid-1",
        CONF_SERVER_ID: "s1",
        CONF_NODE_ID: "n1",
        CONF_CONFIG: {},
    }
    nrt = NodeRedTime(hass, config, fake_connection)

    # Initially no native value
    assert nrt._attr_native_value is None

    # Update state with a time string
    nrt.update_entity_state_attributes({CONF_STATE: "01:02:03"})
    assert nrt._attr_native_value == dt_time(1, 2, 3)

    # Update state with timezone-aware datetime string -> naive time expected
    nrt.update_entity_state_attributes({CONF_STATE: "2023-08-01T09:10:11Z"})
    assert nrt._attr_native_value == dt_time(9, 10, 11)

    # Discovery config without icon leaves it to Home Assistant
    nrt.update_discovery_config({CONF_CONFIG: {}})
    assert nrt._attr_icon is None

    # Discovery config with icon overrides
    nrt.update_discovery_config({CONF_CONFIG: {CONF_ICON: "mdi:clock"}})
    assert nrt._attr_icon == "mdi:clock"


def test_class_attributes() -> None:
    """Class-level attributes should be set correctly."""
    assert issubclass(NodeRedTime, NodeRedBidirectionalEntity)
    assert NodeRedTime.component == CONF_TIME
