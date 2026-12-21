"""Switch platform for nodered."""

import logging
from typing import Any

from homeassistant.components.switch import SwitchDeviceClass
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.const import CONF_STATE, CONF_TYPE, EVENT_STATE_CHANGED
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity import ToggleEntity
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_DATA, CONF_MESSAGE, CONF_OUTPUT_PATH, CONF_SWITCH
from .data import NodeRedConfigEntry
from .entity import NodeRedBidirectionalEntity, async_setup_discovery
from .utils import parse_on_state

# Nothing polls, and actions only queue a message to Node-RED
PARALLEL_UPDATES = 0

_LOGGER = logging.getLogger(__name__)

EVENT_TRIGGER_NODE = "automation_triggered"
EVENT_DEVICE_TRIGGER = "device_trigger"

TYPE_SWITCH = "switch"
TYPE_DEVICE_TRIGGER = "device_trigger"


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: NodeRedConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Switch platform."""

    async_setup_discovery(hass, config_entry, NodeRedSwitch, async_add_entities)


class NodeRedSwitch(NodeRedBidirectionalEntity, ToggleEntity):
    """Node-RED Switch class."""

    component = CONF_SWITCH
    device_classes = SwitchDeviceClass
    update_attrs = (
        *NodeRedBidirectionalEntity.update_attrs,
        "_attr_is_on",
    )

    def __init__(
        self,
        hass: HomeAssistant,
        config: dict[str, Any],
        connection: ActiveConnection,
    ) -> None:
        """Initialize the switch."""
        super().__init__(hass, config, connection)

        self._attr_state = config.get(CONF_STATE, True)

    async def async_turn_off(self, **_kwargs: Any) -> None:
        """Turn off the switch."""
        self._notify_node_red_off()

    async def async_turn_on(self, **_kwargs: Any) -> None:
        """Turn on the switch."""
        self._notify_node_red_on()

    async def async_trigger_node(self, **kwargs: object) -> None:
        """Trigger node in Node-RED."""
        data = {}
        data[CONF_OUTPUT_PATH] = kwargs.get(CONF_OUTPUT_PATH, True)
        if kwargs.get(CONF_MESSAGE) is not None:
            data[CONF_MESSAGE] = kwargs[CONF_MESSAGE]

        self.send_event({CONF_TYPE: EVENT_TRIGGER_NODE, CONF_DATA: data})

    def _notify_node_red_on(self) -> None:
        """Notify Node-RED that the entity switched on."""
        self.send_event({CONF_TYPE: EVENT_STATE_CHANGED, CONF_STATE: True})

    def _notify_node_red_off(self) -> None:
        """Notify Node-RED that the entity switched off."""
        self.send_event({CONF_TYPE: EVENT_STATE_CHANGED, CONF_STATE: False})

    def update_entity_state_attributes(self, msg: dict[str, Any]) -> None:
        """Update the entity state attributes."""
        super().update_entity_state_attributes(msg)
        if CONF_STATE in msg:
            self._attr_is_on = parse_on_state(msg[CONF_STATE])
