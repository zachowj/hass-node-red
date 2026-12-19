"""Tests for the diagnostics download."""

from http import HTTPStatus
import json
from typing import Any

import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.typing import (
    ClientSessionGenerator,
    MockHAClientWebSocket,
    WebSocketGenerator,
)

from custom_components.nodered.const import CONF_CONTRIB_VERSION, DOMAIN, VERSION
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component


@pytest.fixture(name="config_entry", autouse=True)
async def config_entry_fixture(hass: HomeAssistant) -> MockConfigEntry:
    """Set up the integration and diagnostics."""
    assert await async_setup_component(hass, "diagnostics", {})
    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def _send(client: MockHAClientWebSocket, msg: dict[str, Any]) -> None:
    await client.send_json_auto_id(msg)
    assert (await client.receive_json())["success"]


async def _discover(
    hass: HomeAssistant, client: MockHAClientWebSocket, node_id: str, **extra: Any
) -> None:
    await _send(
        client,
        {
            "type": "nodered/discovery",
            "component": "sensor",
            "server_id": "server",
            "node_id": node_id,
            "config": {"name": node_id},
            **extra,
        },
    )
    await hass.async_block_till_done()


async def _download(
    hass_client: ClientSessionGenerator, entry: MockConfigEntry
) -> dict[str, Any]:
    """Download the diagnostics as the frontend does."""
    client = await hass_client()
    response = await client.get(f"/api/diagnostics/config_entry/{entry.entry_id}")
    assert response.status == HTTPStatus.OK
    return (await response.json())["data"]


async def test_server_with_contrib_version_and_entities(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    hass_ws_client: WebSocketGenerator,
    config_entry: MockConfigEntry,
) -> None:
    """Each server lists its contrib version and entities, also once it's gone."""
    client = await hass_ws_client(hass)
    await _send(client, {"type": "nodered/version", CONF_CONTRIB_VERSION: "0.90.0"})
    await _discover(hass, client, "temp", state=21, attributes={"b": 1, "a": 2})
    await _discover(hass, client, "empty", state=None)
    await _discover(hass, client, "button", component="button")

    entities = [
        {
            "entity_id": "sensor.temp",
            "node_id": "temp",
            "component": "sensor",
            "available": True,
            "state": "set",
            "attributes": ["a", "b"],
            "config": {"name": "temp"},
        },
        {
            "entity_id": "sensor.empty",
            "node_id": "empty",
            "component": "sensor",
            "available": True,
            "state": "unknown",
            "attributes": [],
            "config": {"name": "empty"},
        },
        {
            "entity_id": "button.button",
            "node_id": "button",
            "component": "button",
            "available": True,
            "state": "unknown",
            "attributes": [],
            "config": {"name": "button"},
        },
    ]
    assert await _download(hass_client, config_entry) == {
        "companion_version": VERSION,
        "contrib_versions": ["0.90.0"],
        "servers": [
            {
                "server_id": "server",
                "connections": [{"contrib_version": "0.90.0"}],
                "entities": entities,
            }
        ],
        "inactive_entities": [],
        "webhook_count": 0,
    }

    await client.close()
    await hass.async_block_till_done()

    # A button goes unavailable with its connection
    entities[2] |= {"available": False, "state": "unavailable"}
    data = await _download(hass_client, config_entry)
    assert data["contrib_versions"] == []
    assert data["servers"] == [
        {"server_id": "server", "connections": [], "entities": entities}
    ]


async def test_private_data_is_left_out(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    hass_ws_client: WebSocketGenerator,
    config_entry: MockConfigEntry,
) -> None:
    """States, attribute values, picture URLs and webhook IDs aren't included."""
    client = await hass_ws_client(hass)
    await _discover(
        hass,
        client,
        "node",
        state="secret-state",
        attributes={"location": "secret-attribute"},
        config={"name": "Name", "entity_picture": "http://host/secret-picture"},
    )
    await _send(
        client,
        {
            "type": "nodered/webhook",
            "server_id": "server",
            "name": "hook",
            "webhook_id": "secret-webhook",
        },
    )

    data = await _download(hass_client, config_entry)

    assert "secret" not in json.dumps(data)
    assert data["webhook_count"] == 1
    assert data["servers"][0]["entities"][0]["config"] == {
        "name": "Name",
        "entity_picture": "**REDACTED**",
    }


async def test_inactive_entities(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    hass_ws_client: WebSocketGenerator,
    config_entry: MockConfigEntry,
) -> None:
    """Entities that are disabled or not registered again are listed apart."""
    client = await hass_ws_client(hass)
    for node_id in ("disabled", "leftover", "live"):
        await _discover(hass, client, node_id, state=1)
    er.async_get(hass).async_update_entity(
        "sensor.disabled", disabled_by=er.RegistryEntryDisabler.USER
    )
    assert await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done()
    await _discover(hass, client, "disabled", state=1)
    await _discover(hass, client, "live", state=1)

    data = await _download(hass_client, config_entry)

    assert [e["entity_id"] for e in data["servers"][0]["entities"]] == ["sensor.live"]
    assert sorted(data["inactive_entities"], key=lambda e: e["entity_id"]) == [
        {
            "entity_id": "sensor.disabled",
            "unique_id": "nodered-server-disabled",
            "disabled_by": "user",
        },
        {
            "entity_id": "sensor.leftover",
            "unique_id": "nodered-server-leftover",
            "disabled_by": None,
        },
    ]


async def test_entry_not_loaded(
    hass: HomeAssistant,
    hass_client: ClientSessionGenerator,
    config_entry: MockConfigEntry,
) -> None:
    """Diagnostics can be downloaded while the entry isn't loaded."""
    assert await hass.config_entries.async_unload(config_entry.entry_id)

    assert await _download(hass_client, config_entry) == {
        "companion_version": VERSION,
        "contrib_versions": [],
        "servers": [],
        "inactive_entities": [],
        "webhook_count": 0,
    }
