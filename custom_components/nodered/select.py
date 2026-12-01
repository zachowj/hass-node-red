"""Select platform for nodered."""

from typing import Any

import voluptuous as vol

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ICON, CONF_STATE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from .const import CONF_CONFIG, CONF_OPTIONS, CONF_SELECT, SELECT_ICON
from .entity import NodeRedInputEntity, async_setup_discovery


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the text platform."""

    async_setup_discovery(hass, config_entry, NodeRedSelect, async_add_entities)


class NodeRedSelect(NodeRedInputEntity, SelectEntity, RestoreEntity):
    """Node-RED text class."""

    component = CONF_SELECT
    value_attr = "_attr_current_option"
    update_attrs = (
        *NodeRedInputEntity.update_attrs,
        "_attr_current_option",
    )

    async def async_get_restored_value(self) -> str | None:
        """Return the option saved before Home Assistant restarted, if any."""
        if (value := await self.async_get_saved_value()) is not None:
            return value
        # Saved before the value was saved with its version
        if last_state := await self.async_get_last_state():
            return last_state.state
        return None

    def default_value(self) -> str | None:
        """Use the first option, like input_select."""
        options = getattr(self, "_attr_options", [])
        return options[0] if options else None

    def accept_value(self, value: str) -> str:
        """Return the option, or raise vol.Invalid if it isn't one of the options."""
        # HA shows an option that isn't listed as unknown instead of raising
        if value not in getattr(self, "_attr_options", []):
            raise vol.Invalid(f"'{value}' is not one of the options", path=[CONF_STATE])
        return value

    async def async_select_option(self, option: str) -> None:
        """Set new option."""
        self.apply_value_from_ha(option)

    def value_from_node_red(self, state: Any) -> str:
        """Use the state if it's one of the options."""
        return self.accept_value(state)

    def validate_state(self) -> None:
        """Raise vol.Invalid if there are no options, which HA can't add."""
        if not getattr(self, "_attr_options", None):
            raise vol.Invalid(
                "A select needs at least one option", path=[CONF_CONFIG, CONF_OPTIONS]
            )
        super().validate_state()

    def update_discovery_config(self, msg: dict[str, Any]) -> None:
        """Update the entity config."""
        super().update_discovery_config(msg)

        self._attr_icon = msg[CONF_CONFIG].get(CONF_ICON, SELECT_ICON)
        if msg[CONF_CONFIG].get(CONF_OPTIONS) is not None:
            self._attr_options = msg[CONF_CONFIG].get(CONF_OPTIONS)
