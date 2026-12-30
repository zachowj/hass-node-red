"""Support for Node-RED discovery."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

import voluptuous as vol

from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er

from .const import (
    CONF_BINARY_SENSOR,
    CONF_BUTTON,
    CONF_COMPONENT,
    CONF_NODE_ID,
    CONF_NUMBER,
    CONF_REMOVE,
    CONF_SELECT,
    CONF_SENSOR,
    CONF_SERVER_ID,
    CONF_SWITCH,
    CONF_TEXT,
    CONF_TIME,
    DOMAIN,
)
from .data import (
    DiscoverCallback,
    NodeRedConfigEntry,
    async_get_data,
    async_require_data,
)
from .errors import InvalidSettingError, UnsupportedComponentError

if TYPE_CHECKING:
    from homeassistant.components.websocket_api.connection import ActiveConnection

    from .entity import NodeRedEntity

SUPPORTED_COMPONENTS = [
    CONF_BINARY_SENSOR,
    CONF_BUTTON,
    CONF_NUMBER,
    CONF_SELECT,
    CONF_SENSOR,
    CONF_SWITCH,
    CONF_TEXT,
    CONF_TIME,
]

_LOGGER = logging.getLogger(__name__)


def discovery_hash(server_id: str, node_id: str) -> str:
    """Return the hash identifying a Node-RED node's entity."""
    return f"{DOMAIN}-{server_id}-{node_id}"


@callback
def async_register_platform(
    config_entry: NodeRedConfigEntry, component: str, discover: DiscoverCallback
) -> CALLBACK_TYPE:
    """Register the callback that creates a component's entities."""
    platforms = config_entry.runtime_data.discovery_platforms
    platforms[component] = discover

    @callback
    def unregister() -> None:
        platforms.pop(component, None)

    return unregister


@callback
def async_register_entity(hass: HomeAssistant, entity: NodeRedEntity) -> CALLBACK_TYPE:
    """Route Node-RED messages for this entity's node to it."""
    entities = async_require_data(hass).entities
    unique_id = discovery_hash(entity.server_id, entity.node_id)
    entities[unique_id] = entity

    @callback
    def unregister() -> None:
        if entities.get(unique_id) is entity:
            del entities[unique_id]

    return unregister


@callback
def async_forget_discovery(hass: HomeAssistant, unique_id: str) -> None:
    """Let the next discovery message for this node create its entity again."""
    if (data := async_get_data(hass)) is not None:
        data.already_discovered.discard(unique_id)


def _entities(hass: HomeAssistant) -> dict[str, NodeRedEntity]:
    """Return the added entities by unique ID."""
    data = async_get_data(hass)
    return data.entities if data is not None else {}


@callback
def async_get_entity(
    hass: HomeAssistant, server_id: str, node_id: str
) -> NodeRedEntity | None:
    """Return the entity for a Node-RED node, if there is one."""
    return _entities(hass).get(discovery_hash(server_id, node_id))


@callback
def async_server_has_entities(hass: HomeAssistant, server_id: str) -> bool:
    """Return whether any entity belongs to a Node-RED server."""
    return any(entity.server_id == server_id for entity in _entities(hass).values())


@callback
def async_discover(
    hass: HomeAssistant, msg: dict[str, Any], connection: ActiveConnection
) -> None:
    """Create or update the entity described by a discovery message.

    Raises if the component is unsupported, a new entity can't be created, a
    setting is bad or a value is rejected, so the caller can reply with the error.
    """
    data = async_require_data(hass)

    component = msg[CONF_COMPONENT]
    server_id = msg[CONF_SERVER_ID]
    node_id = msg[CONF_NODE_ID]

    if component not in SUPPORTED_COMPONENTS:
        # There can be nothing of it to remove
        if msg.get(CONF_REMOVE):
            return
        _LOGGER.warning("Component %s is not supported", component)
        raise UnsupportedComponentError(component)

    _LOGGER.debug("Discovery message: %s", msg)

    discovered = data.already_discovered
    unique_id = discovery_hash(server_id, node_id)

    if unique_id in discovered:
        log_text = "Removing" if msg.get(CONF_REMOVE) else "Updating"
        _LOGGER.debug("%s %s %s %s", log_text, component, server_id, node_id)

        if (entity := async_get_entity(hass, server_id, node_id)) is None:
            return
        try:
            entity.handle_discovery_update(msg, connection)
        except (InvalidSettingError, vol.Invalid):
            raise
        except Exception:
            _LOGGER.exception("Error updating %s", entity.entity_id)
    elif msg.get(CONF_REMOVE):
        # Deleted while there was no entity, such as during a restart
        registry = er.async_get(hass)
        if entity_id := registry.async_get_entity_id(component, DOMAIN, unique_id):
            _LOGGER.debug("Removing %s %s %s", component, server_id, node_id)
            registry.async_remove(entity_id)
    else:
        _LOGGER.debug("Creating %s %s %s", component, server_id, node_id)

        if (discover := data.discovery_platforms.get(component)) is None:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="platform_not_loaded",
                translation_placeholders={"platform": component},
            )
        # Adding starts eagerly, so an aborted add forgets the node before this returns
        discovered.add(unique_id)
        try:
            discover(msg, connection)
        except Exception:
            discovered.discard(unique_id)
            raise
