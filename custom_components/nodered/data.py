"""Runtime data for Node-RED."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError

from .const import DOMAIN

if TYPE_CHECKING:
    from homeassistant.components.websocket_api.connection import ActiveConnection

    from .entity import NodeRedEntity
    from .subscriptions import Subscription

type DiscoverCallback = Callable[[dict[str, Any], ActiveConnection], None]
type NodeRedConfigEntry = ConfigEntry[NodeRedData]


@dataclass
class NodeRedData:
    """State kept while the config entry is loaded."""

    # Callbacks that create a platform's entities, by component
    discovery_platforms: dict[str, DiscoverCallback] = field(default_factory=dict)
    # Unique IDs of the nodes that have been discovered
    already_discovered: set[str] = field(default_factory=set)
    # Added entities by unique ID
    entities: dict[str, NodeRedEntity] = field(default_factory=dict)
    # Open Subscriptions
    subscriptions: set[Subscription] = field(default_factory=set)
    # Requests waiting for a reply, by response id
    pending_replies: dict[int, asyncio.Future[str | None]] = field(default_factory=dict)


@callback
def async_get_data(hass: HomeAssistant) -> NodeRedData | None:
    """Return the runtime data, or None while the integration isn't loaded."""
    entries: list[NodeRedConfigEntry] = hass.config_entries.async_loaded_entries(DOMAIN)
    return entries[0].runtime_data if entries else None


@callback
def async_require_data(hass: HomeAssistant) -> NodeRedData:
    """Return the runtime data, or raise while the integration isn't loaded.

    A command that raises this replies with the error. Node-RED takes a success
    to mean it is subscribed, and then doesn't subscribe again when the
    integration loads.
    """
    if (data := async_get_data(hass)) is None:
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="integration_not_loaded"
        )
    return data
