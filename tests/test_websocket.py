"""Tests for websocket handlers."""

import asyncio
from http import HTTPStatus
import json
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.typing import ClientSessionGenerator, WebSocketGenerator
import voluptuous as vol

from custom_components.nodered import websocket
from custom_components.nodered.const import (
    CONF_ATTRIBUTES,
    CONF_AVAILABLE,
    CONF_CONTRIB_VERSION,
    CONTRIB_VERSION_DATA,
    DOMAIN,
    VERSION,
)
from custom_components.nodered.utils import contrib_announced_version
from custom_components.nodered.websocket import (
    websocket_device_trigger,
    websocket_version,
)
from homeassistant.components.device_automation.exceptions import (
    DeviceNotFound,
    InvalidDeviceAutomationConfig,
)
from homeassistant.components.webhook import async_register as webhook_real_register
from homeassistant.components.websocket_api.messages import (
    error_message,
    result_message,
)
from homeassistant.const import CONF_STATE, CONF_TYPE
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
from tests.helpers import FakeConnection, add_entry_with_data, create_device_with_entity


@pytest.mark.asyncio
@patch.object(websocket.device_automation, "async_get_device_automation_platform")
async def test_websocket_device_action_calls_platform_and_sends_result(
    mock_get_platform: Any,
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
) -> None:
    called: dict[str, Any] = {}

    class Platform:
        async def async_call_action_from_config(
            self, _hass: HomeAssistant, action: Any, _variables: Any, _context: Any
        ) -> None:
            called["action"] = action

    async def fake_get(_hass: HomeAssistant, _domain: Any, _t: Any) -> Platform:
        return Platform()

    # Patch the object imported in the websocket module directly
    mock_get_platform.side_effect = fake_get
    # Create a real entity registry entry so the handler can resolve it
    ent_reg = er.async_get(hass)
    ent_reg.async_get_or_create("sensor", "nodered", "foo", suggested_object_id="foo")

    websocket.register_websocket_handlers(hass)
    client = await hass_ws_client(hass)
    msg = {
        "id": 5,
        "action": {"domain": "light", "entity_id": "sensor.foo", "device_id": "dev-1"},
    }

    await client.send_json(
        {"id": msg["id"], "type": "nodered/device/action", "action": msg["action"]}
    )
    resp = await client.receive_json()

    # Platform should be called; at minimum we expect a success result message
    assert resp == result_message(msg["id"])


@pytest.mark.asyncio
async def test_websocket_device_action_entity_not_found(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
) -> None:
    # entity lookup returns None (no entity created in registry)
    websocket.register_websocket_handlers(hass)
    client = await hass_ws_client(hass)
    msg = {
        "id": 6,
        "action": {"domain": "light", "entity_id": "missing", "device_id": "dev-1"},
    }

    await client.send_json(
        {"id": msg["id"], "type": "nodered/device/action", "action": msg["action"]}
    )
    sent = await client.receive_json()
    # Should be an error message when entity not found
    assert sent == error_message(
        msg["id"],
        "entity_not_found",
        "Entity 'missing' not found",
        translation_domain=DOMAIN,
        translation_key="entity_not_found",
        translation_placeholders={"entity_id": "missing"},
    )


@pytest.mark.asyncio
@patch.object(websocket.device_automation, "async_get_device_automation_platform")
async def test_websocket_device_action_handles_device_not_found(
    mock_get_platform: Any,
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
) -> None:
    class Platform:
        async def async_call_action_from_config(
            self, _hass: HomeAssistant, _action: Any, _variables: Any, _context: Any
        ) -> None:
            msg = "no device"
            raise DeviceNotFound(msg)

    async def fake_get2(_hass: HomeAssistant, _domain: Any, _t: Any) -> Platform:
        return Platform()

    mock_get_platform.side_effect = fake_get2
    websocket.register_websocket_handlers(hass)
    client = await hass_ws_client(hass)
    msg = {
        "id": 7,
        "action": {"domain": "light", "device_id": "dev-2"},
    }

    await client.send_json(
        {"id": msg["id"], "type": "nodered/device/action", "action": msg["action"]}
    )
    sent = await client.receive_json()

    assert sent == error_message(msg["id"], "device_not_found", "no device")


@pytest.mark.asyncio
@patch.object(websocket.device_automation, "async_get_device_automation_platform")
async def test_websocket_device_action_unknown_domain(
    mock_get_platform: AsyncMock,
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
) -> None:
    mock_get_platform.side_effect = InvalidDeviceAutomationConfig("no platform")
    websocket.register_websocket_handlers(hass)
    client = await hass_ws_client(hass)

    await client.send_json(
        {
            "id": 8,
            "type": "nodered/device/action",
            "action": {"domain": "nope", "device_id": "dev-3"},
        }
    )
    sent = await client.receive_json()

    assert sent == error_message(8, "invalid_config", "no platform")


@pytest.mark.asyncio
async def test_websocket_device_remove_handles_device_and_entities(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
) -> None:
    # Use real device and entity registries
    # Create a config entry so we can link the device to it

    # Create a device and linked entity using the test helper
    _config_entry, device, entity = create_device_with_entity(hass, "node-1")

    websocket.register_websocket_handlers(hass)
    client = await hass_ws_client(hass)
    msg = {"id": 8, "node_id": "node-1"}

    await client.send_json(
        {"id": msg["id"], "type": "nodered/device/remove", "node_id": msg["node_id"]}
    )
    resp = await client.receive_json()

    assert resp == result_message(msg["id"])
    # Device should be removed
    assert all(
        entry.id != device.id
        for entry in dr.async_entries_for_config_entry(
            dr.async_get(hass), _config_entry.entry_id
        )
    )
    # Entity should have device_id cleared
    updated_entry = er.async_get(hass).async_get(entity.entity_id)
    assert updated_entry is not None
    assert updated_entry.device_id is None


@pytest.mark.asyncio
async def test_websocket_device_remove_does_not_use_deprecated_lookup(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    caplog: pytest.LogCaptureFixture,
) -> None:
    _config_entry, device, _entity = create_device_with_entity(hass, "node-1")

    websocket.register_websocket_handlers(hass)
    client = await hass_ws_client(hass)

    await client.send_json(
        {"id": 9, "type": "nodered/device/remove", "node_id": "node-1"}
    )

    assert await client.receive_json() == result_message(9)
    assert dr.async_get(hass).async_get(device.id) is None
    assert "device_registry.async_get_device`" not in caplog.text


@pytest.mark.asyncio
@patch.object(websocket, "async_get_entity")
@patch.object(websocket, "async_discover")
async def test_websocket_discovery_and_entity_and_update_config_and_version(
    mock_discover: MagicMock,
    mock_get_entity: MagicMock,
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
) -> None:
    entity = mock_get_entity.return_value
    entity.handle_entity_update.return_value = None
    entity.handle_config_update.return_value = None

    websocket.register_websocket_handlers(hass)
    client = await hass_ws_client(hass)

    msg = {"id": 9, "component": "sensor", "server_id": "s", "node_id": "n"}
    await client.send_json(
        {
            "id": msg["id"],
            "type": "nodered/discovery",
            "component": msg["component"],
            "server_id": msg["server_id"],
            "node_id": msg["node_id"],
        }
    )
    resp = await client.receive_json()
    assert resp == result_message(msg["id"])
    mock_discover.assert_called_once()

    msg2 = {"id": 10, "server_id": "s", "node_id": "n", "state": True}
    await client.send_json(
        {
            "id": msg2["id"],
            "type": "nodered/entity",
            "server_id": "s",
            "node_id": "n",
            "state": True,
        }
    )
    resp2 = await client.receive_json()
    assert resp2 == result_message(msg2["id"])
    mock_get_entity.assert_called_with(hass, "s", "n")
    entity_msg = entity.handle_entity_update.call_args.args[0]
    assert entity_msg[CONF_STATE] is True
    # Nothing announced on this connection, so the update is read as legacy
    assert entity_msg[CONF_ATTRIBUTES] == {}
    assert entity_msg[CONF_AVAILABLE] is True

    msg3 = {"id": 11, "server_id": "s", "node_id": "n", "config": {}}
    await client.send_json(
        {
            "id": msg3["id"],
            "type": "nodered/entity/update_config",
            "server_id": "s",
            "node_id": "n",
            "config": {},
        }
    )
    resp3 = await client.receive_json()
    assert resp3 == result_message(msg3["id"])
    entity.handle_config_update.assert_called_once()

    # version
    await client.send_json({"id": 12, "type": "nodered/version"})
    resp4 = await client.receive_json()
    assert resp4 == result_message(12, VERSION)


@pytest.mark.asyncio
@patch.object(websocket, "async_get_entity")
@patch.object(websocket, "async_discover")
async def test_websocket_entity_accepts_available_and_omitted_state(
    mock_discover: MagicMock,
    mock_get_entity: MagicMock,
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Entity/discovery schemas accept available; entity state may be omitted."""
    entity = mock_get_entity.return_value
    entity.handle_entity_update.return_value = None
    entity.handle_config_update.return_value = None

    websocket.register_websocket_handlers(hass)
    client = await hass_ws_client(hass)

    await client.send_json(
        {
            "id": 40,
            "type": "nodered/discovery",
            "component": "sensor",
            "server_id": "s",
            "node_id": "n",
            "available": False,
        }
    )
    resp = await client.receive_json()
    assert resp == result_message(40)
    disc_msg = mock_discover.call_args.args[1]
    assert disc_msg[CONF_AVAILABLE] is False

    await client.send_json(
        {
            "id": 41,
            "type": "nodered/entity",
            "server_id": "s",
            "node_id": "n",
            "available": False,
        }
    )
    resp2 = await client.receive_json()
    assert resp2 == result_message(41)
    mock_get_entity.assert_called_with(hass, "s", "n")
    entity_msg = entity.handle_entity_update.call_args.args[0]
    assert CONF_STATE not in entity_msg
    assert entity_msg[CONF_AVAILABLE] is False
    assert CONF_ATTRIBUTES not in entity_msg

    await client.send_json(
        {
            "id": 42,
            "type": "nodered/entity",
            "server_id": "s",
            "node_id": "n",
            "state": 21.5,
            "attributes": {"friendly": "x"},
            "available": True,
        }
    )
    resp3 = await client.receive_json()
    assert resp3 == result_message(42)
    full_msg = entity.handle_entity_update.call_args.args[0]
    assert full_msg[CONF_STATE] == 21.5
    assert full_msg[CONF_ATTRIBUTES] == {"friendly": "x"}
    assert full_msg[CONF_AVAILABLE] is True


async def test_webhook_reachable_with_only_the_config_entry(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    hass_client_no_auth: ClientSessionGenerator,
) -> None:
    """The manifest loads what a webhook needs to be served over HTTP."""
    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    client = await hass_ws_client(hass)
    await client.send_json(
        {
            "id": 1,
            "type": "nodered/webhook",
            "server_id": "s1",
            "name": "hook",
            "webhook_id": "hook-id",
        }
    )
    assert await client.receive_json() == result_message(1)

    http_client = await hass_client_no_auth()
    response = await http_client.post("/api/webhook/hook-id", json={"a": 1})
    assert response.status == HTTPStatus.OK

    async with asyncio.timeout(1):
        event = await client.receive_json()
    assert event["id"] == 1
    assert event["event"]["data"]["payload"] == {"a": 1}


@pytest.mark.asyncio
@patch.object(websocket, "webhook_async_register")
async def test_websocket_webhook_register_handle_and_remove(
    mock_register: Any,
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Register a webhook and ensure requests forward to the websocket connection."""
    add_entry_with_data(hass)
    # Capture handler during registration instead of inspecting hass.data
    captured: dict[str, Any] = {}

    def fake_register(
        _hass2: HomeAssistant,
        _domain: str,
        _name: str,
        _webhook_id: str,
        _handler: Any,
        allowed_methods: Any = None,
    ) -> None:
        captured["webhook_id"] = _webhook_id
        captured["handler"] = _handler
        captured["allowed_methods"] = allowed_methods
        # Call through to the real register so HA state is populated
        return webhook_real_register(
            _hass2,
            _domain,
            _name,
            _webhook_id,
            _handler,
            allowed_methods=allowed_methods,
        )

    # Patch the registration function to capture the handler BEFORE the webhook
    # registration message is sent so we capture the handler when HA registers it.
    mock_register.side_effect = fake_register

    websocket.register_websocket_handlers(hass)
    client = await hass_ws_client(hass)
    msg = {
        "id": 13,
        "server_id": "s1",
        "name": "n",
        "webhook_id": "wid",
    }

    await client.send_json(
        {
            "id": msg["id"],
            "type": "nodered/webhook",
            "server_id": msg["server_id"],
            "name": msg["name"],
            "webhook_id": msg["webhook_id"],
        }
    )
    resp = await client.receive_json()

    assert resp == result_message(msg["id"])

    assert captured.get("handler") is not None

    request = AsyncMock()
    request.text.return_value = json.dumps({"a": 1})
    request.headers = {"h": "v"}
    request.query = {"p": "v"}
    await captured["handler"](hass, captured["webhook_id"], request)

    # Ensure the websocket connection received the event message with the payload
    event = await client.receive_json()
    assert event["type"] == "event"
    assert event["event"]["data"]["payload"] == {"a": 1}
    assert event["event"]["data"]["headers"] == {"h": "v"}
    assert event["event"]["data"]["params"] == {"p": "v"}

    # Remove the webhook and verify it is removed from hass.data
    websocket.webhook_async_unregister(hass, msg["webhook_id"])

    # Handler should no longer be registered
    found = any(
        isinstance(val, dict) and msg["webhook_id"] in val for val in hass.data.values()
    )
    assert not found


@pytest.mark.asyncio
@patch.object(websocket, "webhook_async_register")
async def test_webhook_allowed_methods_valid(
    mock_register: Any,
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Providing valid allowed methods should be normalized to uppercase and passed to register."""
    add_entry_with_data(hass)
    captured: dict[str, Any] = {}

    def fake_register(
        _hass2: HomeAssistant,
        _domain: str,
        _name: str,
        _webhook_id: str,
        _handler: Any,
        allowed_methods: Any = None,
    ) -> None:
        captured["webhook_id"] = _webhook_id
        captured["allowed_methods"] = allowed_methods
        return webhook_real_register(
            _hass2,
            _domain,
            _name,
            _webhook_id,
            _handler,
            allowed_methods=allowed_methods,
        )

    mock_register.side_effect = fake_register

    websocket.register_websocket_handlers(hass)
    client = await hass_ws_client(hass)

    msg = {
        "id": 30,
        "server_id": "s1",
        "name": "n",
        "webhook_id": "wid-methods",
        "allowed_methods": ["post", "get"],
    }

    await client.send_json({"id": msg["id"], "type": "nodered/webhook", **msg})
    resp = await client.receive_json()

    assert resp == result_message(msg["id"])
    assert "allowed_methods" in captured
    assert set(captured["allowed_methods"]) == {"GET", "POST"}


@pytest.mark.asyncio
async def test_webhook_allowed_methods_invalid(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Providing invalid allowed methods should result in validation error."""
    websocket.register_websocket_handlers(hass)
    client = await hass_ws_client(hass)

    msg = {
        "id": 31,
        "server_id": "s1",
        "name": "n",
        "webhook_id": "wid-bad",
        "allowed_methods": ["FOO"],
    }

    await client.send_json({"id": msg["id"], "type": "nodered/webhook", **msg})
    resp = await client.receive_json()

    # Schema validation should cause websocket to return an error
    assert resp["success"] is False
    assert "error" in resp


@pytest.mark.asyncio
@patch.object(websocket, "webhook_async_register")
async def test_websocket_webhook_register_value_error(
    mock_register: Any,
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Simulate registration failure when webhook async register raises ValueError."""
    add_entry_with_data(hass)

    def fake_register(
        _hass2: HomeAssistant,
        _domain: str,
        _name: str,
        _webhook_id: str,
        _handler: Any,
        allowed_methods: Any = None,
    ) -> None:
        msg = "bad"
        raise ValueError(msg)

    mock_register.side_effect = fake_register

    websocket.register_websocket_handlers(hass)
    client = await hass_ws_client(hass)
    msg = {"id": 14, "server_id": "s1", "name": "n", "webhook_id": "wid"}

    await client.send_json(
        {
            "id": msg["id"],
            "type": "nodered/webhook",
            "server_id": msg["server_id"],
            "name": msg["name"],
            "webhook_id": msg["webhook_id"],
        }
    )
    resp = await client.receive_json()

    assert resp == error_message(msg["id"], "value_error", "bad")


@pytest.mark.asyncio
@patch.object(websocket.trigger, "async_initialize_triggers")
@patch.object(websocket.trigger, "async_validate_trigger_config")
async def test_websocket_device_trigger_success_and_errors(
    mock_validate: Any,
    mock_initialize: Any,
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
) -> None:
    # Success path
    add_entry_with_data(hass)

    async def fake_validate(_hass2: Any, config: Any) -> list[Any]:
        return [config]

    async def fake_initialize(
        _hass2: HomeAssistant,
        _cfg: Any,
        _forward: Any,
        _domain: str,
        _platform: str,
        _logger: Any,
    ) -> Any:
        # return a removecallback
        def remove() -> None:
            pass

        return remove

    mock_validate.side_effect = fake_validate
    mock_initialize.side_effect = fake_initialize

    websocket.register_websocket_handlers(hass)
    client = await hass_ws_client(hass)
    msg = {"id": 15, "node_id": "n1", "device_trigger": {}}

    await client.send_json(
        {
            "id": msg["id"],
            "type": "nodered/device/trigger",
            "node_id": msg["node_id"],
            "device_trigger": msg["device_trigger"],
        }
    )
    resp = await client.receive_json()
    assert resp == result_message(msg["id"])

    # Validation error: MultipleInvalid
    async def fake_validate_raise(_hass2: HomeAssistant, _config: Any) -> list[Any]:
        raise vol.MultipleInvalid([vol.Invalid("x")])

    mock_validate.side_effect = fake_validate_raise
    msg2 = {"id": 16, "node_id": "n2", "device_trigger": {}}
    await client.send_json(
        {
            "id": msg2["id"],
            "type": "nodered/device/trigger",
            "node_id": msg2["node_id"],
            "device_trigger": msg2["device_trigger"],
        }
    )
    resp2 = await client.receive_json()
    # Should have sent an error response
    assert resp2["success"] is False
    assert resp2["error"]["code"] == "invalid_trigger"

    # RuntimeError path
    async def fake_validate_ok(_hass2: HomeAssistant, config: Any) -> list[Any]:
        return [config]

    async def fake_initialize_raise(
        _hass2: HomeAssistant,
        _cfg: Any,
        _forward: Any,
        _domain: str,
        _platform: str,
        _logger: Any,
    ) -> Any:
        msg = "fail"
        raise RuntimeError(msg)

    mock_validate.side_effect = fake_validate_ok
    mock_initialize.side_effect = fake_initialize_raise

    msg3 = {"id": 17, "node_id": "n3", "device_trigger": {}}
    await client.send_json(
        {
            "id": msg3["id"],
            "type": "nodered/device/trigger",
            "node_id": msg3["node_id"],
            "device_trigger": msg3["device_trigger"],
        }
    )
    resp3 = await client.receive_json()
    assert resp3["success"] is False
    assert resp3["error"]["code"] == "runtime_error"


@pytest.mark.asyncio
@patch.object(websocket.trigger, "async_initialize_triggers")
@patch.object(websocket.trigger, "async_validate_trigger_config")
async def test_websocket_device_trigger_remove_on_connection_close(
    mock_validate: Any,
    mock_initialize: Any,
    hass: HomeAssistant,
) -> None:
    """When the websocket connection is closed, the device trigger removal callback should be called."""
    add_entry_with_data(hass)
    captured: dict[str, Any] = {"removed": False}

    async def fake_validate(_hass2: HomeAssistant, config: Any) -> list[Any]:
        return [config]

    async def fake_initialize(
        _hass2: HomeAssistant,
        _cfg: Any,
        _forward: Any,
        _domain: str,
        _platform: str,
        _logger: Any,
    ) -> Any:
        def remove() -> None:
            captured["removed"] = True

        return remove

    # Patch the trigger helpers directly
    mock_validate.side_effect = fake_validate
    mock_initialize.side_effect = fake_initialize

    # Call the raw handler with a FakeConnection so we can inspect subscriptions
    func: Any = websocket_device_trigger
    while hasattr(func, "__wrapped__"):
        func = func.__wrapped__

    fake_conn = FakeConnection()
    msg = {"id": 99, "node_id": "node-close", "device_trigger": {}}

    # Call the handler
    await func(hass, fake_conn, msg)

    # Registration should have set a subscription for this message id
    assert msg["id"] in fake_conn.subscriptions

    # Closing the connection should call all unsubscribe callbacks
    fake_conn.close()

    # Our remove callback should have been invoked
    assert captured["removed"] is True
    # and subscriptions should now be cleared
    assert fake_conn.subscriptions == {}


@pytest.mark.asyncio
async def test_websocket_version_stores_and_clears_contrib_version(
    hass: HomeAssistant,
) -> None:
    """contrib_version is kept per connection; empty clears; omit leaves it.

    The config entry is never touched, since updating it would reload the
    integration.
    """
    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)
    fake_conn = FakeConnection()

    func: Any = websocket_version
    while hasattr(func, "__wrapped__"):
        func = func.__wrapped__

    func(hass, fake_conn, {"id": 1, "type": "nodered/version"})
    assert not contrib_announced_version(hass, fake_conn)
    assert fake_conn.sent == result_message(1, VERSION)

    func(
        hass,
        fake_conn,
        {
            "id": 2,
            "type": "nodered/version",
            CONF_CONTRIB_VERSION: "0.80.3",
        },
    )
    assert contrib_announced_version(hass, fake_conn)
    assert 2 in fake_conn.subscriptions

    func(hass, fake_conn, {"id": 3, "type": "nodered/version"})
    assert contrib_announced_version(hass, fake_conn)

    func(
        hass,
        fake_conn,
        {"id": 4, "type": "nodered/version", CONF_CONTRIB_VERSION: ""},
    )
    assert not contrib_announced_version(hass, fake_conn)
    assert CONF_CONTRIB_VERSION not in entry.data


@pytest.mark.asyncio
async def test_websocket_version_clears_contrib_version_on_disconnect(
    hass: HomeAssistant,
) -> None:
    """Disconnect after announce clears the stored contrib_version."""
    fake_conn = FakeConnection()

    func: Any = websocket_version
    while hasattr(func, "__wrapped__"):
        func = func.__wrapped__

    func(
        hass,
        fake_conn,
        {
            "id": 5,
            "type": "nodered/version",
            CONF_CONTRIB_VERSION: "0.80.3",
        },
    )
    assert contrib_announced_version(hass, fake_conn)

    fake_conn.close()
    assert not contrib_announced_version(hass, fake_conn)


async def test_websocket_version_announce_does_not_reload_entry(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """Announcing contrib_version and disconnecting must not reload the entry.

    A reload fires ``unloaded``/``loaded`` while the connection stays open, and
    contrib then registers all of its nodes a second time (device triggers
    fire twice).
    """
    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    events: list[str] = []

    @callback
    def _listener(event: Event) -> None:
        events.append(event.data[CONF_TYPE])

    hass.bus.async_listen(DOMAIN, _listener)
    client = await hass_ws_client(hass)

    await client.send_json(
        {"id": 1, "type": "nodered/version", CONF_CONTRIB_VERSION: "0.81.0"}
    )
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()
    assert hass.data[CONTRIB_VERSION_DATA]

    await client.close()
    await hass.async_block_till_done()
    assert not hass.data[CONTRIB_VERSION_DATA]

    assert events == []


@pytest.mark.asyncio
@patch.object(
    websocket.trigger, "async_initialize_triggers", new=AsyncMock(return_value=None)
)
@patch.object(websocket.trigger, "async_validate_trigger_config")
async def test_websocket_device_trigger_attach_failure(
    mock_validate: AsyncMock,
    hass: HomeAssistant,
) -> None:
    """A trigger that fails to attach replies an error and stores no subscription."""
    add_entry_with_data(hass)
    mock_validate.side_effect = lambda _hass, config: config

    func: Any = websocket_device_trigger
    while hasattr(func, "__wrapped__"):
        func = func.__wrapped__

    fake_conn = FakeConnection()
    msg = {"id": 98, "node_id": "node-fail", "device_trigger": {}}

    await func(hass, fake_conn, msg)

    assert fake_conn.sent == error_message(
        98,
        "trigger_not_attached",
        "Device trigger could not be attached, check the Home Assistant log",
        translation_domain=DOMAIN,
        translation_key="trigger_not_attached",
    )
    assert fake_conn.subscriptions == {}
