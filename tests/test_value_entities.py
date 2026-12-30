"""Websocket tests shared by the number, text, select and time entities."""

from collections.abc import Callable
from time import monotonic
from typing import Any
from unittest.mock import patch

import pytest
from pytest_homeassistant.common import (
    MockConfigEntry,
    async_capture_events,
    mock_restore_cache_with_extra_data,
)
from pytest_homeassistant.typing import MockHAClientWebSocket, WebSocketGenerator

from custom_components.nodered.const import DOMAIN, ECHO_TIMEOUT
from custom_components.nodered.discovery import async_get_entity
from homeassistant.const import EVENT_STATE_CHANGED, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant, State

VALUE_ENTITIES = [
    pytest.param("number", {}, 5, "5", id="number"),
    pytest.param("text", {}, "hello", "hello", id="text"),
    pytest.param("select", {"options": ["a", "b"]}, "b", "b", id="select"),
    pytest.param("time", {}, "12:34:00", "12:34:00", id="time"),
]


async def _setup_nodered(hass: HomeAssistant) -> None:
    config_entry = MockConfigEntry(domain=DOMAIN, data={})
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()


def _sync(value: Any, version: int) -> list[dict[str, Any]]:
    """Return the events expected when the companion sends an entity_sync."""
    return [
        {
            "type": "entity_sync",
            "version": version,
            "payload": [{"type": "state", "value": value}],
            "values": {"state": value},
        }
    ]


async def _discover(
    client: MockHAClientWebSocket, msg: dict[str, Any]
) -> list[dict[str, Any]]:
    """Send a discovery message and return the events sent for it."""
    await client.send_json({"id": 1, "type": "nodered/discovery"} | msg)
    # The ping's reply comes after anything sent while handling the discovery
    await client.send_json({"id": 2, "type": "ping"})
    events = []
    while (resp := await client.receive_json())["type"] != "pong":
        if resp["type"] == "event":
            events.append(resp["event"])
        else:
            assert resp["success"]
    return events


@pytest.mark.parametrize(("component", "config", "value", "expected"), VALUE_ENTITIES)
@pytest.mark.parametrize(
    "update",
    [
        pytest.param({"available": False}, id="available"),
        pytest.param({"attributes": {"foo": "bar"}}, id="attributes"),
    ],
)
async def test_update_without_state_keeps_value(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    *,
    component: str,
    config: dict[str, Any],
    value: Any,
    expected: str,
    update: dict[str, Any],
) -> None:
    """An update without state leaves the value as it was."""
    await _setup_nodered(hass)
    client = await hass_ws_client(hass)
    entity_id = f"{component}.value_entity"

    await client.send_json(
        {
            "id": 1,
            "type": "nodered/discovery",
            "component": component,
            "server_id": "s1",
            "node_id": "n1",
            "config": {"name": "Value Entity", **config},
            "state": value,
        }
    )
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()

    await client.send_json(
        {"id": 2, "type": "nodered/entity", "server_id": "s1", "node_id": "n1"} | update
    )
    assert (await client.receive_json())["success"]
    await client.send_json(
        {
            "id": 3,
            "type": "nodered/entity",
            "server_id": "s1",
            "node_id": "n1",
            "available": True,
        }
    )
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()

    state = hass.states.get(entity_id)
    assert state is not None
    assert state.state == expected


@pytest.mark.parametrize(
    ("component", "config", "expected", "events"),
    [
        pytest.param("number", {}, "0.0", _sync(0.0, 1), id="number"),
        pytest.param("number", {"min_value": 10}, "10", _sync(10, 1), id="number_min"),
        pytest.param("text", {}, "", _sync("", 1), id="text"),
        pytest.param(
            "text", {"min_length": 2}, STATE_UNKNOWN, [], id="text_min_length"
        ),
        pytest.param(
            "text", {"pattern": "[a-z]+"}, STATE_UNKNOWN, [], id="text_pattern"
        ),
        pytest.param(
            "select", {"options": ["a", "b"]}, "a", _sync("a", 1), id="select"
        ),
        pytest.param("time", {}, "00:00:00", _sync("00:00:00", 1), id="time"),
    ],
)
async def test_discovery_without_state_uses_default(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    *,
    component: str,
    config: dict[str, Any],
    expected: str,
    events: list[dict[str, Any]],
) -> None:
    """Without a value at discovery or a restored state, the helper default is used."""
    await _setup_nodered(hass)
    client = await hass_ws_client(hass)

    assert (
        await _discover(
            client,
            {
                "component": component,
                "server_id": "s1",
                "node_id": "n1",
                "config": {"name": "Value Entity", **config},
            },
        )
        == events
    )
    await hass.async_block_till_done()

    state = hass.states.get(f"{component}.value_entity")
    assert state is not None
    assert state.state == expected


@pytest.mark.parametrize(("component", "config", "value", "expected"), VALUE_ENTITIES)
async def test_null_state_update_is_rejected(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    *,
    component: str,
    config: dict[str, Any],
    value: Any,
    expected: str,
) -> None:
    """An update with a null state is rejected and the value is kept."""
    await _setup_nodered(hass)
    client = await hass_ws_client(hass)

    await client.send_json(
        {
            "id": 1,
            "type": "nodered/discovery",
            "component": component,
            "server_id": "s1",
            "node_id": "n1",
            "config": {"name": "Value Entity", **config},
            "state": value,
        }
    )
    assert (await client.receive_json())["success"]

    await client.send_json(
        {
            "id": 2,
            "type": "nodered/entity",
            "server_id": "s1",
            "node_id": "n1",
            "state": None,
        }
    )
    resp = await client.receive_json()
    assert not resp["success"]
    assert resp["error"]["code"] == "invalid_format"
    await hass.async_block_till_done()

    state = hass.states.get(f"{component}.value_entity")
    assert state is not None
    assert state.state == expected


@pytest.mark.parametrize(
    ("component", "config"),
    [pytest.param(*p.values[:2], id=p.id) for p in VALUE_ENTITIES],
)
async def test_null_state_discovery_is_rejected(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    component: str,
    config: dict[str, Any],
) -> None:
    """Discovery with a null state is rejected and no entity is created."""
    await _setup_nodered(hass)
    client = await hass_ws_client(hass)

    await client.send_json(
        {
            "id": 1,
            "type": "nodered/discovery",
            "component": component,
            "server_id": "s1",
            "node_id": "n1",
            "config": {"name": "Value Entity", **config},
            "state": None,
        }
    )
    resp = await client.receive_json()
    assert not resp["success"]
    assert resp["error"]["code"] == "invalid_format"
    await hass.async_block_till_done()

    assert hass.states.get(f"{component}.value_entity") is None


DISCOVERY_VALUES = {p.values[0]: p.values[2:] for p in VALUE_ENTITIES}

RESTORED_ENTITIES = [
    pytest.param(
        "number",
        {},
        "7",
        {
            "native_value": 7,
            "native_min_value": 0,
            "native_max_value": 100,
            "native_step": 1,
            "native_unit_of_measurement": None,
        },
        7,
        id="number",
    ),
    pytest.param(
        "text",
        {},
        "restored",
        {"native_value": "restored", "native_min": 0, "native_max": 100},
        "restored",
        id="text",
    ),
    pytest.param("select", {"options": ["a", "b"]}, "a", {}, "a", id="select"),
    pytest.param("time", {}, "07:30:00", {}, "07:30:00", id="time"),
]


async def _discover_with_restored_state(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    *,
    component: str,
    config: dict[str, Any],
    restored: str,
    extra_data: dict[str, Any],
    discovery: dict[str, Any],
) -> tuple[State | None, list[dict[str, Any]]]:
    """Discover an entity that has a restored state.

    Returns its state and the events sent for the discovery.
    """
    entity_id = f"{component}.value_entity"
    mock_restore_cache_with_extra_data(hass, [(State(entity_id, restored), extra_data)])
    await _setup_nodered(hass)
    client = await hass_ws_client(hass)

    events = await _discover(
        client,
        {
            "component": component,
            "server_id": "s1",
            "node_id": "n1",
            "config": {"name": "Value Entity", **config},
        }
        | discovery,
    )
    await hass.async_block_till_done()
    return hass.states.get(entity_id), events


@pytest.mark.parametrize(
    ("component", "config", "restored", "extra_data", "synced"), RESTORED_ENTITIES
)
async def test_restored_state_used_without_discovery_value(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    *,
    component: str,
    config: dict[str, Any],
    restored: str,
    extra_data: dict[str, Any],
    synced: Any,
) -> None:
    """Without a value at discovery, the restored state is used and synced."""
    state, events = await _discover_with_restored_state(
        hass,
        hass_ws_client,
        component=component,
        config=config,
        restored=restored,
        extra_data=extra_data,
        discovery={},
    )
    assert state is not None
    assert state.state == restored
    assert events == _sync(synced, 0)


@pytest.mark.parametrize(
    ("component", "config", "restored", "extra_data", "synced"), RESTORED_ENTITIES
)
async def test_discovery_value_wins_over_restored_state(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    *,
    component: str,
    config: dict[str, Any],
    restored: str,
    extra_data: dict[str, Any],
    synced: Any,
) -> None:
    """The value sent at discovery is used instead of the restored state."""
    value, expected = DISCOVERY_VALUES[component]
    state, events = await _discover_with_restored_state(
        hass,
        hass_ws_client,
        component=component,
        config=config,
        restored=restored,
        extra_data=extra_data,
        discovery={"state": value},
    )
    assert state is not None
    assert state.state == expected
    assert events == []


@pytest.mark.parametrize(
    ("config", "expected", "events"),
    [
        pytest.param({"max_length": 5}, "", _sync("", 1), id="max_length"),
        pytest.param({"pattern": "[0-9]+"}, STATE_UNKNOWN, [], id="pattern"),
    ],
)
async def test_restored_text_that_breaks_the_limits_is_dropped(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    config: dict[str, Any],
    expected: str,
    events: list[dict[str, Any]],
) -> None:
    """A restored text value the current config rejects falls back to the default."""
    state, sent = await _discover_with_restored_state(
        hass,
        hass_ws_client,
        component="text",
        config=config,
        restored="restored",
        extra_data={"native_value": "restored", "native_min": 0, "native_max": 100},
        discovery={},
    )
    assert state is not None
    assert state.state == expected
    assert sent == events


@pytest.mark.parametrize(
    "config",
    [
        pytest.param({}, id="missing"),
        pytest.param({"options": []}, id="empty"),
    ],
)
async def test_select_discovery_without_options_is_rejected(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    config: dict[str, Any],
) -> None:
    """Discovery of a select without options is rejected and no entity is created."""
    await _setup_nodered(hass)
    client = await hass_ws_client(hass)

    await client.send_json(
        {
            "id": 1,
            "type": "nodered/discovery",
            "component": "select",
            "server_id": "s1",
            "node_id": "n1",
            "config": {"name": "Value Entity", **config},
        }
    )
    resp = await client.receive_json()
    assert not resp["success"]
    assert resp["error"]["code"] == "invalid_config"
    await hass.async_block_till_done()

    assert hass.states.get("select.value_entity") is None


@pytest.mark.parametrize(
    ("component", "config", "value"),
    [pytest.param(*p.values[:3], id=p.id) for p in VALUE_ENTITIES],
)
@pytest.mark.parametrize(
    ("rediscovery", "available"),
    [
        pytest.param({"available": False}, False, id="unavailable"),
        pytest.param({}, True, id="no_available"),
    ],
)
async def test_rediscovery_uses_available(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    *,
    component: str,
    config: dict[str, Any],
    value: Any,
    rediscovery: dict[str, Any],
    available: bool,
) -> None:
    """Re-discovery of an existing entity uses available from the message."""
    await _setup_nodered(hass)
    client = await hass_ws_client(hass)
    discovery = {
        "type": "nodered/discovery",
        "component": component,
        "server_id": "s1",
        "node_id": "n1",
        "config": {"name": "Value Entity", **config},
        "state": value,
    }

    await client.send_json({"id": 1} | discovery)
    assert (await client.receive_json())["success"]
    await client.send_json(
        {
            "id": 2,
            "type": "nodered/entity",
            "server_id": "s1",
            "node_id": "n1",
            "available": False,
        }
    )
    assert (await client.receive_json())["success"]

    await client.send_json({"id": 3} | discovery | rediscovery)
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()

    state = hass.states.get(f"{component}.value_entity")
    assert state is not None
    assert (state.state != STATE_UNAVAILABLE) is available


async def _send(
    client: MockHAClientWebSocket, msg: dict[str, Any]
) -> list[dict[str, Any]]:
    """Send a message and return the event messages sent while handling it."""
    await client.send_json(msg)
    # The ping's reply comes after anything sent while handling the message
    await client.send_json({"id": msg["id"] + 1, "type": "ping"})
    events = []
    while (resp := await client.receive_json())["type"] != "pong":
        if resp["type"] == "event":
            events.append(resp)
        else:
            assert resp["success"]
    return events


NUMBER_DISCOVERY = {
    "type": "nodered/discovery",
    "component": "number",
    "server_id": "s1",
    "node_id": "n1",
    "config": {"name": "Value Entity"},
    "state": 5,
}


@pytest.mark.parametrize(
    ("limits", "expected", "events"),
    [
        pytest.param(
            {"min_value": 10},
            "10",
            [
                {
                    "type": "value_change",
                    "version": 2,
                    "value": 10,
                    "values": {"state": 10},
                }
            ],
            id="min_raised",
        ),
        pytest.param(
            {"max_value": 3},
            "3",
            [
                {
                    "type": "value_change",
                    "version": 2,
                    "value": 3,
                    "values": {"state": 3},
                }
            ],
            id="max_lowered",
        ),
        pytest.param({"min_value": 1, "max_value": 9}, "5", [], id="still_inside"),
    ],
)
@pytest.mark.parametrize(
    ("make_msg", "event_id"),
    [
        pytest.param(
            lambda limits: {
                "id": 3,
                "type": "nodered/entity/update_config",
                "server_id": "s1",
                "node_id": "n1",
                "config": limits,
            },
            1,
            id="update_config",
        ),
        pytest.param(
            lambda limits: (
                NUMBER_DISCOVERY
                | {"id": 3, "config": {"name": "Value Entity", **limits}}
            ),
            3,
            id="rediscovery",
        ),
    ],
)
async def test_number_limit_change_clamps_value(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    *,
    limits: dict[str, Any],
    expected: str,
    events: list[dict[str, Any]],
    make_msg: Callable[[dict[str, Any]], dict[str, Any]],
    event_id: int,
) -> None:
    """A limit change moves the value inside the limits and sends value_change."""
    await _setup_nodered(hass)
    client = await hass_ws_client(hass)
    assert await _send(client, {"id": 1} | NUMBER_DISCOVERY) == []

    sent = await _send(client, make_msg(limits))
    await hass.async_block_till_done()

    # Re-discovery moves the subscription, so the event goes to its id
    assert sent == [{"id": event_id, "type": "event", "event": e} for e in events]
    state = hass.states.get("number.value_entity")
    assert state is not None
    assert state.state == expected


async def test_restored_number_outside_the_limits_is_clamped(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """A restored number outside the discovery limits is clamped and synced."""
    state, events = await _discover_with_restored_state(
        hass,
        hass_ws_client,
        component="number",
        config={"min_value": 10},
        restored="7",
        extra_data={
            "native_value": 7,
            "native_min_value": 0,
            "native_max_value": 100,
            "native_step": 1,
            "native_unit_of_measurement": None,
        },
        discovery={},
    )
    assert state is not None
    assert state.state == "10"
    assert events == _sync(10, 1)


@pytest.mark.parametrize(
    ("component", "config", "service", "data", "expected", "value"),
    [
        pytest.param(
            "number", {}, "number.set_value", {"value": 7}, "7.0", 7.0, id="number"
        ),
        pytest.param(
            "text", {}, "text.set_value", {"value": "bye"}, "bye", "bye", id="text"
        ),
        pytest.param(
            "select",
            {"options": ["a", "b"]},
            "select.select_option",
            {"option": "a"},
            "a",
            "a",
            id="select",
        ),
        pytest.param(
            "time",
            {},
            "time.set_value",
            {"time": "05:06:07"},
            "05:06:07",
            "05:06:07",
            id="time",
        ),
    ],
)
async def test_set_from_ha_applies_value(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    *,
    component: str,
    config: dict[str, Any],
    service: str,
    data: dict[str, Any],
    expected: str,
    value: Any,
) -> None:
    """A value set in HA shows straight away and is sent as value_change."""
    await _setup_nodered(hass)
    client = await hass_ws_client(hass)
    initial = {"number": 5, "text": "hello", "select": "b", "time": "12:34:00"}
    await _discover(
        client,
        {
            "component": component,
            "server_id": "s1",
            "node_id": "n1",
            "config": {"name": "Value Entity", **config},
            "state": initial[component],
        },
    )
    entity_id = f"{component}.value_entity"
    domain, action = service.split(".")

    await hass.services.async_call(
        domain, action, {"entity_id": entity_id, **data}, blocking=True
    )

    state = hass.states.get(entity_id)
    assert state is not None
    assert state.state == expected
    resp = await client.receive_json()
    assert resp == {
        "id": 1,
        "type": "event",
        "event": {
            "type": "value_change",
            "version": 2,
            "value": value,
            "values": {"state": value},
        },
    }


async def _set_number_twice_from_ha(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    contrib_version: str | None,
) -> MockHAClientWebSocket:
    """Discover a number at 5, then set it to 1 and 2 from HA."""
    await _setup_nodered(hass)
    client = await hass_ws_client(hass)
    if contrib_version is not None:
        await _send(
            client,
            {"id": 1, "type": "nodered/version", "contrib_version": contrib_version},
        )
    assert await _send(client, {"id": 3} | NUMBER_DISCOVERY) == []
    for value in (1, 2):
        await hass.services.async_call(
            "number",
            "set_value",
            {"entity_id": "number.value_entity", "value": value},
            blocking=True,
        )
    return client


async def _echo(client: MockHAClientWebSocket, msg_id: int, value: Any) -> None:
    """Send contrib's echo of a value_change."""
    await _send(
        client,
        {
            "id": msg_id,
            "type": "nodered/entity",
            "server_id": "s1",
            "node_id": "n1",
            "state": value,
        },
    )


@pytest.mark.parametrize("contrib_version", [None, "0.83.0", "not-a-version"])
async def test_older_contrib_echo_of_an_older_value_is_skipped(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    contrib_version: str | None,
) -> None:
    """An echo doesn't step the value back while a newer one is on its way."""
    client = await _set_number_twice_from_ha(hass, hass_ws_client, contrib_version)
    changes = async_capture_events(hass, EVENT_STATE_CHANGED)

    await _echo(client, 10, 1)
    assert hass.states.get("number.value_entity").state == "2.0"
    await _echo(client, 20, 2)
    assert hass.states.get("number.value_entity").state == "2.0"
    assert changes == []


@pytest.mark.parametrize("contrib_version", ["0.84.0", "dev"])
async def test_newer_contrib_update_is_never_skipped(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    contrib_version: str,
) -> None:
    """Contrib that doesn't echo has every state applied."""
    client = await _set_number_twice_from_ha(hass, hass_ws_client, contrib_version)

    await _echo(client, 10, 1)
    assert hass.states.get("number.value_entity").state == "1"


async def test_update_from_node_red_between_echoes_is_applied(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """A real update is applied, and the last echo then matches contrib again."""
    client = await _set_number_twice_from_ha(hass, hass_ws_client, None)

    await _echo(client, 10, 7)
    assert hass.states.get("number.value_entity").state == "7"
    await _echo(client, 20, 1)
    assert hass.states.get("number.value_entity").state == "7"
    await _echo(client, 30, 2)
    assert hass.states.get("number.value_entity").state == "2"


async def test_echo_is_forgotten_after_the_timeout(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """A value whose echo never came doesn't hold back later updates."""
    client = await _set_number_twice_from_ha(hass, hass_ws_client, None)

    with patch(
        "custom_components.nodered.input_value.monotonic",
        return_value=monotonic() + ECHO_TIMEOUT + 1,
    ):
        await _echo(client, 10, 1)
    assert hass.states.get("number.value_entity").state == "1"


async def test_rediscovery_forgets_pending_echoes(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Values sent on the old subscription aren't waited for."""
    client = await _set_number_twice_from_ha(hass, hass_ws_client, None)
    await _send(client, {"id": 10} | NUMBER_DISCOVERY)

    await _echo(client, 20, 1)
    assert hass.states.get("number.value_entity").state == "1"


async def test_lost_connection_forgets_pending_echoes(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Values sent on a lost connection aren't waited for."""
    client = await _set_number_twice_from_ha(hass, hass_ws_client, None)
    await client.close()
    await hass.async_block_till_done()

    other = await hass_ws_client(hass)
    await other.send_json(
        {
            "id": 1,
            "type": "nodered/entity",
            "server_id": "s1",
            "node_id": "n1",
            "state": 1,
        }
    )
    reply = await other.receive_json()
    # Applied, not dropped as the echo of the first value
    assert reply["result"] == {"version": 4}


@pytest.mark.parametrize(
    ("component", "config", "restored", "extra_data", "synced"), RESTORED_ENTITIES
)
@pytest.mark.parametrize(
    ("saved", "version"),
    [
        pytest.param(4, 4, id="saved"),
        pytest.param("4", 0, id="not_a_number"),
    ],
)
async def test_restored_value_keeps_its_version(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    *,
    component: str,
    config: dict[str, Any],
    restored: str,
    extra_data: dict[str, Any],
    synced: Any,
    saved: Any,
    version: int,
) -> None:
    """A restored value is synced with the version saved with it."""
    _state, events = await _discover_with_restored_state(
        hass,
        hass_ws_client,
        component=component,
        config=config,
        restored=restored,
        extra_data=extra_data | {"version": saved},
        discovery={},
    )
    assert events == _sync(synced, version)


async def test_adjusted_restored_value_gets_a_new_version(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """A restored number clamped to the limits is a new value."""
    _state, events = await _discover_with_restored_state(
        hass,
        hass_ws_client,
        component="number",
        config={"min_value": 10},
        restored="7",
        extra_data={
            "native_value": 7,
            "native_min_value": 0,
            "native_max_value": 100,
            "native_step": 1,
            "native_unit_of_measurement": None,
            "version": 4,
        },
        discovery={},
    )
    assert events == _sync(10, 5)


async def _update(client: MockHAClientWebSocket, msg: dict[str, Any]) -> Any:
    """Send a nodered/entity update and return the result it's answered with."""
    await client.send_json(
        {"type": "nodered/entity", "server_id": "s1", "node_id": "n1"} | msg
    )
    # Skip events sent before the reply
    while (resp := await client.receive_json())["type"] != "result":
        pass
    assert resp["success"]
    return resp["result"]


@pytest.mark.parametrize(
    ("discovered", "next_version"),
    [
        pytest.param("b", 6, id="different"),
        pytest.param("a", 5, id="same"),
    ],
)
async def test_discovery_value_is_new_only_if_it_differs(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    discovered: str,
    next_version: int,
) -> None:
    """A discovery value other than the restored one gets the next version."""
    mock_restore_cache_with_extra_data(
        hass, [(State("select.value_entity", "a"), {"version": 4})]
    )
    await _setup_nodered(hass)
    client = await hass_ws_client(hass)
    await _discover(
        client,
        {
            "component": "select",
            "server_id": "s1",
            "node_id": "n1",
            "config": {"name": "Value Entity", "options": ["a", "b"]},
            "state": discovered,
        },
    )

    assert await _update(client, {"id": 3, "state": "b"}) == {"version": next_version}


async def test_update_reply_carries_the_version_when_it_sets_the_value(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Only an update that sets the value is answered with a version."""
    await _setup_nodered(hass)
    client = await hass_ws_client(hass)
    await _discover(client, NUMBER_DISCOVERY)

    assert await _update(client, {"id": 3, "state": 6}) == {"version": 2}
    assert await _update(client, {"id": 4, "available": False}) is None
    assert await _update(client, {"id": 5, "state": 7}) == {"version": 3}


async def test_skipped_echo_keeps_the_version(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """An echo that isn't applied doesn't count as a new value."""
    client = await _set_number_twice_from_ha(hass, hass_ws_client, None)

    assert await _update(client, {"id": 10, "state": 1}) is None
    assert await _update(client, {"id": 20, "state": 2}) is None
    assert await _update(client, {"id": 30, "state": 8}) == {"version": 4}


@pytest.mark.parametrize(
    ("component", "config", "value", "saved"),
    [
        pytest.param(
            "number",
            {},
            5,
            {
                "native_value": 5,
                "native_min_value": 0.0,
                "native_max_value": 100.0,
                "native_step": 1.0,
                "native_unit_of_measurement": None,
            },
            id="number",
        ),
        pytest.param(
            "text",
            {},
            "hello",
            {"native_value": "hello", "native_min": 0, "native_max": 100},
            id="text",
        ),
        pytest.param("select", {"options": ["a", "b"]}, "b", {}, id="select"),
        pytest.param("time", {}, "12:34:00", {}, id="time"),
    ],
)
async def test_version_is_saved_with_the_restore_data(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    *,
    component: str,
    config: dict[str, Any],
    value: Any,
    saved: dict[str, Any],
) -> None:
    """The version is saved next to the platform's own restore data."""
    await _setup_nodered(hass)
    client = await hass_ws_client(hass)
    await _discover(
        client,
        {
            "component": component,
            "server_id": "s1",
            "node_id": "n1",
            "config": {"name": "Value Entity", **config},
            "state": value,
        },
    )
    entity = async_get_entity(hass, "s1", "n1")
    assert entity is not None

    # Select and time have no restore data of their own, so the value is kept
    assert entity.extra_restore_state_data.as_dict() == (saved or {"value": value}) | {
        "version": 1
    }


@pytest.mark.parametrize(
    ("component", "config", "restored", "extra_data", "synced"), RESTORED_ENTITIES
)
@pytest.mark.parametrize(
    ("discovery", "synced_back"),
    [
        pytest.param({}, True, id="restored"),
        pytest.param({"version": 4}, False, id="equal"),
    ],
)
async def test_value_saved_while_unavailable_keeps_its_version(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    *,
    component: str,
    config: dict[str, Any],
    restored: str,
    extra_data: dict[str, Any],
    synced: Any,
    discovery: dict[str, Any],
    synced_back: bool,
) -> None:
    """The value saved with the version is used, though the state was unavailable."""
    if discovery:
        discovery = {"state": synced} | discovery
    state, sent = await _discover_with_restored_state(
        hass,
        hass_ws_client,
        component=component,
        config=config,
        restored=STATE_UNAVAILABLE,
        extra_data=(extra_data or {"value": synced}) | {"version": 4},
        discovery=discovery,
    )
    assert sent == (_sync(synced, 4) if synced_back else [])
    assert state is not None
    assert state.state == restored


@pytest.mark.parametrize(
    ("component", "config", "saved", "restored"),
    [
        pytest.param("select", {"options": ["a", "b"]}, "c", "b", id="select"),
        pytest.param("time", {}, "noon-ish", "12:34:00", id="time"),
    ],
)
async def test_unusable_saved_value_falls_back_to_the_last_state(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    *,
    component: str,
    config: dict[str, Any],
    saved: str,
    restored: str,
) -> None:
    """A saved value the entity can't use is dropped for the last state."""
    state, events = await _discover_with_restored_state(
        hass,
        hass_ws_client,
        component=component,
        config=config,
        restored=restored,
        extra_data={"value": saved, "version": 4},
        discovery={},
    )
    assert state is not None
    assert state.state == restored
    assert events == _sync(restored, 4)


async def test_value_sent_while_unavailable_is_kept_over_a_reconnect(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """A value sent while unavailable shows once the entity is available again."""
    await _setup_nodered(hass)
    client = await hass_ws_client(hass)
    await _discover(client, NUMBER_DISCOVERY)
    assert await _update(client, {"id": 3, "available": False}) is None
    assert await _update(client, {"id": 4, "state": 9, "available": False}) == {
        "version": 2
    }
    assert hass.states.get("number.value_entity").state == STATE_UNAVAILABLE

    await client.close()
    await hass.async_block_till_done()
    assert hass.states.get("number.value_entity").state == STATE_UNAVAILABLE
    entity = async_get_entity(hass, "s1", "n1")
    assert entity is not None
    assert entity.extra_restore_state_data.as_dict()["native_value"] == 9

    client = await hass_ws_client(hass)
    assert await _discover(client, NUMBER_DISCOVERY | {"state": 9, "version": 2}) == []
    assert hass.states.get("number.value_entity").state == "9"
    assert await _update(client, {"id": 3, "state": 10}) == {"version": 3}


async def test_no_value_keeps_the_saved_version(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """When the restored text and the default are both rejected, nothing is new."""
    mock_restore_cache_with_extra_data(
        hass,
        [
            (
                State("text.value_entity", "restored"),
                {
                    "native_value": "restored",
                    "native_min": 0,
                    "native_max": 100,
                    "version": 4,
                },
            )
        ],
    )
    await _setup_nodered(hass)
    client = await hass_ws_client(hass)
    assert (
        await _discover(
            client,
            {
                "component": "text",
                "server_id": "s1",
                "node_id": "n1",
                "config": {"name": "Value Entity", "pattern": "[0-9]+"},
            },
        )
        == []
    )

    assert await _update(client, {"id": 3, "state": "12"}) == {"version": 5}


async def test_settings_change_without_a_value_sends_nothing(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """With no value, there is nothing to fit to new settings."""
    await _setup_nodered(hass)
    client = await hass_ws_client(hass)
    # The default, an empty string, doesn't match the pattern
    discovery = {
        "component": "text",
        "server_id": "s1",
        "node_id": "n1",
        "config": {"name": "Value Entity", "pattern": "[0-9]+"},
    }
    assert await _discover(client, discovery) == []

    msg = {
        "id": 3,
        "type": "nodered/entity/update_config",
        "server_id": "s1",
        "node_id": "n1",
        "config": {"max_length": 5},
    }
    assert await _send(client, msg) == []
    state = hass.states.get("text.value_entity")
    assert state is not None
    assert state.state == STATE_UNKNOWN


SELECT_DISCOVERY = {
    "type": "nodered/discovery",
    "component": "select",
    "server_id": "s1",
    "node_id": "n1",
    "config": {"name": "Value Entity", "options": ["a", "b"]},
}


@pytest.mark.parametrize(
    ("restored", "discovered", "expected", "events", "next_version"),
    [
        pytest.param(
            "a", {"state": "b", "version": 3}, "a", _sync("a", 4), 5, id="lower"
        ),
        pytest.param(
            "c",
            {"state": "b", "version": 3},
            "b",
            _sync("b", 5),
            6,
            id="lower_restored_not_an_option",
        ),
        pytest.param("a", {"state": "a", "version": 4}, "a", [], 5, id="equal"),
        pytest.param(
            "a",
            {"state": "b", "version": 4},
            "b",
            _sync("b", 5),
            6,
            id="equal_changed_in_node_red",
        ),
        pytest.param("a", {"state": "b", "version": 9}, "b", [], 10, id="higher"),
        pytest.param("a", {"state": "b"}, "b", [], 6, id="no_version"),
    ],
)
async def test_discovery_keeps_the_newer_value(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    *,
    restored: str,
    discovered: dict[str, Any],
    expected: str,
    events: list[dict[str, Any]],
    next_version: int,
) -> None:
    """The value versions decide between Node-RED's value and the restored one."""
    mock_restore_cache_with_extra_data(
        hass, [(State("select.value_entity", restored), {"version": 4})]
    )
    await _setup_nodered(hass)
    client = await hass_ws_client(hass)

    assert await _discover(client, SELECT_DISCOVERY | discovered) == events
    assert hass.states.get("select.value_entity").state == expected
    assert await _update(client, {"id": 3, "state": "a"}) == {"version": next_version}


async def test_discovery_with_an_older_version_clamps_the_restored_number(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """A newer restored number outside the limits is clamped and synced."""
    _state, events = await _discover_with_restored_state(
        hass,
        hass_ws_client,
        component="number",
        config={"min_value": 10},
        restored="7",
        extra_data={
            "native_value": 7,
            "native_min_value": 0,
            "native_max_value": 100,
            "native_step": 1,
            "native_unit_of_measurement": None,
            "version": 4,
        },
        discovery={"state": 12, "version": 3},
    )
    assert events == _sync(10, 5)


@pytest.mark.parametrize(
    ("discovery", "events", "next_version"),
    [
        pytest.param({"state": 120}, _sync(100, 1), 2, id="no_version"),
        pytest.param({"state": 120, "version": 0}, _sync(100, 1), 2, id="equal"),
        pytest.param({"state": 120, "version": 3}, _sync(100, 4), 5, id="higher"),
    ],
)
async def test_discovery_number_outside_the_limits_is_clamped(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    *,
    discovery: dict[str, Any],
    events: list[dict[str, Any]],
    next_version: int,
) -> None:
    """Node-RED's number outside the limits is clamped and synced as a new value."""
    await _setup_nodered(hass)
    client = await hass_ws_client(hass)

    assert (
        await _discover(
            client,
            {
                "component": "number",
                "server_id": "s1",
                "node_id": "n1",
                "config": {"name": "Value Entity", "max_value": 100},
            }
            | discovery,
        )
        == events
    )
    assert hass.states.get("number.value_entity").state == "100"
    assert await _update(client, {"id": 3, "state": 50}) == {"version": next_version}


@pytest.mark.parametrize(
    ("rediscovered", "expected", "events", "next_version"),
    [
        pytest.param({"state": "b", "version": 0}, "a", _sync("a", 1), 2, id="lower"),
        pytest.param({"state": "a", "version": 1}, "a", [], 2, id="equal"),
        pytest.param(
            {"state": "b", "version": 1},
            "b",
            _sync("b", 2),
            3,
            id="equal_changed_in_node_red",
        ),
        pytest.param({"state": "b", "version": 5}, "b", [], 6, id="higher"),
        pytest.param(
            {"state": "c", "version": 1}, "a", _sync("a", 2), 3, id="not_an_option"
        ),
        pytest.param({"state": "b"}, "a", [], 2, id="no_version"),
    ],
)
async def test_rediscovery_keeps_the_newer_value(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    *,
    rediscovered: dict[str, Any],
    expected: str,
    events: list[dict[str, Any]],
    next_version: int,
) -> None:
    """Re-discovery with a version compares Node-RED's value with the entity's."""
    await _setup_nodered(hass)
    client = await hass_ws_client(hass)
    # Version 1 for "a", told to Node-RED with entity_sync
    sent = await _send(client, {"id": 1, "state": "a", "version": 0} | SELECT_DISCOVERY)
    assert [e["event"] for e in sent] == _sync("a", 1)

    sent = await _send(client, {"id": 3} | SELECT_DISCOVERY | rediscovered)

    # Re-discovery moves the subscription, so events go to its id
    assert sent == [{"id": 3, "type": "event", "event": e} for e in events]
    assert hass.states.get("select.value_entity").state == expected
    assert await _update(client, {"id": 5, "state": "a"}) == {"version": next_version}


async def test_discovery_rejects_a_negative_version(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """A value version can't be negative."""
    await _setup_nodered(hass)
    client = await hass_ws_client(hass)

    await client.send_json({"id": 1, "state": "a", "version": -1} | SELECT_DISCOVERY)
    resp = await client.receive_json()

    assert not resp["success"]
    assert resp["error"]["code"] == "invalid_format"


async def test_number_is_shown_in_the_displayed_unit(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """A temperature number converts between its own unit and the displayed one."""
    await _setup_nodered(hass)
    client = await hass_ws_client(hass)
    await _discover(
        client,
        {
            "component": "number",
            "server_id": "s1",
            "node_id": "n1",
            "config": {
                "name": "Value Entity",
                "device_class": "temperature",
                "unit_of_measurement": "°F",
                "max_value": 500,
            },
            "state": 212,
        },
    )
    await hass.async_block_till_done()

    state = hass.states.get("number.value_entity")
    assert state is not None
    assert state.state == "100.0"
    assert state.attributes["unit_of_measurement"] == "°C"

    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": "number.value_entity", "value": 50},
        blocking=True,
    )

    event = (await client.receive_json())["event"]
    assert event["value"] == 122.0
    state = hass.states.get("number.value_entity")
    assert state is not None
    assert state.state == "50.0"


async def test_number_accepts_a_numeric_string(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """A number sent as a string is converted, and other strings are rejected."""
    await _setup_nodered(hass)
    client = await hass_ws_client(hass)
    node = {"server_id": "s1", "node_id": "n1"}
    await _discover(
        client,
        {
            "component": "number",
            "config": {
                "name": "Value Entity",
                "device_class": "temperature",
                "unit_of_measurement": "°F",
                "max_value": 500,
            },
            "state": "212",
            **node,
        },
    )
    await hass.async_block_till_done()
    state = hass.states.get("number.value_entity")
    assert state is not None
    assert state.state == "100.0"

    await client.send_json({"id": 3, "type": "nodered/entity", "state": "122"} | node)
    assert (await client.receive_json())["success"]

    await client.send_json({"id": 4, "type": "nodered/entity", "state": "warm"} | node)
    resp = await client.receive_json()
    assert resp["error"]["code"] == "invalid_format"

    state = hass.states.get("number.value_entity")
    assert state is not None
    assert state.state == "50.0"
