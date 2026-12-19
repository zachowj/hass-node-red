"""Adds config flow for Node-RED."""

from typing import Any

from homeassistant import config_entries

from .const import DOMAIN


class NodeRedFlowHandler(config_entries.ConfigFlow, domain=DOMAIN):
    """Config flow for Node-RED."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.ConfigFlowResult:
        """Handle a user initiated set up flow to create a webhook."""
        if user_input is None:
            return self.async_show_form(step_id="user")
        return self.async_create_entry(title="Node-RED", data={})
