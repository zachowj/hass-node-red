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
from .values import InputValue

# Nothing polls, and actions only queue a message to Node-RED
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: NodeRedConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the text platform."""

    async_setup_discovery(hass, config_entry, NodeRedSelect, async_add_entities)


def _default_option(entity: "NodeRedSelect") -> str | None:
    """Return the first option, like input_select."""
    options = entity.options
    return options[0] if options else None


def _accept_option(entity: "NodeRedSelect", value: str) -> str:
    """Return the option, or raise vol.Invalid if it isn't one of the options."""
    # HA shows an option that isn't listed as unknown instead of raising
    if value not in entity.options:
        raise vol.Invalid(f"'{value}' is not one of the options", path=[CONF_STATE])
    return value


def _fit_option(entity: "NodeRedSelect", value: str) -> str | None:
    """Take the first option if the current one was removed."""
    return value if value in entity.options else _default_option(entity)


class NodeRedSelect(NodeRedInputEntity, SelectEntity):
    """Node-RED text class."""

    component = CONF_SELECT
    values = (
        *NodeRedInputEntity.values,
        InputValue(
            CONF_STATE,
            "_attr_current_option",
            _accept_option,
            accept=_accept_option,
            fit=_fit_option,
            default=_default_option,
        ),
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

    async def async_get_restored_value(self) -> str | None:
        """Return the option saved before Home Assistant restarted, if any."""
        value: str | None = await self.async_get_saved_value()
        if value is not None:
            return value
        # Saved before the value was saved with its version
        if last_state := await self.async_get_last_state():
            return last_state.state
        return None

    async def async_select_option(self, option: str) -> None:
        """Set new option."""
        self.apply_value_from_ha(option)
