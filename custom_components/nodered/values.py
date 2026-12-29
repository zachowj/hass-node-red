"""The values an entity reads, declared by its platform like its settings."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .entity import NodeRedEntity


def _as_sent(_entity: NodeRedEntity, value: Any) -> Any:
    return value


@dataclass(frozen=True)
class Value:
    """One thing Node-RED can say an entity currently reads."""

    key: str
    attr: str
    # Takes the entity of the declaring platform, hence Any. Raises vol.Invalid
    # for a value it rejects.
    convert: Callable[[Any, Any], Any] = _as_sent


def apply_values(entity: NodeRedEntity, msg: dict[str, Any]) -> None:
    """Set the attributes of the entity's values that the message has.

    All are converted before any is set.
    """
    converted = {
        value.attr: value.convert(entity, msg[value.key])
        for value in entity.values
        if value.key in msg
    }
    for attr, new in converted.items():
        setattr(entity, attr, new)
