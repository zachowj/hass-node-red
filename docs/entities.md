# Entities

Entities are defined in Node-RED and show up in Home Assistant under the Node-RED Companion integration. See the node pages for how to configure them.

## Entity types

| Home Assistant entity | Node-RED node | What you can do in Home Assistant |
| --- | --- | --- |
| Binary sensor | [Binary sensor](https://zachowj.github.io/node-red-contrib-home-assistant-websocket/node/binary-sensor.html) | Read it |
| Button | [Button](https://zachowj.github.io/node-red-contrib-home-assistant-websocket/node/button.html) | Press it to start a flow |
| Number | [Number](https://zachowj.github.io/node-red-contrib-home-assistant-websocket/node/number.html) | Set a number |
| Select | [Select](https://zachowj.github.io/node-red-contrib-home-assistant-websocket/node/select.html) | Choose an option |
| Sensor | [Sensor](https://zachowj.github.io/node-red-contrib-home-assistant-websocket/node/sensor.html) | Read it |
| Switch | [Switch](https://zachowj.github.io/node-red-contrib-home-assistant-websocket/node/switch.html) | Turn it on or off |
| Text | [Text](https://zachowj.github.io/node-red-contrib-home-assistant-websocket/node/text.html) | Enter text |
| Time | [Time entity](https://zachowj.github.io/node-red-contrib-home-assistant-websocket/node/time-entity.html) | Set a time |

Switches are also used to turn [exposed nodes](./exposed-nodes.md) on and off.

## Creating, changing and removing

- An entity is created when Node-RED registers it, usually when you deploy. Changes you deploy later update the same entity.
- To remove an entity, delete its [entity config](https://zachowj.github.io/node-red-contrib-home-assistant-websocket/node/entity-config.html) in Node-RED and deploy while Node-RED is connected to Home Assistant.
- If you delete an entity in Home Assistant but keep it in Node-RED, it is created again the next time Node-RED registers it.

## Devices

Entities can be grouped into devices with a [device config](https://zachowj.github.io/node-red-contrib-home-assistant-websocket/node/device-config.html) in Node-RED. If you delete such a device in Home Assistant, its entities are kept without a device.

## Setting values from either side

Number, select, text and time entities work like Home Assistant's input helpers: both a flow and Home Assistant can set the value, and a change made in Home Assistant is sent to Node-RED.

The value is kept when Home Assistant restarts. With current versions of the Node-RED nodes, if Home Assistant and Node-RED disagree when they reconnect, the newer value is used.

When there is no value yet, a number starts at its minimum, a select at its first option, a text empty and a time at 00:00.

## Availability

- Buttons, switches, numbers, selects, texts and times need Node-RED to work. They become unavailable when the connection to Node-RED is lost.
- Sensors and binary sensors keep their last state when Node-RED disconnects. A flow can mark them unavailable.
- A new sensor or binary sensor that has no state yet is unavailable. The same applies after a Home Assistant restart, unless the entity config resends the last state. With older versions of the Node-RED nodes, it shows as unknown instead.
