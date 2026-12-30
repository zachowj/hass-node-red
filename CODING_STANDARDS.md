# Coding standards

## Code and tests
- Imports at module top (tests too); inline imports only with a comment explaining why (e.g. circular import). Type-only imports go in `if TYPE_CHECKING:`.
- Type-hint public APIs and tests (`-> None` on `__init__`, built-in generics, `collections.abc.Callable`). Google-style docstrings (ruff `D` rules enforced; relaxed for `tests/**`).
- Tests use `pytest-homeassistant` (`asyncio_mode = auto`). Prefer realistic integration tests: `MockConfigEntry` + `hass.config_entries.async_setup`, drive behaviour through websocket commands (`hass_ws_client`) rather than calling internals, mocking heavily or hand-editing `hass.data`, and `await hass.async_block_till_done()`.
- `tests/helpers.py` `FakeConnection` (fixture `fake_connection`) stands in for an `ActiveConnection`; assert multiple/ordered messages via `fake_connection.sent_history` (deep-copied), `reset()` between phases.

## Docs and commits

- A change to behaviour that `agents/architecture.md` or an ADR describes updates it in the same commit.
- A new wire protocol capability is a `feat` commit, even when users see no change yet: a `refactor` is left out of the release notes.
