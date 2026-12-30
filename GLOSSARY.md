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

**Value**:
Something an entity currently reads, sent outside its entity config, such as its state or attributes. Whether it is available is not a value: that says whether the values can be trusted.
_Avoid_: State (for all values), reading

**Input value**:
A value that Home Assistant can set as well as Node-RED. It has a version, so the newer of the two can be told apart.
_Avoid_: Settable value, value (when only this kind is meant)

**Feature**:
One capability of the integration or of Node-RED that the other side can't assume, named flatly, such as `values` or an entity platform. Each side lists its features in `nodered/info`; the integration lists one only if this Home Assistant can run it.
_Avoid_: Capability, flag, version check
