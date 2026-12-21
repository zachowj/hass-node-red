# Getting Started

Node-RED Companion (`nodered`) is the Home Assistant side of the [Node-RED websocket nodes](/) (`node-red-contrib-home-assistant-websocket`). With it, your Node-RED flows can:

- create and update [entities](./entities.md) in Home Assistant
- add a [switch to a node](./exposed-nodes.md) so you can turn it on or off from Home Assistant
- receive [webhooks](/node/webhook.md) and [Assist sentences](/node/sentence.md)
- use [device triggers and actions](/node/device.md)

## Use cases

Use the integration when something a flow knows or does should be part of Home Assistant:

- **Show a flow's results.** Publish data that Node-RED collects or calculates, such as a reading from a web API or a total from several sensors, as a sensor. You can then put it on a dashboard and use it in automations.
- **Start a flow from Home Assistant.** Add a button for a routine you want to run from a dashboard, an automation or a script.
- **Change a flow's settings without editing it.** Give a flow a number, select, text or time entity, such as a brightness level, a mode or a wake-up time, and change it from a dashboard.
- **Turn a flow off for a while.** Expose a trigger node as a switch and turn it off while you're away or have guests.
- **Let other things reach your flows.** Receive a webhook from another service, or answer a sentence spoken to Assist.

## Requirements

- Home Assistant 2026.4 or newer
- `node-red-contrib-home-assistant-websocket` 0.57 or newer in Node-RED, connected to Home Assistant with the access token of an administrator

## Installation

### 1. Download the integration

Home Assistant 2026.11 and newer has the Marketplace built in. On 2026.10 and older, use [HACS](https://hacs.xyz/) instead.

[Open Node-RED Companion in the Marketplace or HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=zachowj&repository=hass-node-red), or find it yourself.

With the Marketplace:

1. Go to **Settings** > **Marketplace** and search for "Node-RED Companion". If this is your first time, accept the warning.
2. Select **Install**, then **Install** again to confirm. No restart is needed.

With HACS:

1. Go to HACS and search for "Node-RED Companion".
2. Select **Download**, and confirm the version.
3. Restart Home Assistant.

Or manually:

1. Download `nodered.zip` from the [latest release](https://github.com/zachowj/hass-node-red/releases/latest).
2. In your Home Assistant configuration directory (where `configuration.yaml` is), create the directory `custom_components/nodered`.
3. Extract the zip file into that directory.
4. Restart Home Assistant.

### 2. Add the integration

1. [Start the setup](https://my.home-assistant.io/redirect/config_flow_start/?domain=nodered), or go to **Settings** > **Devices & services**, select **Add integration** and search for "Node-RED Companion". If it isn't listed, refresh your browser.
2. Confirm that you want to add it.

The integration has no settings, and you can only add it once. Everything else is configured in Node-RED.

## Tip: set the entity ID before your first deploy

When you configure an entity in Node-RED, consider filling in the **Entity ID** field before you first deploy it. Enter only the part after the dot: `living_room_fan` on a sensor creates `sensor.living_room_fan`.

If **Entity ID** is blank, Home Assistant creates the entity ID from the friendly name (with the device name in front, if the entity belongs to a device). If both are blank, the name is `nodered <node id>`, which gives an entity ID such as `sensor.nodered_<node id>`, or `sensor.<device name>_nodered_<node id>` if the entity belongs to a device. `<node id>` is the unique identifier Node-RED assigned to the entity config.

![The Friendly name and Entity ID fields in Node-RED](./images/tip.png)

The **Entity ID** field is only used when the entity is first created. Changing it later does nothing, but you can change the entity ID in Home Assistant. If the ID is already taken, Home Assistant adds a suffix such as `_2` and logs a warning. If you delete an entity in Home Assistant and Node-RED creates it again, Home Assistant can give it back its old entity ID, even if you entered a new one. The field requires Node-RED Companion 5.2.0 or newer.

## Removing the integration

Removing the integration also removes the entities and devices it created, so update any dashboards, automations and scripts that use them.

In Home Assistant:

1. Go to **Settings** > **Devices & services** > **Node-RED Companion**.
2. Open the three-dot menu of the integration entry and select **Delete**. If Home Assistant asks whether to uninstall it too, accept, and skip the next step.
3. To uninstall the files:
   - Marketplace: open Node-RED Companion in the Marketplace, open the three-dot menu and select **Uninstall**.
   - HACS: open Node-RED Companion in HACS, open the three-dot menu and select **Remove**.
   - Manual installation: delete the `custom_components/nodered` directory.
4. Restart Home Assistant.

In Node-RED, clean up the parts of your flows that need the integration:

- entity nodes, such as sensor and button, and their entity configs and device configs
- the **Expose as** setting on nodes that have a switch in Home Assistant
- webhook, sentence and device nodes
- `nodered.trigger` actions in Home Assistant automations and scripts

Then deploy.

## Next steps

- [Entities](./entities.md)
- [Exposed nodes](./exposed-nodes.md)
- [Troubleshooting](./troubleshooting.md)
