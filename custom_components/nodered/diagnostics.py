"""Diagnostics download for Node-RED."""

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er

from .const import CONF_ENTITY_PICTURE, CONTRIB_VERSION_DATA, DOMAIN_DATA, VERSION
from .discovery import ENTITIES
from .entity import NodeRedEntity
from .server import async_server_contrib_versions
from .subscriptions import async_count_webhooks

# The URL can contain an access token
REDACT_CONFIG = {CONF_ENTITY_PICTURE}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for the config entry."""
    data = hass.data.get(DOMAIN_DATA, {})
    entities: list[NodeRedEntity] = list(data.get(ENTITIES, {}).values())
    servers: dict[str, dict[str, Any]] = {
        server_id: _server_as_dict(server_id, versions)
        for server_id, versions in async_server_contrib_versions(hass).items()
    }
    for entity in entities:
        # A server with entities but no open connection
        server = servers.setdefault(
            entity.server_id, _server_as_dict(entity.server_id, [])
        )
        server["entities"].append(_async_entity_as_dict(hass, entity))

    active = {entity.entity_id for entity in entities}
    return {
        "companion_version": VERSION,
        "contrib_versions": list(hass.data.get(CONTRIB_VERSION_DATA, {}).values()),
        "servers": list(servers.values()),
        # Disabled, or not registered by Node-RED since the integration loaded
        "inactive_entities": [
            {
                "entity_id": registry_entry.entity_id,
                "unique_id": registry_entry.unique_id,
                "disabled_by": registry_entry.disabled_by,
            }
            for registry_entry in er.async_entries_for_config_entry(
                er.async_get(hass), entry.entry_id
            )
            if registry_entry.entity_id not in active
        ],
        # Anyone who knows a webhook's ID can call it, so only count them
        "webhook_count": async_count_webhooks(hass),
    }


def _server_as_dict(server_id: str, versions: list[str | None]) -> dict[str, Any]:
    """Return a Node-RED server with its open connections and no entities yet."""
    return {
        "server_id": server_id,
        "connections": [{"contrib_version": version} for version in versions],
        "entities": [],
    }


@callback
def _async_entity_as_dict(hass: HomeAssistant, entity: NodeRedEntity) -> dict[str, Any]:
    """Return an entity without its state and attribute values.

    Flows can put anything in those, and diagnostics get posted in public.
    """
    state = hass.states.get(entity.entity_id)
    # There is no state yet while the entity is being added
    value = state.state if state else STATE_UNKNOWN
    return {
        "entity_id": entity.entity_id,
        "node_id": entity.node_id,
        "component": entity.component,
        "available": entity.available,
        "state": value if value in (STATE_UNAVAILABLE, STATE_UNKNOWN) else "set",
        "attributes": sorted(entity.extra_state_attributes or {}),
        "config": async_redact_data(entity.discovery_config, REDACT_CONFIG),
    }
