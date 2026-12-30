"""Websocket tests for nodered/info and advertised features."""

from typing import Any

import pytest
from pytest_homeassistant.common import MockConfigEntry, async_capture_events
from pytest_homeassistant.typing import MockHAClientWebSocket, WebSocketGenerator

from custom_components.nodered.const import (
    CONTRIB_FEATURES_DATA,
    CONTRIB_VERSION_DATA,
    DOMAIN,
    VERSION,
)
from custom_components.nodered.diagnostics import async_get_config_entry_diagnostics
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant

INFO = {"type": "nodered/info", "contrib_version": "1.1.0", "features": []}


async def _send(client: MockHAClientWebSocket, message: dict[str, Any]) -> Any:
    await client.send_json_auto_id(message)
    return await client.receive_json()


async def test_info_replies_with_version_and_features(
    client: MockHAClientWebSocket,
) -> None:
    """The reply lists the integration's version and features."""
    resp = await _send(client, dict(INFO))

    assert resp["success"]
    assert resp["result"] == {"version": VERSION, "features": ["values"]}


async def test_info_stores_version_and_features_until_disconnect(
    hass: HomeAssistant, client: MockHAClientWebSocket
) -> None:
    """What contrib announced is kept for its connection, and only that long."""
    assert (await _send(client, INFO | {"features": ["something_new"]}))["success"]

    assert list(hass.data[CONTRIB_VERSION_DATA].values()) == ["1.1.0"]
    assert list(hass.data[CONTRIB_FEATURES_DATA].values()) == [["something_new"]]

    await client.close()
    await hass.async_block_till_done()

    assert not hass.data[CONTRIB_VERSION_DATA]
    assert not hass.data[CONTRIB_FEATURES_DATA]


async def test_info_alone_announces_the_contrib_version(
    hass: HomeAssistant, client: MockHAClientWebSocket
) -> None:
    """Contrib that only sends nodered/info gets the current handling."""
    assert (await _send(client, dict(INFO)))["success"]

    assert (
        await _send(
            client,
            {
                "type": "nodered/discovery",
                "component": "sensor",
                "server_id": "s1",
                "node_id": "n1",
                "config": {"name": "No State"},
            },
        )
    )["success"]
    await hass.async_block_till_done()

    # Only legacy contrib gets unknown here rather than unavailable
    assert hass.states.get("sensor.no_state").state == STATE_UNAVAILABLE

    diagnostics = await async_get_config_entry_diagnostics(
        hass, hass.config_entries.async_entries(DOMAIN)[0]
    )
    assert diagnostics["contrib_versions"] == ["1.1.0"]


@pytest.mark.parametrize("missing", ["contrib_version", "features"])
async def test_info_requires_both_fields(
    client: MockHAClientWebSocket, missing: str
) -> None:
    """A message without contrib's version or features is rejected."""
    message = {key: value for key, value in INFO.items() if key != missing}

    resp = await _send(client, message)

    assert resp["error"]["code"] == "invalid_format"


async def test_info_is_admin_only(
    hass: HomeAssistant,
    client: MockHAClientWebSocket,
    hass_ws_client: WebSocketGenerator,
    hass_read_only_access_token: str,
) -> None:
    """A user who isn't an admin can't call it."""
    read_only = await hass_ws_client(hass, hass_read_only_access_token)

    resp = await _send(read_only, dict(INFO))

    assert resp["error"]["code"] == "unauthorized"


async def test_loaded_event_lists_features(hass: HomeAssistant) -> None:
    """The loaded event tells contrib what a reload brought."""
    events = async_capture_events(hass, DOMAIN)
    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert [event.data for event in events] == [
        {"type": "loaded", "version": VERSION, "features": ["values"]}
    ]
