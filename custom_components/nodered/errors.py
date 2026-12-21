"""Errors raised by Node-RED."""

from homeassistant.exceptions import HomeAssistantError

from .const import DOMAIN


class InvalidSettingError(HomeAssistantError):
    """A setting that can't be used, answered with invalid_config.

    Not vol.Invalid: contrib takes invalid_format to mean the value it stored is
    bad, and deletes it.
    """

    def __init__(self, translation_key: str, **placeholders: object) -> None:
        """Initialize with the message's translation key and placeholders."""
        super().__init__(
            translation_domain=DOMAIN,
            translation_key=translation_key,
            translation_placeholders={
                key: str(value) for key, value in placeholders.items()
            },
        )
