"""Tests that entities on a device keep their names.

The expected names are what Home Assistant gives the same entities without
`has_entity_name`.
"""

from collections.abc import Awaitable, Callable
from typing import Any

import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.typing import WebSocketGenerator

from custom_components.nodered.const import DOMAIN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er

DEVICE_ID = "device1"
UNIQUE_ID = "nodered-s1-n1"

type Send = Callable[..., Awaitable[None]]


@pytest.fixture(name="send")
async def send_fixture(
    hass: HomeAssistant,
    hass_ws_client: WebSocketGenerator,
    config_entry: MockConfigEntry,
) -> Send:
    """Return a function that sends a command for the node and checks it worked."""
    client = await hass_ws_client(hass)

    async def send(command: str, **fields: Any) -> None:
        await client.send_json_auto_id(
            {"type": f"nodered/{command}", "node_id": "n1", **fields}
        )
        assert (await client.receive_json())["success"]
        await hass.async_block_till_done()

    return send


async def discover(
    send: Send, name: str | None, device_name: str | None = "Kitchen"
) -> None:
    """Discover a sensor, on a device unless device_name is None."""
    fields: dict[str, Any] = {}
    if device_name is not None:
        fields["device_info"] = {"id": DEVICE_ID, "name": device_name}
    await send(
        "discovery",
        server_id="s1",
        component="sensor",
        state="1",
        config={} if name is None else {"name": name},
        **fields,
    )


def names(hass: HomeAssistant) -> tuple[str, str | None]:
    """Return the sensor's entity ID and friendly name."""
    entity_id = er.async_get(hass).async_get_entity_id("sensor", DOMAIN, UNIQUE_ID)
    assert entity_id is not None
    state = hass.states.get(entity_id)
    assert state is not None
    return entity_id, state.attributes.get("friendly_name")


def get_device(hass: HomeAssistant, config_entry: MockConfigEntry) -> dr.DeviceEntry:
    """Return the sensor's device."""
    (device,) = dr.async_entries_for_config_entry(
        dr.async_get(hass), config_entry.entry_id
    )
    assert isinstance(device, dr.DeviceEntry)
    return device


@pytest.mark.parametrize(
    ("name", "entity_id", "friendly_name"),
    [
        ("Temp", "sensor.kitchen_temp", "Kitchen Temp"),
        ("Kitchen Temp", "sensor.kitchen_temp", "Kitchen Temp"),
        ("kitchen temp", "sensor.kitchen_temp", "Kitchen Temp"),
        ("kitchen tempC", "sensor.kitchen_tempc", "Kitchen tempC"),
        ("Kitchen - Temp", "sensor.kitchen_temp", "Kitchen Temp"),
        ("Kitchen: Temp", "sensor.kitchen_temp", "Kitchen Temp"),
        ("Kitchen", "sensor.kitchen", "Kitchen"),
        ("Kitchenette", "sensor.kitchen_kitchenette", "Kitchen Kitchenette"),
        ("My Kitchen", "sensor.kitchen_my_kitchen", "Kitchen My Kitchen"),
        (None, "sensor.kitchen_nodered_n1", "Kitchen nodered n1"),
    ],
)
async def test_name_on_device(
    hass: HomeAssistant,
    send: Send,
    name: str | None,
    entity_id: str,
    friendly_name: str,
) -> None:
    """The device name is added once, whether or not the name starts with it."""
    await discover(send, name)
    assert names(hass) == (entity_id, friendly_name)


async def test_name_without_device(hass: HomeAssistant, send: Send) -> None:
    """The name is used as it is without a device."""
    await discover(send, "Kitchen Temp", None)
    assert names(hass) == ("sensor.kitchen_temp", "Kitchen Temp")


async def test_name_follows_updates(
    hass: HomeAssistant, config_entry: MockConfigEntry, send: Send
) -> None:
    """The name follows config updates, and the device changing or going away."""
    await discover(send, "Kitchen Temp")

    await send(
        "entity/update_config", server_id="s1", config={"name": "Kitchen Humidity"}
    )
    assert names(hass)[1] == "Kitchen Humidity"

    # Reload, as Home Assistant can keep showing the old name until then
    await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done()
    await discover(send, "Kitchen Humidity", "Pantry")
    assert names(hass)[1] == "Pantry Kitchen Humidity"

    await discover(send, "Pantry Temp", "Pantry")
    assert names(hass)[1] == "Pantry Temp"

    await discover(send, "Pantry Temp", None)
    assert names(hass)[1] == "Pantry Temp"

    await discover(send, "Pantry Temp", "Pantry")
    assert names(hass)[1] == "Pantry Temp"

    await send("device/remove", node_id=DEVICE_ID)
    assert names(hass)[1] == "Pantry Temp"


async def test_name_when_user_renames_device(
    hass: HomeAssistant, config_entry: MockConfigEntry, send: Send
) -> None:
    """The user's device name replaces Node-RED's, also after a reload."""
    await discover(send, "Kitchen Temp")
    dr.async_get(hass).async_update_device(
        get_device(hass, config_entry).id, name_by_user="Cucina"
    )
    await hass.async_block_till_done()
    assert names(hass) == ("sensor.kitchen_temp", "Cucina Temp")

    await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done()
    await discover(send, "Kitchen Temp")
    assert names(hass) == ("sensor.kitchen_temp", "Cucina Temp")


async def test_new_entity_on_device_renamed_by_user(
    hass: HomeAssistant, config_entry: MockConfigEntry, send: Send
) -> None:
    """A new entity's name can start with the user's name for the device."""
    device_registry = dr.async_get(hass)
    device = device_registry.async_get_or_create(
        config_entry_id=config_entry.entry_id,
        identifiers={(DOMAIN, DEVICE_ID)},
        name="Kitchen",
    )
    device_registry.async_update_device(device.id, name_by_user="Cucina")

    await discover(send, "Cucina Temp")
    assert names(hass) == ("sensor.cucina_temp", "Cucina Temp")


def register_without_has_entity_name(
    hass: HomeAssistant, config_entry: MockConfigEntry, original_name: str
) -> er.RegistryEntry:
    """Register the sensor as a companion that didn't set has_entity_name did."""
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=config_entry.entry_id,
        identifiers={(DOMAIN, DEVICE_ID)},
        name="Kitchen",
    )
    return er.async_get(hass).async_get_or_create(
        "sensor",
        DOMAIN,
        UNIQUE_ID,
        config_entry=config_entry,
        device_id=device.id,
        original_name=original_name,
        suggested_object_id="old_id",
    )


@pytest.mark.parametrize(
    ("name", "friendly_name"),
    [("Temp", "Kitchen Temp"), ("Kitchen Temp", "Kitchen Temp")],
)
async def test_registered_entity_keeps_its_names(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    send: Send,
    name: str,
    friendly_name: str,
) -> None:
    """Setting has_entity_name changes neither the entity ID nor the name."""
    register_without_has_entity_name(hass, config_entry, name)

    await discover(send, name)

    assert names(hass) == ("sensor.old_id", friendly_name)
    entry = er.async_get(hass).async_get("sensor.old_id")
    assert entry is not None
    assert entry.has_entity_name


@pytest.mark.skipif(
    not hasattr(er.RegistryEntry, "compat_name"),
    reason="Home Assistant before 2026.11 has no compat_name",
)
async def test_registered_entity_keeps_users_name(
    hass: HomeAssistant, config_entry: MockConfigEntry, send: Send
) -> None:
    """A name from the user that Home Assistant kept isn't lost.

    It stays until something else clears it, such as the user renaming the
    entity, and has_entity_name is set the next time the entity is added.
    """
    registry = er.async_get(hass)
    entry = register_without_has_entity_name(hass, config_entry, "Temp")
    # As the registry's migration leaves it
    registry._async_update_entity(
        entry.entity_id, name="Thermometer", compat_name="Thermometer"
    )

    await discover(send, "Temp")
    assert names(hass) == ("sensor.old_id", "Thermometer")

    registry.async_update_entity(entry.entity_id, name="Probe")
    await hass.async_block_till_done()
    assert names(hass) == ("sensor.old_id", "Kitchen Probe")

    await hass.config_entries.async_reload(config_entry.entry_id)
    await hass.async_block_till_done()
    await discover(send, "Temp")
    assert names(hass) == ("sensor.old_id", "Kitchen Probe")
    updated = registry.async_get(entry.entity_id)
    assert updated is not None
    assert updated.has_entity_name
