"""Node-RED base entity class."""

from __future__ import annotations

from abc import abstractmethod
from collections import deque
from collections.abc import Generator
from contextlib import contextmanager
import logging
from time import monotonic
from typing import TYPE_CHECKING, Any, ClassVar, Literal

import voluptuous as vol

from homeassistant.components.websocket_api.messages import event_message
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
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.entity_registry import async_get

from .const import (
    CONF_ATTRIBUTES,
    CONF_AVAILABLE,
    CONF_CONFIG,
    CONF_DEVICE_INFO,
    CONF_ENTITY_PICTURE,
    CONF_NAME,
    CONF_NODE_ID,
    CONF_OPTIONS,
    CONF_PAYLOAD,
    CONF_REMOVE,
    CONF_SERVER_ID,
    CONF_VALUE,
    DOMAIN,
    ECHO_TIMEOUT,
    EVENT_ENTITY_SYNC,
    EVENT_VALUE_CHANGE,
    HA_MAX_STATE_LENGTH,
)
from .discovery import (
    CHANGE_ENTITY_TYPE,
    async_discover,
    async_forget_discovery,
    async_register_entity,
    async_register_platform,
)
from .utils import contrib_echoes_value_change

if TYPE_CHECKING:
    from homeassistant.components.websocket_api.connection import ActiveConnection
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.helpers.entity_platform import AddEntitiesCallback

_LOGGER = logging.getLogger(__name__)

_UNSET = object()


class MissingConfigError(TypeError):
    """Raised when config is missing required values."""


class NodeRedEntity(Entity):
    """Base entity for Node-RED integration."""

    component: ClassVar[str] = ""
    # Every _attr_ an entity update can change, restored if HA rejects the update
    update_attrs: ClassVar[tuple[str, ...]] = (
        "_attr_available",
        "_attr_extra_state_attributes",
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
        self._server_id = config.get(CONF_SERVER_ID)
        self._node_id = config.get(CONF_NODE_ID)
        if self._server_id is None or self._node_id is None:
            msg = f"{type(self).__name__} requires 'server_id' and 'node_id'"
            raise MissingConfigError(msg)
        self._attr_unique_id = f"{DOMAIN}-{self._server_id}-{self._node_id}"
        self._attr_should_poll = False

        device_info = config.get(CONF_DEVICE_INFO, {})
        device_id = device_info.get("id")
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

        self.update_discovery_config(config)
        self.update_entity_state_attributes(config)
        # Also runs when adding the entity is aborted
        self.async_on_remove(lambda: async_forget_discovery(hass, self.unique_id))

    @callback
    def handle_config_update(self, msg: dict[str, Any]) -> None:
        """Handle an incoming config update and write state."""
        self.update_config(msg)
        self.async_write_ha_state()

    @callback
    def handle_entity_update(self, msg: dict[str, Any]) -> None:
        """Update entity state attributes and write state."""
        with self._undo_on_error():
            self.update_entity_state_attributes(msg)
            self.validate_state()
        self.async_write_ha_state()

    @contextmanager
    def _undo_on_error(self) -> Generator[None]:
        """Restore the update attributes if the block raises.

        The block must not await, so nothing else can read a rejected update.
        """
        saved = {name: getattr(self, name, _UNSET) for name in self.update_attrs}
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

    def update_entity_state_attributes(self, msg: dict[str, Any]) -> None:
        """Apply attributes and availability from an incoming message."""
        if CONF_ATTRIBUTES in msg:
            self._attr_extra_state_attributes = msg[CONF_ATTRIBUTES]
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
        if CONF_REMOVE in msg:
            if msg[CONF_REMOVE] == CHANGE_ENTITY_TYPE:

                @callback
                def recreate_entity() -> None:
                    del msg[CONF_REMOVE]
                    async_discover(self.hass, msg, connection)

                self.async_on_remove(recreate_entity)
                # Schedule entity removal; recreation will happen when the on_remove
                # callback runs and re-dispatches discovery for the new entity
                self.hass.async_create_task(self._async_remove_from_hass())
            else:
                self.hass.async_create_task(self._async_remove_from_hass())

            return

        self.update_discovery_device_info(msg)
        if CONF_CONFIG in msg:
            self.update_discovery_config(msg)
        self.async_write_ha_state()

    def entity_category_mapper(self, category: str) -> None | EntityCategory:
        """Map Node-RED category strings to Home Assistant EntityCategory."""
        if category == "config":
            return EntityCategory.CONFIG
        if category == "diagnostic":
            return EntityCategory.DIAGNOSTIC
        return None

    def update_discovery_config(self, msg: dict[str, Any]) -> None:
        """Apply discovery config fields to the entity attributes."""
        self._config = msg[CONF_CONFIG]
        self._attr_icon = self._config.get(CONF_ICON)
        self._attr_name = self._config.get(CONF_NAME, f"{DOMAIN} {self._node_id}")
        self._attr_device_class = self._config.get(CONF_DEVICE_CLASS)
        self._attr_entity_category = self.entity_category_mapper(
            self._config.get(CONF_ENTITY_CATEGORY)
        )
        self._attr_entity_picture = self._config.get(CONF_ENTITY_PICTURE)
        self._attr_unit_of_measurement = self._config.get(CONF_UNIT_OF_MEASUREMENT)

    def update_config(self, msg: dict[str, Any]) -> None:
        """Apply runtime config updates to the entity."""
        config = msg.get(CONF_CONFIG, {})

        if config.get(CONF_NAME):
            self._attr_name = config.get(CONF_NAME)
        if config.get(CONF_ICON):
            self._attr_icon = config.get(CONF_ICON)
        if config.get(CONF_ENTITY_PICTURE):
            self._attr_entity_picture = config.get(CONF_ENTITY_PICTURE)
        if config.get(CONF_OPTIONS):
            self._attr_options = config.get(CONF_OPTIONS)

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

        # Exit early when there is no device info. If an entity existed, dissociate it from any device.
        if device_info is None:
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

    async def async_added_to_hass(self) -> None:
        """Start receiving Node-RED messages when added to Home Assistant."""
        self.async_on_remove(async_register_entity(self.hass, self))


class NodeRedBidirectionalEntity(NodeRedEntity):
    """An entity that also sends events to Node-RED over its connection."""

    def __init__(
        self,
        hass: HomeAssistant,
        config: dict[str, Any],
        connection: ActiveConnection | None = None,
    ) -> None:
        """Initialize the entity with the connection that discovered it."""
        if connection is None:
            msg = f"{type(self).__name__} requires a connection"
            raise TypeError(msg)
        self._message_id = config[CONF_ID]
        self._connection = connection
        super().__init__(hass, config, connection)

    @callback
    def send_event(self, event: dict[str, Any]) -> None:
        """Send an event to Node-RED on the discovery's subscription."""
        self._connection.send_message(event_message(self._message_id, event))

    @callback
    def handle_lost_connection(self) -> None:
        """Mark entity unavailable after losing connection."""
        self._attr_available = False
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        """Go unavailable when the discovery's connection closes."""
        await super().async_added_to_hass()
        self._connection.subscriptions[self._message_id] = self.handle_lost_connection

    @callback
    def handle_discovery_update(
        self, msg: dict[str, Any], connection: ActiveConnection
    ) -> None:
        """Move to the re-discovery's connection and subscription."""
        if CONF_REMOVE not in msg and CONF_ID in msg:
            self._attr_available = msg.get(CONF_AVAILABLE, True)
            self._message_id = msg[CONF_ID]
            self._connection = connection
            connection.subscriptions[msg[CONF_ID]] = self.handle_lost_connection
        super().handle_discovery_update(msg, connection)


class NodeRedInputEntity(NodeRedBidirectionalEntity):
    """Like HA's input helpers: the value can be set from Node-RED or Home Assistant."""

    # The _attr_ that holds the entity's value
    value_attr: ClassVar[str] = "_attr_native_value"
    # (time sent, value) for each value_change an older contrib will echo.
    # None until the first value_change is sent, False if contrib doesn't echo.
    _pending_echoes: deque[tuple[float, Any]] | Literal[False] | None = None

    @property
    def value(self) -> Any:
        """Return the entity's value."""
        return getattr(self, self.value_attr, None)

    def value_from_node_red(self, state: Any) -> Any:
        """Convert a state from Node-RED to a value, or raise vol.Invalid."""
        return state

    def value_to_node_red(self, value: Any) -> Any:
        """Convert a value to what Node-RED receives."""
        return value

    def update_entity_state_attributes(self, msg: dict[str, Any]) -> None:
        """Apply the value, attributes and availability from Node-RED."""
        reject_null_state(msg)
        value = (
            self.value_from_node_red(msg[CONF_STATE]) if CONF_STATE in msg else _UNSET
        )
        super().update_entity_state_attributes(msg)
        if value is not _UNSET:
            setattr(self, self.value_attr, value)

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
        """Use the discovery value, else the restored value, else the default.

        Node-RED is told about a restored or default value with entity_sync.
        """
        await super().async_added_to_hass()
        if self.value is not None:
            return
        value = self._accepted_or_none(await self.async_get_restored_value())
        if value is None:
            value = self._accepted_or_none(self.default_value())
        if value is None:
            return
        setattr(self, self.value_attr, value)
        self.send_entity_sync()

    @callback
    def apply_value_from_ha(self, value: Any) -> None:
        """Apply a value set in Home Assistant, then tell Node-RED.

        Home Assistant has already validated the value. An older contrib echoes
        it back, which _skip_stale_echo drops.
        """
        setattr(self, self.value_attr, value)
        self.async_write_ha_state()
        self.send_value_change(value)

    @callback
    def send_value_change(self, value: Any) -> None:
        """Tell Node-RED the value changed, which fires its Listen nodes."""
        value = self.value_to_node_red(value)
        if self._pending_echoes is None:
            # First value_change on this subscription
            self._pending_echoes = (
                deque()
                if contrib_echoes_value_change(self.hass, self._connection)
                else False
            )
        if self._pending_echoes is not False:
            self._pending_echoes.append((monotonic(), value))
        self.send_event({CONF_TYPE: EVENT_VALUE_CHANGE, CONF_VALUE: value})

    @callback
    def handle_entity_update(self, msg: dict[str, Any]) -> None:
        """Skip echoes of older values, then apply the update."""
        self._skip_stale_echo(msg)
        super().handle_entity_update(msg)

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
            if pending or self.value_to_node_red(self.value) == msg[CONF_STATE]:
                del msg[CONF_STATE]

    @callback
    def handle_lost_connection(self) -> None:
        """Forget values sent on the lost connection."""
        if self._pending_echoes:
            self._pending_echoes.clear()
        super().handle_lost_connection()

    @callback
    def handle_discovery_update(
        self, msg: dict[str, Any], connection: ActiveConnection
    ) -> None:
        """Forget values sent on the old subscription."""
        if CONF_ID in msg:
            self._pending_echoes = None
        super().handle_discovery_update(msg, connection)

    @callback
    def send_entity_sync(self) -> None:
        """Tell Node-RED about a value it didn't send, without a value change."""
        self.send_event(
            {
                CONF_TYPE: EVENT_ENTITY_SYNC,
                CONF_PAYLOAD: [
                    {
                        CONF_TYPE: CONF_STATE,
                        CONF_VALUE: self.value_to_node_red(self.value),
                    }
                ],
            }
        )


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
    config_entry: ConfigEntry,
    entity_class: type[NodeRedEntity],
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Add an entity of entity_class for each new Node-RED discovery."""

    @callback
    def discover(config: dict[str, Any], connection: ActiveConnection) -> None:
        entity = entity_class(hass, config, connection)
        entity.validate_state()
        async_add_entities([entity])

    config_entry.async_on_unload(
        async_register_platform(hass, entity_class.component, discover)
    )


def generate_device_identifiers(device_id: str) -> set[tuple[str, str]]:
    """Create identifiers set from device info."""
    return {(DOMAIN, device_id)}
