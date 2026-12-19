"""Tests for Node-RED button entity."""

import threading
from typing import Any

from pytest_homeassistant.common import MockConfigEntry

from custom_components.nodered.const import DOMAIN
from custom_components.nodered.websocket import websocket_discovery
from homeassistant.core import HomeAssistant
from tests.helpers import FakeConnection


class ThreadRecordingConnection(FakeConnection):
    """Also record which thread each message was sent from."""

    def __init__(self) -> None:
        """Start with no messages sent."""
        super().__init__()
        self.threads: list[int] = []

    def send_message(self, msg: dict[str, Any]) -> None:
        """Record the sending thread."""
        self.threads.append(threading.get_ident())
        super().send_message(msg)


async def test_button_press_sends_event_from_the_event_loop(
    hass: HomeAssistant,
) -> None:
    """Pressing sends one event, on the event loop as the connection requires."""
    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)

    connection = ThreadRecordingConnection()
    websocket_discovery(
        hass,
        connection,
        {
            "id": 1,
            "type": "nodered/discovery",
            "component": "button",
            "server_id": "server",
            "node_id": "node",
            "config": {"name": "test"},
        },
    )
    await hass.async_block_till_done()
    connection.sent_history.clear()
    connection.threads.clear()

    await hass.services.async_call(
        "button", "press", {"entity_id": "button.test"}, blocking=True
    )

    assert connection.sent["type"] == "event"
    assert connection.sent["event"]["type"] == "automation_triggered"
    assert connection.sent["event"]["data"]["entity"].entity_id == "button.test"
    assert (
        connection.sent["event"]["data"]["entity"].state
        == hass.states.get("button.test").state
    )
    assert connection.threads == [threading.get_ident()]
