"""Tests for discovery logic."""

from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from pytest_homeassistant.common import (
    MockConfigEntry,
    mock_restore_cache_with_extra_data,
)
from pytest_homeassistant.typing import MockHAClientWebSocket, WebSocketGenerator
import voluptuous as vol

from custom_components.nodered.const import (
    CONF_COMPONENT,
    CONF_NODE_ID,
    CONF_REMOVE,
    CONF_SENSOR,
    CONF_SERVER_ID,
    DOMAIN,
)
from custom_components.nodered.data import NodeRedData
from custom_components.nodered.discovery import (
    async_discover,
    async_get_entity,
    async_register_entity,
    async_register_platform,
)
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant, State
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr, entity_registry as er
from tests.helpers import FakeConnection, add_entry_with_data

SENSOR_MSG = {CONF_COMPONENT: CONF_SENSOR, CONF_SERVER_ID: "srv", CONF_NODE_ID: "node"}
SENSOR_HASH = "nodered-srv-node"
ENTITY_LOGGER = "custom_components.nodered.entity"


def _fake_entity() -> MagicMock:
    entity = MagicMock(server_id="srv", node_id="node")
    entity.entity_id = "sensor.fake"
    return entity


async def test_discover_new_calls_platform(hass: HomeAssistant) -> None:
    """A new node's discovery creates the entity through its platform."""
    entry = add_entry_with_data(hass)
    created: list[tuple[dict[str, Any], Any]] = []
    async_register_platform(
        entry, CONF_SENSOR, lambda msg, conn: created.append((msg, conn))
    )
    connection = object()

    async_discover(hass, SENSOR_MSG, connection)  # type: ignore[arg-type]

    assert created == [(SENSOR_MSG, connection)]
    assert SENSOR_HASH in entry.runtime_data.already_discovered


async def test_discover_existing_updates_entity(hass: HomeAssistant) -> None:
    """A discovered node's discovery updates its entity, including removal."""
    entry = add_entry_with_data(hass)
    entry.runtime_data.already_discovered.add(SENSOR_HASH)
    entity = _fake_entity()
    async_register_entity(hass, entity)
    connection = object()

    async_discover(hass, SENSOR_MSG, connection)  # type: ignore[arg-type]
    remove_msg = {**SENSOR_MSG, CONF_REMOVE: True}
    async_discover(hass, remove_msg, connection)  # type: ignore[arg-type]

    assert entity.handle_discovery_update.call_args_list == [
        ((SENSOR_MSG, connection),),
        ((remove_msg, connection),),
    ]


@pytest.mark.usefixtures("config_entry")
async def test_discovery_rejects_an_unsupported_component(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """A component the integration doesn't have is answered with an error."""
    client = await hass_ws_client(hass)

    await client.send_json_auto_id(
        {
            "type": "nodered/discovery",
            "component": "light",
            "server_id": "s1",
            "node_id": "n1",
        }
    )
    reply = await client.receive_json()

    assert not reply["success"]
    assert reply["error"] == {
        "code": "unsupported_component",
        "message": "Component light is not supported",
        "translation_domain": DOMAIN,
        "translation_key": "unsupported_component",
        "translation_placeholders": {"component": "light"},
    }


@pytest.mark.usefixtures("config_entry")
async def test_discovery_removes_an_unsupported_component(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Removing a component the integration doesn't have succeeds."""
    client = await hass_ws_client(hass)

    await client.send_json_auto_id(
        {
            "type": "nodered/discovery",
            "component": "light",
            "server_id": "s1",
            "node_id": "n1",
            "remove": True,
        }
    )

    assert (await client.receive_json())["success"]


async def test_discover_raises_when_not_loaded(hass: HomeAssistant) -> None:
    """Discovery raises while the integration is not loaded."""
    with pytest.raises(HomeAssistantError) as exc_info:
        async_discover(hass, SENSOR_MSG, object())  # type: ignore[arg-type]

    assert exc_info.value.translation_key == "integration_not_loaded"


async def test_discover_raises_for_unloaded_platform(hass: HomeAssistant) -> None:
    """Discovery for an unloaded platform raises and creates nothing."""
    entry = add_entry_with_data(hass)
    platform = MagicMock()
    unregister = async_register_platform(entry, CONF_SENSOR, platform)

    unregister()
    with pytest.raises(HomeAssistantError) as exc_info:
        async_discover(hass, SENSOR_MSG, object())  # type: ignore[arg-type]

    assert exc_info.value.translation_key == "platform_not_loaded"
    platform.assert_not_called()
    assert SENSOR_HASH not in entry.runtime_data.already_discovered


@pytest.mark.parametrize(
    ("loaded", "expected"),
    [
        (
            False,
            {
                "message": "Node-RED integration is not loaded",
                "translation_key": "integration_not_loaded",
                "translation_placeholders": None,
            },
        ),
        (
            True,
            {
                "message": "Node-RED sensor platform is not loaded",
                "translation_key": "platform_not_loaded",
                "translation_placeholders": {"platform": "sensor"},
            },
        ),
    ],
)
async def test_discover_not_loaded_reply(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    loaded: bool,
    expected: dict[str, Any],
) -> None:
    """Node-RED gets the English message and the translation key."""
    entry = MockConfigEntry(domain=DOMAIN)
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    client = await hass_ws_client(hass)
    # The websocket commands stay registered after unloading
    assert await hass.config_entries.async_unload(entry.entry_id)
    if loaded:
        entry.runtime_data = NodeRedData()
        entry.mock_state(hass, ConfigEntryState.LOADED)

    await client.send_json_auto_id({"type": "nodered/discovery", **SENSOR_MSG})
    resp = await client.receive_json()

    assert resp["error"] == {
        "code": "home_assistant_error",
        "translation_domain": DOMAIN,
        **expected,
    }


async def test_discover_during_unload_is_refused(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A node discovered while platforms unload can be created after a reload.

    An entity added to an unloaded platform is never removed, and blocks its
    unique ID in every later load.
    """
    entry = await _setup_entry(hass)
    client = await hass_ws_client(hass)
    discovery = {
        "type": "nodered/discovery",
        "component": "switch",
        "server_id": "srv",
        "node_id": "node",
        "state": True,
        "config": {"name": "Late"},
    }
    replies: list[dict[str, Any]] = []
    unload_platform = hass.config_entries.async_forward_entry_unload

    async def unload_then_discover(entry: ConfigEntry, platform: str) -> bool:
        result = await unload_platform(entry, platform)
        if platform == "switch":
            await client.send_json_auto_id(discovery)
            replies.append(await client.receive_json())
        return result

    with patch.object(
        hass.config_entries, "async_forward_entry_unload", unload_then_discover
    ):
        assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()

    await client.send_json_auto_id(discovery)
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()

    assert "does not generate unique IDs" not in caplog.text
    state = hass.states.get("switch.late")
    assert state is not None
    assert state.state == "on"
    assert [reply["error"]["translation_key"] for reply in replies] == [
        "integration_not_loaded"
    ]


async def test_discover_platform_error_is_raised(hass: HomeAssistant) -> None:
    """An error creating the entity is raised and the node isn't marked discovered."""
    entry = add_entry_with_data(hass)
    async_register_platform(
        entry, CONF_SENSOR, MagicMock(side_effect=vol.Invalid("bad state"))
    )

    with pytest.raises(vol.Invalid, match="bad state"):
        async_discover(hass, SENSOR_MSG, object())  # type: ignore[arg-type]

    assert SENSOR_HASH not in entry.runtime_data.already_discovered


async def test_rediscovery_and_config_update_reach_entity(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Rediscovery and config updates over the websocket update the entity."""
    config_entry = MockConfigEntry(domain=DOMAIN, data={})
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    client = await hass_ws_client(hass)
    discovery = {
        "type": "nodered/discovery",
        "component": "sensor",
        "server_id": "s1",
        "node_id": "n1",
        "state": "on",
        "config": {"name": "First"},
    }

    await client.send_json({"id": 1, **discovery})
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()
    state = hass.states.get("sensor.first")
    assert state is not None

    await client.send_json({"id": 2, **discovery, "config": {"name": "Second"}})
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()
    state = hass.states.get("sensor.first")
    assert state is not None
    assert state.attributes["friendly_name"] == "Second"

    await client.send_json(
        {
            "id": 3,
            "type": "nodered/entity/update_config",
            "server_id": "s1",
            "node_id": "n1",
            "config": {"name": "Third"},
        }
    )
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()
    state = hass.states.get("sensor.first")
    assert state is not None
    assert state.attributes["friendly_name"] == "Third"


@pytest.mark.parametrize(
    "missing_id_info",
    [
        {"name": "No ID"},
        {},
        {"id": ""},
    ],
)
async def test_rediscovery_without_device_id_detaches_the_device(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    missing_id_info: dict[str, Any],
) -> None:
    """A device_info without an ID means no device, as when the entity is created."""
    await _setup_entry(hass)
    client = await hass_ws_client(hass)
    discovery = {"type": "nodered/discovery", **SENSOR_MSG, "state": 1}

    for device_info, name, expected_name, has_device in (
        (missing_id_info, "First", "First", False),
        ({"id": "dev", "name": "Device"}, "Second", "Device Second", True),
        (missing_id_info, "Third", "Third", False),
    ):
        await client.send_json_auto_id(
            {**discovery, "device_info": device_info, "config": {"name": name}}
        )
        assert (await client.receive_json())["success"]
        await hass.async_block_till_done()

        state = hass.states.get("sensor.first")
        assert state is not None
        assert state.attributes["friendly_name"] == expected_name
        entity = er.async_get(hass).async_get("sensor.first")
        assert entity is not None
        assert (entity.device_id is not None) is has_device


async def test_discovery_with_invalid_state_is_rejected(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """A discovery state HA would reject is returned as an error, then retried."""
    config_entry = MockConfigEntry(domain=DOMAIN, data={})
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    client = await hass_ws_client(hass)
    discovery = {
        "type": "nodered/discovery",
        "component": "sensor",
        "server_id": "s1",
        "node_id": "n1",
        "config": {"name": "Temp", "unit_of_measurement": "°C"},
    }

    await client.send_json({"id": 1, **discovery, "state": "not a number"})
    resp = await client.receive_json()
    await hass.async_block_till_done()

    assert not resp["success"]
    assert resp["error"]["code"] == "invalid_format"
    assert "non-numeric value" in resp["error"]["message"]
    assert hass.states.get("sensor.temp") is None

    await client.send_json({"id": 2, **discovery, "state": 21.5})
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()

    state = hass.states.get("sensor.temp")
    assert state is not None
    assert state.state == "21.5"


ADD_WITHOUT_WAITING_CASES = [
    pytest.param("binary_sensor", {"state": True}, id="binary_sensor"),
    pytest.param("button", {}, id="button"),
    pytest.param("number", {"state": 5}, id="number"),
    pytest.param(
        "select", {"state": "a", "config": {"options": ["a", "b"]}}, id="select"
    ),
    pytest.param("sensor", {"state": 21.5}, id="sensor"),
    pytest.param("switch", {"state": True}, id="switch"),
    pytest.param("text", {"state": "hi"}, id="text"),
    pytest.param("time", {"state": "12:34:00"}, id="time"),
]


async def _setup_entry(hass: HomeAssistant) -> MockConfigEntry:
    config_entry = MockConfigEntry(domain=DOMAIN, data={})
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    return config_entry


@pytest.mark.parametrize(("component", "fields"), ADD_WITHOUT_WAITING_CASES)
async def test_entity_is_added_without_waiting(
    hass: HomeAssistant, component: str, fields: dict[str, Any]
) -> None:
    """Discovery adds the entity before returning, without awaiting anything.

    Updates sent straight after discovery rely on this: if adding the entity
    ever waits (on I/O, for example), they would find no entity and be dropped.
    A registered entity with restore data runs every await in the add path.
    """
    entity_id = f"{component}.sync"
    mock_restore_cache_with_extra_data(hass, [(State(entity_id, "restored"), {})])
    config_entry = await _setup_entry(hass)
    er.async_get(hass).async_get_or_create(
        component,
        DOMAIN,
        "nodered-s1-n1",
        suggested_object_id="sync",
        config_entry=config_entry,
    )

    async_discover(
        hass,
        {
            "id": 1,
            CONF_COMPONENT: component,
            CONF_SERVER_ID: "s1",
            CONF_NODE_ID: "n1",
            **fields,
            "config": {"name": "Sync", **fields.get("config", {})},
        },
        FakeConnection(),
    )

    assert async_get_entity(hass, "s1", "n1") is not None
    assert hass.states.get(entity_id) is not None


async def test_node_is_forgotten_when_add_is_aborted(hass: HomeAssistant) -> None:
    """A node whose entity add is aborted is not left marked as discovered."""
    config_entry = await _setup_entry(hass)
    er.async_get(hass).async_get_or_create(
        "sensor",
        DOMAIN,
        "nodered-s1-n1",
        config_entry=config_entry,
        disabled_by=er.RegistryEntryDisabler.USER,
    )

    # Adding starts eagerly, so the add aborts before async_discover returns
    async_discover(
        hass,
        {
            CONF_COMPONENT: "sensor",
            CONF_SERVER_ID: "s1",
            CONF_NODE_ID: "n1",
            "state": 1,
            "config": {"name": "Disabled"},
        },
        FakeConnection(),
    )

    assert async_get_entity(hass, "s1", "n1") is None
    assert "nodered-s1-n1" not in config_entry.runtime_data.already_discovered


def _switch_discovery(msg_id: int, config: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": msg_id,
        "type": "nodered/discovery",
        "component": "switch",
        "server_id": "s1",
        "node_id": "n1",
        "state": True,
        "config": {"name": "Friendly", **config},
    }


def _entity_id_warnings(
    caplog: pytest.LogCaptureFixture,
) -> list[tuple[str, str]]:
    """Return (got, requested) for each entity_id collision warning."""
    return [
        (record.args[1], record.args[2])  # type: ignore[index]
        for record in caplog.records
        if record.name == ENTITY_LOGGER and record.levelname == "WARNING"
    ]


async def _discover_switch(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    config: dict[str, Any],
) -> MockHAClientWebSocket:
    """Discover switch s1/n1 with the config and return the client (next id 2)."""
    await _setup_entry(hass)
    client = await hass_ws_client(hass)
    await client.send_json(_switch_discovery(1, config))
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()
    return client


@pytest.mark.parametrize(
    ("config", "entity_id"),
    [
        pytest.param({"object_id": "foo"}, "switch.foo", id="object_id"),
        pytest.param({"object_id": "Foo Bar"}, "switch.foo_bar", id="slugified"),
        pytest.param({}, "switch.friendly", id="missing"),
        pytest.param({"object_id": ""}, "switch.friendly", id="empty"),
        pytest.param({"object_id": "  "}, "switch.friendly", id="blank"),
    ],
)
async def test_object_id_suggests_entity_id(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    config: dict[str, Any],
    entity_id: str,
) -> None:
    """A new entity uses the slugified object_id, else the name, as entity_id."""
    await _discover_switch(hass, hass_ws_client, config)

    assert hass.states.get(entity_id) is not None
    assert (
        er.async_get(hass).async_get_entity_id("switch", DOMAIN, "nodered-s1-n1")
        == entity_id
    )


async def test_object_id_collision_with_state_is_suffixed_and_warns(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A taken entity_id gets HA's _2 suffix and a warning is logged."""
    hass.states.async_set("switch.foo", "on")

    await _discover_switch(hass, hass_ws_client, {"object_id": "foo"})

    assert hass.states.get("switch.foo_2") is not None
    assert _entity_id_warnings(caplog) == [("switch.foo_2", "switch.foo")]


async def test_object_id_collision_with_registry_is_suffixed_and_warns(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """An entity_id held only in the registry also gets the suffix and warning."""
    er.async_get(hass).async_get_or_create(
        "switch", "other", "other-id", suggested_object_id="foo"
    )

    await _discover_switch(hass, hass_ws_client, {"object_id": "foo"})

    assert hass.states.get("switch.foo_2") is not None
    assert _entity_id_warnings(caplog) == [("switch.foo_2", "switch.foo")]


async def test_object_id_ignored_for_registered_entity(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """An already registered entity keeps its entity_id, without a warning."""
    er.async_get(hass).async_get_or_create(
        "switch", DOMAIN, "nodered-s1-n1", suggested_object_id="legacy"
    )

    await _discover_switch(hass, hass_ws_client, {"object_id": "foo"})

    assert hass.states.get("switch.legacy") is not None
    assert hass.states.get("switch.foo") is None
    assert _entity_id_warnings(caplog) == []


async def test_object_id_ignored_on_runtime_updates(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """Rediscovery and update_config never change the entity_id."""
    client = await _discover_switch(hass, hass_ws_client, {"object_id": "foo"})

    await client.send_json(_switch_discovery(2, {"object_id": "bar"}))
    assert (await client.receive_json())["success"]
    await client.send_json(
        {
            "id": 3,
            "type": "nodered/entity/update_config",
            "server_id": "s1",
            "node_id": "n1",
            "config": {"object_id": "baz"},
        }
    )
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()

    assert hass.states.get("switch.foo") is not None
    assert hass.states.get("switch.bar") is None
    assert hass.states.get("switch.baz") is None


async def test_object_id_after_remove_does_not_warn_when_not_taken(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """HA restoring a removed entity's old entity_id is not a collision."""
    client = await _discover_switch(hass, hass_ws_client, {"object_id": "foo"})
    await client.send_json({**_switch_discovery(2, {}), "remove": True})
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()
    assert hass.states.get("switch.foo") is None

    await client.send_json(_switch_discovery(3, {"object_id": "bar"}))
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()

    assert _entity_id_warnings(caplog) == []


@pytest.mark.parametrize("registered", [True, False])
async def test_remove_before_discovery_creates_nothing(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator, registered: bool
) -> None:
    """A node deleted while Home Assistant was down loses its registry entry."""
    registry = er.async_get(hass)
    entry = MockConfigEntry(domain=DOMAIN)
    entry.add_to_hass(hass)
    if registered:
        registry.async_get_or_create(
            "switch", DOMAIN, "nodered-s1-n1", config_entry=entry
        )
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    client = await hass_ws_client(hass)

    await client.send_json({**_switch_discovery(1, {}), "remove": True})
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()

    assert hass.states.async_all("switch") == []
    assert registry.async_get_entity_id("switch", DOMAIN, "nodered-s1-n1") is None


@pytest.mark.parametrize(
    ("component", "defaults", "changes"),
    [
        pytest.param("sensor", {"icon": None}, {}, id="sensor"),
        pytest.param("button", {"icon": None}, {}, id="button"),
        pytest.param("switch", {"icon": None}, {}, id="switch"),
        pytest.param("text", {"icon": None}, {}, id="text"),
        pytest.param("time", {"icon": None}, {}, id="time"),
        pytest.param(
            "select",
            {"icon": None, "options": ["a"]},
            {},
            id="select",
        ),
        pytest.param(
            "number",
            {
                "icon": None,
                "min": 0,
                "max": 100,
                "step": 1,
                "mode": "auto",
                "unit_of_measurement": None,
            },
            {
                "min_value": -5,
                "max_value": 5,
                "step_value": 2,
                "mode": "box",
                "unit_of_measurement": "%",
            },
            id="number",
        ),
    ],
)
async def test_update_config_null_goes_back_to_default(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    component: str,
    defaults: dict[str, Any],
    changes: dict[str, Any],
) -> None:
    """A null setting in update_config goes back to its default."""
    config_entry = MockConfigEntry(domain=DOMAIN, data={})
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    client = await hass_ws_client(hass)
    node = {"server_id": "s1", "node_id": "n1"}
    config = {"options": ["a"]} if component == "select" else {}

    async def send(msg: dict[str, Any]) -> None:
        await client.send_json(msg | node)
        # Input entities also send events
        while (reply := await client.receive_json())["type"] != "result":
            pass
        assert reply["success"]
        await hass.async_block_till_done()

    await send(
        {
            "id": 1,
            "type": "nodered/discovery",
            "component": component,
            "config": config,
        }
    )
    entity_id = f"{component}.nodered_n1"
    changes = {
        "name": "New",
        "icon": "mdi:fan",
        "entity_picture": "/local/new.png",
        **changes,
    }

    async def update_config(msg_id: int, config: dict[str, Any]) -> dict[str, Any]:
        await send(
            {
                "id": msg_id,
                "type": "nodered/entity/update_config",
                "config": config,
            }
        )
        state = hass.states.get(entity_id)
        assert state is not None
        return dict(state.attributes)

    attributes = await update_config(2, changes)
    assert attributes["friendly_name"] == "New"
    assert attributes["icon"] == "mdi:fan"
    assert attributes["entity_picture"] == "/local/new.png"

    attributes = await update_config(3, dict.fromkeys(changes))
    assert attributes["friendly_name"] == "nodered n1"
    assert "entity_picture" not in attributes
    assert {key: attributes.get(key) for key in defaults} == defaults


async def test_update_config_empty_number_settings_are_ignored(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
) -> None:
    """An empty string in update_config leaves a number setting unchanged."""
    config_entry = MockConfigEntry(domain=DOMAIN, data={})
    config_entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    client = await hass_ws_client(hass)
    node = {"server_id": "s1", "node_id": "n1"}
    settings = {
        "min_value": -5,
        "max_value": 5,
        "step_value": 2,
        "mode": "box",
        "unit_of_measurement": "%",
    }

    async def send(msg: dict[str, Any]) -> None:
        await client.send_json(msg | node)
        # Input entities also send events
        while (reply := await client.receive_json())["type"] != "result":
            pass
        assert reply["success"]
        await hass.async_block_till_done()

    await send(
        {"id": 1, "type": "nodered/discovery", "component": "number", "config": {}}
    )
    await send({"id": 2, "type": "nodered/entity/update_config", "config": settings})
    await send(
        {
            "id": 3,
            "type": "nodered/entity/update_config",
            "config": dict.fromkeys(settings, ""),
        }
    )

    state = hass.states.get("number.nodered_n1")
    assert state is not None
    assert {
        key: state.attributes.get(key)
        for key in ("min", "max", "step", "mode", "unit_of_measurement")
    } == {"min": -5, "max": 5, "step": 2, "mode": "box", "unit_of_measurement": "%"}


async def _send_sensor_discovery(
    hass: HomeAssistant,
    client: MockHAClientWebSocket,
    node_id: str = "n1",
    **fields: Any,
) -> None:
    """Discover a sensor over the websocket, and check it worked."""
    await client.send_json_auto_id(
        {
            "type": "nodered/discovery",
            "component": "sensor",
            "server_id": "s1",
            "node_id": node_id,
            "state": "on",
            "config": {"name": "Temp"},
            **fields,
        }
    )
    assert (await client.receive_json())["success"]
    await hass.async_block_till_done()


def _sensor_device(hass: HomeAssistant) -> dr.DeviceEntry | None:
    """Return the device the sensor of node n1 is on, if any."""
    entity_registry = er.async_get(hass)
    entity_id = entity_registry.async_get_entity_id("sensor", DOMAIN, "nodered-s1-n1")
    assert entity_id is not None
    entry = entity_registry.async_get(entity_id)
    assert entry is not None
    if entry.device_id is None:
        return None
    return dr.async_get(hass).async_get(entry.device_id)


@pytest.mark.usefixtures("config_entry")
async def test_rediscovery_updates_the_device(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """A redeploy with a renamed or changed device updates it in place."""
    client = await hass_ws_client(hass)
    await _send_sensor_discovery(
        hass,
        client,
        device_info={
            "id": "d1",
            "name": "Kitchen",
            "manufacturer": "Acme",
            "model": "M1",
            "hw_version": "h1",
            "sw_version": "1.0",
        },
    )
    device = _sensor_device(hass)
    assert device is not None

    await _send_sensor_discovery(
        hass,
        client,
        device_info={"id": "d1", "name": "Pantry", "model": "M2", "sw_version": "2.0"},
    )

    updated = _sensor_device(hass)
    assert updated is not None
    assert updated.id == device.id
    # Fields Node-RED no longer sends are cleared
    assert (
        updated.name,
        updated.manufacturer,
        updated.model,
        updated.hw_version,
        updated.sw_version,
    ) == ("Pantry", None, "M2", None, "2.0")


@pytest.mark.usefixtures("config_entry")
async def test_rediscovery_moves_the_entity_to_another_device(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """A redeploy with another device's ID moves the entity to that device."""
    client = await hass_ws_client(hass)
    await _send_sensor_discovery(
        hass, client, device_info={"id": "d1", "name": "Kitchen"}
    )

    await _send_sensor_discovery(
        hass, client, device_info={"id": "d2", "name": "Pantry"}
    )

    device = _sensor_device(hass)
    assert device is not None
    assert device.identifiers == {(DOMAIN, "d2")}
    assert device.name == "Pantry"


@pytest.mark.usefixtures("config_entry")
async def test_rediscovery_without_device_info_takes_the_entity_off_its_device(
    hass: HomeAssistant, hass_ws_client: WebSocketGenerator
) -> None:
    """A redeploy without device info leaves the entity on no device."""
    client = await hass_ws_client(hass)
    await _send_sensor_discovery(
        hass, client, device_info={"id": "d1", "name": "Kitchen"}
    )
    assert _sensor_device(hass) is not None

    await _send_sensor_discovery(hass, client)

    assert _sensor_device(hass) is None


@pytest.mark.usefixtures("config_entry")
async def test_failed_rediscovery_does_not_stop_other_updates(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """An entity that fails to update is logged, and the next one still updates."""
    client = await hass_ws_client(hass)
    await _send_sensor_discovery(hass, client, "n1", config={"name": "One"})
    await _send_sensor_discovery(hass, client, "n2", config={"name": "Two"})
    failing = async_get_entity(hass, "s1", "n1")
    assert failing is not None

    with patch.object(
        failing, "handle_discovery_update", side_effect=RuntimeError("boom")
    ):
        await _send_sensor_discovery(hass, client, "n1", config={"name": "New one"})
        await _send_sensor_discovery(hass, client, "n2", config={"name": "New two"})

    assert "Error updating sensor.one" in caplog.text
    one = hass.states.get("sensor.one")
    two = hass.states.get("sensor.two")
    assert one is not None
    assert two is not None
    assert one.attributes["friendly_name"] == "One"
    assert two.attributes["friendly_name"] == "New two"
