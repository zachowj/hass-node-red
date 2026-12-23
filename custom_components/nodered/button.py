"""Button platform for nodered."""

import logging

from homeassistant.components.button import ButtonDeviceClass, ButtonEntity
from homeassistant.const import CONF_TYPE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_BUTTON
from .data import NodeRedConfigEntry
from .entity import NodeRedBidirectionalEntity, async_setup_discovery

# Nothing polls, and actions only queue a message to Node-RED
PARALLEL_UPDATES = 0

_LOGGER = logging.getLogger(__name__)
EVENT_TRIGGER_NODE = "automation_triggered"


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: NodeRedConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up button platform."""

    async_setup_discovery(hass, config_entry, NodeRedButton, async_add_entities)


class NodeRedButton(NodeRedBidirectionalEntity, ButtonEntity):
    """Node-RED button class."""

    component = CONF_BUTTON
    device_classes = ButtonDeviceClass

    async def async_press(self) -> None:
        """Handle the button press."""
        self.send_event(
            {
                CONF_TYPE: EVENT_TRIGGER_NODE,
                "data": {
                    "entity": self.hass.states.get(self.entity_id),
                },
            }
        )
