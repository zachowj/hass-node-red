"""Websocket API for Node-RED."""

from collections.abc import Callable
import contextlib
import json
import logging
from typing import Any

from aiohttp.web import Request, Response
import voluptuous as vol

from homeassistant.components import device_automation
from homeassistant.components.device_automation import DeviceAutomationType
from homeassistant.components.device_automation.exceptions import (
    DeviceNotFound,
    InvalidDeviceAutomationConfig,
)
from homeassistant.components.device_automation.trigger import TRIGGER_SCHEMA
from homeassistant.components.webhook import (
    SUPPORTED_METHODS,
    async_register as webhook_async_register,
    async_unregister as webhook_async_unregister,
)
from homeassistant.components.websocket_api import async_register_command
from homeassistant.components.websocket_api.connection import ActiveConnection
from homeassistant.components.websocket_api.decorators import (
    async_response,
    require_admin,
    websocket_command,
)
from homeassistant.components.websocket_api.messages import (
    error_message,
    result_message,
)
from homeassistant.const import (
    CONF_DOMAIN,
    CONF_ID,
    CONF_NAME,
    CONF_TYPE,
    CONF_WEBHOOK_ID,
)
from homeassistant.core import CALLBACK_TYPE, Context, HomeAssistant, callback
from homeassistant.helpers import (
    config_validation as cv,
    device_registry as dr,
    trigger,
)
from homeassistant.helpers.entity_registry import async_entries_for_device, async_get

from .const import (
    CONF_AVAILABLE,
    CONF_COMPONENT,
    CONF_CONFIG,
    CONF_CONTRIB_VERSION,
    CONF_DEVICE_INFO,
    CONF_DEVICE_TRIGGER,
    CONF_FEATURES,
    CONF_NODE_ID,
    CONF_REMOVE,
    CONF_SERVER_ID,
    CONF_SUB_TYPE,
    CONF_VALUES,
    CONF_VERSION,
    CONTRIB_FEATURES_DATA,
    CONTRIB_VERSION_DATA,
    DOMAIN,
    FEATURES,
    VERSION,
)
from .data import async_require_data
from .discovery import async_discover, async_get_entity
from .entity import NodeRedEntity, apply_legacy_availability
from .errors import InvalidSettingError, ReplyError, UnsupportedComponentError
from .message import VALUES_SCHEMA, split_message, unpack_values
from .sentence import websocket_sentence, websocket_sentence_response
from .server import async_log_server_reconnected, async_track_server
from .subscriptions import async_subscribe
from .utils import (
    NodeRedJSONEncoder,
    async_get_device,
    contrib_supports_presence_available,
)

CONF_ALLOWED_METHODS = "allowed_methods"
CONF_LOCAL_ONLY = "local_only"

_LOGGER = logging.getLogger(__name__)


def register_websocket_handlers(hass: HomeAssistant) -> None:
    """Register the websocket handlers."""
    async_register_command(hass, websocket_device_action)
    async_register_command(hass, websocket_device_remove)
    async_register_command(hass, websocket_device_trigger)
    async_register_command(hass, websocket_discovery)
    async_register_command(hass, websocket_entity)
    async_register_command(hass, websocket_info)
    async_register_command(hass, websocket_config_update)
    async_register_command(hass, websocket_version)
    async_register_command(hass, websocket_webhook)
    async_register_command(hass, websocket_sentence)
    async_register_command(hass, websocket_sentence_response)


@require_admin
@websocket_command(
    {
        vol.Required(CONF_TYPE): "nodered/device/action",
        vol.Required("action"): cv.DEVICE_ACTION_SCHEMA,
    }
)
@async_response
async def websocket_device_action(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Execute a device action."""
    context = connection.context(msg)

    try:
        platform = await device_automation.async_get_device_automation_platform(
            hass, msg["action"][CONF_DOMAIN], DeviceAutomationType.ACTION
        )
        if "entity_id" in msg["action"]:
            entity_registry = async_get(hass)
            entity_entry = entity_registry.async_get(msg["action"]["entity_id"])
            if entity_entry is None:
                connection.send_message(
                    error_message(
                        msg[CONF_ID],
                        "entity_not_found",
                        f"Entity '{msg['action']['entity_id']}' not found",
                        translation_domain=DOMAIN,
                        translation_key="entity_not_found",
                        translation_placeholders={
                            "entity_id": msg["action"]["entity_id"]
                        },
                    )
                )
                return
            msg["action"]["entity_id"] = entity_entry.entity_id

        await platform.async_call_action_from_config(hass, msg["action"], {}, context)
        connection.send_message(result_message(msg[CONF_ID]))
    except InvalidDeviceAutomationConfig as err:
        connection.send_message(error_message(msg[CONF_ID], "invalid_config", str(err)))
    except DeviceNotFound as err:
        connection.send_message(
            error_message(msg[CONF_ID], "device_not_found", str(err))
        )
    except ValueError as err:
        connection.send_message(error_message(msg[CONF_ID], "value_error", str(err)))
    except RuntimeError as err:
        connection.send_message(error_message(msg[CONF_ID], "runtime_error", str(err)))


@require_admin
@websocket_command(
    {
        vol.Required(CONF_TYPE): "nodered/device/remove",
        vol.Required(CONF_NODE_ID): cv.string,
        vol.Optional(CONF_CONFIG, default={}): dict,
    }
)
@async_response
async def websocket_device_remove(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Remove a device."""
    device_registry = dr.async_get(hass)
    device = async_get_device(hass, device_registry, msg[CONF_NODE_ID])
    if device is not None:
        entity_registry = async_get(hass)
        entries = async_entries_for_device(entity_registry, device.id)
        # Remove entities from device before removing device so the entities
        # are not removed from HA
        if entries:
            for entry in entries:
                entity_registry.async_update_entity(entry.entity_id, device_id=None)

        device_registry.async_remove_device(device.id)

    connection.send_message(result_message(msg[CONF_ID]))


@require_admin
@websocket_command(
    {
        vol.Required(CONF_TYPE): "nodered/discovery",
        vol.Required(CONF_COMPONENT): cv.string,
        vol.Required(CONF_SERVER_ID): cv.string,
        vol.Required(CONF_NODE_ID): cv.string,
        vol.Optional(CONF_CONFIG, default={}): dict,
        **VALUES_SCHEMA,
        vol.Optional(CONF_VALUES): VALUES_SCHEMA,
        # Node-RED's value version for the state
        vol.Optional(CONF_VERSION): vol.All(int, vol.Range(min=0)),
        vol.Optional(CONF_AVAILABLE): bool,
        vol.Optional(CONF_REMOVE): bool,
        vol.Optional(CONF_DEVICE_INFO): dict,
        vol.Optional(CONF_DEVICE_TRIGGER): TRIGGER_SCHEMA,
        vol.Optional(CONF_SUB_TYPE): str,
    }
)
def websocket_discovery(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Sensor command."""
    unpack_values(msg)
    async_track_server(hass, connection, msg[CONF_SERVER_ID])
    try:
        async_discover(hass, msg, connection)
    except InvalidSettingError as err:
        _send_invalid_setting(connection, msg, err)
        return
    except UnsupportedComponentError as err:
        _send_reply_error(connection, msg, err)
        return
    async_log_server_reconnected(hass, msg[CONF_SERVER_ID])
    connection.send_message(result_message(msg[CONF_ID]))


@require_admin
@websocket_command(
    {
        vol.Required(CONF_TYPE): "nodered/entity",
        vol.Required(CONF_SERVER_ID): cv.string,
        vol.Required(CONF_NODE_ID): cv.string,
        **VALUES_SCHEMA,
        vol.Optional(CONF_VALUES): VALUES_SCHEMA,
        vol.Optional(CONF_AVAILABLE): bool,
    }
)
def websocket_entity(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Sensor command."""
    unpack_values(msg)
    if not contrib_supports_presence_available(hass, connection):
        apply_legacy_availability(msg)
    _, values = split_message(msg)
    _async_handle_update(
        hass, connection, msg, lambda entity: entity.handle_entity_update(values)
    )


@require_admin
@websocket_command(
    {
        vol.Required(CONF_TYPE): "nodered/entity/update_config",
        vol.Required(CONF_SERVER_ID): cv.string,
        vol.Required(CONF_NODE_ID): cv.string,
        vol.Optional(CONF_CONFIG, default={}): dict,
    }
)
def websocket_config_update(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Sensor command."""
    settings, _ = split_message(msg)
    _async_handle_update(
        hass, connection, msg, lambda entity: entity.handle_config_update(settings)
    )


@callback
def _async_handle_update(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg: dict[str, Any],
    handler: Callable[[NodeRedEntity], dict[str, Any] | None],
) -> None:
    """Apply an update to its node's entity, if there is one, and reply.

    If the update raises, the websocket API replies with the error instead.
    """
    async_track_server(hass, connection, msg[CONF_SERVER_ID])
    entity = async_get_entity(hass, msg[CONF_SERVER_ID], msg[CONF_NODE_ID])
    try:
        result = handler(entity) if entity is not None else None
    except InvalidSettingError as err:
        _send_invalid_setting(connection, msg, err)
        return
    connection.send_message(result_message(msg[CONF_ID], result))


@callback
def _send_invalid_setting(
    connection: ActiveConnection, msg: dict[str, Any], err: InvalidSettingError
) -> None:
    """Log a bad setting and reply with it."""
    _LOGGER.error("Invalid settings for node %s: %s", msg[CONF_NODE_ID], err)
    _send_reply_error(connection, msg, err)


@callback
def _send_reply_error(
    connection: ActiveConnection, msg: dict[str, Any], err: ReplyError
) -> None:
    """Reply with the error's code, which the websocket API won't do by itself."""
    connection.send_message(
        error_message(
            msg[CONF_ID],
            err.code,
            str(err),
            translation_domain=err.translation_domain,
            translation_key=err.translation_key,
            translation_placeholders=err.translation_placeholders,
        )
    )


def _store_announced(
    hass: HomeAssistant,
    connection: ActiveConnection,
    msg_id: int,
    announced: dict[str, str | list[str] | None],
) -> None:
    """Store what contrib announced on a connection, until it disconnects.

    ``announced`` maps a ``hass.data`` key to a value, and an empty value clears
    it. Kept per connection, so each Node-RED's messages are read by what its
    own contrib supports. Kept in hass.data, not on the config entry: updating
    the entry reloads it, and contrib then registers all of its nodes again on
    the same connection.
    """
    # ActiveConnection has __slots__ without __weakref__, so key by id()
    for data_key, value in announced.items():
        stored = hass.data.setdefault(data_key, {})
        if value:
            stored[id(connection)] = value
        else:
            stored.pop(id(connection), None)

    def clear_announced() -> None:
        for data_key in announced:
            hass.data[data_key].pop(id(connection), None)

    if any(announced.values()):
        connection.subscriptions[msg_id] = clear_announced


@require_admin
@websocket_command(
    {
        vol.Required(CONF_TYPE): "nodered/version",
        vol.Optional(CONF_CONTRIB_VERSION): cv.string,
    }
)
def websocket_version(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Version command.

    Optional ``contrib_version`` is stored for this connection. Only update
    when the key is present so a version probe without it does not clear a
    prior announce. Empty string clears. It is cleared on disconnect, so a
    reconnect that does not announce gets legacy handling.
    """
    if CONF_CONTRIB_VERSION in msg:
        _store_announced(
            hass,
            connection,
            msg[CONF_ID],
            {CONTRIB_VERSION_DATA: msg[CONF_CONTRIB_VERSION]},
        )

    connection.send_message(result_message(msg[CONF_ID], VERSION))


@require_admin
@websocket_command(
    {
        vol.Required(CONF_TYPE): "nodered/info",
        vol.Required(CONF_CONTRIB_VERSION): cv.string,
        vol.Required(CONF_FEATURES): [cv.string],
    }
)
def websocket_info(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Exchange versions and features with contrib."""
    _store_announced(
        hass,
        connection,
        msg[CONF_ID],
        {
            CONTRIB_VERSION_DATA: msg[CONF_CONTRIB_VERSION],
            CONTRIB_FEATURES_DATA: msg[CONF_FEATURES],
        },
    )
    connection.send_message(
        result_message(
            msg[CONF_ID], {CONF_VERSION: VERSION, CONF_FEATURES: list(FEATURES)}
        )
    )


@require_admin
@websocket_command(
    {
        vol.Required(CONF_TYPE): "nodered/webhook",
        vol.Required(CONF_SERVER_ID): cv.string,
        vol.Required(CONF_NAME): cv.string,
        vol.Required(CONF_WEBHOOK_ID): cv.string,
        vol.Optional(CONF_ALLOWED_METHODS): vol.All(
            cv.ensure_list,
            [vol.All(vol.Upper, vol.In(SUPPORTED_METHODS))],
            vol.Unique(),
        ),
    }
)
@async_response
async def websocket_webhook(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Create webhook command."""
    async_track_server(hass, connection, msg[CONF_SERVER_ID])
    async_require_data(hass)
    webhook_id = msg[CONF_WEBHOOK_ID]
    allowed_methods = msg.get(CONF_ALLOWED_METHODS)

    @callback
    async def handle_webhook(
        hass: HomeAssistant, webhook_id: str, request: Request
    ) -> Response | None:
        """Handle webhook callback."""
        body = await request.text()
        try:
            payload = json.loads(body) if body else {}
        except ValueError:
            payload = body

        data = {
            "payload": payload,
            "headers": dict(request.headers),
            "params": dict(request.query),
        }

        _LOGGER.debug("Webhook received %s..: %s", webhook_id[:15], data)
        subscription.send({"data": data})
        return None

    def remove_webhook() -> None:
        """Remove webhook command."""
        with contextlib.suppress(ValueError):
            webhook_async_unregister(hass, webhook_id)

        _LOGGER.debug("Webhook removed: %s..", webhook_id[:15])
        connection.send_message(result_message(msg[CONF_ID]))

    try:
        webhook_async_register(
            hass,
            DOMAIN,
            msg[CONF_NAME],
            webhook_id,
            handle_webhook,
            allowed_methods=allowed_methods,
        )
    except ValueError as err:
        connection.send_message(error_message(msg[CONF_ID], "value_error", str(err)))
        return

    _LOGGER.debug("Webhook created: %s..", webhook_id[:15])
    subscription = async_subscribe(
        hass, connection, msg[CONF_ID], remove_webhook, is_webhook=True
    )
    connection.send_message(result_message(msg[CONF_ID]))


@require_admin
@websocket_command(
    {
        vol.Required(CONF_TYPE): "nodered/device/trigger",
        vol.Required(CONF_NODE_ID): cv.string,
        vol.Required(CONF_DEVICE_TRIGGER, default={}): dict,
    }
)
@async_response
async def websocket_device_trigger(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Create device trigger."""
    async_require_data(hass)
    node_id = msg[CONF_NODE_ID]
    trigger_data = msg[CONF_DEVICE_TRIGGER]

    remove_trigger: CALLBACK_TYPE | None = None

    def forward_trigger(event: dict[str, Any], _context: Context | None = None) -> None:
        """Forward events to websocket."""
        subscription.send(
            {"type": "device_trigger", "data": event["trigger"]},
            encoder=NodeRedJSONEncoder,
        )

    @callback
    def unsubscribe() -> None:
        """Remove the device trigger, if it is attached yet."""
        if remove_trigger is not None:
            remove_trigger()
            _LOGGER.debug("Device trigger removed: %s", node_id)

    # Before attaching, so that ending meanwhile isn't missed
    subscription = async_subscribe(hass, connection, msg[CONF_ID], unsubscribe)

    try:
        trigger_config = await trigger.async_validate_trigger_config(
            hass, [trigger_data]
        )
        remove_trigger = await trigger.async_initialize_triggers(
            hass,
            trigger_config,
            forward_trigger,
            DOMAIN,
            DOMAIN,
            _LOGGER.log,
        )
    except vol.Invalid as err:
        _LOGGER.error("Invalid device trigger config for node_id %s: %s", node_id, err)
        connection.send_message(
            error_message(
                msg[CONF_ID],
                "invalid_trigger",
                str(err),
            )
        )
        return
    except RuntimeError as err:
        _LOGGER.exception("Error initializing device trigger for node_id: %s", node_id)
        connection.send_message(
            error_message(
                msg[CONF_ID],
                "runtime_error",
                str(err),
            )
        )
        return
    finally:
        # Nothing was attached, however that came about
        if remove_trigger is None:
            subscription.detach()

    # async_initialize_triggers logs the reason and returns None if attaching failed
    if remove_trigger is None:
        connection.send_message(
            error_message(
                msg[CONF_ID],
                "trigger_not_attached",
                "Device trigger could not be attached, check the Home Assistant log",
                translation_domain=DOMAIN,
                translation_key="trigger_not_attached",
            )
        )
        return

    _LOGGER.debug("Device trigger created: %s, config: %s", node_id, trigger_data)
    if subscription.closed:
        # Ended while attaching, so there was nothing to remove at the time
        unsubscribe()
        async_require_data(hass)
    connection.send_message(result_message(msg[CONF_ID]))
