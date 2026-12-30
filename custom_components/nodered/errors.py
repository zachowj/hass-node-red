"""Errors raised by Node-RED."""

from homeassistant.exceptions import HomeAssistantError

from .const import DOMAIN


class ReplyError(HomeAssistantError):
    """A translated error, answered to Node-RED with its own code."""

    code: str

    def __init__(self, translation_key: str, **placeholders: object) -> None:
        """Initialize with the message's translation key and placeholders."""
        super().__init__(
            translation_domain=DOMAIN,
            translation_key=translation_key,
            translation_placeholders={
                key: str(value) for key, value in placeholders.items()
            },
        )


class InvalidSettingError(ReplyError):
    """A setting that can't be used, answered with invalid_config.

    Not vol.Invalid: contrib takes invalid_format to mean the value it stored is
    bad, and deletes it.
    """

    code = "invalid_config"


class UnsupportedComponentError(ReplyError):
    """Discovery of a component this integration doesn't have.

    Not invalid_format, for the same reason as InvalidSettingError.
    """

    code = "unsupported_component"

    def __init__(self, component: str) -> None:
        """Initialize with the component Node-RED asked for."""
        super().__init__("unsupported_component", component=component)
