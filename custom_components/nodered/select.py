"""Select platform for nodered."""

from typing import Any

import voluptuous as vol

from homeassistant.components.select import SelectEntity
from homeassistant.const import CONF_STATE
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_OPTIONS, CONF_SELECT
from .data import NodeRedConfigEntry
from .entity import NodeRedInputEntity, Setting, async_setup_discovery, convert_options
from .errors import InvalidSettingError

# Nothing polls, and actions only queue a message to Node-RED
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: NodeRedConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the text platform."""

    async_setup_discovery(hass, config_entry, NodeRedSelect, async_add_entities)


class NodeRedSelect(NodeRedInputEntity, SelectEntity):
    """Node-RED text class."""

    component = CONF_SELECT
    value_attr = "_attr_current_option"
    update_attrs = (
        *NodeRedInputEntity.update_attrs,
        "_attr_current_option",
    )
    settings = (
        *NodeRedInputEntity.settings,
        Setting(
            CONF_OPTIONS,
            "_attr_options",
            convert=convert_options,
            null_is_ignored=True,
        ),
    )

    def _check_settings(self, values: dict[str, Any]) -> None:
        """Require options, as Home Assistant can't add a select without them."""
        if not values["_attr_options"]:
            raise InvalidSettingError("no_options")

    def _fit_value(self) -> bool:
        """Take the first option if the current one was removed."""
        if (value := self._attr_current_option) is None or value in self._attr_options:
            return False
        self._attr_current_option = self.default_value()
        return True

    async def async_get_restored_value(self) -> str | None:
        """Return the option saved before Home Assistant restarted, if any."""
        value: str | None = await self.async_get_saved_value()
        if value is not None:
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
