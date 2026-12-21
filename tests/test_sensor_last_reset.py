"""Tests for a sensor's last_reset, through the websocket API."""

from typing import Any

import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.typing import MockHAClientWebSocket, WebSocketGenerator

from homeassistant.core import HomeAssistant

ENTITY_ID = "sensor.nodered_n1"
LAST_RESET = "2020-01-01T00:00:00+00:00"
TOTAL = {"state_class": "total", "last_reset": LAST_RESET}


@pytest.fixture(name="client")
async def client_fixture(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    config_entry: MockConfigEntry,
) -> MockHAClientWebSocket:
    """Return a websocket client for the set-up integration."""
    _ = config_entry
    return await hass_ws_client(hass)


async def _discover(
    hass: HomeAssistant,
    client: MockHAClientWebSocket,
    msg_id: int,
    config: dict[str, Any],
) -> None:
    await client.send_json(
        {
            "id": msg_id,
            "type": "nodered/discovery",
            "component": "sensor",
            "server_id": "s1",
            "node_id": "n1",
            "state": 1,
            "config": config,
        }
    )
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()


def _last_reset(hass: HomeAssistant) -> str | None:
    state = hass.states.get(ENTITY_ID)
    assert state is not None
    return state.attributes.get("last_reset")


@pytest.mark.parametrize(
    "config",
    [
        pytest.param({"state_class": "total"}, id="not_sent"),
        pytest.param(
            {"state_class": "measurement", "last_reset": LAST_RESET}, id="unsupported"
        ),
        pytest.param(
            {"state_class": "total_increasing", "last_reset": LAST_RESET},
            id="total_increasing",
        ),
        pytest.param({}, id="no_state_class"),
    ],
)
async def test_rediscovery_clears_a_stale_last_reset(
    hass: HomeAssistant, client: MockHAClientWebSocket, config: dict[str, Any]
) -> None:
    """A last_reset that's gone or no longer supported isn't kept."""
    await _discover(hass, client, 1, TOTAL)
    assert _last_reset(hass) == LAST_RESET

    await _discover(hass, client, 2, config)

    assert _last_reset(hass) is None
    state = hass.states.get(ENTITY_ID)
    assert state is not None
    assert state.attributes.get("state_class") == config.get("state_class")


@pytest.mark.parametrize(
    "config",
    [
        pytest.param({"device_class": "timestamp"}, id="timestamp"),
        pytest.param({"state_class": "total_increasing"}, id="total_increasing"),
    ],
)
async def test_unsupported_last_reset_is_ignored_at_creation(
    hass: HomeAssistant,
    client: MockHAClientWebSocket,
    caplog: pytest.LogCaptureFixture,
    config: dict[str, Any],
) -> None:
    """Home Assistant only takes last_reset with state_class total."""
    await _discover(hass, client, 1, config | {"last_reset": LAST_RESET})

    assert _last_reset(hass) is None
    assert "ignoring last_reset" in caplog.text


async def test_rediscovery_replaces_last_reset(
    hass: HomeAssistant, client: MockHAClientWebSocket
) -> None:
    """A new last_reset takes the old one's place."""
    await _discover(hass, client, 1, TOTAL)

    await _discover(hass, client, 2, TOTAL | {"last_reset": "2023-01-02T03:04:05Z"})

    assert _last_reset(hass) == "2023-01-02T03:04:05+00:00"


async def test_unparsable_last_reset_is_dropped(
    hass: HomeAssistant,
    client: MockHAClientWebSocket,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """An unparsable last_reset is logged and the old one isn't kept."""
    await _discover(hass, client, 1, TOTAL)

    await _discover(hass, client, 2, TOTAL | {"last_reset": "not-a-date"})

    assert _last_reset(hass) is None
    assert "requires last_reset to be an iso date formatted string" in caplog.text
