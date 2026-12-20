"""Helpers for testing Node-RED Home Assistant integration.

Provides fake connection classes and utilities for test cases.

Note:
    `FakeConnection.sent` is a convenience alias for the most recent
    entry in `sent_history` (the last sent message). Prefer using
    `sent_history` when asserting ordering or multiple sent messages.
"""

import asyncio
from collections.abc import Callable, Hashable
import contextlib
import copy
from types import SimpleNamespace
from typing import Any

from pytest_homeassistant.common import MockConfigEntry

from custom_components.nodered.const import CONF_CONTRIB_VERSION, DOMAIN
from custom_components.nodered.data import NodeRedData
from custom_components.nodered.websocket import websocket_version
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.components.websocket_api.messages import (
    error_message,
    event_message,
    result_message,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.device_registry import DeviceEntry
from homeassistant.helpers.entity_registry import RegistryEntry


class FakeConnection(ActiveConnection):
    """A Fake ActiveConnection-compatible connection for tests."""

    def __init__(self) -> None:
        # history of sent messages (deepcopied) for easier assertions
        self.sent_history: list[Any] = []
        # subscriptions map message ids to removal callbacks
        self.subscriptions: dict[Hashable, Callable[[], Any]] = {}
        # mimic an admin user required by the websocket decorators
        self.user = type("U", (), {"is_admin": True})
        self.last_id = 0
        self.can_coalesce = False
        self.supported_features: dict[str, float] = {}

    @property
    def sent(self) -> Any | None:
        """Return the most recent sent message or None.

        This is a read-only convenience that reflects `sent_history`.
        """
        return self.sent_history[-1] if self.sent_history else None

    def send_message(self, msg: dict[str, Any]) -> None:
        """Store the message that would be sent over the websocket.

        The message is deep-copied before storing to avoid tests being affected by
        subsequent mutations of the object passed in.
        """
        msg_copy = copy.deepcopy(msg)
        self.sent_history.append(msg_copy)

    def send_result(self, msg_id: int, result: Any | None = None) -> None:
        """Send a websocket result message (wrapper around `send_message`)."""
        self.send_message(result_message(msg_id, result))

    def send_event(self, msg_id: int, event: Any | None = None) -> None:
        """Send a websocket event message (wrapper around `send_message`)."""
        self.send_message(event_message(msg_id, event))

    def send_error(  # noqa: PLR0917
        self,
        msg_id: int,
        code: str,
        message: str,
        translation_key: str | None = None,
        translation_domain: str | None = None,
        translation_placeholders: dict[str, Any] | None = None,
    ) -> None:
        """Send a websocket error message (wrapper around `send_message`)."""
        self.send_message(
            error_message(
                msg_id,
                code,
                message,
                translation_key=translation_key,
                translation_domain=translation_domain,
                translation_placeholders=translation_placeholders,
            )
        )

    def context(self, msg: dict[str, Any]) -> Context:
        """Return a basic Home Assistant Context for use in tests."""
        _ = msg
        return Context()

    def async_handle_exception(self, msg: dict[str, Any], err: Exception) -> None:
        """Record an exception so tests can inspect it."""
        _ = msg
        exc = {"_exception": str(err)}
        # store a deepcopy to preserve immutability guarantees
        self.sent_history.append(copy.deepcopy(exc))

    def async_handle_close(self) -> None:
        """Clean up subscriptions similar to a real connection closing."""
        for unsub in list(self.subscriptions.values()):
            with contextlib.suppress(Exception):
                unsub()
        self.subscriptions.clear()

    # Convenience helpers
    def reset(self) -> None:
        """Reset the connection state (clears history and subscriptions)."""
        self.sent_history.clear()
        self.subscriptions.clear()

    def close(self) -> None:
        """Synchronous alias for closing the connection and cleaning up subscriptions."""
        self.async_handle_close()

    def register_subscription(
        self, msg_id: Hashable, unsubscribe: Callable[[], Any]
    ) -> None:
        """Register a subscription removal callback for a given message id."""
        self.subscriptions[msg_id] = unsubscribe

    def set_supported_features(self, features: dict[str, float]) -> None:
        """Set supported features and update coalescing flag."""
        self.supported_features = features
        self.can_coalesce = features.get("coalesce", False)

    def get_description(self, request: Any | None = None) -> str:
        """Return a basic description of the connection.

        Optionally includes the request in the string.
        """
        name = getattr(self.user, "name", "")
        if request:
            return f"{name} {request}"
        return name


def user_input(text: str) -> Any:
    """Return what a sentence trigger reads from a ConversationInput."""
    return SimpleNamespace(text=text, device_id="dev1", satellite_id=None)


def add_entry_with_data(hass: HomeAssistant) -> MockConfigEntry:
    """Add a loaded entry with empty runtime data, without its platforms."""
    entry = MockConfigEntry(domain=DOMAIN)
    entry.add_to_hass(hass)
    entry.runtime_data = NodeRedData()
    entry.mock_state(hass, ConfigEntryState.LOADED)
    return entry


class FakeConversationManager:
    """Stand in for the conversation agent manager, which fires sentence triggers."""

    def __init__(self) -> None:
        self.handlers: list[Callable[..., Any]] = []

    def register_trigger(
        self, sentences: list[str], trigger: Callable[..., Any]
    ) -> Callable[[], None]:
        self.handlers.append(trigger)
        return lambda: self.handlers.remove(trigger)

    def speak(self, trigger: int = 0) -> asyncio.Task[str]:
        """Start a run of a registered sentence trigger."""
        return asyncio.create_task(self.handlers[trigger](user_input("hello"), None))


def create_device_with_entity(
    hass: HomeAssistant,
    device_id: str,
    entity_domain: str = "sensor",
    entity_unique_id: str | None = None,
) -> tuple[MockConfigEntry, DeviceEntry, RegistryEntry]:
    """Create a device linked to a config entry and an entity for tests.

    Returns a tuple: (config_entry, device_entry, entity_entry).

    - `device_id` is used as the underlying Node-RED device identifier.
    - `entity_domain` and `entity_unique_id` determine the created entity; if
      `entity_unique_id` is None it will default to the device_id.
    """
    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)

    dev_reg = dr.async_get(hass)
    device = dev_reg.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, device_id)},
    )

    ent_reg = er.async_get(hass)
    unique_id = entity_unique_id or device_id
    entity = ent_reg.async_get_or_create(
        entity_domain, DOMAIN, unique_id, device_id=device.id
    )

    return entry, device, entity


def announce_contrib_version(
    hass: HomeAssistant,
    connection: FakeConnection | None = None,
    contrib_version: str = "0.80.3",
) -> FakeConnection:
    """Announce a contrib version through ``nodered/version``, as contrib does.

    Returns the connection; close it to drop the announce again.
    """
    connection = connection or FakeConnection()
    func: Any = websocket_version
    while hasattr(func, "__wrapped__"):
        func = func.__wrapped__
    func(
        hass,
        connection,
        {"id": 1, "type": "nodered/version", CONF_CONTRIB_VERSION: contrib_version},
    )
    return connection
