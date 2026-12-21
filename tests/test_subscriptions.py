"""Tests for how Node-RED's Subscriptions end, through the websocket API."""

import asyncio
from collections.abc import Callable, Iterator
from typing import Any
from unittest.mock import patch

import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.typing import (
    ClientSessionGenerator,
    MockHAClientWebSocket,
    WebSocketGenerator,
)

from custom_components.nodered import websocket
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.setup import async_setup_component
from tests.helpers import FakeConversationManager, user_input


@pytest.fixture(autouse=True)
async def webhook_fixture(hass: HomeAssistant) -> None:
    """Serve webhooks, as Home Assistant's default config does."""
    assert await async_setup_component(hass, "webhook", {})


async def _send(client: MockHAClientWebSocket, msg: dict[str, Any]) -> int:
    """Send a command that must succeed; return its message id."""
    await client.send_json_auto_id(dict(msg))
    result = await client.receive_json()
    assert result["success"], result
    return result["id"]


SENTENCE = {
    "type": "nodered/sentence",
    "server_id": "s",
    "sentences": ["hello"],
    "response": "Done",
}


WEBHOOK = {
    "type": "nodered/webhook",
    "server_id": "s",
    "name": "hook",
    "webhook_id": "hook-id",
}


DEVICE_TRIGGER = {
    "type": "nodered/device/trigger",
    "node_id": "button",
    "device_trigger": {},
}


BUTTON = {
    "type": "nodered/discovery",
    "component": "button",
    "server_id": "s",
    "node_id": "button",
    "config": {"name": "button"},
}


class FakeDeviceTriggers:
    """Stand in for attaching device triggers, which can be held back."""

    def __init__(self) -> None:
        self.actions: list[Callable[..., None]] = []
        self.attaching = asyncio.Event()
        self.attach = asyncio.Event()
        self.attach.set()

    async def initialize(
        self, _hass: HomeAssistant, _config: Any, action: Any, *_: Any
    ) -> Callable[[], None]:
        self.attaching.set()
        await self.attach.wait()
        self.actions.append(action)
        return lambda: self.actions.remove(action)

    def press(self) -> None:
        for action in list(self.actions):
            action({"trigger": {"button": 1}})


@pytest.fixture(name="triggers")
def triggers_fixture() -> Iterator[FakeDeviceTriggers]:
    """Fake attaching device triggers."""
    triggers = FakeDeviceTriggers()

    async def validate(_hass: HomeAssistant, config: Any) -> Any:
        return config

    with (
        patch.object(websocket.trigger, "async_validate_trigger_config", validate),
        patch.object(
            websocket.trigger, "async_initialize_triggers", triggers.initialize
        ),
    ):
        yield triggers


async def _received(client: MockHAClientWebSocket) -> list[dict[str, Any]]:
    """Return everything sent to the client that it hasn't read yet."""
    await client.send_json_auto_id({"type": "ping"})
    messages = []
    while (message := await client.receive_json())["type"] != "pong":
        messages.append(message)
    return messages


async def _webhook_events(
    hass: HomeAssistant,
    hass_client_no_auth: ClientSessionGenerator,
    client: MockHAClientWebSocket,
) -> list[int]:
    """Call the webhook; return the message ids its events arrived on."""
    http = await hass_client_no_auth()
    await http.post("/api/webhook/hook-id")
    await hass.async_block_till_done()
    return [m["id"] for m in await _received(client) if m["type"] == "event"]


async def _reload(hass: HomeAssistant, entry: MockConfigEntry) -> None:
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()


async def test_unload_removes_sentence_triggers(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    manager: FakeConversationManager,
    config_entry: MockConfigEntry,
) -> None:
    client = await hass_ws_client(hass)
    await _send(client, SENTENCE)

    assert await hass.config_entries.async_unload(config_entry.entry_id)

    assert not manager.handlers


async def test_unload_removes_webhooks(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    hass_client_no_auth: ClientSessionGenerator,
    config_entry: MockConfigEntry,
) -> None:
    client = await hass_ws_client(hass)
    message_id = await _send(client, WEBHOOK)
    assert await _webhook_events(hass, hass_client_no_auth, client) == [message_id]

    assert await hass.config_entries.async_unload(config_entry.entry_id)

    assert await _webhook_events(hass, hass_client_no_auth, client) == []


async def test_old_connection_closing_after_a_reload_keeps_the_new_webhook(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    hass_client_no_auth: ClientSessionGenerator,
    config_entry: MockConfigEntry,
) -> None:
    old = await hass_ws_client(hass)
    await _send(old, WEBHOOK)
    await _reload(hass, config_entry)
    new = await hass_ws_client(hass)
    message_id = await _send(new, WEBHOOK)

    await old.close()
    await hass.async_block_till_done()

    assert await _webhook_events(hass, hass_client_no_auth, new) == [message_id]


async def test_unload_removes_device_triggers(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    triggers: FakeDeviceTriggers,
    config_entry: MockConfigEntry,
) -> None:
    client = await hass_ws_client(hass)
    await _send(client, DEVICE_TRIGGER)

    assert await hass.config_entries.async_unload(config_entry.entry_id)

    assert not triggers.actions


async def test_device_trigger_fires_once_after_a_reload(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    triggers: FakeDeviceTriggers,
    config_entry: MockConfigEntry,
) -> None:
    client = await hass_ws_client(hass)
    await _send(client, DEVICE_TRIGGER)
    await _reload(hass, config_entry)
    message_id = await _send(client, DEVICE_TRIGGER)

    triggers.press()

    assert await _received(client) == [
        {
            "id": message_id,
            "type": "event",
            "event": {"type": "device_trigger", "data": {"button": 1}},
        }
    ]


@pytest.mark.usefixtures("config_entry")
async def test_device_trigger_fired_off_the_event_loop_is_sent(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    triggers: FakeDeviceTriggers,
) -> None:
    client = await hass_ws_client(hass)
    message_id = await _send(client, DEVICE_TRIGGER)

    await hass.async_add_executor_job(triggers.press)

    assert [m["id"] for m in await _received(client)] == [message_id]


async def test_sentence_trigger_fires_once_after_a_reload(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    manager: FakeConversationManager,
    config_entry: MockConfigEntry,
) -> None:
    client = await hass_ws_client(hass)
    await _send(client, SENTENCE)
    await _reload(hass, config_entry)
    message_id = await _send(client, SENTENCE)

    for trigger in range(len(manager.handlers)):
        assert await manager.speak(trigger) == "Done"

    assert [m["id"] for m in await _received(client)] == [message_id]


@pytest.mark.usefixtures("config_entry")
async def test_run_of_a_removed_sentence_trigger_falls_back_at_once(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    manager: FakeConversationManager,
) -> None:
    client = await hass_ws_client(hass)
    message_id = await _send(
        client, SENTENCE | {"response_type": "dynamic", "response_timeout": 60}
    )
    # The conversation agent may still hold the callback of a removed trigger
    handle_trigger = manager.handlers[0]
    await _send(client, {"type": "unsubscribe_events", "subscription": message_id})

    async with asyncio.timeout(1):
        assert await handle_trigger(user_input("hello"), None) == "Done"
    assert await _received(client) == []


@pytest.mark.parametrize("ending", ["close", "unload", "unsubscribe"])
async def test_ending_while_attaching_leaves_nothing_attached(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    triggers: FakeDeviceTriggers,
    config_entry: MockConfigEntry,
    ending: str,
) -> None:
    client = await hass_ws_client(hass)
    triggers.attach.clear()
    await client.send_json({"id": 1, **DEVICE_TRIGGER})
    await triggers.attaching.wait()

    if ending == "close":
        await client.close()
    elif ending == "unload":
        assert await hass.config_entries.async_unload(config_entry.entry_id)
    else:
        await client.send_json(
            {"id": 2, "type": "unsubscribe_events", "subscription": 1}
        )
        assert (await client.receive_json())["success"]
    triggers.attach.set()
    await hass.async_block_till_done(wait_background_tasks=True)

    assert not triggers.actions
    if ending != "close":
        result = await client.receive_json()
        assert result["success"] is (ending == "unsubscribe"), result


@pytest.mark.parametrize("command", [SENTENCE, DEVICE_TRIGGER, WEBHOOK])
async def test_subscribing_while_unloaded_is_rejected(  # noqa: PLR0917
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    hass_client_no_auth: ClientSessionGenerator,
    manager: FakeConversationManager,
    triggers: FakeDeviceTriggers,
    config_entry: MockConfigEntry,
    command: dict[str, Any],
) -> None:
    client = await hass_ws_client(hass)
    assert await hass.config_entries.async_unload(config_entry.entry_id)

    await client.send_json_auto_id(dict(command))
    result = await client.receive_json()
    await hass.async_block_till_done()

    assert not result["success"], result
    assert result["error"]["translation_key"] == "integration_not_loaded"
    await _assert_not_subscribed(client, result["id"])
    assert await _received(client) == []
    assert not manager.handlers
    assert not triggers.actions
    assert await _webhook_events(hass, hass_client_no_auth, client) == []


async def test_failed_unload_keeps_subscriptions(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    hass_client_no_auth: ClientSessionGenerator,
    triggers: FakeDeviceTriggers,
    config_entry: MockConfigEntry,
) -> None:
    client = await hass_ws_client(hass)
    webhook_id = await _send(client, WEBHOOK)
    trigger_id = await _send(client, DEVICE_TRIGGER)

    with patch.object(
        hass.config_entries, "async_forward_entry_unload", return_value=False
    ):
        assert not await hass.config_entries.async_unload(config_entry.entry_id)

    triggers.press()
    assert [m["id"] for m in await _received(client)] == [trigger_id]
    assert await _webhook_events(hass, hass_client_no_auth, client) == [webhook_id]


async def test_unload_ends_every_subscription_when_one_fails(  # noqa: PLR0917
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    hass_client_no_auth: ClientSessionGenerator,
    triggers: FakeDeviceTriggers,
    config_entry: MockConfigEntry,
    caplog: pytest.LogCaptureFixture,
) -> None:
    client = await hass_ws_client(hass)
    removed: list[str] = []

    def initialize_with_failing_removal(node_id: str) -> Callable[..., Any]:
        async def initialize(*args: Any) -> Callable[[], None]:
            await triggers.initialize(*args)

            def remove() -> None:
                removed.append(node_id)
                raise RuntimeError("boom")

            return remove

        return initialize

    # Both fail, so whichever ends first, the other must still be ended
    for node_id in ("button-1", "button-2"):
        with patch.object(
            websocket.trigger,
            "async_initialize_triggers",
            initialize_with_failing_removal(node_id),
        ):
            await _send(client, {**DEVICE_TRIGGER, "node_id": node_id})
    await _send(client, WEBHOOK)

    assert await hass.config_entries.async_unload(config_entry.entry_id)

    assert sorted(removed) == ["button-1", "button-2"]
    assert caplog.text.count("Error closing a subscription") == 2
    assert await _webhook_events(hass, hass_client_no_auth, client) == []


async def _is_available(hass: HomeAssistant) -> bool:
    await hass.async_block_till_done()
    state = hass.states.get("button.button")
    assert state
    return state.state != STATE_UNAVAILABLE


@pytest.mark.usefixtures("config_entry")
@pytest.mark.parametrize("ending", ["close", "unsubscribe"])
async def test_entity_goes_unavailable_when_its_subscription_ends(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, ending: str
) -> None:
    client = await hass_ws_client(hass)
    message_id = await _send(client, BUTTON)
    assert await _is_available(hass)

    if ending == "close":
        await client.close()
    else:
        await _send(client, {"type": "unsubscribe_events", "subscription": message_id})

    assert not await _is_available(hass)


@pytest.mark.usefixtures("config_entry")
async def test_entity_follows_rediscovery_to_the_new_connection(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    old = await hass_ws_client(hass)
    await _send(old, BUTTON)
    new = await hass_ws_client(hass)
    message_id = await _send(new, BUTTON)

    await old.close()
    assert await _is_available(hass)
    await hass.services.async_call(
        "button", "press", {"entity_id": "button.button"}, blocking=True
    )
    assert [m["id"] for m in await _received(new)] == [message_id]

    await new.close()
    assert not await _is_available(hass)


async def test_entity_does_not_go_unavailable_during_unload(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    config_entry: MockConfigEntry,
) -> None:
    client = await hass_ws_client(hass)
    await _send(client, BUTTON)
    await hass.async_block_till_done()
    written_by_entity: list[str] = []

    @callback
    def record(event: Event[EventStateChangedData]) -> None:
        new_state = event.data["new_state"]
        # Removing the entity leaves Home Assistant's own "restored" state
        if new_state and not new_state.attributes.get("restored"):
            written_by_entity.append(new_state.state)

    async_track_state_change_event(hass, "button.button", record)

    assert await hass.config_entries.async_unload(config_entry.entry_id)
    await hass.async_block_till_done()

    assert STATE_UNAVAILABLE not in written_by_entity


async def _assert_not_subscribed(
    client: MockHAClientWebSocket, message_id: int
) -> None:
    """Assert that there is nothing to unsubscribe under the message id."""
    await client.send_json_auto_id(
        {"type": "unsubscribe_events", "subscription": message_id}
    )
    result = await client.receive_json()
    assert not result["success"], result
    assert result["error"]["code"] == "not_found"


@pytest.mark.usefixtures("config_entry")
async def test_rejected_discovery_leaves_no_subscription(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    client = await hass_ws_client(hass)

    await client.send_json_auto_id(
        {
            "type": "nodered/discovery",
            "component": "text",
            "server_id": "s",
            "node_id": "text",
            "config": {"max_length": 3},
            "state": "too long",
        }
    )
    result = await client.receive_json()

    assert not result["success"], result
    await _assert_not_subscribed(client, result["id"])


@pytest.mark.usefixtures("config_entry", "triggers")
async def test_failed_device_trigger_leaves_no_subscription(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    client = await hass_ws_client(hass)

    with patch.object(
        websocket.trigger,
        "async_initialize_triggers",
        side_effect=HomeAssistantError("boom"),
    ):
        await client.send_json_auto_id(dict(DEVICE_TRIGGER))
        result = await client.receive_json()

    assert not result["success"], result
    await _assert_not_subscribed(client, result["id"])
