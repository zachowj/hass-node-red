"""Tests for tracking which connections each Node-RED server uses."""

from typing import Any

import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.typing import MockHAClientWebSocket, WebSocketGenerator

from custom_components.nodered.const import CONF_CONTRIB_VERSION, DOMAIN
from custom_components.nodered.utils import async_server_contrib_versions
from homeassistant.core import HomeAssistant


@pytest.fixture(name="config_entry", autouse=True)
async def config_entry_fixture(hass: HomeAssistant) -> MockConfigEntry:
    """Set up the integration."""
    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def _send(client: MockHAClientWebSocket, msg: dict[str, Any]) -> None:
    await client.send_json_auto_id(msg)
    assert (await client.receive_json())["success"]


async def _announce(client: MockHAClientWebSocket, version: str) -> None:
    await _send(client, {"type": "nodered/version", CONF_CONTRIB_VERSION: version})


async def _discover(client: MockHAClientWebSocket, server_id: str) -> None:
    await _send(
        client,
        {
            "type": "nodered/discovery",
            "component": "sensor",
            "server_id": server_id,
            "node_id": "node",
            "state": 1,
        },
    )


async def test_versions_are_kept_per_server(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Each server gets the version its own connection announced, if any."""
    assert async_server_contrib_versions(hass) == {}
    new = await hass_ws_client(hass)
    old = await hass_ws_client(hass)
    silent = await hass_ws_client(hass)
    await _announce(new, "0.90.0")
    await _announce(old, "0.80.3")
    # Announcing doesn't say which server it is
    assert async_server_contrib_versions(hass) == {}

    await _discover(new, "new")
    await _discover(old, "old")
    await _discover(silent, "silent")

    assert async_server_contrib_versions(hass) == {
        "new": ["0.90.0"],
        "old": ["0.80.3"],
        "silent": [None],
    }


async def test_server_is_forgotten_when_its_last_connection_closes(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Connections sharing a server ID are tracked separately."""
    first = await hass_ws_client(hass)
    second = await hass_ws_client(hass)
    await _announce(first, "0.80.3")
    await _announce(second, "0.90.0")
    await _discover(first, "server")
    await _discover(second, "server")
    # Later messages don't add the connection again
    await _discover(second, "server")
    assert async_server_contrib_versions(hass) == {"server": ["0.80.3", "0.90.0"]}

    await first.close()
    await hass.async_block_till_done()
    assert async_server_contrib_versions(hass) == {"server": ["0.90.0"]}

    await second.close()
    await hass.async_block_till_done()
    assert async_server_contrib_versions(hass) == {}


async def test_connection_is_still_tracked_after_reload(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    config_entry: MockConfigEntry,
) -> None:
    """Reloading the entry keeps the open connections, and closing still clears."""
    client = await hass_ws_client(hass)
    await _announce(client, "0.90.0")
    await _discover(client, "server")

    assert await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done()
    assert async_server_contrib_versions(hass) == {"server": ["0.90.0"]}

    await client.close()
    await hass.async_block_till_done()
    assert async_server_contrib_versions(hass) == {}


@pytest.mark.parametrize(
    "msg",
    [
        pytest.param({"type": "nodered/entity", "node_id": "node"}, id="entity"),
        pytest.param(
            {"type": "nodered/entity/update_config", "node_id": "node"},
            id="update_config",
        ),
        pytest.param(
            {"type": "nodered/webhook", "name": "hook", "webhook_id": "hook-id"},
            id="webhook",
        ),
    ],
)
async def test_other_messages_track_the_server(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, msg: dict[str, Any]
) -> None:
    """A server without entities is tracked too."""
    client = await hass_ws_client(hass)
    await _send(client, {**msg, "server_id": "server"})
    assert async_server_contrib_versions(hass) == {"server": [None]}
