"""Own Node-RED's Subscriptions.

A Subscription is one (connection, message id) on which Node-RED awaits events.
It ends when its connection closes, Node-RED unsubscribes, or the integration
unloads, and whatever lives as long as it does ends with it.

Server tracking and the contrib version are not Subscriptions: they belong to
the connection and must survive an unload.
"""

import asyncio
from collections.abc import Callable, Iterator
from itertools import count
import json
import logging
import threading
import time
from typing import Any

from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.components.websocket_api.messages import event_message
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util.hass_dict import HassKey

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)


class Subscription:
    """One message id on which Node-RED awaits events.

    Create with `async_subscribe`.
    """

    def __init__(
        self,
        hass: HomeAssistant,
        connection: ActiveConnection,
        message_id: int,
        on_close: CALLBACK_TYPE,
        is_webhook: bool,
    ) -> None:
        """Initialize an open Subscription."""
        self.is_webhook = is_webhook
        self._hass = hass
        self._connection = connection
        self._message_id = message_id
        self._on_close = on_close
        self._closed = False
        # Requests waiting for a reply
        self._waiting: set[asyncio.Future[str | None]] = set()

    @property
    def connection(self) -> ActiveConnection:
        """Return the connection events are sent on."""
        return self._connection

    @property
    def closed(self) -> bool:
        """Return whether the Subscription has ended, with or without teardown."""
        return self._closed

    def send(
        self, event: Any, *, encoder: type[json.JSONEncoder] | None = None
    ) -> None:
        """Send an event, unless the Subscription has ended.

        Safe to call off the event loop. With an encoder, the event is serialized
        here, in the caller's thread.
        """
        if self._closed:
            return
        message: Any = event_message(self._message_id, event)
        if encoder is not None:
            message = json.dumps(message, cls=encoder, allow_nan=False)
        if self._hass.loop_thread_id == threading.get_ident():
            self._connection.send_message(message)
        else:
            self._hass.loop.call_soon_threadsafe(self._connection.send_message, message)

    async def request(
        self, build_event: Callable[[int], Any], timeout: float
    ) -> str | None:
        """Send an event with a new response id and wait for the reply to it.

        Returns None if no reply arrives in time, or if the Subscription ends.
        """
        if self._closed:
            return None
        hass = self._hass
        # Seeded from the clock, so a Home Assistant restart doesn't reuse ids
        ids = hass.data.setdefault(RESPONSE_IDS, count(time.time_ns() // 1_000_000))
        pending = hass.data.setdefault(PENDING_REPLIES, {})
        response_id = next(ids)
        future: asyncio.Future[str | None] = hass.loop.create_future()
        pending[response_id] = future
        self._waiting.add(future)
        try:
            self.send(build_event(response_id))
            return await asyncio.wait_for(future, timeout)
        except TimeoutError:
            _LOGGER.debug("Timeout reached for response %s", response_id)
            return None
        finally:
            del pending[response_id]
            self._waiting.discard(future)

    @callback
    def detach(self) -> None:
        """Give the Subscription up without running its teardown.

        The message id is left alone if something else took it over.
        """
        self._async_release_message_id()
        self._async_mark_closed()

    @callback
    def _async_release_message_id(self) -> None:
        """Remove the message id from the connection, if it is still ours."""
        subscriptions = self._connection.subscriptions
        if subscriptions.get(self._message_id) == self._async_tear_down:
            del subscriptions[self._message_id]

    @callback
    def async_close(self) -> None:
        """End the Subscription from this side, running its teardown."""
        self._async_release_message_id()
        self._async_tear_down()

    @callback
    def _async_mark_closed(self) -> None:
        """Stop sending, and release the pending requests."""
        self._closed = True
        self._hass.data.get(SUBSCRIPTIONS, set()).discard(self)
        for future in self._waiting:
            if not future.done():
                future.set_result(None)

    @callback
    def _async_tear_down(self) -> None:
        """Tear down, once.

        The connection calls this when it closes or Node-RED unsubscribes, and
        drops the message id itself.
        """
        if self._closed:
            return
        self._async_mark_closed()
        self._on_close()

    @callback
    def async_attach(self) -> None:
        """Start the Subscription, or tear it down if the integration is unloaded."""
        if self._hass.data.get(UNLOADED):
            self._async_tear_down()
            return
        self._hass.data.setdefault(SUBSCRIPTIONS, set()).add(self)
        self._connection.subscriptions[self._message_id] = self._async_tear_down


# In hass.data, not on the config entry: connections and waiting runs outlive a
# reload, and a reload must not restart the response ids.
SUBSCRIPTIONS: HassKey[set[Subscription]] = HassKey(f"{DOMAIN}_subscriptions")
UNLOADED: HassKey[bool] = HassKey(f"{DOMAIN}_unloaded")
RESPONSE_IDS: HassKey[Iterator[int]] = HassKey(f"{DOMAIN}_response_ids")
PENDING_REPLIES: HassKey[dict[int, asyncio.Future[str | None]]] = HassKey(
    f"{DOMAIN}_pending_replies"
)


@callback
def async_raise_if_unloaded(hass: HomeAssistant) -> None:
    """Raise if the integration is unloaded, so the caller replies with the error.

    Node-RED takes a success to mean it is subscribed, and then doesn't subscribe
    again when the integration loads.
    """
    if hass.data.get(UNLOADED):
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="integration_not_loaded"
        )


@callback
def async_subscribe(
    hass: HomeAssistant,
    connection: ActiveConnection,
    message_id: int,
    on_close: CALLBACK_TYPE,
    *,
    is_webhook: bool = False,
) -> Subscription:
    """Subscribe a message id; on_close runs once when the Subscription ends.

    The connection must be open, which it is until a command handler first
    awaits. Subscribe before that, and check `closed` afterwards.
    """
    subscription = Subscription(hass, connection, message_id, on_close, is_webhook)
    subscription.async_attach()
    return subscription


@callback
def async_resolve(hass: HomeAssistant, response_id: int, response: str) -> bool:
    """Hand a reply to the request waiting for it. Return False if none is."""
    future = hass.data.get(PENDING_REPLIES, {}).get(response_id)
    if future is None or future.done():
        return False
    future.set_result(response)
    return True


@callback
def async_count_webhooks(hass: HomeAssistant) -> int:
    """Return the number of open webhook Subscriptions."""
    return sum(
        subscription.is_webhook for subscription in hass.data.get(SUBSCRIPTIONS, ())
    )


@callback
def async_open(hass: HomeAssistant) -> None:
    """Accept Subscriptions again, as the integration is set up."""
    hass.data.pop(UNLOADED, None)


@callback
def async_close_all(hass: HomeAssistant) -> None:
    """End every Subscription, and any made before the next `async_open`."""
    hass.data[UNLOADED] = True
    for subscription in list(hass.data.get(SUBSCRIPTIONS, ())):
        try:
            subscription.async_close()
        except Exception:
            _LOGGER.exception("Error closing a subscription")
