"""Which of Node-RED's and Home Assistant's value for an input entity is newest."""

from __future__ import annotations

from collections import deque
from collections.abc import Generator
from contextlib import contextmanager
import logging
from time import monotonic
from typing import TYPE_CHECKING, Any, Literal

import voluptuous as vol

from homeassistant.const import CONF_TYPE
from homeassistant.core import callback
from homeassistant.helpers.restore_state import ExtraStoredData

from .const import (
    CONF_PAYLOAD,
    CONF_VALUE,
    CONF_VALUES,
    CONF_VERSION,
    ECHO_TIMEOUT,
    EVENT_ENTITY_SYNC,
    EVENT_VALUE_CHANGE,
)
from .utils import contrib_echoes_value_change

if TYPE_CHECKING:
    from homeassistant.components.websocket_api.connection import ActiveConnection

    from .entity import NodeRedInputEntity
    from .values import InputValue

_LOGGER = logging.getLogger(__name__)


class InputValueTracker:
    """One input value of an entity: its version and what Node-RED knows of it.

    The entity holds the value itself, in the declaration's attribute.
    """

    def __init__(
        self,
        entity: NodeRedInputEntity,
        declaration: InputValue,
        discovered_version: int | None,
    ) -> None:
        """Initialize with Node-RED's version for the value sent at discovery."""
        self._entity = entity
        self._declaration = declaration
        self._discovered_version = discovered_version
        # Goes up each time the companion applies a value, and is kept with the
        # restored state, so Node-RED can tell which value is newer
        self._version = 0
        # (time sent, value) for each value_change an older contrib will echo.
        # None until the first value_change is sent, False if contrib doesn't echo.
        self._pending_echoes: deque[tuple[float, Any]] | Literal[False] | None = None

    @property
    def value(self) -> Any:
        """Return the entity's value."""
        return getattr(self._entity, self._declaration.attr, None)

    @value.setter
    def value(self, value: Any) -> None:
        setattr(self._entity, self._declaration.attr, value)

    def _to_node_red(self, value: Any) -> Any:
        return self._declaration.to_node_red(self._entity, value)

    def _accept(self, value: Any) -> Any:
        return self._declaration.accept(self._entity, value)

    def _accepted_or_none(self, value: Any) -> Any:
        """Return what accept makes of the value, which may be adjusted.

        None stays None. A rejected value is logged and gives None.
        """
        if value is None:
            return None
        try:
            return self._accept(value)
        except vol.Invalid as err:
            _LOGGER.debug("Not using %r for %s: %s", value, self._entity.entity_id, err)
            return None

    @callback
    def restore(self, restored: Any, extra_data: ExtraStoredData | None) -> None:
        """Pick the value and its version at startup, and sync Node-RED."""
        saved = _saved_version(extra_data)
        from_node_red = self._pick_value(restored, saved)
        if self.value is None:
            self._version = saved
            return
        self._version = self._pick_version(restored, saved, from_node_red)
        contrib_version = self._discovered_version
        if not from_node_red or (
            contrib_version is not None and contrib_version != self._version
        ):
            self.send_entity_sync()

    def _pick_value(self, restored: Any, saved: int) -> bool:
        """Set the newest usable value, and return whether it's Node-RED's.

        Node-RED's value from discovery is used unless its version shows it
        missed the restored value. With neither, the default is used. Node-RED's
        value that accept adjusts is a new value, not Node-RED's.
        """
        contrib_version = self._discovered_version
        if self.value is not None and (
            contrib_version is None or contrib_version >= saved
        ):
            return self._accept_node_red_value()
        if (value := self._accepted_or_none(restored)) is not None:
            self.value = value
            return False
        if self.value is not None:
            # Node-RED's value, as the newer restored one can't be used
            return self._accept_node_red_value()
        self.value = self._accepted_or_none(self._declaration.default(self._entity))
        return False

    def _accept_node_red_value(self) -> bool:
        """Apply accept to Node-RED's value, and return whether it's unchanged.

        The value passed validate_state at discovery, but a number's limits
        are only set after its value.
        """
        sent = self.value
        self.value = self._accept(sent)
        return bool(self.value == sent)

    def _pick_version(self, restored: Any, saved: int, from_node_red: bool) -> int:
        """Return the version for the value picked."""
        contrib_version = self._discovered_version
        if contrib_version is not None and contrib_version > saved:
            # The restored state is older than Node-RED's value, which is used
            # as sent or as accept adjusted it
            return contrib_version if from_node_red else contrib_version + 1
        # Only the restored value as it was keeps the saved version
        return saved + 1 if self.value != restored else saved

    @callback
    def sync(self, state: Any, contrib_version: int) -> bool:
        """Apply a re-discovery's value unless older, and return if it's missing one.

        A value from Node-RED that the entity rejects is replaced by the
        entity's own value.
        """
        if contrib_version < self._version:
            return True
        previous = self.value
        try:
            # Rejects a null state and applies the value as any message does
            self._entity.update_entity_state_attributes({self._declaration.key: state})
            self._entity.validate_state()
        except vol.Invalid as err:
            self.value = previous
            _LOGGER.debug(
                "Keeping %s instead of %r from Node-RED: %s",
                self._entity.entity_id,
                state,
                err,
            )
            self._version = contrib_version + 1
        else:
            if contrib_version > self._version:
                self._version = contrib_version
            elif self.value != previous:
                self._version += 1
        return self._version != contrib_version

    @callback
    def fit(self) -> bool:
        """Make the value fit new settings, and return whether it changed."""
        if (value := self.value) is None:
            return False
        if (fitted := self._declaration.fit(self._entity, value)) == value:
            return False
        self.value = fitted
        return True

    @contextmanager
    def undo_version_on_error(self) -> Generator[None]:
        """Restore the version if the block raises."""
        version = self._version
        try:
            yield
        except Exception:
            self._version = version
            raise

    @callback
    def next_version(self) -> int:
        """Return the version for a new value."""
        self._version += 1
        return self._version

    @callback
    def send_value_change(self, connection: ActiveConnection, value: Any) -> None:
        """Tell Node-RED the value changed, which fires its Listen nodes.

        An older contrib echoes it back, which skip_stale_echo drops.
        """
        version = self.next_version()
        value = self._to_node_red(value)
        if self._pending_echoes is None:
            # First value_change on this subscription
            self._pending_echoes = (
                deque()
                if contrib_echoes_value_change(self._entity.hass, connection)
                else False
            )
        if self._pending_echoes is not False:
            self._pending_echoes.append((monotonic(), value))
        self._entity.send_event(
            {
                CONF_TYPE: EVENT_VALUE_CHANGE,
                CONF_VERSION: version,
                CONF_VALUE: value,
                CONF_VALUES: {self._declaration.key: value},
            }
        )

    @callback
    def send_entity_sync(self) -> None:
        """Tell Node-RED about a value it didn't send, without a value change."""
        key = self._declaration.key
        value = self._to_node_red(self.value)
        self._entity.send_event(
            {
                CONF_TYPE: EVENT_ENTITY_SYNC,
                CONF_VERSION: self._version,
                CONF_PAYLOAD: [{CONF_TYPE: key, CONF_VALUE: value}],
                CONF_VALUES: {key: value},
            }
        )

    @callback
    def skip_stale_echo(self, msg: dict[str, Any]) -> None:
        """Drop the state of an echo when newer values are still on their way.

        An older contrib sends each value_change straight back, in order. The
        echoes of older values are skipped, so the value doesn't step back
        through them, and so is the last one unless a real update from Node-RED
        changed the value meanwhile. Skipping also keeps a number at 2.0 from
        becoming 2. A state that isn't the next echo is a real update.
        """
        pending = self._pending_echoes
        key = self._declaration.key
        if not pending or key not in msg:
            return
        expired = monotonic() - ECHO_TIMEOUT
        while pending and pending[0][0] < expired:
            pending.popleft()
        if pending and pending[0][1] == msg[key]:
            pending.popleft()
            # The last echo is applied only if a real update moved the value
            if pending or self._to_node_red(self.value) == msg[key]:
                del msg[key]

    @callback
    def forget_sent(self) -> None:
        """Expect no echo of the values sent so far."""
        if self._pending_echoes:
            self._pending_echoes.clear()

    @callback
    def new_subscription(self) -> None:
        """Ask again whether contrib echoes, as it may have changed."""
        self._pending_echoes = None

    def saved_value(self, extra_data: ExtraStoredData | None) -> Any:
        """Return the value saved with the version, if any.

        Only saved for platforms without restore data of their own, whose
        restored state is lost while the entity is unavailable.
        """
        if (
            extra_data is None
            or (value := extra_data.as_dict().get(CONF_VALUE)) is None
        ):
            return None
        try:
            return self._declaration.convert(self._entity, value)
        except vol.Invalid as err:
            _LOGGER.debug(
                "Not using saved %r for %s: %s", value, self._entity.entity_id, err
            )
            return None

    def extra_data(self, data: ExtraStoredData | None) -> ExtraStoredData:
        """Keep the version with the platform's restore data.

        The value is kept too when the platform has no restore data of its own.
        """
        value = None
        if data is None and self.value is not None:
            value = self._to_node_red(self.value)
        return VersionedExtraStoredData(data, self._version, value)


def _saved_version(extra_data: ExtraStoredData | None) -> int:
    """Return the value version saved before Home Assistant restarted."""
    if extra_data is None:
        return 0
    version = extra_data.as_dict().get(CONF_VERSION)
    return version if isinstance(version, int) else 0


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
