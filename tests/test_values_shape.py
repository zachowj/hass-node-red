"""Websocket tests for state and attributes sent in ``values``."""

from typing import Any

import pytest
from pytest_homeassistant.typing import MockHAClientWebSocket

from homeassistant.core import HomeAssistant, State

NODE = {"server_id": "s1", "node_id": "n1"}


async def _send(
    hass: HomeAssistant, client: MockHAClientWebSocket, message: dict[str, Any]
) -> dict[str, Any]:
    """Send a command and return its reply, skipping events."""
    await client.send_json_auto_id(message)
    while (resp := await client.receive_json())["type"] != "result":
        pass
    await hass.async_block_till_done()
    return resp


def _shaped(shape: str, sent: dict[str, Any]) -> dict[str, Any]:
    """Put a state and attributes at the root or in values."""
    return sent if shape == "root" else {"values": sent}


def _discovery(component: str, config: dict[str, Any] | None = None) -> dict[str, Any]:
    return NODE | {
        "type": "nodered/discovery",
        "component": component,
        "config": {"name": "Shaped", **(config or {})},
    }


ENTITY = NODE | {"type": "nodered/entity"}


def _state(hass: HomeAssistant, component: str) -> State:
    state = hass.states.get(f"{component}.shaped")
    assert state is not None
    return state


# component, config, then (sent, shown) for discovery and for a later update
PLATFORMS = [
    pytest.param("binary_sensor", {}, (True, "on"), (False, "off"), id="binary_sensor"),
    pytest.param("number", {}, (5, "5"), (7, "7"), id="number"),
    pytest.param(
        "select", {"options": ["a", "b"]}, ("a", "a"), ("b", "b"), id="select"
    ),
    pytest.param("sensor", {}, ("a", "a"), (23, "23"), id="sensor"),
    pytest.param("switch", {}, (True, "on"), (False, "off"), id="switch"),
    pytest.param("text", {}, ("hi", "hi"), ("bye", "bye"), id="text"),
    pytest.param(
        "time", {}, ("12:34:00", "12:34:00"), ("01:02:00", "01:02:00"), id="time"
    ),
]


@pytest.mark.parametrize("shape", ["root", "values"])
@pytest.mark.parametrize(("component", "config", "first", "second"), PLATFORMS)
async def test_both_shapes_set_state_and_attributes(
    hass: HomeAssistant,
    client: MockHAClientWebSocket,
    *,
    shape: str,
    component: str,
    config: dict[str, Any],
    first: tuple[Any, str],
    second: tuple[Any, str],
) -> None:
    """Discovery and updates read either shape."""
    assert (
        await _send(
            hass,
            client,
            _discovery(component, config)
            | _shaped(shape, {"state": first[0], "attributes": {"room": "hall"}}),
        )
    )["success"]

    assert _state(hass, component).state == first[1]
    assert _state(hass, component).attributes["room"] == "hall"

    assert (
        await _send(
            hass,
            client,
            ENTITY
            | _shaped(shape, {"state": second[0], "attributes": {"room": "office"}}),
        )
    )["success"]

    assert _state(hass, component).state == second[1]
    assert _state(hass, component).attributes["room"] == "office"


@pytest.mark.parametrize("shape", ["root", "values"])
async def test_both_shapes_set_a_buttons_attributes(
    hass: HomeAssistant, client: MockHAClientWebSocket, shape: str
) -> None:
    """A button reads no state, only attributes."""
    attributes = {"attributes": {"room": "hall"}}
    reply = await _send(hass, client, _discovery("button") | _shaped(shape, attributes))
    assert reply["success"]
    assert _state(hass, "button").attributes["room"] == "hall"

    attributes = {"attributes": {"room": "office"}}
    assert (await _send(hass, client, ENTITY | _shaped(shape, attributes)))["success"]
    assert _state(hass, "button").attributes["room"] == "office"


@pytest.mark.parametrize(
    ("sent", "state", "room"),
    [
        pytest.param({}, "a", "hall", id="empty"),
        pytest.param({"attributes": {}}, "a", None, id="attributes_replaced"),
        pytest.param({"state": None}, "unknown", "hall", id="null_state"),
    ],
)
async def test_omitted_key_in_values_is_unchanged(
    hass: HomeAssistant,
    client: MockHAClientWebSocket,
    *,
    sent: dict[str, Any],
    state: str,
    room: str | None,
) -> None:
    """An omitted key is unchanged and null is unknown."""
    # Without this the connection gets legacy handling of omitted attributes
    await _send(hass, client, {"type": "nodered/version", "contrib_version": "1.0.0"})
    first = {"state": "a", "attributes": {"room": "hall"}}
    await _send(hass, client, _discovery("sensor") | {"values": first})

    assert (await _send(hass, client, ENTITY | {"values": sent}))["success"]

    assert _state(hass, "sensor").state == state
    assert _state(hass, "sensor").attributes.get("room") == room


@pytest.mark.parametrize(
    "message",
    [
        pytest.param(_discovery("sensor"), id="discovery"),
        pytest.param(ENTITY, id="entity"),
    ],
)
@pytest.mark.parametrize(
    "sent",
    [
        pytest.param({"values": {}, "state": "b"}, id="root_state"),
        pytest.param({"values": {}, "attributes": {}}, id="root_attributes"),
        pytest.param({"values": {"available": False}}, id="available"),
        pytest.param({"values": {"version": 1}}, id="version"),
        pytest.param({"values": {"extra": 1}}, id="unknown_key"),
        pytest.param({"values": {"state": ["b"]}}, id="state_type"),
        pytest.param({"values": {"attributes": "b"}}, id="attributes_type"),
        pytest.param({"values": None}, id="not_an_object"),
    ],
)
async def test_bad_values_are_rejected(
    hass: HomeAssistant,
    client: MockHAClientWebSocket,
    *,
    message: dict[str, Any],
    sent: dict[str, Any],
) -> None:
    """A rejected message changes nothing."""
    await _send(hass, client, _discovery("sensor") | {"values": {"state": "a"}})

    reply = await _send(hass, client, message | sent)

    assert reply["error"]["code"] == "invalid_format"
    assert _state(hass, "sensor").state == "a"


@pytest.mark.parametrize(
    ("component", "good", "bad"),
    [
        pytest.param("number", 5, "not a number", id="number"),
        pytest.param("number", 5, None, id="number_null"),
        pytest.param("time", "12:34:00", "noon", id="time"),
    ],
)
async def test_platform_rejects_a_state_alike_in_both_shapes(
    hass: HomeAssistant,
    client: MockHAClientWebSocket,
    *,
    component: str,
    good: Any,
    bad: Any,
) -> None:
    """A platform's own checks give the same error code for either shape."""
    await _send(hass, client, _discovery(component) | {"values": {"state": good}})
    shown = _state(hass, component).state

    replies = [
        await _send(hass, client, ENTITY | _shaped(shape, {"state": bad}))
        for shape in ("root", "values")
    ]

    assert [reply["error"]["code"] for reply in replies] == ["invalid_format"] * 2
    assert _state(hass, component).state == shown


@pytest.mark.parametrize("shape", ["root", "values"])
async def test_legacy_availability_reads_either_shape(
    hass: HomeAssistant, client: MockHAClientWebSocket, shape: str
) -> None:
    """From a contrib that never announced, a state means available."""
    first = {"state": "a", "attributes": {"room": "hall"}}
    await _send(hass, client, _discovery("sensor") | _shaped(shape, first))
    await _send(hass, client, ENTITY | {"available": False})

    await _send(hass, client, ENTITY | _shaped(shape, {"state": "b"}))

    assert _state(hass, "sensor").state == "b"
    assert "room" not in _state(hass, "sensor").attributes


@pytest.mark.parametrize("shape", ["root", "values"])
async def test_echo_is_skipped_in_either_shape(
    hass: HomeAssistant, client: MockHAClientWebSocket, shape: str
) -> None:
    """An older contrib's echo of an older value doesn't step the value back."""
    await _send(hass, client, _discovery("number") | _shaped(shape, {"state": 5}))
    for value in (1, 2):
        await hass.services.async_call(
            "number",
            "set_value",
            {"entity_id": "number.shaped", "value": value},
            blocking=True,
        )

    assert (await _send(hass, client, ENTITY | _shaped(shape, {"state": 1})))["success"]

    assert _state(hass, "number").state == "2.0"


@pytest.mark.parametrize("shape", ["root", "values"])
@pytest.mark.parametrize(
    ("version", "shown"),
    [pytest.param(1, "5", id="older"), pytest.param(3, "9", id="newer")],
)
async def test_rediscovery_compares_the_version_in_either_shape(
    hass: HomeAssistant,
    client: MockHAClientWebSocket,
    *,
    shape: str,
    version: int,
    shown: str,
) -> None:
    """The version stays at the root and applies to the state in values."""
    discovery = _discovery("number")
    await _send(hass, client, discovery | {"version": 1} | _shaped(shape, {"state": 5}))
    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": "number.shaped", "value": 5},
        blocking=True,
    )
    again = {"version": version} | _shaped(shape, {"state": 9})

    assert (await _send(hass, client, discovery | again))["success"]

    assert float(_state(hass, "number").state) == float(shown)
