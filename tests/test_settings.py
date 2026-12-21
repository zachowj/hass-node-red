"""Tests that a setting has the same effect on every path, through the websocket API."""

from dataclasses import dataclass
from typing import Any

import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.typing import MockHAClientWebSocket, WebSocketGenerator

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

NODE = {"server_id": "s1", "node_id": "n1"}

COMMON = {
    "name": "New",
    "icon": "mdi:fan",
    "entity_picture": "/local/new.png",
    "unit_of_measurement": "x",
}
COMMON_APPLIED = {
    "friendly_name": "New",
    "icon": "mdi:fan",
    "entity_picture": "/local/new.png",
    "unit_of_measurement": "x",
    "entity_category": "diagnostic",
}
COMMON_DEFAULTS = {
    "friendly_name": "nodered n1",
    "icon": None,
    "entity_picture": None,
    "device_class": None,
    "unit_of_measurement": None,
    "entity_category": None,
}


@dataclass
class Platform:
    """A platform's settings, and what they look like applied and not."""

    component: str
    settings: dict[str, Any]
    applied: dict[str, Any]
    defaults: dict[str, Any]
    values: dict[str, Any]
    # The settings the platform can't do without, sent with every discovery
    base: dict[str, Any]


def _case(
    component: str,
    settings: dict[str, Any],
    applied: dict[str, Any],
    defaults: dict[str, Any] | None = None,
    *,
    state: Any = None,
    base: dict[str, Any] | None = None,
    id_: str | None = None,
) -> Any:
    """Return a platform's case, with the common settings added."""
    platform = Platform(
        component,
        COMMON | {"entity_category": "diagnostic"} | settings,
        COMMON_APPLIED | applied,
        COMMON_DEFAULTS | (defaults or {}),
        {} if state is None else {"state": state},
        base or {},
    )
    return pytest.param(platform, id=id_ or component)


PLATFORMS = [
    _case(
        "binary_sensor",
        {"device_class": "door"},
        {"device_class": "door"},
        state="on",
    ),
    _case(
        "button",
        {"device_class": "restart", "entity_category": "config"},
        {"device_class": "restart", "entity_category": "config"},
    ),
    _case(
        "switch",
        {"device_class": "outlet", "entity_category": "config"},
        {"device_class": "outlet", "entity_category": "config"},
        state=True,
    ),
    _case(
        "time",
        {"entity_category": "config"},
        {"entity_category": "config"},
    ),
    _case(
        "sensor",
        {
            "device_class": "energy",
            "unit_of_measurement": "kWh",
            "state_class": "total",
            "last_reset": "2020-01-01T00:00:00+00:00",
        },
        {
            "device_class": "energy",
            "unit_of_measurement": "kWh",
            "state_class": "total",
            "last_reset": "2020-01-01T00:00:00+00:00",
        },
        {"state_class": None, "last_reset": None},
        state=1,
    ),
    _case(
        "sensor",
        {"device_class": "enum", "unit_of_measurement": None, "options": ["a", "b"]},
        {"device_class": "enum", "unit_of_measurement": None, "options": ["a", "b"]},
        {"options": None},
        state="a",
        id_="sensor_enum",
    ),
    _case(
        "number",
        {
            "device_class": "distance",
            "unit_of_measurement": "m",
            "min_value": -5,
            "max_value": 5,
            "step_value": 2,
            "mode": "box",
        },
        {
            "device_class": "distance",
            "unit_of_measurement": "m",
            "min": -5,
            "max": 5,
            "step": 2,
            "mode": "box",
        },
        {"min": 0, "max": 100, "step": 1, "mode": "auto"},
    ),
    _case(
        "text",
        {"min_length": 2, "max_length": 50, "pattern": "[a-z]+", "mode": "password"},
        {"min": 2, "max": 50, "pattern": "[a-z]+", "mode": "password"},
        {"min": 0, "max": 100, "pattern": None, "mode": "text"},
        state="abc",
    ),
    # A select keeps its options when re-discovered without them
    _case(
        "select",
        {"options": ["b", "c"], "entity_category": "config"},
        {"options": ["b", "c"], "entity_category": "config"},
        {"options": ["b", "c"]},
        state="b",
        base={"options": ["b"]},
    ),
]


class Node:
    """A Node-RED node's entity, driven over the websocket API."""

    def __init__(
        self,
        hass: HomeAssistant,
        client: MockHAClientWebSocket,
        component: str,
        values: dict[str, Any],
        base: dict[str, Any] | None = None,
    ) -> None:
        self.hass = hass
        self.client = client
        self.component = component
        self.values = values
        self.base = base or {}
        self.msg_id = 0

    async def _send(self, msg: dict[str, Any]) -> None:
        self.msg_id += 1
        await self.client.send_json({"id": self.msg_id} | msg | NODE)
        # Input entities and switches also send events
        while (reply := await self.client.receive_json())["type"] != "result":
            pass
        assert reply["success"], reply
        await self.hass.async_block_till_done()

    async def discover(self, config: dict[str, Any]) -> None:
        await self._send(
            {
                "type": "nodered/discovery",
                "component": self.component,
                "config": self.base | config,
            }
            | self.values
        )

    async def update_config(self, config: dict[str, Any]) -> None:
        await self._send({"type": "nodered/entity/update_config", "config": config})

    def shown(self, keys: dict[str, Any]) -> dict[str, Any]:
        """Return what Home Assistant has for the keys."""
        registry = er.async_get(self.hass)
        entity_id = registry.async_get_entity_id(
            self.component, "nodered", "nodered-s1-n1"
        )
        assert entity_id is not None
        entry = registry.async_get(entity_id)
        state = self.hass.states.get(entity_id)
        assert entry is not None
        assert state is not None
        found = dict(state.attributes) | {"entity_category": entry.entity_category}
        return {key: found.get(key) for key in keys}


@pytest.fixture(name="client")
async def client_fixture(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    config_entry: MockConfigEntry,
) -> MockHAClientWebSocket:
    """Return a websocket client for the set-up integration."""
    _ = config_entry
    return await hass_ws_client(hass)


@pytest.mark.parametrize("path", ["creation", "rediscovery", "update_config"])
@pytest.mark.parametrize("platform", PLATFORMS)
async def test_settings_are_applied(
    hass: HomeAssistant,
    client: MockHAClientWebSocket,
    path: str,
    platform: Platform,
) -> None:
    """A platform's settings have the same effect however they arrive."""
    node = Node(hass, client, platform.component, platform.values, platform.base)
    if path == "creation":
        await node.discover(platform.settings)
    else:
        await node.discover({})
        send = node.discover if path == "rediscovery" else node.update_config
        await send(platform.settings)

    assert node.shown(platform.applied) == platform.applied


@pytest.mark.parametrize("reset", ["rediscovery", "null"])
@pytest.mark.parametrize("platform", PLATFORMS)
async def test_settings_go_back_to_their_defaults(
    hass: HomeAssistant,
    client: MockHAClientWebSocket,
    reset: str,
    platform: Platform,
) -> None:
    """Re-discovery without a setting, or null in update_config, resets it."""
    node = Node(hass, client, platform.component, platform.values, platform.base)
    await node.discover(platform.settings)

    if reset == "rediscovery":
        await node.discover({})
    else:
        await node.update_config(dict.fromkeys(platform.settings))

    expected = {key: platform.defaults[key] for key in platform.applied}
    if reset == "rediscovery":
        expected |= platform.base
    assert node.shown(expected) == expected


@pytest.mark.parametrize(
    "ignored",
    [
        pytest.param(None, id="omitted"),
        pytest.param("", id="empty_string"),
        pytest.param([], id="empty_list"),
    ],
)
@pytest.mark.parametrize("platform", PLATFORMS)
async def test_update_config_leaves_settings(
    hass: HomeAssistant,
    client: MockHAClientWebSocket,
    ignored: str | list[str] | None,
    platform: Platform,
) -> None:
    """update_config leaves a setting that's omitted, "" or [] as it was."""
    node = Node(hass, client, platform.component, platform.values, platform.base)
    await node.discover(platform.settings)

    await node.update_config(
        {} if ignored is None else dict.fromkeys(platform.settings, ignored)
    )

    assert node.shown(platform.applied) == platform.applied


@pytest.mark.parametrize("path", ["creation", "rediscovery", "update_config"])
@pytest.mark.parametrize(
    ("settings", "applied"),
    [
        pytest.param({"max_length": 1000}, {"max": 255}, id="max_length_capped"),
        pytest.param(
            {"min_length": 0, "max_length": 0},
            {"min": 0, "max": 0},
            id="zero_is_a_limit",
        ),
    ],
)
async def test_text_lengths(
    hass: HomeAssistant,
    client: MockHAClientWebSocket,
    path: str,
    settings: dict[str, Any],
    applied: dict[str, Any],
) -> None:
    """A long max_length is capped and 0 is used."""
    node = Node(hass, client, "text", {"state": ""})
    if path == "creation":
        await node.discover(settings)
    else:
        await node.discover({})
        send = node.discover if path == "rediscovery" else node.update_config
        await send(settings)

    assert node.shown(applied) == applied


@pytest.mark.parametrize("path", ["creation", "rediscovery", "update_config"])
async def test_sensor_config_category_is_ignored(
    hass: HomeAssistant,
    client: MockHAClientWebSocket,
    caplog: pytest.LogCaptureFixture,
    path: str,
) -> None:
    """A sensor can't be in the config category."""
    node = Node(hass, client, "sensor", {"state": 1})
    settings = {"entity_category": "config"}
    if path == "creation":
        await node.discover(settings)
    else:
        await node.discover({})
        send = node.discover if path == "rediscovery" else node.update_config
        await send(settings)

    assert node.shown({"entity_category": None}) == {"entity_category": None}
    assert "category 'config' which is not supported" in caplog.text


async def test_update_config_state_class_clears_an_unsupported_last_reset(
    hass: HomeAssistant, client: MockHAClientWebSocket
) -> None:
    """last_reset goes when the new state_class doesn't support it."""
    node = Node(hass, client, "sensor", {"state": 1})
    await node.discover(
        {"state_class": "total", "last_reset": "2020-01-01T00:00:00+00:00"}
    )

    await node.update_config({"state_class": "total_increasing"})

    assert node.shown({"state_class": None, "last_reset": None}) == {
        "state_class": "total_increasing",
        "last_reset": None,
    }
