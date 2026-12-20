# Node-RED Companion – AI Guide

## Architecture Overview

- **Integration Structure:**

  - The custom integration resides in `custom_components/nodered`.
  - `manifest.json` defines `dependencies` (`webhook`, `websocket_api`) and `after_dependencies` (`conversation`, `mqtt`), and exposes a single config entry.
  - `__init__.py` registers the services (`services.py`) in `async_setup`, so they exist whether or not the entry is loaded. In `async_setup_entry` it forwards the platforms in `discovery.SUPPORTED_COMPONENTS`, registers websocket handlers, and fires `nodered` lifecycle events (`loaded`/`unloaded`).
  - Each entity platform (e.g., `binary_sensor.py`, `button.py`) calls `entity.async_setup_discovery` in `async_setup_entry` to register the callback that creates its entities.

- **Discovery and Communication:**

  - Node-RED communicates with Home Assistant only via websocket commands (`websocket.py`, `sentence.py`).
  - Discovery is a direct registry in the config entry's `runtime_data` (`NodeRedData` in `data.py`), with no dispatcher signals, managed by `discovery.py`:
    - `nodered/discovery` → `async_discover`. Entities are keyed by `discovery_hash` (`nodered-{server_id}-{node_id}`, also the `unique_id`). The first message creates the entity through the platform's registered callback and records the key in `already_discovered`; later messages call `entity.handle_discovery_update` (config/device updates, or `remove`).
    - Entities register themselves on `async_added_to_hass`; `nodered/entity` (state) and `nodered/entity/update_config` find them with `async_get_entity`.
    - A removed entity (including an aborted add) forgets its discovery key so a later discovery recreates it.
  - The contrib version announced via `nodered/version` is stored per connection (`hass.data[CONTRIB_VERSION_DATA]`, keyed by `id(connection)`, cleared on disconnect). Use the `utils.contrib_*` helpers to gate behaviour on contrib features (e.g. legacy availability for connections that never announced).

- **Entity Implementation:**
  - `NodeRedEntity`: base for read-only entities (sensor, binary_sensor). State updates run inside `_undo_on_error`, which restores every attribute listed in `update_attrs` if `validate_state()` raises.
  - `NodeRedBidirectionalEntity` (button, switch): holds a Subscription for the discovering connection and message id, sends events to Node-RED with `send_event`, goes unavailable when that Subscription closes, and moves to the new connection on re-discovery.
  - `NodeRedInputEntity` (number, select, text, time): values can be set from Node-RED or Home Assistant, like HA input helpers. Subclasses implement `async_get_restored_value` and `default_value` (optionally `accept_value`, `value_from_node_red`, `value_to_node_red`). A value version saved in restore data decides which side's value is newer; HA-side changes send `value_change` events and missing values are pushed with `entity_sync`.

- **Subscriptions** (`subscriptions.py`, see `GLOSSARY.md`):
  - Anything that sends events to Node-RED (sentence, webhook, device trigger, bidirectional entity) uses `async_subscribe(..., on_close)`, never `connection.subscriptions` directly.
  - `on_close` runs once, on connection close, unsubscribe or unload. `detach` ends a Subscription without it.
  - Subscribe before the handler's first `await`, then check `closed`.
  - Server tracking and the contrib version are not Subscriptions: they survive unload.

## Developer Workflows

- **Setup:**

  - Run `scripts/setup` to install dependencies and register pre-commit hooks.
  - Use `scripts/dev` to launch Home Assistant with the integration mounted via `PYTHONPATH`.

- **Testing:**

  - Execute tests with `scripts/test` (wraps `pytest` with coverage).
  - For specific tests: `pytest tests/<file>.py -k <test>`.
  - When writing tests, follow Home Assistant testing best practices and use the
    `pytest-homeassistant` package to leverage HA fixtures and helpers.
  - **Write idiomatic integration tests.** When testing integration features:
    - Use `MockConfigEntry` and `async_setup()` to set up the integration realistically
    - Leverage built-in fixtures like `hass_ws_client` for websocket testing
    - Test through public APIs (websocket commands, services) rather than calling internal functions directly
    - Avoid excessive mocking or manual `hass.data` manipulation; test actual code paths
    - Use `await hass.async_block_till_done()` to ensure async operations complete
    - Example: Instead of monkeypatching and calling cleanup functions directly, set up the integration, perform actions through the API, then unload and verify cleanup happened
  - **Avoid inline imports in tests.** Prefer module-level imports at the top of test files; inline imports inside test functions can hide issues from linters, introduce unintended side effects, and make tests harder to read. If a lazy import is required, add a short comment explaining why.
  - **Keep imports at top level in production code.** Prefer module-level imports at the top of Python files for runtime code to avoid obscuring dependency relationships and surprising side-effects; use type-checking blocks (`if TYPE_CHECKING:`) for imports needed only for typing where necessary.
  - **Prefer `FakeConnection.sent_history` for multi-message assertions.** When a test needs to assert multiple messages or message ordering, assert on `fake_connection.sent_history` (e.g., `sent_history[-2:]`), and use `fake_connection.reset()` in setup when needed. Also rely on the deep-copy guarantee so tests are safe from later mutations to the original message objects.

  ## Typing & Type Hints 🔧

  - **Use type hints for public APIs and tests.** Annotate function/method parameters and return types to improve readability and enable static checks.
  - **Annotate `__init__` as returning `None`.** Example: `def __init__(self, x: int) -> None:`.
  - **Prefer built-in generics (Python 3.9+).** Use `list[str]`, `dict[str, Any]` instead of `List[str]` from `typing` when possible.
  - **Use `collections.abc` for callables and ABCs.** For example: `from collections.abc import Callable`.
  - **In tests, annotate fixtures and helper objects.** Example: `def test_example(hass: HomeAssistant) -> None:` and annotate helper classes used in tests to avoid linter warnings.
  - **Use `Any` for heavy/deferred imports.** When importing types would introduce runtime overhead or circular deps, prefer `Any` and add a short comment.
  - **Consider `from __future__ import annotations` for forward refs.** This keeps runtime overhead low and simplifies typing of nested classes.

  These practices help keep the test suite and integration code clearer, reduce false positives from linters, and make type-based refactors easier.

- **Linting and Formatting:**
  - Run `scripts/lint` to run the new pre-commit checks (see `.pre-commit-config.yaml` for details).

## Project-Specific Conventions

- **Import Organization:**

  - **Always place imports at the top of the file.** Never use inline imports within functions or methods unless absolutely necessary (e.g., avoiding circular imports or conditional feature availability).
  - Group imports in standard order: standard library, third-party packages, local imports.
  - In tests, all imports should be at module level at the top of the file. Inline imports inside test functions hide dependencies from linters and make code harder to understand.
  - Use `from __future__ import annotations` for forward references when needed.
  - Use type-checking blocks for type-only imports: `if TYPE_CHECKING:` to avoid runtime overhead.
  - If an inline import is genuinely required, add a clear comment explaining why (e.g., `# Import here to avoid circular dependency with X`).

- **Entity Discovery:**

  - Platforms set up discovery with `async_setup_discovery(hass, config_entry, EntityClass, async_add_entities)`; entity constructors take `(hass, config, connection)`.
  - Update `SUPPORTED_COMPONENTS` in `discovery.py` when adding new platforms.

- **Websocket Commands:**

  - Validate commands against schemas in `websocket.py`.
  - Ensure structured responses (`result_message`, `error_message`).

- **Dynamic Configuration:**
  - Non-disruptive updates (e.g., name, icon) arrive via `nodered/entity/update_config` and are applied in `update_config`.
  - Sync device registry via `NodeRedEntity.update_discovery_device_info`.

## Key Files and Directories

- `custom_components/nodered/`: Core integration code.
- `tests/`: Test suite leveraging `pytest_homeassistant`.
- `scripts/`: Developer utilities for setup, testing, and linting.
- `config/`: Example Home Assistant configuration files.

## External Dependencies

- Requires `node-red-contrib-home-assistant-websocket` (v0.57+) and Home Assistant (2026.4+).
- HACS metadata (`hacs.json`, `info.md`) supports distribution.

## Extending the Integration

- Subclass the right base (`NodeRedEntity`, `NodeRedBidirectionalEntity` or `NodeRedInputEntity`) for new entity types.
- When a subclass adds `_attr_*` fields that an update can change, extend `update_attrs` (e.g. `update_attrs = (*NodeRedInputEntity.update_attrs, "_attr_native_value")`) so rejected updates are rolled back.
- Registrations (`async_register_platform`, `async_register_entity`) return removal callbacks; hand them to `async_on_unload` / `async_on_remove` for cleanup.
- Maintain compatibility with Home Assistant versions by using conditional imports (e.g., `binary_sensor.py`, `sentence.py`).
- When creating a new entity subclass, set the `component` class attribute to the Home Assistant
  component constant (for example `CONF_SENSOR`, `CONF_SWITCH`). The repository enforces at runtime
  that subclasses define `component` and will raise a `TypeError` if it is missing — this helps
  catch errors early during development.
