# Exposed Nodes

## Nodes Available for Exposure

The following nodes can be exposed to Home Assistant, appearing as switches that can be toggled to enable or disable them in Node-RED:

- [Device](https://zachowj.github.io/node-red-contrib-home-assistant-websocket/node/device.html) (triggers)
- [Events: all](https://zachowj.github.io/node-red-contrib-home-assistant-websocket/node/events-all.html)
- [Events: calendar](https://zachowj.github.io/node-red-contrib-home-assistant-websocket/node/events-calendar.html)
- [Events: state](https://zachowj.github.io/node-red-contrib-home-assistant-websocket/node/events-state.html)
- [Number](https://zachowj.github.io/node-red-contrib-home-assistant-websocket/node/number.html) (listen mode)
- [Poll State](https://zachowj.github.io/node-red-contrib-home-assistant-websocket/node/poll-state.html)
- [Select](https://zachowj.github.io/node-red-contrib-home-assistant-websocket/node/select.html) (listen mode)
- [Sentence](https://zachowj.github.io/node-red-contrib-home-assistant-websocket/node/sentence.html) (trigger mode)
- [Tag](https://zachowj.github.io/node-red-contrib-home-assistant-websocket/node/tag.html)
- [Text](https://zachowj.github.io/node-red-contrib-home-assistant-websocket/node/text.html) (listen mode)
- [Time](https://zachowj.github.io/node-red-contrib-home-assistant-websocket/node/time.html)
- [Time entity](https://zachowj.github.io/node-red-contrib-home-assistant-websocket/node/time-entity.html) (listen mode)
- [Trigger: state](https://zachowj.github.io/node-red-contrib-home-assistant-websocket/node/trigger-state.html)
- [Webhook](https://zachowj.github.io/node-red-contrib-home-assistant-websocket/node/webhook.html)
- [Zone](https://zachowj.github.io/node-red-contrib-home-assistant-websocket/node/zone.html)

This feature provides a cleaner alternative to creating `input_booleans` in Home Assistant for controlling flow activation.

## Triggering Exposed Nodes via `nodered.trigger`

Exposed nodes can be activated using the `nodered.trigger` action (service call). The message is sent out of the node's outputs.

The action does nothing if the node's switch is off or unavailable.

```yaml
action: nodered.trigger
data:
  entity_id: switch.my_node
  output_path: "1,2"
  message:
    payload: hello world
```

The action takes the following parameters:

### `entity_id`

- **Required**
- The `entity_id` of the exposed node's switch, as seen in Home Assistant. For example, use `switch.my_node` if that is the node's `entity_id`.

### `output_path`

- **Optional**
- Default: `0`
- Can be a comma-separated list of output paths.
- Determines which output path(s) the message will be sent through:
  - `0`: Send through all output paths.
  - `1`: Send through the first output path.
  - `2`: Send through the second output path, and so on.
- Numbers higher than the node's number of outputs are ignored.

### `message`

- **Optional**
- Default: an empty message
- The message to be sent when triggering the node. This must be an object. For example, `{ "payload": "hello world" }` sets `msg.payload` to `hello world`.
