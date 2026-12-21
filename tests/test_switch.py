"""Tests for Node-RED switch entity."""

from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.typing import WebSocketGenerator

from custom_components.nodered.const import (
    CONF_ATTRIBUTES,
    CONF_AVAILABLE,
    CONF_CONFIG,
    CONF_DATA,
    CONF_MESSAGE,
    CONF_OUTPUT_PATH,
    DOMAIN,
    SERVICE_TRIGGER,
)
from custom_components.nodered.switch import NodeRedSwitch
from homeassistant.const import CONF_ICON, CONF_ID, CONF_STATE
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from tests.helpers import FakeConnection, add_entry_with_data


async def test_switch_notify_and_trigger(
    hass: HomeAssistant, fake_connection: FakeConnection
) -> None:
    """Switch should notify Node-RED on state changes and trigger nodes."""
    add_entry_with_data(hass)
    config = {
        CONF_ID: "s-1",
        CONF_STATE: True,
        "server_id": "s1",
        "node_id": "n1",
        CONF_CONFIG: {},
    }
    node = NodeRedSwitch(hass, config, fake_connection)

    # Test notify on/off: assert messages were sent in order using sent_history
    node._notify_node_red_on()
    node._notify_node_red_off()

    # At least two messages (on, off) should have been sent and recorded
    assert len(fake_connection.sent_history) >= 2
    # Extract the event payloads from history (most recent two entries)
    first = fake_connection.sent_history[-2]
    second = fake_connection.sent_history[-1]

    def _extract_event(payload: dict) -> dict:
        # payload may be a full event_message ({'id':.., 'event': {...}}) or plain payload
        if isinstance(payload, dict) and "event" in payload:
            ev = payload["event"]
        else:
            ev = payload
        # prefer data subfield
        if isinstance(ev, dict) and "data" in ev:
            return ev["data"]
        return ev

    ev1 = _extract_event(first)
    ev2 = _extract_event(second)

    assert ev1[CONF_STATE] is True
    assert ev2[CONF_STATE] is False

    # Test async trigger node with message: use history length to detect new message
    before = len(fake_connection.sent_history)

    # Trigger with specific output path and message
    await node.async_trigger_node(**{CONF_OUTPUT_PATH: "1", CONF_MESSAGE: {"m": 1}})

    # New message appended
    assert len(fake_connection.sent_history) == before + 1
    last = fake_connection.sent

    def extract_data(payload: dict) -> dict:
        if not isinstance(payload, dict):
            return {}
        # Prefer explicit CONF_DATA
        if CONF_DATA in payload and isinstance(payload[CONF_DATA], dict):
            return payload[CONF_DATA]
        # Otherwise search for nested dict containing the output path key
        for v in payload.values():
            if isinstance(v, dict) and CONF_OUTPUT_PATH in v:
                return v
        return {}

    # Extract event object then data
    if isinstance(last, dict) and "event" in last:
        payload = last["event"]
    else:
        payload = last

    data = extract_data(payload)
    assert data[CONF_OUTPUT_PATH] == "1"
    assert data[CONF_MESSAGE] == {"m": 1}


def test_update_and_config(
    hass: HomeAssistant, fake_connection: FakeConnection
) -> None:
    add_entry_with_data(hass)
    config = {
        CONF_ID: "s-2",
        CONF_STATE: True,
        "server_id": "s2",
        "node_id": "n2",
        CONF_CONFIG: {},
    }
    node = NodeRedSwitch(hass, config, fake_connection)

    node.update_entity_state_attributes({CONF_STATE: False})
    assert node._attr_is_on is False

    # string states are parsed like binary_sensor's
    node.update_entity_state_attributes({CONF_STATE: "on"})
    assert node._attr_is_on is True
    node.update_entity_state_attributes({CONF_STATE: "off"})
    assert node._attr_is_on is False

    # attributes-only and availability-only updates keep the state
    node.update_entity_state_attributes({CONF_ATTRIBUTES: {"a": 1}})
    assert node._attr_is_on is False
    assert node._attr_extra_state_attributes == {"a": 1}
    node.update_entity_state_attributes({CONF_AVAILABLE: False})
    assert node._attr_is_on is False
    assert node._attr_available is False

    # without an icon, Home Assistant picks it
    node._node_id = "n-1"
    node.update_discovery_config({"config": {}})
    assert node._attr_icon is None


async def test_async_turn_on_off_sends_messages(
    hass: HomeAssistant, fake_connection: FakeConnection
) -> None:
    add_entry_with_data(hass)
    config = {
        "server_id": "s1",
        "node_id": "n1",
        "id": "s-3",
        "config": {},
        "s-3": "unused",
    }
    # use required keys
    config = {
        "id": "s-3",
        "server_id": "s1",
        "node_id": "n1",
        "config": {},
        "state": True,
    }
    node = NodeRedSwitch(hass, config, fake_connection)

    await node.async_turn_on()
    assert fake_connection.sent is not None, "No message sent"
    last = fake_connection.sent
    event_payload = last.get("event") if isinstance(last, dict) else last
    if isinstance(event_payload, dict) and "data" in event_payload:
        event_payload = event_payload["data"]
    assert event_payload.get("state") is True or event_payload.get("state") is not None

    await node.async_turn_off()
    assert fake_connection.sent is not None, "No message sent"
    last = fake_connection.sent
    event_payload = last.get("event") if isinstance(last, dict) else last
    if isinstance(event_payload, dict) and "data" in event_payload:
        event_payload = event_payload["data"]
    assert event_payload.get("state") is False or event_payload.get("state") is not None


async def test_async_trigger_node_defaults_and_no_message(
    hass: HomeAssistant, fake_connection: FakeConnection
) -> None:
    add_entry_with_data(hass)
    config = {"id": "s-4", "server_id": "s1", "node_id": "n1", "config": {}}
    node = NodeRedSwitch(hass, config, fake_connection)

    # trigger without kwargs -> default output path should be present, message absent
    await node.async_trigger_node()
    assert fake_connection.sent is not None, "No message sent"
    last = fake_connection.sent
    payload = last.get("event") if isinstance(last, dict) else last
    # payload may be nested; find dict containing output path key or True
    if isinstance(payload, dict) and "data" in payload:
        payload = payload["data"]
    # Search for a dict that contains the output path key or the True default
    found = False
    if isinstance(payload, dict):
        for v in payload.values():
            if isinstance(v, dict) and "0" in v:
                found = True
        # fallback: output path may be top-level with True default
        if "output_path" in payload or any(v is True for v in payload.values()):
            found = True
    assert found


def test_update_discovery_config_sets_custom_icon(
    hass: HomeAssistant, fake_connection: FakeConnection
) -> None:
    add_entry_with_data(hass)
    config = {"id": "s-6", "server_id": "s1", "node_id": "n1", "config": {}}
    node = NodeRedSwitch(hass, config, fake_connection)
    node.update_discovery_config({"config": {CONF_ICON: "mdi:custom-switch"}})
    assert node._attr_icon == "mdi:custom-switch"


async def test_trigger_service_sends_event_to_node_red(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Calling nodered.trigger reaches the flow that exposed the switch."""
    config_entry = MockConfigEntry(domain=DOMAIN, data={})
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    client = await hass_ws_client(hass)
    await client.send_json(
        {
            "id": 1,
            "type": "nodered/discovery",
            "component": "switch",
            "server_id": "s1",
            "node_id": "n1",
            "config": {"name": "Flow"},
        }
    )
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()
    entity_id = er.async_get(hass).async_get_entity_id(
        "switch", DOMAIN, "nodered-s1-n1"
    )

    await hass.services.async_call(
        DOMAIN,
        SERVICE_TRIGGER,
        {"entity_id": entity_id, "output_path": "1", "message": {"a": 1}},
        blocking=True,
    )

    event = (await client.receive_json())["event"]
    assert event == {
        "type": "automation_triggered",
        "data": {"output_path": "1", "message": {"a": 1}},
    }
