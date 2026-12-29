"""Tests that a re-discovery applies the values it's sent, through the websocket API."""

from typing import Any

import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.typing import MockHAClientWebSocket, WebSocketGenerator

from homeassistant.core import HomeAssistant, State
from homeassistant.helpers import device_registry as dr

NODE = {"server_id": "s1", "node_id": "n1"}


async def _send(
    hass: HomeAssistant, client: MockHAClientWebSocket, msg: dict[str, Any]
) -> dict[str, Any]:
    """Send a message and return the reply to it."""
    await client.send_json_auto_id(msg)
    reply = await client.receive_json()
    await hass.async_block_till_done()
    return reply


async def _discover(
    hass: HomeAssistant,
    client: MockHAClientWebSocket,
    component: str,
    **message: Any,
) -> dict[str, Any]:
    """Discover the node's entity and return the reply."""
    msg = {"type": "nodered/discovery", "component": component, "config": {}}
    return await _send(hass, client, msg | NODE | message)


def _state(hass: HomeAssistant, component: str) -> State:
    state = hass.states.get(f"{component}.nodered_n1")
    assert state is not None
    return state


def _device_names(hass: HomeAssistant, entry: MockConfigEntry) -> list[str | None]:
    devices = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    return [device.name for device in devices]


@pytest.mark.parametrize("component", ["sensor", "binary_sensor"])
async def test_rediscovery_applies_values_of_read_only_entity(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    config_entry: MockConfigEntry,
    component: str,
) -> None:
    """Sent state, attributes and availability replace the entity's."""
    client = await hass_ws_client(hass)
    before, after = ("1", "2") if component == "sensor" else ("off", "on")
    await _discover(hass, client, component, state=before, attributes={"a": 1})

    reply = await _discover(hass, client, component, state=after, attributes={"b": 2})

    assert reply["success"]
    state = _state(hass, component)
    assert state.state == after
    assert state.attributes["b"] == 2
    assert "a" not in state.attributes

    await _discover(hass, client, component, available=False)

    assert _state(hass, component).state == "unavailable"


@pytest.mark.parametrize("component", ["sensor", "binary_sensor"])
async def test_rediscovery_keeps_values_not_sent_to_read_only_entity(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    config_entry: MockConfigEntry,
    component: str,
) -> None:
    """Without state, attributes or available, the entity's stay."""
    client = await hass_ws_client(hass)
    value = "1" if component == "sensor" else "on"
    await _discover(hass, client, component, state=value, attributes={"a": 1})

    await _discover(hass, client, component)

    state = _state(hass, component)
    assert state.state == value
    assert state.attributes["a"] == 1

    await _send(hass, client, {"type": "nodered/entity", "available": False} | NODE)
    await _discover(hass, client, component, state=value)

    assert _state(hass, component).state == "unavailable"


async def test_rediscovery_applies_switch_values(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    config_entry: MockConfigEntry,
) -> None:
    """State and attributes apply if sent; omitted `available` means available."""
    client = await hass_ws_client(hass)
    await _discover(hass, client, "switch", state=True, attributes={"a": 1})

    await _discover(hass, client, "switch", state=False, attributes={"b": 2})

    state = _state(hass, "switch")
    assert state.state == "off"
    assert state.attributes["b"] == 2
    assert "a" not in state.attributes

    await _discover(hass, client, "switch", available=False)
    assert _state(hass, "switch").state == "unavailable"

    await _discover(hass, client, "switch")
    state = _state(hass, "switch")
    assert state.state == "off"
    assert state.attributes["b"] == 2


async def test_rediscovery_applies_button_attributes(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    config_entry: MockConfigEntry,
) -> None:
    """A button has no value, only attributes."""
    client = await hass_ws_client(hass)
    await _discover(hass, client, "button", attributes={"a": 1})

    await _discover(hass, client, "button", attributes={"b": 2})

    assert _state(hass, "button").attributes["b"] == 2
    assert "a" not in _state(hass, "button").attributes

    await _discover(hass, client, "button")

    assert _state(hass, "button").attributes["b"] == 2
    assert _state(hass, "button").state == "unknown"


async def test_rediscovery_of_input_entity_compares_versions(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    config_entry: MockConfigEntry,
) -> None:
    """An input entity takes a newer value, and omitted `available` is available."""
    client = await hass_ws_client(hass)
    await _discover(hass, client, "number", state=1, version=5, available=False)
    assert _state(hass, "number").state == "unavailable"

    # The new Subscription gets events, so read past them to each reply
    async def rediscover(**message: Any) -> None:
        await client.send_json_auto_id(
            {"type": "nodered/discovery", "component": "number", "config": {}}
            | NODE
            | message
        )
        while (reply := await client.receive_json())["type"] != "result":
            pass
        assert reply["success"]
        await hass.async_block_till_done()

    await rediscover(state=2, version=4, attributes={"a": 1})
    state = _state(hass, "number")
    assert state.state == "1"
    assert "a" not in state.attributes

    await rediscover(state=3, version=6)
    assert _state(hass, "number").state == "3"


@pytest.mark.parametrize("component", ["sensor", "switch"])
async def test_value_set_while_node_red_is_offline_applies_on_rediscovery(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    config_entry: MockConfigEntry,
    component: str,
) -> None:
    """With resend on, the discovery after reconnecting carries the value."""
    client = await hass_ws_client(hass)
    before, after = ("1", "2") if component == "sensor" else (False, True)
    await _discover(hass, client, component, state=before)
    await client.close()
    await hass.async_block_till_done()

    client = await hass_ws_client(hass)
    reply = await _discover(hass, client, component, state=after)

    assert reply["success"]
    assert _state(hass, component).state == ("2" if component == "sensor" else "on")


@pytest.mark.parametrize(
    ("component", "config", "value"),
    [
        pytest.param(
            "sensor",
            {"device_class": "enum", "options": ["new"]},
            "old",
            id="sensor-outside-new-options",
        ),
        pytest.param(
            "sensor", {"state_class": "measurement"}, "text", id="sensor-not-a-number"
        ),
        pytest.param(
            "sensor", {"device_class": "date"}, "text", id="sensor-not-a-date"
        ),
    ],
)
async def test_rejected_value_on_rediscovery_changes_nothing(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    config_entry: MockConfigEntry,
    *,
    component: str,
    config: dict[str, Any],
    value: str,
) -> None:
    """The reply is invalid_format, and retrying without state applies the settings."""
    client = await hass_ws_client(hass)
    device = {"id": "d1", "name": "Device"}
    await _discover(
        hass, client, component, state="1", attributes={"a": 1}, device_info=device
    )
    entity_id = hass.states.async_all(component)[0].entity_id
    before = hass.states.get(entity_id)
    changed = {
        "config": config | {"name": "Changed"},
        "device_info": device | {"name": "Moved"},
    }

    reply = await _discover(
        hass, client, component, state=value, attributes={"b": 2}, **changed
    )

    assert not reply["success"]
    assert reply["error"]["code"] == "invalid_format"
    assert hass.states.get(entity_id) == before
    assert _device_names(hass, config_entry) == ["Device"]

    reply = await _discover(hass, client, component, **changed)

    assert reply["success"]
    assert _device_names(hass, config_entry) == ["Moved"]


async def test_rediscovered_value_is_judged_under_the_new_settings(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    config_entry: MockConfigEntry,
) -> None:
    """A value only the new options allow is applied with them."""
    client = await hass_ws_client(hass)
    enum = {"device_class": "enum", "options": ["old"]}
    await _discover(hass, client, "sensor", config=enum, state="old")

    reply = await _discover(
        hass, client, "sensor", config=enum | {"options": ["new"]}, state="new"
    )

    assert reply["success"]
    assert _state(hass, "sensor").state == "new"
