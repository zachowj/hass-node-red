"""Websocket tests shared by the number, text, select and time entities."""

from collections.abc import Callable
from time import monotonic
from typing import Any
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_capture_events,
    mock_restore_cache_with_extra_data,
)
from pytest_homeassistant_custom_component.typing import (
    MockHAClientWebSocket,
    WebSocketGenerator,
)

from custom_components.nodered.const import DOMAIN, ECHO_TIMEOUT
from custom_components.nodered.number import NodeRedNumber
from homeassistant.const import EVENT_STATE_CHANGED, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant, State
from tests.helpers import FakeConnection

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


def _sync(value: Any) -> list[dict[str, Any]]:
    """Return the events expected when the companion sends an entity_sync."""
    return [{"type": "entity_sync", "payload": [{"type": "state", "value": value}]}]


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
        pytest.param("number", {}, "0.0", _sync(0.0), id="number"),
        pytest.param("number", {"min_value": 10}, "10", _sync(10), id="number_min"),
        pytest.param("text", {}, "", _sync(""), id="text"),
        pytest.param(
            "text", {"min_length": 2}, STATE_UNKNOWN, [], id="text_min_length"
        ),
        pytest.param(
            "text", {"pattern": "[a-z]+"}, STATE_UNKNOWN, [], id="text_pattern"
        ),
        pytest.param("select", {"options": ["a", "b"]}, "a", _sync("a"), id="select"),
        pytest.param("time", {}, "00:00:00", _sync("00:00:00"), id="time"),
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
    assert events == _sync(synced)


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
        pytest.param({"max_length": 5}, "", _sync(""), id="max_length"),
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
    assert resp["error"]["code"] == "invalid_format"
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
            [{"type": "value_change", "value": 10}],
            id="min_raised",
        ),
        pytest.param(
            {"max_value": 3},
            "3",
            [{"type": "value_change", "value": 3}],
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
    assert events == _sync(10)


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
        "event": {"type": "value_change", "value": value},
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
        "custom_components.nodered.entity.monotonic",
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


def test_lost_connection_forgets_pending_echoes(
    hass: HomeAssistant, fake_connection: FakeConnection
) -> None:
    """Values sent on a lost connection aren't waited for."""
    number = NodeRedNumber(
        hass,
        {"id": 1, "server_id": "s1", "node_id": "n1", "config": {}},
        fake_connection,
    )
    number.async_write_ha_state = lambda: None  # type: ignore[method-assign]
    number.send_value_change(1)

    number.handle_lost_connection()

    assert not number._pending_echoes
