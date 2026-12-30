# AGENTS.md

Guidance for coding agents working in this repository.

## What this is

Node-RED Companion: a Home Assistant custom integration (`custom_components/nodered`, domain `nodered`) that is the HA-side counterpart of the `node-red-contrib-home-assistant-websocket` Node-RED package. Node-RED talks to it only over the HA websocket API (`nodered/*` commands); it creates/updates HA entities, registers webhooks, fires device triggers/actions, and handles conversation sentences. Supports HA 2026.4+ and contrib v0.57+. Distributed via the Home Assistant Marketplace (HACS before 2026.11).

## Commands

A uv-managed `.venv` (Python 3.14) is used; activate it or prefix with `.venv/bin/`.

- Setup deps + pre-commit hooks: `scripts/setup`
- All tests (stops on first failure, writes coverage.xml): `scripts/test`
- Single test: `pytest tests/test_init.py -k test_setup_unload_and_reload_entry`
- Coverage for the integration: `pytest --cov=custom_components.nodered --cov-report term-missing tests`
- Lint/format (ruff check --fix + ruff format, via pre-commit): `scripts/lint`
- Strict type check of the integration (settings in `mypy.ini`): `uv run --isolated --no-project --python "$(cat .python-version)" --with-requirements requirements_typing.txt mypy`
- Check `quality_scale.yaml` against core's hassfest rules (needs Docker): `scripts/quality_scale`
- Run a dev HA instance with the integration loaded (config in `./config`): `scripts/dev`
- Switch installed HA version for testing: `scripts/version [stable|beta|dev|list|<x.y.z>]`

CI also runs HACS and hassfest validation. Commits follow Conventional Commits; release-please bumps `manifest.json`'s `version`, which is the single source of truth (`version.py` reads it).

When you open a pull request, write its body from `.github/PULL_REQUEST_TEMPLATE.md` (`gh pr create --body` skips it) and delete the sections that don't apply. Under Testing, list only what was actually run. The title and every commit message must be Conventional Commits, with `!` for a breaking change: a squash merge uses the title, a rebase merge the commits. CI fails on a bad title and only warns on a bad commit message.

## Architecture

**Setup** (`__init__.py`): `async_setup` registers the services (`services.py`), which exist whether or not an entry is loaded. `async_setup_entry` forwards all platforms in `discovery.SUPPORTED_COMPONENTS`, registers the websocket commands (`websocket.register_websocket_handlers`), and fires a `nodered` bus event (`loaded`/`unloaded`). Runtime state lives in the entry's `runtime_data` (`NodeRedData` in `data.py`; `async_get_data` finds it from `hass`). Only what must survive a reload of the entry stays in `hass.data`: contrib versions and server connections, as the websocket connections outlive it, and the sentence response id counter.

**Discovery / entity routing** (`discovery.py`) — no dispatcher signals; it is a direct registry in `NodeRedData`:
- Each platform's `async_setup_entry` calls `entity.async_setup_discovery(...)`, which registers a `discover` callback per component in `discovery_platforms`.
- `nodered/discovery` → `async_discover`: the entity key is `nodered-{server_id}-{node_id}` (also the `unique_id`). First message creates the entity via the platform callback and records the key in `already_discovered`; later messages call `entity.handle_discovery_update` (config/device-info updates and values, or `remove`).
- Entities register themselves in `entities` on `async_added_to_hass`; `nodered/entity` (state) and `nodered/entity/update_config` look entities up there via `async_get_entity`.
- On removal (including an aborted add), the entity forgets its discovery key so a later discovery recreates it.

**Entities** (`entity.py`): three-level hierarchy; every concrete class must set `component` (the `CONF_*` constant) or `__init__` raises `TypeError`.
- `NodeRedEntity`: read-only entities (sensor, binary_sensor). State updates run inside `_undo_on_error`: `_attr_available` and every `Value.attr` and `Setting.attr` are snapshotted and restored if `validate_state()` raises, so HA never holds a rejected state. `unavailable_until_read` makes an entity created without a state unavailable (sensor, binary_sensor).
- `NodeRedBidirectionalEntity` (button, switch): holds a Subscription for the discovering websocket `connection` + message `id`, sends events to Node-RED with `send_event`, goes unavailable when that Subscription closes, and moves to the new connection on re-discovery.
- `NodeRedInputEntity` (number, select, text, time; modeled on HA input helpers): value can be set from either side. Subclasses declare an `InputValue` for `state` in their `values` table (`convert`, `default`, and optionally `to_node_red` / `accept` / `fit`) and implement only `async_get_restored_value`. The `InputValueTracker` the entity holds (`input_value.py`) owns everything about which value is newest, and sends `value_change` / `entity_sync` itself through the entity's `send_event`; the entity holds the `_attr_` and the Subscription, writes state and passes the tracker events. A monotonically increasing value version (persisted via `VersionedExtraStoredData` in restore data) decides whether Node-RED's or HA's value is newer at startup and re-discovery; HA-side changes are sent as `value_change`, and missing values are pushed with `entity_sync`. Older contrib (< `CONTRIB_MIN_VERSION_NO_ECHO`) echoes `value_change` back, which `skip_stale_echo` drops.
- Values (what an entity reads: state, attributes) are declared in a platform's `values` table of `Value` entries (`values.py`), which creation, `nodered/entity` and re-discovery all apply (an input entity's re-discovery only the state, by version). Don't set a value's `_attr_` from a message anywhere else. A converter raises `vol.Invalid` to reject a value.
- Settings (the fields of an entity config) are declared in a platform's `settings` table of `Setting` entries, which creation, re-discovery and `update_config` all apply. Don't apply a setting anywhere else. A bad setting raises `InvalidSettingError` (`errors.py`) from `convert` or `_check_settings`, before anything is assigned, and is answered with `invalid_config`, never `invalid_format`. A setting that another rules out is cleared in `_drop_unsupported_settings`.
- Removing an entity deletes its registry entry (MQTT-style) rather than leaving a restored "unavailable" entity.

**Contrib version and features are per connection**: `nodered/info` (`contrib_version`, `features`; replies with this integration's `version` and `features`) stores what contrib announced in `hass.data[CONTRIB_VERSION_DATA]` and `hass.data[CONTRIB_FEATURES_DATA]`, keyed by `id(connection)`, and clears it on disconnect. Older contrib announces only its version, with `nodered/version`. The integration's own features are `const.FEATURES`, also sent on the `loaded` event (see `agents/adr/0002`). `utils.contrib_*` helpers gate behaviour on the version (e.g. connections that never announced get `apply_legacy_availability`: a state without `available` means available). Something new sent to Node-RED, such as an event type, is sent only to a connection that lists its feature.

**Websocket** (`websocket.py`, `sentence.py`): all commands are `@require_admin` with voluptuous schemas; reply with `result_message`/`error_message`. Exceptions raised in handlers become error replies. `sentence.py` registers conversation triggers.

**Subscriptions** (`subscriptions.py`, see `GLOSSARY.md`): anything that sends events to Node-RED (sentence, webhook, device trigger, bidirectional entity) uses `async_subscribe(..., on_close)`, never `connection.subscriptions` directly. `on_close` runs once, on connection close, unsubscribe or unload; `detach` ends a Subscription without it. Subscribe before the handler's first `await`, then check `closed`. Server tracking and the contrib version stay outside: they survive unload.

**Compatibility and cleanup**: import HA APIs missing from the oldest supported version conditionally (see `binary_sensor.py`). Registrations such as `async_register_platform` and `async_register_entity` return removal callbacks; hand them to `async_on_unload` / `async_on_remove`.

Adding a platform: add the module, the `CONF_*` constant, add it to `SUPPORTED_COMPONENTS`, and subclass `NodeRedEntity` using `async_setup_discovery`.

When adding a platform, action or user-facing error, check the affected [quality scale rules](https://contributors.home-assistant.io/core/quality-scale/rules/) and update `custom_components/nodered/quality_scale.yaml`. See `agents/adr/0001-follow-quality-scale.md`.

## Conventions
- Imports at module top (tests too); inline imports only with a comment explaining why (e.g. circular import). Type-only imports go in `if TYPE_CHECKING:`.
- Type-hint public APIs and tests (`-> None` on `__init__`, built-in generics, `collections.abc.Callable`). Google-style docstrings (ruff `D` rules enforced; relaxed for `tests/**`).
- Tests use `pytest-homeassistant` (`asyncio_mode = auto`). Prefer realistic integration tests: `MockConfigEntry` + `hass.config_entries.async_setup`, drive behaviour through websocket commands (`hass_ws_client`) rather than calling internals, mocking heavily or hand-editing `hass.data`, and `await hass.async_block_till_done()`.
- `tests/helpers.py` `FakeConnection` (fixture `fake_connection`) stands in for an `ActiveConnection`; assert multiple/ordered messages via `fake_connection.sent_history` (deep-copied), `reset()` between phases.

## Agent skills

### Issue tracker

GitHub Issues on `zachowj/hass-node-red` via the `gh` CLI. See `agents/issue-tracker.md`.

### Triage labels

Default roles; `needs-info` is the label for needs-info. See `agents/triage-labels.md`.

### Domain docs

Single-context: `GLOSSARY.md` + `agents/adr/` at the repo root. See `agents/domain.md`.
