"""Sentence platform for nodered."""

from enum import Enum
import logging
from typing import TYPE_CHECKING, Any

from hassil.expression import Sentence
from hassil.recognize import RecognizeResult
import voluptuous as vol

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
from homeassistant.const import CONF_ID, CONF_TYPE
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv, entity_registry as er

from .const import CONF_SERVER_ID, DOMAIN
from .data import async_require_data
from .server import async_track_server
from .subscriptions import async_resolve, async_subscribe

if TYPE_CHECKING:
    from homeassistant.components.conversation.models import ConversationInput

_LOGGER = logging.getLogger(__name__)


class ResponseType(Enum):
    """Enumeration for sentence response types used in Node-RED triggers."""

    FIXED = "fixed"
    DYNAMIC = "dynamic"


@require_admin
@websocket_command(
    {
        vol.Required(CONF_TYPE): "nodered/sentence",
        vol.Required(CONF_SERVER_ID): cv.string,
        vol.Required("sentences", default=[]): [cv.string],
        vol.Optional("response", default="Done"): cv.string,
        vol.Optional("response_type", default=ResponseType.FIXED): vol.Coerce(
            ResponseType
        ),
        vol.Optional("response_timeout", default=1): cv.positive_float,
    }
)
@async_response
async def websocket_sentence(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Create sentence trigger."""
    async_track_server(hass, connection, msg[CONF_SERVER_ID])
    async_require_data(hass)
    message_id = msg[CONF_ID]
    sentences = msg["sentences"]
    response = msg["response"]
    response_timeout = msg["response_timeout"]
    response_type = msg["response_type"]

    @callback
    async def handle_trigger(
        user_input: "ConversationInput", result: RecognizeResult
    ) -> Any:
        """Handle Sentence trigger."""
        sentence = user_input.text
        # A satellite's own device wins, as in HA's conversation trigger
        device_id = user_input.device_id
        if user_input.satellite_id is not None and (
            satellite := er.async_get(hass).async_get(user_input.satellite_id)
        ):
            device_id = satellite.device_id

        # RecognizeResult in 2024.12 is not serializable,
        # so we need to convert it to a serializable format
        serialized = convert_recognize_result_to_dict(result)

        _LOGGER.debug("Sentence trigger: %s", sentence)

        def build_event(response_id: int) -> dict[str, Any]:
            return {
                "data": {
                    "sentence": sentence,
                    "result": serialized,
                    "deviceId": device_id,
                    "responseId": response_id,
                }
            }

        if response_type == ResponseType.FIXED:
            # Nothing waits for a reply, so the response id is unused
            subscription.send(build_event(message_id))
            return response

        reply = await subscription.request(build_event, response_timeout)
        return response if reply is None else reply

    def remove_trigger() -> None:
        """Remove sentence trigger."""

        _remove_trigger()
        _LOGGER.debug("Sentence trigger removed: %s", sentences)

    try:
        from homeassistant.components.conversation.agent_manager import (  # noqa: PLC0415
            get_agent_manager,
        )

        manager = get_agent_manager(hass)
        if manager is None:
            connection.send_message(
                error_message(
                    message_id,
                    "value_error",
                    "Conversation integration not loaded",
                    translation_domain=DOMAIN,
                    translation_key="conversation_not_loaded",
                )
            )
            return

        # Try to use TriggerDetails for backwards compatibility with HA < 2026.3
        try:
            from homeassistant.components.conversation.trigger import TriggerDetails  # noqa: PLC0415  # type: ignore[attr-defined]

            # log that we’re on the older API and are using the backwards‑compatible
            # TriggerDetails “fallback” path
            _LOGGER.debug(
                "Using TriggerDetails compatibility layer for sentence trigger "
                "(fallback for HA < 2026.3)"
            )
            # Older signature, which takes the one TriggerDetails
            _remove_trigger = manager.register_trigger(  # type: ignore[call-arg]
                TriggerDetails(sentences, handle_trigger)
            )
        except ImportError:
            # TriggerDetails removed in HA 2026.3+, use new API
            _remove_trigger = manager.register_trigger(sentences, handle_trigger)
    except ValueError as err:
        connection.send_message(error_message(message_id, "value_error", str(err)))
        return
    except TypeError as err:
        connection.send_message(error_message(message_id, "type_error", str(err)))
        return
    except RuntimeError as err:
        connection.send_message(error_message(message_id, "runtime_error", str(err)))
        return

    if response_type == ResponseType.FIXED:
        _LOGGER.debug("Sentence trigger created: %s", sentences)
    else:
        _LOGGER.debug(
            "Sentence trigger created: %s with dynamic response and "
            "timeout of %s seconds",
            sentences,
            response_timeout,
        )
    subscription = async_subscribe(hass, connection, message_id, remove_trigger)
    connection.send_message(result_message(message_id))


@require_admin
@websocket_command(
    {
        vol.Required(CONF_TYPE): "nodered/sentence_response",
        vol.Required("response_id"): cv.positive_int,
        vol.Required("response"): cv.string,
    }
)
@callback
def websocket_sentence_response(
    hass: HomeAssistant, connection: ActiveConnection, msg: dict[str, Any]
) -> None:
    """Send response to sentence trigger."""
    message_id = msg[CONF_ID]
    response_id = msg["response_id"]
    response = msg["response"]

    if async_resolve(hass, response_id, response):
        _LOGGER.debug("Sentence response received: %s", response)
        connection.send_message(result_message(message_id))
        return

    message = f"Sentence response not found for id: {response_id}"
    _LOGGER.warning(message)
    connection.send_message(
        error_message(
            message_id,
            "sentence_response_not_found",
            message,
            translation_domain=DOMAIN,
            translation_key="sentence_response_not_found",
            translation_placeholders={"response_id": str(response_id)},
        ),
    )


def convert_recognize_result_to_dict(result: Any) -> Any:
    """Serialize a RecognizeResult object into a JSON-serializable dictionary."""

    def serialize(obj: Any) -> Any:
        if isinstance(obj, Sentence):
            # Custom serialization for Sentence
            return {
                "text": obj.text,
                "pattern": (
                    obj.pattern.pattern
                    if hasattr(obj, "pattern") and obj.pattern is not None
                    else None
                ),
            }
        if hasattr(obj, "__dict__"):
            # For objects with attributes, serialize attributes
            return {key: serialize(value) for key, value in vars(obj).items()}
        if isinstance(obj, list):
            # Recursively handle lists
            return [serialize(item) for item in obj]
        if isinstance(obj, dict):
            # Recursively handle dictionaries
            return {key: serialize(value) for key, value in obj.items()}
        if isinstance(obj, (int, float, str, type(None))):
            # Primitive types are already serializable
            return obj
        # Fallback for non-serializable types
        return str(obj)

    return serialize(result)
