# Entities

Entities are defined in Node-RED and show up in Home Assistant under the Node-RED Companion integration. See the node pages for how to configure them.

## Entity types

| Home Assistant entity | Node-RED node | What you can do in Home Assistant |
| --- | --- | --- |
| Binary sensor | [Binary sensor](/node/binary-sensor.md) | Read it |
| Button | [Button](/node/button.md) | Press it to start a flow |
| Number | [Number](/node/number.md) | Set a number |
| Select | [Select](/node/select.md) | Choose an option |
| Sensor | [Sensor](/node/sensor.md) | Read it |
| Switch | [Switch](/node/switch.md) | Turn it on or off |
| Text | [Text](/node/text.md) | Enter text |
| Time | [Time entity](/node/time-entity.md) | Set a time |

Switches are also used to turn [exposed nodes](./exposed-nodes.md) on and off.

## How data is updated

Nothing is polled. Node-RED pushes every change to Home Assistant over the websocket connection, so an entity changes when a flow sends it a new value. How often that happens depends only on your flows.

In the other direction, Home Assistant sends button presses, switch changes and new input values to Node-RED as they happen.

## Creating, changing and removing

- An entity is created when Node-RED registers it, usually when you deploy. Changes you deploy later update the same entity.
- To remove an entity, delete its [entity config](/node/entity-config.md) in Node-RED and deploy while Node-RED is connected to Home Assistant.
- If you delete an entity in Home Assistant but keep it in Node-RED, it is created again the next time Node-RED registers it.

## Settings

Settings are how Node-RED says an entity looks and behaves, such as its name, icon, limits or options. They have the same effect whether they arrive when the entity is created, when you deploy again, or from an update config action:

- A deploy replaces all settings, so one you removed from the node goes back to its default.
- Update config changes only the settings it sends. `null` restores a setting's default. An empty string or list is ignored.
- Options of `null` leave the options as they are.
- A name of `null` means the default name, `nodered` followed by the node's ID, not the device's name.

A setting that can't be used, such as a minimum above the maximum, an invalid text pattern or a select without options, is rejected with an `invalid_config` error and nothing is changed. See [a setting is rejected](./troubleshooting.md#a-setting-is-rejected).

When new settings no longer allow the current value:

| Entity | What happens |
| --- | --- |
| Number | The value is moved inside the new limits, and Node-RED is told |
| Select | The first option is selected, and Node-RED is told |
| Text | The settings are rejected, unless the same message sends a newer text that meets them. A saved text that doesn't meet the settings is dropped when Home Assistant restarts |
| Sensor | The settings are applied, and the state is unknown until Node-RED sends a new one |

## Devices

Entities can be grouped into devices with a [device config](/node/device-config.md) in Node-RED. If you delete such a device in Home Assistant, its entities are kept without a device.

## Setting values from either side

Number, select, text and time entities work like Home Assistant's input helpers: both a flow and Home Assistant can set the value, and a change made in Home Assistant is sent to Node-RED.

The value is kept when Home Assistant restarts. With current versions of the Node-RED nodes, if Home Assistant and Node-RED disagree when they reconnect, the newer value is used.

When there is no value yet, a number starts at its minimum, a select at its first option, a text empty and a time at 00:00.

## Availability

- Buttons, switches, numbers, selects, texts and times need Node-RED to work. They become unavailable when the connection to Node-RED is lost.
- Sensors and binary sensors keep their last state when Node-RED disconnects. A flow can mark them unavailable.
- A new sensor or binary sensor that has no state yet is unavailable. The same applies after a Home Assistant restart, unless the entity config resends the last state. With older versions of the Node-RED nodes, it shows as unknown instead.

## Automation examples

Replace the entity IDs with your own.

### React to a value from a flow

Send a notification when a binary sensor that a flow updates turns on:

```yaml
triggers:
  - trigger: state
    entity_id: binary_sensor.washing_done
    to: "on"
actions:
  - action: notify.persistent_notification
    data:
      message: The washing is done.
```

### Start a flow

Press a Node-RED button at sunset, which starts the flow behind it:

```yaml
triggers:
  - trigger: sun
    event: sunset
actions:
  - action: button.press
    target:
      entity_id: button.evening_routine
```

### Change a flow's setting

Set a number that a flow reads, every evening:

```yaml
triggers:
  - trigger: time
    at: "22:00:00"
actions:
  - action: number.set_value
    target:
      entity_id: number.hallway_brightness
    data:
      value: 20
```

To send a whole message into a flow, see [triggering exposed nodes](./exposed-nodes.md#triggering-exposed-nodes-via-nodered-trigger).
