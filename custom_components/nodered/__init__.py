"""Component to integrate with node-red.

For more details about this component, please refer to
https://github.com/zachowj/hass-node-red
"""

import logging

from homeassistant.const import CONF_TYPE
from homeassistant.core import HomeAssistant
import homeassistant.helpers.config_validation as cv
from homeassistant.helpers.device_registry import DeviceEntry
from homeassistant.helpers.entity_registry import async_entries_for_device, async_get
from homeassistant.helpers.typing import ConfigType

from .const import CONF_VERSION, DOMAIN, STARTUP_MESSAGE
from .data import NodeRedConfigEntry, NodeRedData
from .discovery import SUPPORTED_COMPONENTS
from .services import async_setup_services
from .subscriptions import async_close_all
from .version import __version__
from .websocket import register_websocket_handlers

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, _config: ConfigType) -> bool:
    """Register the services, which exist whether or not an entry is loaded."""
    async_setup_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: NodeRedConfigEntry) -> bool:
    """Set up this integration using UI."""
    _LOGGER.debug(STARTUP_MESSAGE)

    entry.runtime_data = NodeRedData()

    await hass.config_entries.async_forward_entry_setups(entry, SUPPORTED_COMPONENTS)

    register_websocket_handlers(hass)
    hass.bus.async_fire(DOMAIN, {CONF_TYPE: "loaded", CONF_VERSION: __version__})

    entry.async_on_unload(entry.add_update_listener(async_reload_entry))

    return True


async def async_unload_entry(hass: HomeAssistant, entry: NodeRedConfigEntry) -> bool:
    """Handle removal of an entry."""
    unloaded = await hass.config_entries.async_unload_platforms(
        entry, SUPPORTED_COMPONENTS
    )

    if unloaded:
        # After the platforms, so entities have detached and don't go unavailable
        async_close_all(entry.runtime_data)
        hass.bus.async_fire(DOMAIN, {CONF_TYPE: "unloaded"})

    return unloaded


async def async_reload_entry(hass: HomeAssistant, entry: NodeRedConfigEntry) -> None:
    """Reload config entry."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_remove_config_entry_device(
    hass: HomeAssistant, config_entry: NodeRedConfigEntry, device_entry: DeviceEntry
) -> bool:
    """Remove a entry from the device registry."""
    entity_registry = async_get(hass)
    entries = async_entries_for_device(entity_registry, device_entry.id)
    # Remove entities from device before removing device
    # so the entities are not removed from HA
    if entries:
        for entry in entries:
            entity_registry.async_update_entity(entry.entity_id, device_id=None)

    return True
