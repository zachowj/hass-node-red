"""Tests for sentence websocket triggers and helpers."""

import asyncio
import sys
import time
import types
from typing import Any
from unittest.mock import patch

import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.typing import MockHAClientWebSocket, WebSocketGenerator

from custom_components.nodered import sentence as sentence_mod, websocket
from custom_components.nodered.const import DOMAIN
from custom_components.nodered.sentence import convert_recognize_result_to_dict
from custom_components.nodered.server import async_server_contrib_versions
from homeassistant.components import conversation
from homeassistant.components.websocket_api.messages import error_message
from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.setup import async_setup_component
from tests.helpers import FakeConversationManager, add_entry_with_data


def test_convert_recognize_result_to_dict_various(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """convert_recognize_result_to_dict should serialize different types."""

    # Sentence-like object
    class DummySentence:
        def __init__(self, text: str) -> None:
            self.text = text
            self.pattern = None

    monkeypatch.setattr(sentence_mod, "Sentence", DummySentence)

    s = DummySentence("hello")
    assert convert_recognize_result_to_dict(s) == {"text": "hello", "pattern": None}

    # Object with __dict__ and nested structures
    class Obj:
        def __init__(self) -> None:
            self.a = 1
            self.b = [2, "x"]
            self.c = {"k": 3}

    o = Obj()
    assert convert_recognize_result_to_dict(o) == {"a": 1, "b": [2, "x"], "c": {"k": 3}}

    # Lists and dicts
    assert convert_recognize_result_to_dict([1, 2, "x"]) == [1, 2, "x"]
    assert convert_recognize_result_to_dict({"k": "v"}) == {"k": "v"}

    # Primitive
    primitive_value = 5
    assert convert_recognize_result_to_dict(primitive_value) == primitive_value

    # Fallback for non-serializable (object with no __dict__)
    obj = object()
    assert isinstance(convert_recognize_result_to_dict(obj), str)


@pytest.mark.asyncio
@patch.dict(sys.modules)
async def test_websocket_sentence_manager_none_returns_value_error(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """When get_agent_manager returns None, websocket_sentence should send value_error."""
    add_entry_with_data(hass)

    # Simulate manager missing by creating fake conversation submodules
    agent_manager_mod = types.ModuleType(
        "homeassistant.components.conversation.agent_manager"
    )

    def get_agent_manager(_hass: HomeAssistant) -> None:
        return None

    agent_manager_mod.get_agent_manager = get_agent_manager  # pyright: ignore[reportAttributeAccessIssue]

    trigger_mod = types.ModuleType("homeassistant.components.conversation.trigger")

    class TriggerDetails:
        def __init__(self, sentences: list[str], trigger: Any) -> None:
            self.sentences = sentences
            self.trigger = trigger

    trigger_mod.TriggerDetails = TriggerDetails  # pyright: ignore[reportAttributeAccessIssue]

    sys.modules["homeassistant.components.conversation.agent_manager"] = (
        agent_manager_mod
    )
    sys.modules["homeassistant.components.conversation.trigger"] = trigger_mod

    websocket.register_websocket_handlers(hass)
    client = await hass_ws_client(hass)

    msg = {
        "id": 10,
        "type": "nodered/sentence",
        "server_id": "s1",
        "sentences": ["hi"],
        "response": "Done",
        "response_timeout": 1,
        "response_type": "fixed",
    }

    await client.send_json(msg)
    resp = await client.receive_json()

    assert resp == error_message(
        msg["id"],
        "value_error",
        "Conversation integration not loaded",
        translation_domain=DOMAIN,
        translation_key="conversation_not_loaded",
    )


async def _subscribe(client: MockHAClientWebSocket, timeout: float = 5) -> int:
    """Add a sentence trigger with a dynamic response; return its message id."""
    await client.send_json_auto_id(
        {
            "type": "nodered/sentence",
            "server_id": "s",
            "sentences": ["hello"],
            "response": "Done",
            "response_type": "dynamic",
            "response_timeout": timeout,
        }
    )
    result = await client.receive_json()
    assert result["success"]
    return result["id"]


async def _response_id(client: MockHAClientWebSocket) -> int:
    """Receive a sentence event and return its response id."""
    event = await client.receive_json()
    assert event["type"] == "event"
    return event["event"]["data"]["responseId"]


async def _reply(
    client: MockHAClientWebSocket, response_id: int, response: str
) -> dict[str, Any]:
    await client.send_json_auto_id(
        {
            "type": "nodered/sentence_response",
            "response_id": response_id,
            "response": response,
        }
    )
    return await client.receive_json()


@pytest.mark.usefixtures("config_entry")
async def test_overlapping_runs_each_get_their_own_reply(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    manager: FakeConversationManager,
) -> None:
    client = await hass_ws_client(hass)
    await _subscribe(client)
    assert async_server_contrib_versions(hass) == {"s": [None]}

    first = manager.speak()
    first_id = await _response_id(client)
    second = manager.speak()
    second_id = await _response_id(client)

    assert (await _reply(client, second_id, "two"))["success"]
    assert (await _reply(client, first_id, "one"))["success"]

    assert await first == "one"
    assert await second == "two"


async def _assert_not_found(
    client: MockHAClientWebSocket, response_id: int, response: str
) -> None:
    result = await _reply(client, response_id, response)
    assert result == error_message(
        result["id"],
        "sentence_response_not_found",
        f"Sentence response not found for id: {response_id}",
        translation_domain=DOMAIN,
        translation_key="sentence_response_not_found",
        translation_placeholders={"response_id": str(response_id)},
    )


async def test_response_ids_continue_across_an_entry_reload(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    manager: FakeConversationManager,
    config_entry: MockConfigEntry,
) -> None:
    client = await hass_ws_client(hass)
    await _subscribe(client)
    run = manager.speak()
    before = await _response_id(client)
    await _reply(client, before, "ok")
    await run

    assert await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done()
    await _subscribe(client)
    run = manager.speak(-1)
    after = await _response_id(client)
    await _reply(client, after, "ok")
    await run

    assert after == before + 1


@pytest.mark.usefixtures("config_entry")
async def test_response_ids_start_from_the_clock(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    manager: FakeConversationManager,
) -> None:
    """A Home Assistant restart doesn't start the ids over."""
    client = await hass_ws_client(hass)
    await _subscribe(client)

    started = time.time()
    run = manager.speak()
    response_id = await _response_id(client)
    await _reply(client, response_id, "ok")
    await run

    # Milliseconds, so ids from before a restart stay behind the new ones
    assert started * 1000 - 1 <= response_id <= time.time() * 1000


@pytest.mark.usefixtures("config_entry")
async def test_late_reply_is_not_found_and_does_not_answer_a_later_run(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    manager: FakeConversationManager,
) -> None:
    client = await hass_ws_client(hass)
    await _subscribe(client, timeout=0.2)
    first = manager.speak()
    first_id = await _response_id(client)
    assert await first == "Done"

    second = manager.speak()
    second_id = await _response_id(client)
    await _assert_not_found(client, first_id, "late")
    assert (await _reply(client, second_id, "two"))["success"]

    assert await second == "two"


@pytest.mark.usefixtures("config_entry")
async def test_overlapping_runs_that_time_out_both_fall_back(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    manager: FakeConversationManager,
) -> None:
    client = await hass_ws_client(hass)
    await _subscribe(client, timeout=0.05)

    runs = [manager.speak(), manager.speak()]

    assert await asyncio.gather(*runs) == ["Done", "Done"]


@pytest.mark.usefixtures("config_entry")
async def test_reply_from_another_connection_is_accepted(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    manager: FakeConversationManager,
) -> None:
    trigger_client = await hass_ws_client(hass)
    response_client = await hass_ws_client(hass)
    await _subscribe(trigger_client)
    run = manager.speak()
    response_id = await _response_id(trigger_client)

    assert (await _reply(response_client, response_id, "other"))["success"]

    assert await run == "other"


@pytest.mark.usefixtures("config_entry")
async def test_connections_with_the_same_message_id_do_not_share_a_reply(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    manager: FakeConversationManager,
) -> None:
    first_client = await hass_ws_client(hass)
    second_client = await hass_ws_client(hass)
    # Each client numbers its own messages, so both triggers get the same id
    assert await _subscribe(first_client) == await _subscribe(second_client)

    first = manager.speak(0)
    first_id = await _response_id(first_client)
    second = manager.speak(1)
    second_id = await _response_id(second_client)
    assert (await _reply(first_client, first_id, "one"))["success"]
    assert (await _reply(second_client, second_id, "two"))["success"]

    assert await first == "one"
    assert await second == "two"


@pytest.mark.usefixtures("config_entry")
@pytest.mark.parametrize("ending", ["unsubscribe", "close"])
async def test_removing_a_trigger_makes_its_waiting_run_fall_back_at_once(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    manager: FakeConversationManager,
    ending: str,
) -> None:
    client = await hass_ws_client(hass)
    message_id = await _subscribe(client, timeout=60)
    run = manager.speak()
    response_id = await _response_id(client)

    if ending == "unsubscribe":
        await client.send_json_auto_id(
            {"type": "unsubscribe_events", "subscription": message_id}
        )
        assert (await client.receive_json())["success"]
    else:
        await client.close()

    async with asyncio.timeout(1):
        assert await run == "Done"
    assert not manager.handlers
    await _assert_not_found(await hass_ws_client(hass), response_id, "late")


@pytest.mark.usefixtures("config_entry")
@pytest.mark.parametrize("from_satellite", [False, True])
async def test_sentence_trigger_sends_spoken_text_and_device(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    entity_registry: er.EntityRegistry,
    device_registry: dr.DeviceRegistry,
    from_satellite: bool,
) -> None:
    """A sentence heard by Assist reaches Node-RED as text, with its device."""
    assert await async_setup_component(hass, "homeassistant", {})
    assert await async_setup_component(hass, "conversation", {})
    client = await hass_ws_client(hass)

    device_id: str | None = "dev1"
    satellite_id: str | None = None
    if from_satellite:
        # The satellite's device wins over the one the request came from
        entry = MockConfigEntry(domain="test")
        entry.add_to_hass(hass)
        device = device_registry.async_get_or_create(
            config_entry_id=entry.entry_id, identifiers={("test", "satellite")}
        )
        satellite_id = entity_registry.async_get_or_create(
            "assist_satellite", "test", "satellite", device_id=device.id
        ).entity_id

    await client.send_json(
        {
            "id": 5,
            "type": "nodered/sentence",
            "server_id": "s",
            "sentences": ["test {thing}"],
            "response": "Done",
        }
    )
    assert (await client.receive_json())["success"]

    await conversation.async_converse(
        hass,
        "test one",
        None,
        Context(),
        device_id="dev1",
        satellite_id=satellite_id,
    )
    data = (await client.receive_json())["event"]["data"]

    if from_satellite:
        device_id = device.id
    assert data["sentence"] == "test one"
    assert data["deviceId"] == device_id
