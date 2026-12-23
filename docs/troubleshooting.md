# Troubleshooting

## Node-RED says the integration isn't loaded

- Check that Node-RED Companion is installed **and** added under **Settings** > **Devices & services**. See [Installation](./index.md#installation).
- Restart Home Assistant after installing or updating it.
- Check that Node-RED is connected to Home Assistant.

## Node-RED gets an "unauthorized" error

The access token Node-RED uses must belong to a Home Assistant administrator.

## A node says it needs a newer version

Update Node-RED Companion under **Settings** > **Updates** (or in HACS on Home Assistant 2026.10 and older), then restart Home Assistant.

## Entities are unavailable

Check that Node-RED is running and connected, and that its flows are deployed. The Home Assistant log says when the connection to a Node-RED server with entities is lost and when it returns.

Which entities depend on the connection, and when a sensor needs a new state, is described under [Availability](./entities.md#availability).

## The entity ID isn't the one I entered

There are several possible reasons, described under [set the entity ID before your first deploy](./index.md#tip-set-the-entity-id-before-your-first-deploy). You can change the entity ID in Home Assistant.

## An entity doesn't take a new state

Home Assistant rejects a state that doesn't suit the entity, for example one longer than 255 characters, a select value that isn't one of the options, or an invalid date on a date sensor. The entity keeps its previous state, and the node in Node-RED reports the error.

## A setting is rejected

The node reports an `invalid_config` error that names the problem. Fix the setting in Node-RED and deploy again. Until then:

- A new entity isn't created. A number, select, text, time, switch or button that already exists keeps its old settings and is unavailable.
- A sensor or binary sensor keeps its old settings and state.
- After an update config action, nothing changes.

## Assist sentences don't work

The [Conversation](https://www.home-assistant.io/integrations/conversation/) integration must be loaded in Home Assistant.

## A webhook can't be registered

Each webhook ID can only be used once in Home Assistant. Check that no other node or automation uses the same ID.

## Known limitations

- Everything is set up in Node-RED. You can't create entities from Home Assistant, and the integration has no settings.
- Only the [entity types](./entities.md#entity-types) listed are supported. There are no lights, covers or climate entities, for example.
- You can only add the integration once. Several Node-RED servers can share it.
- Buttons, switches and input values can't be used while Node-RED is disconnected.
- Webhooks, Assist sentences and device triggers only work while Node-RED is connected. Events that happen in the meantime aren't queued.
- A state can be at most 255 characters. Put longer data in attributes.

## Getting more information

### Diagnostics

Go to **Settings** > **Devices & services** > **Node-RED Companion**, open the three-dot menu of the integration entry and select **Download diagnostics**.

The file lists the versions in use, the connected Node-RED servers, and the entities with their configuration. Entities that are disabled or not currently registered by Node-RED are listed with only their IDs and what disabled them. The file leaves out state and attribute values, entity pictures and webhook IDs. It does include names and other configuration, so read it before you share it.

For the Node-RED side, see [diagnostics for the Node-RED nodes](/help/diagnostics.md).

### Debug logging

On the integration's page, select **Enable debug logging**, reproduce the problem, then select **Disable debug logging** to download the log.

Debug logs can contain states, webhook contents and request headers. Remove anything private before you share them.

## Reporting a bug

[Open an issue](https://github.com/zachowj/hass-node-red/issues/new/choose) and include the diagnostics file and any related log lines.
