"""Node-RED base entity class."""

from __future__ import annotations

from abc import abstractmethod
from collections import deque
from collections.abc import Callable, Generator
from contextlib import contextmanager
from dataclasses import dataclass
from enum import StrEnum
import logging
import math
import re
from time import monotonic
from typing import TYPE_CHECKING, Any, ClassVar, Literal, NamedTuple

import voluptuous as vol

from homeassistant.const import (
    CONF_DEVICE_CLASS,
    CONF_ENTITY_CATEGORY,
    CONF_ICON,
    CONF_ID,
    CONF_STATE,
    CONF_TYPE,
    CONF_UNIT_OF_MEASUREMENT,
    EntityCategory,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity, async_generate_entity_id
from homeassistant.helpers.entity_registry import async_get
from homeassistant.helpers.restore_state import ExtraStoredData, RestoreEntity
from homeassistant.util import slugify

from .const import (
    CONF_ATTRIBUTES,
    CONF_AVAILABLE,
    CONF_DEVICE_INFO,
    CONF_ENTITY_PICTURE,
    CONF_NAME,
    CONF_NODE_ID,
    CONF_OBJECT_ID,
    CONF_OPTIONS,
    CONF_PAYLOAD,
    CONF_REMOVE,
    CONF_SERVER_ID,
    CONF_VALUE,
    CONF_VERSION,
    DOMAIN,
    ECHO_TIMEOUT,
    EVENT_ENTITY_SYNC,
    EVENT_VALUE_CHANGE,
    HA_MAX_STATE_LENGTH,
)
from .discovery import (
    async_forget_discovery,
    async_register_entity,
    async_register_platform,
)
from .errors import InvalidSettingError
from .message import split_message
from .subscriptions import async_subscribe
from .utils import (
    async_get_device,
    contrib_echoes_value_change,
    contrib_supports_presence_available,
)
from .values import Value, apply_values

if TYPE_CHECKING:
    from homeassistant.components.websocket_api.connection import ActiveConnection
    from homeassistant.helpers.entity_platform import AddEntitiesCallback

    from .data import NodeRedConfigEntry

_LOGGER = logging.getLogger(__name__)

_UNSET = object()


class MissingConfigError(TypeError):
    """Raised when config is missing required values."""


# What convert returns for a setting to leave alone
IGNORED = object()


def _as_sent(_entity: NodeRedEntity, value: Any) -> Any:
    return value


def convert_setting[T](key: str, convert: Callable[[Any], T], value: Any) -> T:
    """Convert a setting's value, or raise InvalidSettingError."""
    try:
        return convert(value)
    except (ValueError, TypeError) as err:
        raise InvalidSettingError("invalid_value", setting=key, value=value) from err


def _convert_name(_entity: NodeRedEntity, value: Any) -> str:
    """Take a number as text, since the device's name is compared with it."""
    if not isinstance(value, (str, int, float)):
        raise InvalidSettingError("invalid_value", setting=CONF_NAME, value=value)
    return str(value)


def convert_options(_entity: NodeRedEntity, value: Any) -> Any:
    """Require a list, as a string would match any part of itself."""
    # "" is how an unset field arrives
    if value != "" and not isinstance(value, list):
        raise InvalidSettingError("invalid_value", setting=CONF_OPTIONS, value=value)
    return value


def number_setting(key: str, attr: str, default: float) -> Setting:
    """Return a setting that takes a number."""

    def convert(_entity: NodeRedEntity, value: Any) -> float:
        number = (
            value
            if isinstance(value, (int, float))
            else convert_setting(key, float, value)
        )
        if isinstance(number, float) and not math.isfinite(number):
            raise InvalidSettingError("invalid_value", setting=key, value=value)
        return number

    return Setting(key, attr, default, convert=convert)


def known_class(
    entity: NodeRedEntity, key: str, classes: type[StrEnum] | None, value: Any
) -> Any:
    """Return the class, or IGNORED if this Home Assistant doesn't know it."""
    # An unset field in Node-RED
    if value == "":
        return None
    if classes is None or value in list(classes):
        return value
    _LOGGER.warning(
        "Node %s: ignoring unknown %s %r",
        entity.node_id,
        key,
        value,
    )
    return IGNORED


@dataclass(frozen=True)
class Setting:
    """One thing Node-RED can say about how an entity looks and behaves."""

    key: str
    attr: str
    default: Any = None
    # For a default that depends on the entity, instead of default
    default_from: Callable[[NodeRedEntity], Any] | None = None
    convert: Callable[[NodeRedEntity, Any], Any] = _as_sent
    # Null leaves the setting as it is, instead of being its default
    null_is_ignored: bool = False


class AppliedSettings(NamedTuple):
    """What is left to tell Node-RED about applied settings."""

    # The value was changed to fit
    send_value_change: bool
    # Node-RED is missing the value kept
    unsynced: bool


class NodeRedEntity(Entity):
    """Base entity for Node-RED integration."""

    component: ClassVar[str] = ""
    _attr_has_entity_name = True
    # Always set, unlike on Entity
    _attr_unique_id: str
    # The settings from the last discovery, as sent
    _config: dict[str, Any]
    # The device classes the platform knows, if it has any
    device_classes: ClassVar[type[StrEnum] | None] = None
    # What creation, nodered/entity and re-discovery apply. Undo covers them.
    values: ClassVar[tuple[Value, ...]] = (
        Value(CONF_ATTRIBUTES, "_attr_extra_state_attributes"),
    )
    # Whether an entity created without a state has nothing to show yet
    unavailable_until_read: ClassVar[bool] = False
    # A later entry for a key replaces an earlier one. Undo covers them too.
    settings: ClassVar[tuple[Setting, ...]] = (
        Setting(
            CONF_NAME,
            "_attr_name",
            default_from=lambda entity: entity._default_name,  # noqa: SLF001
            convert=_convert_name,
        ),
        Setting(CONF_ICON, "_attr_icon"),
        Setting(CONF_ENTITY_PICTURE, "_attr_entity_picture"),
        Setting(
            CONF_DEVICE_CLASS,
            "_attr_device_class",
            convert=lambda entity, value: known_class(
                entity, CONF_DEVICE_CLASS, entity.device_classes, value
            ),
        ),
        Setting(
            CONF_ENTITY_CATEGORY,
            "_attr_entity_category",
            convert=lambda entity, value: entity.entity_category_mapper(value),
        ),
        Setting(CONF_UNIT_OF_MEASUREMENT, "_attr_unit_of_measurement"),
    )

    def __init__(
        self,
        hass: HomeAssistant,
        config: dict[str, Any],
        connection: ActiveConnection | None = None,
    ) -> None:
        """Initialize the entity."""
        if not type(self).component:
            msg = f"{type(self).__name__} must set class attribute `component`"
            raise TypeError(msg)
        self.hass = hass
        server_id = config.get(CONF_SERVER_ID)
        node_id = config.get(CONF_NODE_ID)
        if server_id is None or node_id is None:
            msg = f"{type(self).__name__} requires 'server_id' and 'node_id'"
            raise MissingConfigError(msg)
        self._server_id: str = server_id
        self._node_id: str = node_id
        self._attr_unique_id = f"{DOMAIN}-{self._server_id}-{self._node_id}"
        self._attr_should_poll = False
        self._keep_compat_name()

        device_info = config.get(CONF_DEVICE_INFO, {})
        device_id = device_info.get("id")
        self._device_id: str | None = device_id
        if device_id:
            self._attr_device_info = DeviceInfo(
                identifiers=generate_device_identifiers(device_id),
                hw_version=device_info.get("hw_version"),
                manufacturer=device_info.get("manufacturer"),
                model=device_info.get("model"),
                name=device_info.get("name"),
                sw_version=device_info.get("sw_version"),
            )
        else:
            self._attr_device_info = None

        settings, values = split_message(config)
        if settings is None:
            raise MissingConfigError(f"{type(self).__name__} requires 'config'")
        self.update_discovery_config(settings)
        # Before there is a value, so only the settings can be at fault
        self._check_writable()
        self._request_entity_id_from_object_id(settings)
        self.update_entity_state_attributes(values)
        # No value yet: unavailable once presence-available applies
        if (
            self.unavailable_until_read
            and CONF_STATE not in values
            and contrib_supports_presence_available(hass, connection)
        ):
            self._attr_available = False
        # Also runs when adding the entity is aborted
        self.async_on_remove(lambda: async_forget_discovery(hass, self._attr_unique_id))

    @property
    def server_id(self) -> str:
        """Return the ID of the Node-RED server the entity's node uses."""
        return self._server_id

    @property
    def node_id(self) -> str:
        """Return the ID of the entity's node."""
        return self._node_id

    @property
    def discovery_config(self) -> dict[str, Any]:
        """Return the config from the last discovery."""
        return self._config

    @callback
    def handle_config_update(self, settings: dict[str, Any] | None) -> None:
        """Change the settings sent and leave the rest."""
        changes = self._setting_changes(settings or {}, replace=False)
        self._write_applied(self._apply(changes, {}, replace=False))

    @callback
    def _apply(
        self,
        changes: dict[str, Any],
        values: dict[str, Any],
        *,
        replace: bool,
    ) -> AppliedSettings:
        """Apply checked settings to an added entity, without writing its state.

        With replace, as on re-discovery, the values are applied too. Returns
        what _write_applied has to tell Node-RED. A failure leaves the entity as
        it was, and raises InvalidSettingError, or vol.Invalid for a value.
        """
        with self._undo_on_error():
            self._assign_settings(changes)
            unsynced = replace and self._apply_rediscovered_values(values)
            send_value_change = self._fit_value()
            self._check_writable()
        return AppliedSettings(send_value_change, unsynced)

    def _check_writable(self) -> None:
        """Raise InvalidSettingError if the settings stop the state being written."""
        try:
            self.validate_state()
        except vol.Invalid as err:
            raise InvalidSettingError("invalid_settings", error=err) from err

    @callback
    def _write_applied(self, applied: AppliedSettings) -> None:
        """Write the state of applied settings."""
        self.async_write_ha_state()
        self._update_registered_category()

    @callback
    def _update_registered_category(self) -> None:
        """Put a new category in the registry, which HA only does when adding."""
        entry = self.registry_entry
        if entry is not None and entry.entity_category != self.entity_category:
            async_get(self.hass).async_update_entity(
                self.entity_id, entity_category=self.entity_category
            )

    def _apply_rediscovered_values(self, values: dict[str, Any]) -> bool:
        """Apply the values sent with a re-discovery, after the new settings.

        Returns whether Node-RED is missing the value kept.

        Raises vol.Invalid if a value is rejected.
        """
        # Without the new values, so only the settings can be at fault
        self._fit_value()
        self._check_writable()
        self.update_entity_state_attributes(values)
        self.validate_state()
        return False

    def _fit_value(self) -> bool:
        """Make the value fit new settings.

        Returns whether to send Node-RED value_change for it.

        Raises InvalidSettingError if the value rules the settings out.
        """
        return False

    def _setting_changes(
        self, settings: dict[str, Any], *, replace: bool
    ) -> dict[str, Any]:
        """Return the attributes the settings change, converted and checked.

        Null is the default. With replace, so is an omitted setting. Otherwise
        an omitted setting is unchanged, as are empty strings and lists. Raises
        InvalidSettingError, without having changed anything.
        """
        changes: dict[str, Any] = {}
        for setting in {setting.key: setting for setting in self.settings}.values():
            if not replace and (
                setting.key not in settings or settings[setting.key] in ("", [])
            ):
                continue
            value = IGNORED
            if setting.null_is_ignored and settings.get(setting.key) is None:
                continue
            if (sent := settings.get(setting.key)) is not None:
                value = setting.convert(self, sent)
                if value is IGNORED and not replace:
                    continue
            if value is IGNORED:
                value = (
                    setting.default_from(self)
                    if setting.default_from is not None
                    else setting.default
                )
            changes[setting.attr] = value
        self._check_settings(
            {
                setting.attr: getattr(self, setting.attr, None)
                for setting in self.settings
            }
            | changes
        )
        return changes

    def _check_settings(self, values: dict[str, Any]) -> None:
        """Raise InvalidSettingError if the settings don't work together.

        Takes what each setting's attribute would be.
        """

    def _check_range(self, values: dict[str, Any], min_key: str, max_key: str) -> None:
        """Raise InvalidSettingError if the minimum setting is above the maximum."""
        attrs = {setting.key: setting.attr for setting in self.settings}
        minimum, maximum = values[attrs[min_key]], values[attrs[max_key]]
        if minimum > maximum:
            raise InvalidSettingError(
                "min_above_max",
                min_setting=min_key,
                min_value=minimum,
                max_setting=max_key,
                max_value=maximum,
            )

    def _assign_settings(self, changes: dict[str, Any]) -> None:
        """Set the attributes of checked settings."""
        for attr, value in changes.items():
            setattr(self, attr, value)
        self._drop_unsupported_settings()

    def _drop_unsupported_settings(self) -> None:
        """Clear the settings that the other settings don't allow."""

    @callback
    def handle_entity_update(self, msg: dict[str, Any]) -> dict[str, Any] | None:
        """Update entity state attributes and write state.

        Returns the result to reply with, if any.
        """
        with self._undo_on_error():
            self.update_entity_state_attributes(msg)
            self.validate_state()
        self.async_write_ha_state()
        return None

    @contextmanager
    def _undo_on_error(self) -> Generator[None]:
        """Restore what an update can change if the block raises.

        The block must not await, so nothing else can read a rejected update.
        """
        names = self._undo_names()
        saved = {name: getattr(self, name, _UNSET) for name in names}
        try:
            yield
        except Exception:
            for name, value in saved.items():
                if value is _UNSET:
                    if hasattr(self, name):
                        delattr(self, name)
                else:
                    setattr(self, name, value)
            raise

    def _undo_names(self) -> tuple[str, ...]:
        """Return the names of the attributes an update can change."""
        return (
            "_attr_available",
            *(value.attr for value in self.values),
            *(setting.attr for setting in self.settings),
        )

    def update_entity_state_attributes(self, msg: dict[str, Any]) -> None:
        """Apply the values and availability from an incoming message."""
        apply_values(self, msg)
        if CONF_AVAILABLE in msg:
            self._attr_available = msg[CONF_AVAILABLE]

    def validate_state(self) -> None:
        """Raise vol.Invalid if Home Assistant would reject the entity's state.

        Home Assistant checks the state when the state property is read, so
        reading it runs the same check as writing the state.
        """
        try:
            state = self.state
        except ValueError as err:
            raise vol.Invalid(str(err), path=[CONF_STATE]) from err
        # HA stores longer states as unknown instead of raising
        if state is not None and len(str(state)) > HA_MAX_STATE_LENGTH:
            msg = f"State is longer than {HA_MAX_STATE_LENGTH} characters"
            raise vol.Invalid(msg, path=[CONF_STATE])

    @callback
    def async_discard(self) -> None:
        """Release what the entity holds, as it won't be added."""

    async def _async_remove_from_hass(self) -> None:
        """Remove entity state and registry entry.

        Plain async_remove() leaves a restored unavailable entity when the
        entity is registered. Follow MQTT: drop the registry entry when
        present, otherwise force-remove state.
        """
        entity_registry = async_get(self.hass)
        if entity_registry.async_get(self.entity_id):
            entity_registry.async_remove(self.entity_id)
        else:
            await self.async_remove(force_remove=True)

    @callback
    def handle_discovery_update(
        self, msg: dict[str, Any], connection: ActiveConnection
    ) -> None:
        """Update entity config/state based on discovery message."""
        if msg.get(CONF_REMOVE):
            self.hass.async_create_task(self._async_remove_from_hass())
            return

        settings, values = split_message(msg)
        try:
            # Undoes the settings and value if the device can't be applied
            with self._undo_on_error():
                changes = (
                    {}
                    if settings is None
                    else self._setting_changes(settings, replace=True)
                )
                # Before anything moves, as the value can rule the settings out
                applied = self._apply(changes, values, replace=True)
                self.update_discovery_device_info(msg)
        except InvalidSettingError:
            self._reject_discovery()
            raise
        self._accept_discovery(msg, connection)
        self._write_applied(applied)
        if settings is not None:
            self._config = settings

    @callback
    def _accept_discovery(
        self, msg: dict[str, Any], connection: ActiveConnection
    ) -> None:
        """Prepare for a re-discovery whose settings can be used."""

    @callback
    def _reject_discovery(self) -> None:
        """React to a re-discovery with a bad setting, which changes nothing."""

    def entity_category_mapper(self, category: str) -> None | EntityCategory:
        """Map Node-RED category strings to Home Assistant EntityCategory."""
        if category == "config":
            return EntityCategory.CONFIG
        if category == "diagnostic":
            return EntityCategory.DIAGNOSTIC
        return None

    def _keep_compat_name(self) -> None:
        """Don't set has_entity_name if it would lose the user's own name.

        Home Assistant 2026.11 and later keep a name the user gave the entity
        before that version without the device name, as compat_name. Changing
        has_entity_name clears it, which adds the device name.
        """
        entity_registry = async_get(self.hass)
        entity_id = entity_registry.async_get_entity_id(
            self.component, DOMAIN, self._attr_unique_id
        )
        if entity_id is None:
            return
        entry = entity_registry.async_get(entity_id)
        if (
            entry is not None
            and not entry.has_entity_name
            and getattr(entry, "compat_name", None) is not None
        ):
            self._attr_has_entity_name = False

    @property
    def name(self) -> str | None:
        """Return the name from Node-RED without the device name at its start.

        Home Assistant adds the device name. Worked out on each read, as the
        device can be renamed or removed. None if it's the same as the device's.
        """
        name = self._attr_name
        if name is None:
            return None
        for device_name in self._device_names():
            if (stripped := strip_device_name(name, device_name)) is not None:
                return stripped or None
        return name

    def _device_names(self) -> list[str]:
        """Return the names the device goes by, the user's own first."""
        device_registry = dr.async_get(self.hass)
        if self.registry_entry is not None:
            device_id = self.registry_entry.device_id
            device = device_registry.async_get(device_id) if device_id else None
            node_red_name = device.name if device else None
        elif self._attr_device_info is not None and self._device_id is not None:
            # Not added yet, so the device may not exist or still have its old name
            device = async_get_device(self.hass, device_registry, self._device_id)
            node_red_name = self._attr_device_info.get("name")
        else:
            return []
        names = (device.name_by_user if device else None, node_red_name)
        return [name for name in names if name]

    @property
    def _default_name(self) -> str:
        """Return the name to use when Node-RED doesn't set one."""
        return f"{DOMAIN} {self._node_id}"

    def update_discovery_config(self, settings: dict[str, Any]) -> None:
        """Replace all settings with a discovery's."""
        self._assign_settings(self._setting_changes(settings, replace=True))
        self._config = settings

    def update_discovery_device_info(self, msg: dict[str, Any]) -> None:
        """Update or remove device info for this entity based on discovery msg."""
        entity_registry = async_get(self.hass)
        if self.unique_id is None:
            raise RuntimeError("unique_id should be set during initialization")
        entity_id = entity_registry.async_get_entity_id(
            self.component,
            DOMAIN,
            self.unique_id,
        )
        device_info = msg.get(CONF_DEVICE_INFO)

        # Exit early when there is no device id, as creation does.
        # If an entity existed, dissociate it from any device.
        if device_info is None or not device_info.get("id"):
            if entity_id is not None:
                entity_registry.async_update_entity(entity_id, device_id=None)
            return

        device_registry = dr.async_get(self.hass)
        identifiers = generate_device_identifiers(device_info["id"])

        # Get or create the device
        device = device_registry.async_get_or_create(
            config_entry_id=self.hass.config_entries.async_entries(DOMAIN)[0].entry_id,
            identifiers=identifiers,
            name=device_info.get("name"),
            manufacturer=device_info.get("manufacturer"),
            model=device_info.get("model"),
        )

        # Update device properties
        device_registry.async_update_device(
            device_id=device.id,
            hw_version=device_info.get("hw_version"),
            name=device_info.get("name"),
            manufacturer=device_info.get("manufacturer"),
            model=device_info.get("model"),
            sw_version=device_info.get("sw_version"),
        )

        # Associate entity with device
        if entity_id is not None:
            entity_registry.async_update_entity(entity_id, device_id=device.id)

    def _request_entity_id_from_object_id(self, settings: dict[str, Any]) -> None:
        """Ask Home Assistant for an entity_id based on object_id, at creation only.

        Home Assistant only uses the request when the unique_id isn't
        registered yet, so it never renames an existing entity. Sets
        `_requested_entity_id` when a request was made.
        """
        self._requested_entity_id = None
        object_id = settings.get(CONF_OBJECT_ID)
        if not isinstance(object_id, str) or not object_id.strip():
            return
        if async_get(self.hass).async_get_entity_id(
            self.component, DOMAIN, self._attr_unique_id
        ):
            return
        entity_id_format = f"{self.component}.{{}}"
        slug = slugify(object_id)
        self._requested_entity_id = entity_id_format.format(slug)
        self.entity_id = async_generate_entity_id(
            entity_id_format, slug, hass=self.hass
        )

    def _is_entity_id_taken(self, entity_id: str) -> bool:
        """Return whether another entity holds the entity_id."""
        return (
            self.hass.states.get(entity_id) is not None
            or async_get(self.hass).async_get(entity_id) is not None
        )

    async def async_added_to_hass(self) -> None:
        """Start receiving Node-RED messages when added to Home Assistant."""
        requested = self._requested_entity_id
        # Checked after adding, as the registry can also add a suffix. Home
        # Assistant may also restore the ID of a removed entity, which isn't
        # a collision.
        if (
            requested
            and self.entity_id != requested
            and self._is_entity_id_taken(requested)
        ):
            _LOGGER.warning(
                "Node %s: requested entity_id is taken, got %s instead of %s",
                self._node_id,
                self.entity_id,
                requested,
            )
        self.async_on_remove(async_register_entity(self.hass, self))


class NodeRedBidirectionalEntity(NodeRedEntity):
    """An entity that also sends events to Node-RED over its connection."""

    def __init__(
        self,
        hass: HomeAssistant,
        config: dict[str, Any],
        connection: ActiveConnection | None = None,
    ) -> None:
        """Initialize the entity and subscribe the discovery that made it."""
        if connection is None:
            msg = f"{type(self).__name__} requires a connection"
            raise TypeError(msg)
        super().__init__(hass, config, connection)
        # Now, not once added: the connection can close in between
        self._subscribe(connection, config[CONF_ID])
        # Also runs if adding is aborted
        self.async_on_remove(self._detach)

    @callback
    def _subscribe(self, connection: ActiveConnection, message_id: int) -> None:
        self._subscription = async_subscribe(
            self.hass, connection, message_id, self._handle_subscription_closed
        )

    @callback
    def _detach(self) -> None:
        self._subscription.detach()

    @callback
    def async_discard(self) -> None:
        """Detach the Subscription: an entity never added is never removed."""
        self._detach()

    @property
    def available(self) -> bool:
        """Return False without a Subscription, whatever Node-RED last said."""
        return not self._subscription.closed and super().available

    @callback
    def send_event(self, event: dict[str, Any]) -> None:
        """Send an event to Node-RED on the discovery's subscription."""
        self._subscription.send(event)

    @callback
    def _handle_subscription_closed(self) -> None:
        if self.platform is None:
            # Not added yet, so there is no state to write
            self._attr_available = False
        else:
            self.handle_lost_connection()

    @callback
    def handle_lost_connection(self) -> None:
        """Mark entity unavailable after losing connection."""
        self._attr_available = False
        self.async_write_ha_state()

    @callback
    def _accept_discovery(
        self, msg: dict[str, Any], connection: ActiveConnection
    ) -> None:
        """Move to the re-discovery's connection and subscription.

        The old connection may close after the re-discovery, as when Home
        Assistant notices a dropped connection only after Node-RED reconnects.
        """
        if CONF_ID in msg:
            self._detach()
            self._attr_available = msg.get(CONF_AVAILABLE, True)
            self._subscribe(connection, msg[CONF_ID])

    @callback
    def _reject_discovery(self) -> None:
        """Go unavailable with no Subscription: the node isn't in effect."""
        self._detach()
        self.handle_lost_connection()


class NodeRedInputEntity(NodeRedBidirectionalEntity, RestoreEntity):
    """Like HA's input helpers: the value can be set from Node-RED or Home Assistant."""

    # (time sent, value) for each value_change an older contrib will echo.
    # None until the first value_change is sent, False if contrib doesn't echo.
    _pending_echoes: deque[tuple[float, Any]] | Literal[False] | None = None
    # Goes up each time the companion applies a value, and is kept with the
    # restored state, so Node-RED can tell which value is newer
    _value_version = 0

    def __init__(
        self,
        hass: HomeAssistant,
        config: dict[str, Any],
        connection: ActiveConnection | None = None,
    ) -> None:
        """Initialize the entity, keeping Node-RED's version for its value."""
        # Node-RED's version for the value it sent at discovery, if it sent both
        self._discovered_version: int | None = (
            config.get(CONF_VERSION) if CONF_STATE in config else None
        )
        super().__init__(hass, config, connection)

    @property
    def _state_value(self) -> Value:
        """Return the declaration of the value Home Assistant can set too."""
        return next(value for value in self.values if value.key == CONF_STATE)

    @property
    def input_value(self) -> Any:
        """Return the entity's value."""
        return getattr(self, self._state_value.attr, None)

    def value_from_node_red(self, state: Any) -> Any:
        """Convert a state from Node-RED to a value, or raise vol.Invalid."""
        return self._state_value.convert(self, state)

    def value_to_node_red(self, value: Any) -> Any:
        """Convert a value to what Node-RED receives."""
        return value

    def _undo_names(self) -> tuple[str, ...]:
        """Add the value's version, which goes back with the value."""
        return ("_value_version", *super()._undo_names())

    def update_entity_state_attributes(self, msg: dict[str, Any]) -> None:
        """Apply the values and availability, rejecting a null state."""
        reject_null_state(msg)
        super().update_entity_state_attributes(msg)

    @abstractmethod
    async def async_get_restored_value(self) -> Any:
        """Return the value saved before Home Assistant restarted, if any."""

    @abstractmethod
    def default_value(self) -> Any:
        """Return the value to use when there is no other, like the helper's."""

    def accept_value(self, value: Any) -> Any:
        """Return the value to use, possibly adjusted, or raise vol.Invalid."""
        return value

    def _accepted_or_none(self, value: Any) -> Any:
        """Return what accept_value makes of the value, which may be adjusted.

        None stays None. A rejected value is logged and gives None.
        """
        if value is None:
            return None
        try:
            return self.accept_value(value)
        except vol.Invalid as err:
            _LOGGER.debug("Not using %r for %s: %s", value, self.entity_id, err)
            return None

    async def async_added_to_hass(self) -> None:
        """Pick the value and its version, and tell Node-RED what it's missing."""
        await super().async_added_to_hass()
        saved = await self._async_get_restored_version()
        restored = await self.async_get_restored_value()
        from_node_red = self._pick_value(restored, saved)
        if self.input_value is None:
            self._value_version = saved
            return
        self._value_version = self._pick_version(restored, saved, from_node_red)
        contrib_version = self._discovered_version
        if not from_node_red or (
            contrib_version is not None and contrib_version != self._value_version
        ):
            self.send_entity_sync()

    def _pick_value(self, restored: Any, saved: int) -> bool:
        """Set the newest usable value, and return whether it's Node-RED's.

        Node-RED's value from discovery is used unless its version shows it
        missed the restored value. With neither, the default is used. Node-RED's
        value that accept_value adjusts is a new value, not Node-RED's.
        """
        contrib_version = self._discovered_version
        if self.input_value is not None and (
            contrib_version is None or contrib_version >= saved
        ):
            return self._accept_node_red_value()
        if (value := self._accepted_or_none(restored)) is not None:
            setattr(self, self._state_value.attr, value)
            return False
        if self.input_value is not None:
            # Node-RED's value, as the newer restored one can't be used
            return self._accept_node_red_value()
        setattr(
            self, self._state_value.attr, self._accepted_or_none(self.default_value())
        )
        return False

    def _accept_node_red_value(self) -> bool:
        """Apply accept_value to Node-RED's value, and return whether it's unchanged.

        The value passed validate_state at discovery, but a number's limits
        are only set after its value.
        """
        sent = self.input_value
        setattr(self, self._state_value.attr, self.accept_value(sent))
        return bool(self.input_value == sent)

    def _pick_version(self, restored: Any, saved: int, from_node_red: bool) -> int:
        """Return the version for the value picked."""
        contrib_version = self._discovered_version
        if contrib_version is not None and contrib_version > saved:
            # The restored state is older than Node-RED's value, which is used
            # as sent or as accept_value adjusted it
            return contrib_version if from_node_red else contrib_version + 1
        # Only the restored value as it was keeps the saved version
        return saved + 1 if self.input_value != restored else saved

    async def _async_get_restored_version(self) -> int:
        """Return the value version saved before Home Assistant restarted."""
        if (extra_data := await self.async_get_last_extra_data()) is None:
            return 0
        version = extra_data.as_dict().get(CONF_VERSION)
        return version if isinstance(version, int) else 0

    async def async_get_saved_value(self) -> Any:
        """Return the value saved with the version, if any.

        Only saved for platforms without restore data of their own, whose
        restored state is lost while the entity is unavailable.
        """
        if (extra_data := await self.async_get_last_extra_data()) is None or (
            value := extra_data.as_dict().get(CONF_VALUE)
        ) is None:
            return None
        try:
            return self.value_from_node_red(value)
        except vol.Invalid as err:
            _LOGGER.debug("Not using saved %r for %s: %s", value, self.entity_id, err)
            return None

    @property
    def extra_restore_state_data(self) -> ExtraStoredData:
        """Keep the value version with the platform's restore data.

        The value is kept too when the platform has no restore data of its own.
        """
        data = super().extra_restore_state_data
        value = None
        if data is None and self.input_value is not None:
            value = self.value_to_node_red(self.input_value)
        return VersionedExtraStoredData(data, self._value_version, value)

    @callback
    def apply_value_from_ha(self, value: Any) -> None:
        """Apply a value set in Home Assistant, then tell Node-RED.

        Home Assistant has already validated the value. An older contrib echoes
        it back, which _skip_stale_echo drops.
        """
        setattr(self, self._state_value.attr, value)
        self.async_write_ha_state()
        self.send_value_change(value)

    @callback
    def send_value_change(self, value: Any) -> None:
        """Tell Node-RED the value changed, which fires its Listen nodes."""
        self._value_version += 1
        value = self.value_to_node_red(value)
        if self._pending_echoes is None:
            # First value_change on this subscription
            self._pending_echoes = (
                deque()
                if contrib_echoes_value_change(self.hass, self._subscription.connection)
                else False
            )
        if self._pending_echoes is not False:
            self._pending_echoes.append((monotonic(), value))
        self.send_event(
            {
                CONF_TYPE: EVENT_VALUE_CHANGE,
                CONF_VERSION: self._value_version,
                CONF_VALUE: value,
            }
        )

    @callback
    def handle_entity_update(self, msg: dict[str, Any]) -> dict[str, Any] | None:
        """Skip echoes of older values, then apply the update.

        When it sets the value, the reply carries the new value version.
        """
        self._skip_stale_echo(msg)
        super().handle_entity_update(msg)
        if CONF_STATE not in msg:
            return None
        self._value_version += 1
        return {CONF_VERSION: self._value_version}

    def _skip_stale_echo(self, msg: dict[str, Any]) -> None:
        """Drop the state of an echo when newer values are still on their way.

        An older contrib sends each value_change straight back, in order. The
        echoes of older values are skipped, so the value doesn't step back
        through them, and so is the last one unless a real update from Node-RED
        changed the value meanwhile. Skipping also keeps a number at 2.0 from
        becoming 2. A state that isn't the next echo is a real update.
        """
        pending = self._pending_echoes
        if not pending or CONF_STATE not in msg:
            return
        expired = monotonic() - ECHO_TIMEOUT
        while pending and pending[0][0] < expired:
            pending.popleft()
        if pending and pending[0][1] == msg[CONF_STATE]:
            pending.popleft()
            # The last echo is applied only if a real update moved the value
            if pending or self.value_to_node_red(self.input_value) == msg[CONF_STATE]:
                del msg[CONF_STATE]

    @callback
    def handle_lost_connection(self) -> None:
        """Forget values sent on the lost connection."""
        if self._pending_echoes:
            self._pending_echoes.clear()
        super().handle_lost_connection()

    @callback
    def _accept_discovery(
        self, msg: dict[str, Any], connection: ActiveConnection
    ) -> None:
        """Forget values sent on the old subscription."""
        if CONF_ID in msg:
            self._pending_echoes = None
        super()._accept_discovery(msg, connection)

    def _apply_rediscovered_values(self, values: dict[str, Any]) -> bool:
        """Compare Node-RED's value with the entity's.

        Without Node-RED's version, the state is ignored and the value kept.
        """
        if CONF_STATE in values and CONF_VERSION in values:
            return self._sync_rediscovered_value(
                values[CONF_STATE], values[CONF_VERSION]
            )
        return False

    def _sync_rediscovered_value(self, state: Any, contrib_version: int) -> bool:
        """Apply Node-RED's value unless it's older, and return if it's missing one.

        A value from Node-RED that the entity rejects is replaced by the
        entity's own value.
        """
        if contrib_version >= self._value_version:
            previous = self.input_value
            try:
                with self._undo_on_error():
                    self.update_entity_state_attributes({CONF_STATE: state})
                    self.validate_state()
            except vol.Invalid as err:
                _LOGGER.debug(
                    "Keeping %s instead of %r from Node-RED: %s",
                    self.entity_id,
                    state,
                    err,
                )
                self._value_version = contrib_version + 1
            else:
                if contrib_version > self._value_version:
                    self._value_version = contrib_version
                elif self.input_value != previous:
                    self._value_version += 1
                return self._value_version != contrib_version
        return True

    @callback
    def _write_applied(self, applied: AppliedSettings) -> None:
        """Write the state, and tell Node-RED about a value it doesn't have."""
        super()._write_applied(applied)
        # value_change carries the value and version, so it covers a sync too
        if applied.send_value_change:
            self.send_value_change(self.input_value)
        elif applied.unsynced:
            self.send_entity_sync()

    @callback
    def send_entity_sync(self) -> None:
        """Tell Node-RED about a value it didn't send, without a value change."""
        self.send_event(
            {
                CONF_TYPE: EVENT_ENTITY_SYNC,
                CONF_VERSION: self._value_version,
                CONF_PAYLOAD: [
                    {
                        CONF_TYPE: CONF_STATE,
                        CONF_VALUE: self.value_to_node_red(self.input_value),
                    }
                ],
            }
        )


class VersionedExtraStoredData(ExtraStoredData):
    """A platform's restore data with the value version, and the value without it."""

    def __init__(
        self, data: ExtraStoredData | None, version: int, value: Any = None
    ) -> None:
        """Wrap the platform's restore data, if it has any."""
        self.data = data
        self.version = version
        self.value = value

    def as_dict(self) -> dict[str, Any]:
        """Return the platform's data with the version, or the value and version."""
        if self.data is not None:
            return {**self.data.as_dict(), CONF_VERSION: self.version}
        return {CONF_VALUE: self.value, CONF_VERSION: self.version}


def apply_legacy_availability(msg: dict[str, Any]) -> None:
    """Translate an update from a contrib that predates presence-available.

    There, a state without ``available`` means available, and omitted
    attributes mean none.
    """
    if CONF_STATE in msg and CONF_AVAILABLE not in msg:
        msg[CONF_AVAILABLE] = True
        msg.setdefault(CONF_ATTRIBUTES, {})


def reject_null_state(msg: dict[str, Any]) -> None:
    """Raise vol.Invalid if the message sets the state to null."""
    if CONF_STATE in msg and msg[CONF_STATE] is None:
        raise vol.Invalid("State can't be null", path=[CONF_STATE])


@callback
def async_setup_discovery(
    hass: HomeAssistant,
    config_entry: NodeRedConfigEntry,
    entity_class: type[NodeRedEntity],
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add an entity of entity_class for each new Node-RED discovery."""

    @callback
    def discover(config: dict[str, Any], connection: ActiveConnection) -> None:
        entity = entity_class(hass, config, connection)
        try:
            entity.validate_state()
        except Exception:
            entity.async_discard()
            raise
        async_add_entities([entity])

    config_entry.async_on_unload(
        async_register_platform(config_entry, entity_class.component, discover)
    )


def strip_device_name(name: str, device_name: str) -> str | None:
    """Return the name without the device name at its start, or None if not there.

    Follows what Home Assistant does for entities without has_entity_name, so
    setting it doesn't change their names.
    """
    match = re.match(
        rf"{re.escape(device_name)}(?:[ :-]+|\Z)(.*)", name, re.IGNORECASE | re.DOTALL
    )
    if match is None:
        return None
    stripped = match[1]
    if stripped.partition(" ")[0].islower():
        return stripped[0].upper() + stripped[1:]
    return stripped


def generate_device_identifiers(device_id: str) -> set[tuple[str, str]]:
    """Create identifiers set from device info."""
    return {(DOMAIN, device_id)}
