# Node-RED Companion

The Home Assistant side of the Node-RED websocket nodes: it gives Node-RED entities, triggers and webhooks in Home Assistant.

## Language

**Subscription**:
Node-RED's standing request to be sent events. It ends when its connection closes, Node-RED unsubscribes, or the integration unloads.
_Avoid_: Registration, listener

**Entity config**:
What Node-RED sends to describe an entity: the `config` of a discovery message or an `update_config` command. It is made of settings. Matches the `entity-config` node and `update_config` in the contrib package.
_Avoid_: Settings (for the whole bundle), options

**Setting**:
One field of an entity config that says how the entity should look and behave, such as its name, icon, limits or options. It is not what the entity currently reads.
_Avoid_: Config (for a single field), option, property
