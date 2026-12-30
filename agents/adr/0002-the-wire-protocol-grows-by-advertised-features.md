# The wire protocol grows by advertised features

This integration and `node-red-contrib-home-assistant-websocket` release separately, and users upgrade either one first. Any release of one works with any supported release of the other. A feature the other side lacks is unavailable and nothing else changes.

Each side lists what it supports in `nodered/info`, rather than the other side comparing versions. A version needs a number that is only known once released, a beta can compare as older than its release, and a version such as `dev` compares with nothing. The command takes `contrib_version` and `features` and replies with `version` and `features`; the `loaded` event carries `features` too. `nodered/version` keeps returning a plain string, as released packages expect.

A feature is a flat name for one capability, such as `values` or an entity platform. It is listed only if this Home Assistant can run it.

- A released key is never renamed, retyped or removed. A replacement is sent beside it, or only to a side that lists it.
- Node-RED sends a new root key, key in `values`, command or component only if the integration lists its feature, so adding one means adding the feature.
- The integration sends a new event type only to a package that lists it. Released sentence, webhook and device trigger nodes fire on any event.
- An addition inside `config` or `device_info` needs a feature unless it's harmless to ignore.
- Commands with unknown keys or components are rejected. The exception is a remove of an unknown component, which succeeds, as there is nothing of it to remove.

Accepting unknown keys was rejected. With features it isn't needed, and it would turn a loud failure into data silently dropped.
