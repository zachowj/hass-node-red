"""Tests that a setting has the same effect on every path, through the websocket API."""

from dataclasses import dataclass
from typing import Any
from unittest.mock import patch

import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.typing import MockHAClientWebSocket, WebSocketGenerator

from custom_components.nodered.entity import NodeRedEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er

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
    # A select can't be without options, so every discovery sends them
    _case(
        "select",
        {"options": ["b", "c"], "entity_category": "config"},
        {"options": ["b", "c"], "entity_category": "config"},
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
        self.events: list[dict[str, Any]] = []

    async def send(self, msg: dict[str, Any]) -> dict[str, Any]:
        """Send a message about the node and return the reply."""
        self.msg_id += 1
        await self.client.send_json({"id": self.msg_id} | msg | NODE)
        # Input entities and switches also send events
        while (reply := await self.client.receive_json())["type"] != "result":
            self.events.append(reply["event"])
        await self.hass.async_block_till_done()
        return reply

    async def _send(self, msg: dict[str, Any]) -> None:
        reply = await self.send(msg)
        assert reply["success"], reply

    def discovery(self, config: dict[str, Any]) -> dict[str, Any]:
        return {
            "type": "nodered/discovery",
            "component": self.component,
            "config": self.base | config,
        } | self.values

    async def discover(self, config: dict[str, Any]) -> None:
        await self._send(self.discovery(config))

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
        await node.update_config(dict.fromkeys(platform.settings) | platform.base)

    expected = {key: platform.defaults.get(key) for key in platform.applied}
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


@pytest.mark.parametrize("path", ["creation", "rediscovery", "update_config"])
async def test_name_that_is_a_number_is_used_as_text(
    hass: HomeAssistant, client: MockHAClientWebSocket, path: str
) -> None:
    """A named device's name is compared with it, which needs text."""
    node = Node(hass, client, "sensor", {"state": 1})
    if path != "creation":
        reply = await node.send(node.discovery({}) | {"device_info": DEVICE})
        assert reply["success"], reply

    if path == "update_config":
        await node.update_config({"name": 5})
    else:
        reply = await node.send(node.discovery({"name": 5}) | {"device_info": DEVICE})
        assert reply["success"], reply

    [state] = hass.states.async_all("sensor")
    assert state.attributes["friendly_name"] == "Device 5"


@dataclass
class Bad:
    """A setting that can't be used, on an entity that's otherwise fine."""

    component: str
    good: dict[str, Any]
    bad: dict[str, Any]
    state: Any
    message: str


BAD_SETTINGS = [
    pytest.param(
        Bad(
            "number",
            {"min_value": 1, "max_value": 9},
            {"min_value": 10, "max_value": 5},
            3,
            "min_value (10) can't be above max_value (5)",
        ),
        id="min_above_max",
    ),
    pytest.param(
        Bad(
            "number",
            {"min_value": 1, "max_value": 9},
            {"min_value": "low"},
            3,
            "Invalid min_value: low",
        ),
        id="min_value_not_a_number",
    ),
    pytest.param(
        Bad("number", {}, {"min_value": "nan"}, 3, "Invalid min_value: nan"),
        id="min_value_nan",
    ),
    pytest.param(
        Bad("number", {}, {"max_value": "inf"}, 3, "Invalid max_value: inf"),
        id="max_value_infinite",
    ),
    pytest.param(
        Bad(
            "select",
            {"options": ["a", "b"]},
            {"options": "abc"},
            "a",
            "Invalid options: abc",
        ),
        id="select_options_not_a_list",
    ),
    pytest.param(
        Bad(
            "sensor",
            {"device_class": "enum", "options": ["a", "b"]},
            {"options": "abc"},
            "a",
            "Invalid options: abc",
        ),
        id="sensor_options_not_a_list",
    ),
    pytest.param(
        Bad("sensor", {}, {"name": ["x"]}, 1, "Invalid name"),
        id="name_not_text",
    ),
    pytest.param(
        Bad(
            "text",
            {"min_length": 1, "max_length": 9},
            {"min_length": 10, "max_length": 5},
            "abc",
            "min_length (10) can't be above max_length (5)",
        ),
        id="min_above_max_length",
    ),
    pytest.param(
        Bad("text", {"pattern": "[a-z]+"}, {"pattern": "["}, "abc", "Invalid pattern"),
        id="pattern",
    ),
    pytest.param(
        Bad("text", {"mode": "password"}, {"mode": "secret"}, "abc", "Invalid mode"),
        id="text_mode",
    ),
    pytest.param(
        Bad(
            "sensor",
            {"state_class": "total", "last_reset": "2020-01-01T00:00:00+00:00"},
            {"last_reset": "yesterday-ish"},
            1,
            "Invalid last_reset: yesterday-ish is not an ISO date",
        ),
        id="last_reset",
    ),
]

DEVICE = {"id": "d1", "name": "Device", "model": "Old"}


def _snapshot(hass: HomeAssistant, component: str) -> tuple[Any, ...]:
    """Return everything a rejection must leave as it was."""
    entity_id = er.async_get(hass).async_get_entity_id(
        component, "nodered", "nodered-s1-n1"
    )
    assert entity_id is not None
    state = hass.states.get(entity_id)
    entry = er.async_get(hass).async_get(entity_id)
    assert state is not None
    assert entry is not None
    device = dr.async_get(hass).async_get(entry.device_id or "")
    assert device is not None
    return (
        state.state,
        dict(state.attributes),
        entry.entity_category,
        device.name,
        device.model,
    )


def _rejected(reply: dict[str, Any], message: str) -> None:
    assert not reply["success"]
    assert reply["error"]["code"] == "invalid_config"
    assert reply["error"]["translation_domain"] == "nodered"
    assert message in reply["error"]["message"]


@pytest.mark.parametrize("case", BAD_SETTINGS)
async def test_bad_setting_at_creation_creates_nothing(
    hass: HomeAssistant, client: MockHAClientWebSocket, case: Bad
) -> None:
    """No entity is created, and a fixed node creates it."""
    node = Node(hass, client, case.component, {"state": case.state})

    reply = await node.send(node.discovery(case.good | case.bad))

    _rejected(reply, case.message)
    assert not hass.states.async_all(case.component)
    await node.discover(case.good)
    assert len(hass.states.async_all(case.component)) == 1


@pytest.mark.parametrize("path", ["rediscovery", "update_config"])
@pytest.mark.parametrize("case", BAD_SETTINGS)
async def test_bad_setting_changes_nothing(
    hass: HomeAssistant, client: MockHAClientWebSocket, path: str, case: Bad
) -> None:
    """The settings, value and device stay as they were."""
    node = Node(hass, client, case.component, {"state": case.state, "version": 0})
    reply = await node.send(
        node.discovery(case.good | {"name": "Old"}) | {"device_info": DEVICE}
    )
    assert reply["success"], reply
    before = _snapshot(hass, case.component)
    bad = case.good | {"name": "Changed", "icon": "mdi:fan"} | case.bad

    if path == "update_config":
        reply = await node.send({"type": "nodered/entity/update_config", "config": bad})
    else:
        reply = await node.send(
            node.discovery(bad)
            | {"device_info": DEVICE | {"name": "Moved", "model": "New"}}
            | {"version": 100}
        )

    _rejected(reply, case.message)
    after = _snapshot(hass, case.component)
    if path == "rediscovery" and case.component != "sensor":
        # Unavailable shows the deployed node isn't in effect
        assert after[0] == "unavailable"
        assert after[2:] == before[2:]
        # A good deployment brings the old settings and value back
        reply = await node.send(
            node.discovery(case.good | {"name": "Old"}) | {"device_info": DEVICE}
        )
        assert reply["success"], reply
        after = _snapshot(hass, case.component)
    assert after == before


async def test_rejected_rediscovery_keeps_no_subscription(
    hass: HomeAssistant, client: MockHAClientWebSocket
) -> None:
    """Node-RED isn't sent events for a node that isn't in effect."""
    node = Node(hass, client, "number", {"state": 8, "version": 0})
    await node.discover({})
    reply = await node.send(node.discovery({"min_value": 10, "max_value": 5}))
    assert not reply["success"]

    # Clamps the value, which would send value_change on a Subscription
    node.msg_id += 1
    await client.send_json(
        {
            "id": node.msg_id,
            "type": "nodered/entity/update_config",
            "config": {"max_value": 2},
        }
        | NODE
    )

    assert (await client.receive_json())["type"] == "result"


@pytest.mark.parametrize("path", ["rediscovery", "update_config"])
@pytest.mark.parametrize("options", [None, "omitted"])
async def test_select_options_that_are_null_are_ignored(
    hass: HomeAssistant,
    client: MockHAClientWebSocket,
    path: str,
    options: str | None,
) -> None:
    """The old list is kept."""
    node = Node(hass, client, "select", {"state": "a"})
    await node.discover({"options": ["a", "b"]})

    config = {} if options == "omitted" else {"options": None}
    reply = await _change(node, path, config)

    assert reply["success"], reply
    assert hass.states.get("select.nodered_n1").attributes["options"] == ["a", "b"]


async def test_select_without_options_is_invalid_config(
    hass: HomeAssistant, client: MockHAClientWebSocket
) -> None:
    """Home Assistant can't add a select without them."""
    node = Node(hass, client, "select", {"state": "a"})

    reply = await node.send(node.discovery({}))

    assert reply["error"]["code"] == "invalid_config"


@pytest.mark.parametrize("unknown", ["no_such_class", ""])
@pytest.mark.parametrize("path", ["creation", "rediscovery", "update_config"])
@pytest.mark.parametrize(
    ("component", "key", "known"),
    [
        pytest.param("sensor", "device_class", "energy", id="sensor"),
        pytest.param("sensor", "state_class", "total", id="state_class"),
        pytest.param("binary_sensor", "device_class", "door", id="binary_sensor"),
        pytest.param("button", "device_class", "restart", id="button"),
        pytest.param("switch", "device_class", "outlet", id="switch"),
        pytest.param("number", "device_class", "distance", id="number"),
    ],
)
async def test_unknown_class_is_ignored(  # noqa: PLR0917
    hass: HomeAssistant,
    client: MockHAClientWebSocket,
    caplog: pytest.LogCaptureFixture,
    component: str,
    key: str,
    known: str,
    path: str,
    unknown: str,
) -> None:
    """A full replace goes to no class, and update_config keeps the old one."""
    node = Node(hass, client, component, {})
    if path == "creation":
        await node.discover({key: unknown})
    else:
        await node.discover({key: known})
        send = node.discover if path == "rediscovery" else node.update_config
        await send({key: unknown})

    expected = known if path == "update_config" else None
    assert node.shown({key: None}) == {key: expected}
    # "" is how an unset field arrives, so it isn't worth a warning
    assert (f"unknown {key}" in caplog.text) is bool(unknown)


async def test_bad_value_at_creation_is_invalid_format(
    hass: HomeAssistant, client: MockHAClientWebSocket
) -> None:
    """Only settings are answered with invalid_config."""
    node = Node(hass, client, "number", {"state": "not-a-number"})

    reply = await node.send(node.discovery({}))

    assert reply["error"]["code"] == "invalid_format"


async def test_other_rediscovery_errors_are_only_logged(
    hass: HomeAssistant,
    client: MockHAClientWebSocket,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Only a bad setting is answered with an error on re-discovery."""
    node = Node(hass, client, "sensor", {"state": 1})
    await node.discover({})
    with patch.object(
        NodeRedEntity, "update_discovery_device_info", side_effect=RuntimeError
    ):
        reply = await node.send(node.discovery({}) | {"device_info": {"id": "d"}})

    assert reply["success"], reply
    assert "Error updating sensor.nodered_n1" in caplog.text


async def _change(node: Node, path: str, config: dict[str, Any]) -> dict[str, Any]:
    """Send new settings on a path, and keep only the events they cause."""
    node.events.clear()
    if path == "rediscovery":
        return await node.send(node.discovery(config))
    return await node.send({"type": "nodered/entity/update_config", "config": config})


@pytest.mark.parametrize("path", ["rediscovery", "update_config"])
async def test_number_is_clamped_into_new_limits(
    hass: HomeAssistant, client: MockHAClientWebSocket, path: str
) -> None:
    """Node-RED is told the new number."""
    node = Node(hass, client, "number", {"state": 8, "version": 0})
    await node.discover({})

    reply = await _change(node, path, {"max_value": 5})

    assert reply["success"], reply
    assert hass.states.get("number.nodered_n1").state == "5"
    assert node.events == [
        {"type": "value_change", "version": 2, "value": 5, "values": {"state": 5}}
    ]


@pytest.mark.parametrize("path", ["rediscovery", "update_config"])
async def test_select_takes_the_first_option_when_its_own_is_removed(
    hass: HomeAssistant, client: MockHAClientWebSocket, path: str
) -> None:
    """Node-RED is told the new option, and nothing else."""
    node = Node(hass, client, "select", {"state": "b", "version": 0})
    await node.discover({"options": ["a", "b"]})

    reply = await _change(node, path, {"options": ["c", "d"]})

    assert reply["success"], reply
    assert hass.states.get("select.nodered_n1").state == "c"
    assert node.events == [
        {"type": "value_change", "version": 2, "value": "c", "values": {"state": "c"}}
    ]


@pytest.mark.parametrize(
    "limits",
    [{"min_length": 4}, {"max_length": 2}, {"pattern": "[0-9]+"}],
    ids=["min_length", "max_length", "pattern"],
)
async def test_text_settings_the_text_does_not_meet_are_rejected(
    hass: HomeAssistant, client: MockHAClientWebSocket, limits: dict[str, Any]
) -> None:
    """The text is never altered or left invalid, and Node-RED is told nothing."""
    node = Node(hass, client, "text", {"state": "abc", "version": 0})
    await node.discover({})
    before = hass.states.get("text.nodered_n1")

    reply = await _change(node, "update_config", limits)

    assert reply["error"]["code"] == "invalid_config"
    after = hass.states.get("text.nodered_n1")
    assert (after.state, after.attributes) == (before.state, before.attributes)
    assert node.events == []


@pytest.mark.parametrize(
    "limits",
    [{"min_length": 4}, {"max_length": 2}, {"pattern": "[0-9]+"}],
    ids=["min_length", "max_length", "pattern"],
)
async def test_rediscovered_text_that_does_not_meet_settings_is_unavailable(
    hass: HomeAssistant, client: MockHAClientWebSocket, limits: dict[str, Any]
) -> None:
    """No text meets the new settings, so they are rejected like any other."""
    node = Node(hass, client, "text", {"state": "abc", "version": 0})
    await node.discover({})

    reply = await _change(node, "rediscovery", limits)

    assert reply["error"]["code"] == "invalid_config"
    assert hass.states.get("text.nodered_n1").state == "unavailable"


@pytest.mark.parametrize(
    ("component", "old", "new", "settings", "events"),
    [
        pytest.param("text", "abc", "abcdef", {"min_length": 4}, [], id="text"),
        pytest.param("select", "a", "c", {"options": ["c", "d"]}, [], id="select"),
    ],
)
async def test_newer_rediscovered_value_that_fits_is_used(  # noqa: PLR0917
    hass: HomeAssistant,
    client: MockHAClientWebSocket,
    component: str,
    old: str,
    new: str,
    settings: dict[str, Any],
    events: list[dict[str, Any]],
) -> None:
    """The old value causes no rejection and isn't sent to Node-RED."""
    node = Node(hass, client, component, {"state": old, "version": 0})
    base = {"options": ["a"]} if component == "select" else {}
    await node.discover(base)

    node.values = {"state": new, "version": 5}
    reply = await _change(node, "rediscovery", settings)

    assert reply["success"], reply
    assert hass.states.get(f"{component}.nodered_n1").state == new
    assert node.events == events


@pytest.mark.parametrize("path", ["rediscovery", "update_config"])
@pytest.mark.parametrize(
    ("state", "old", "new"),
    [
        pytest.param("warm", {}, {"device_class": "temperature"}, id="numeric"),
        pytest.param(5, {}, {"device_class": "timestamp"}, id="timestamp"),
        pytest.param(
            "a",
            {"device_class": "enum", "options": ["a"]},
            {"device_class": "enum", "options": ["b"]},
            id="options",
        ),
    ],
)
async def test_sensor_reading_that_does_not_fit_is_unknown(  # noqa: PLR0917
    hass: HomeAssistant,
    client: MockHAClientWebSocket,
    path: str,
    state: Any,
    old: dict[str, Any],
    new: dict[str, Any],
) -> None:
    """The settings are applied, and a later reading is shown."""
    node = Node(hass, client, "sensor", {"state": state})
    await node.discover(old)
    # A value sent with the new settings would be rejected, not dropped
    node.values = {}

    reply = await _change(node, path, new)

    assert reply["success"], reply
    shown = hass.states.get("sensor.nodered_n1")
    assert shown.state == "unknown"
    assert shown.attributes["device_class"] == new["device_class"]


@pytest.mark.parametrize("path", ["rediscovery", "update_config"])
async def test_sensor_settings_ha_rejects_without_a_reading_change_nothing(
    hass: HomeAssistant, client: MockHAClientWebSocket, path: str
) -> None:
    """A unit on a non-numeric device class can't be written at all."""
    node = Node(hass, client, "sensor", {"state": 5})
    await node.discover({"unit_of_measurement": "x"})

    reply = await _change(
        node, path, {"unit_of_measurement": "x", "device_class": "timestamp"}
    )

    _rejected(reply, "unit of measurement")
    shown = hass.states.get("sensor.nodered_n1")
    assert shown.state == "5"
    assert "device_class" not in shown.attributes


async def test_select_with_no_usable_value_sends_only_value_change(
    hass: HomeAssistant, client: MockHAClientWebSocket
) -> None:
    """Neither Node-RED's value nor the old one is sent back first."""
    node = Node(hass, client, "select", {"state": "a", "version": 0})
    await node.discover({"options": ["a"]})

    node.values = {"state": "b", "version": 5}
    reply = await _change(node, "rediscovery", {"options": ["c"]})

    assert reply["success"], reply
    assert node.events == [
        {"type": "value_change", "version": 7, "value": "c", "values": {"state": "c"}}
    ]


@pytest.mark.parametrize(
    "values",
    [
        pytest.param({"state": 5}, id="with_state"),
        pytest.param({"state": "not-a-date"}, id="with_bad_state"),
        pytest.param({}, id="without_state"),
    ],
)
async def test_sensor_settings_ha_cannot_write_create_nothing(
    hass: HomeAssistant, client: MockHAClientWebSocket, values: dict[str, Any]
) -> None:
    """The settings are at fault, so Node-RED keeps its value."""
    node = Node(hass, client, "sensor", values)
    settings = {"unit_of_measurement": "x", "device_class": "timestamp"}

    reply = await node.send(node.discovery(settings))

    _rejected(reply, "unit of measurement")
    assert not hass.states.async_all("sensor")
    node.values = {}
    await node.discover({"unit_of_measurement": "x"})
    assert len(hass.states.async_all("sensor")) == 1


async def test_failed_device_info_leaves_the_entity(
    hass: HomeAssistant,
    client: MockHAClientWebSocket,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Settings and value aren't half applied when the device can't be."""
    node = Node(hass, client, "number", {"state": 8, "version": 0})
    await node.send(node.discovery({"name": "Old"}) | {"device_info": DEVICE})
    before = _snapshot(hass, "number")

    node.values = {"state": 9, "version": 5}
    node.events.clear()
    with patch.object(
        NodeRedEntity, "update_discovery_device_info", side_effect=RuntimeError
    ):
        reply = await node.send(
            node.discovery({"name": "Changed", "max_value": 5})
            | {"device_info": DEVICE}
        )
    # Writes the state, which would show anything left assigned
    await node.update_config({})

    assert reply["success"], reply
    assert "Error updating number." in caplog.text
    assert not node.events
    assert _snapshot(hass, "number") == before


@pytest.mark.parametrize(
    ("component", "base", "bad"),
    [
        pytest.param(
            "number", {}, {"min_value": 10, "max_value": 5}, id="number_limits"
        ),
    ],
)
async def test_rejected_rediscovery_stays_unavailable(
    hass: HomeAssistant,
    client: MockHAClientWebSocket,
    component: str,
    base: dict[str, Any],
    bad: dict[str, Any],
) -> None:
    """An available from Node-RED doesn't bring back a node that isn't in effect."""
    node = Node(hass, client, component, {})
    await node.discover(base)
    assert not (await node.send(node.discovery(bad)))["success"]

    reply = await node.send({"type": "nodered/entity", "available": True})

    assert reply["success"], reply
    assert hass.states.get(f"{component}.nodered_n1").state == "unavailable"
