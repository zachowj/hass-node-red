"""Tests for Node-RED number settings, through the websocket API."""

from typing import Any

import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.typing import MockHAClientWebSocket, WebSocketGenerator

from homeassistant.core import HomeAssistant

ENTITY_ID = "number.nodered_n1"
NODE = {"server_id": "s1", "node_id": "n1"}
DISCOVERY = {"type": "nodered/discovery", "component": "number"}
UPDATE_CONFIG = {"type": "nodered/entity/update_config"}

SETTINGS = {
    "min_value": 20,
    "max_value": 300,
    "step_value": 15,
    "mode": "slider",
    "unit_of_measurement": "mph",
    "icon": "mdi:test-icon",
}
APPLIED = {
    "min": 20,
    "max": 300,
    "step": 15,
    "mode": "slider",
    "unit_of_measurement": "mph",
    "icon": "mdi:test-icon",
}
DEFAULTS = {
    "min": 0.0,
    "max": 100.0,
    "step": 1.0,
    "mode": "auto",
    "unit_of_measurement": None,
    "icon": None,
}


@pytest.fixture(name="client")
async def client_fixture(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    config_entry: MockConfigEntry,
) -> MockHAClientWebSocket:
    """Return a websocket client for the set-up integration."""
    _ = config_entry
    return await hass_ws_client(hass)


async def _send(
    hass: HomeAssistant, client: MockHAClientWebSocket, msg: dict[str, Any]
) -> dict[str, Any]:
    """Send a message for the node and return its reply."""
    await client.send_json(msg | NODE)
    # Input entities also send events
    while (reply := await client.receive_json())["type"] != "result":
        pass
    await hass.async_block_till_done()
    return reply


def _settings(hass: HomeAssistant) -> dict[str, Any]:
    """Return the number's settings as Home Assistant shows them."""
    state = hass.states.get(ENTITY_ID)
    assert state is not None
    return {key: state.attributes.get(key) for key in DEFAULTS}


@pytest.mark.parametrize(
    "msg",
    [
        pytest.param(UPDATE_CONFIG, id="update_config"),
        pytest.param(DISCOVERY, id="rediscovery"),
    ],
)
async def test_settings_are_applied(
    hass: HomeAssistant, client: MockHAClientWebSocket, msg: dict[str, Any]
) -> None:
    """Settings sent after creation are applied."""
    await _send(hass, client, {"id": 1, **DISCOVERY})
    assert _settings(hass) == DEFAULTS

    assert (await _send(hass, client, {"id": 2, "config": SETTINGS, **msg}))["success"]

    assert _settings(hass) == APPLIED


async def test_settings_are_applied_at_creation(
    hass: HomeAssistant, client: MockHAClientWebSocket
) -> None:
    """Settings sent with the first discovery are applied."""
    await _send(hass, client, {"id": 1, "config": SETTINGS, **DISCOVERY})

    assert _settings(hass) == APPLIED


@pytest.mark.parametrize(
    ("msg", "expected"),
    [
        pytest.param(UPDATE_CONFIG, APPLIED | {"step": 10}, id="update_config"),
        pytest.param(DISCOVERY, DEFAULTS | {"step": 10}, id="rediscovery"),
    ],
)
async def test_omitted_settings(
    hass: HomeAssistant,
    client: MockHAClientWebSocket,
    msg: dict[str, Any],
    expected: dict[str, Any],
) -> None:
    """update_config keeps an omitted setting, re-discovery puts it back."""
    await _send(hass, client, {"id": 1, "config": SETTINGS, **DISCOVERY})

    await _send(hass, client, {"id": 2, "config": {"step_value": 10}, **msg})

    assert _settings(hass) == expected


async def test_update_config_zero_is_a_limit(
    hass: HomeAssistant, client: MockHAClientWebSocket
) -> None:
    """0 is a setting, not an empty field."""
    await _send(hass, client, {"id": 1, "config": SETTINGS, "state": 50, **DISCOVERY})

    await _send(
        hass,
        client,
        {"id": 2, "config": {"min_value": 0, "max_value": 0}, **UPDATE_CONFIG},
    )

    assert _settings(hass) == APPLIED | {"min": 0, "max": 0}
    state = hass.states.get(ENTITY_ID)
    assert state is not None
    assert state.state == "0"


async def test_failed_update_config_leaves_settings_as_they_were(
    hass: HomeAssistant, client: MockHAClientWebSocket
) -> None:
    """A change that fails part way is undone."""
    await _send(hass, client, {"id": 1, "config": SETTINGS, "state": 50, **DISCOVERY})
    changes = {"icon": "mdi:other", "max_value": 500, "min_value": "low"}

    reply = await _send(hass, client, {"id": 2, "config": changes, **UPDATE_CONFIG})
    assert not reply["success"]
    # Writes the state again
    await _send(hass, client, {"id": 3, "type": "nodered/entity", "available": True})

    assert _settings(hass) == APPLIED
