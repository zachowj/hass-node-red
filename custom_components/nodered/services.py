"""Services for nodered."""

import voluptuous as vol

from homeassistant.components.switch import DOMAIN as SWITCH_DOMAIN
from homeassistant.const import CONF_ENTITY_ID
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv, service
from homeassistant.helpers.typing import VolDictType

from .const import CONF_MESSAGE, CONF_OUTPUT_PATH, DOMAIN, SERVICE_TRIGGER

SERVICE_TRIGGER_SCHEMA: VolDictType = {
    vol.Required(CONF_ENTITY_ID): cv.entity_ids,
    vol.Optional(CONF_OUTPUT_PATH, default="0"): cv.string,
    vol.Optional(CONF_MESSAGE, default={}): dict,
}


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    """Register the integration's services."""
    service.async_register_platform_entity_service(
        hass,
        DOMAIN,
        SERVICE_TRIGGER,
        entity_domain=SWITCH_DOMAIN,
        schema=SERVICE_TRIGGER_SCHEMA,
        func="async_trigger_node",
    )
