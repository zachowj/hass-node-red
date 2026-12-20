"""Component to integrate with node-red.

For more details about this component, please refer to
https://github.com/zachowj/hass-node-red
"""

import asyncio
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_TYPE
from homeassistant.core import HomeAssistant
import homeassistant.helpers.config_validation as cv
from homeassistant.helpers.device_registry import DeviceEntry
from homeassistant.helpers.entity_registry import async_entries_for_device, async_get
from homeassistant.helpers.typing import ConfigType

from .const import CONF_VERSION, DOMAIN, DOMAIN_DATA, STARTUP_MESSAGE
from .discovery import (
    PLATFORMS_LOADED,
    SUPPORTED_COMPONENTS,
    async_unregister_platforms,
)
from .services import async_setup_services
from .subscriptions import async_close_all, async_open
from .version import __version__
from .websocket import register_websocket_handlers

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_setup(hass: HomeAssistant, _config: ConfigType) -> bool:
    """Register the services, which exist whether or not an entry is loaded."""
    async_setup_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up this integration using UI."""
    domain_data = hass.data.setdefault(DOMAIN_DATA, {})

    if not domain_data:
        _LOGGER.info(STARTUP_MESSAGE)

    async_open(hass)
    await hass.config_entries.async_forward_entry_setups(entry, SUPPORTED_COMPONENTS)
    domain_data[PLATFORMS_LOADED] = set(SUPPORTED_COMPONENTS)

    register_websocket_handlers(hass)
    hass.bus.async_fire(DOMAIN, {CONF_TYPE: "loaded", CONF_VERSION: __version__})

    entry.async_on_unload(entry.add_update_listener(async_reload_entry))

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Handle removal of an entry."""
    # Before the platforms, as discoveries can arrive while they unload
    async_unregister_platforms(hass)
    unloaded = all(
        await asyncio.gather(
            *[
                hass.config_entries.async_forward_entry_unload(entry, platform)
                for platform in hass.data[DOMAIN_DATA].get(PLATFORMS_LOADED, set())
            ]
        )
    )

    if unloaded:
        # After the platforms, so entities have detached and don't go unavailable
        async_close_all(hass)
        hass.data.pop(DOMAIN_DATA)
        hass.bus.async_fire(DOMAIN, {CONF_TYPE: "unloaded"})

    return unloaded


async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload config entry."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_remove_config_entry_device(
    hass: HomeAssistant, config_entry: ConfigEntry, device_entry: DeviceEntry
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
