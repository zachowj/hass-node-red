# AGENTS.md

Guidance for coding agents working in this repository.

## What this is

Node-RED Companion: a Home Assistant custom integration (`custom_components/nodered`, domain `nodered`) that is the HA-side counterpart of the `node-red-contrib-home-assistant-websocket` Node-RED package. Node-RED talks to it only over the HA websocket API (`nodered/*` commands); it creates/updates HA entities, registers webhooks, fires device triggers/actions, and handles conversation sentences. Supports HA 2026.4+ and contrib v0.57+. Distributed via the Home Assistant Marketplace (HACS before 2026.11).

## Commands

A uv-managed `.venv` (Python 3.14) is used; activate it or prefix with `.venv/bin/`.

- Setup deps + pre-commit hooks: `scripts/setup`
- All tests (stops on first failure, writes coverage.xml): `scripts/test`
- Single test: `pytest tests/test_init.py -k test_setup_unload_and_reload_entry`
- From a git worktree with no `.venv`: `../main/.venv/bin/python -m pytest tests` (`python -m` tests this worktree's code)
- Coverage for the integration: `pytest --cov=custom_components.nodered --cov-report term-missing tests`
- Lint/format (ruff check --fix + ruff format, via pre-commit): `scripts/lint`
- Strict type check of the integration (settings in `mypy.ini`): `uv run --isolated --no-project --python "$(cat .python-version)" --with-requirements requirements_typing.txt mypy`
- Check `quality_scale.yaml` against core's hassfest rules (needs Docker): `scripts/quality_scale`
- Run a dev HA instance with the integration loaded (config in `./config`): `scripts/dev`
- Switch installed HA version for testing: `scripts/version [stable|beta|dev|list|<x.y.z>]`

CI also runs HACS and hassfest validation. Commits follow Conventional Commits; release-please bumps `manifest.json`'s `version`, which is the single source of truth (`version.py` reads it).

When you open a pull request, write its body from `.github/PULL_REQUEST_TEMPLATE.md` (`gh pr create --body` skips it) and delete the sections that don't apply. Under Testing, list only what was actually run. The title and every commit message must be Conventional Commits, with `!` for a breaking change: a squash merge uses the title, a rebase merge the commits. CI fails on a bad title and only warns on a bad commit message.

## Before you write code

- [agents/architecture.md](agents/architecture.md): setup, discovery and entity routing, entity classes, websocket commands, Subscriptions, adding a platform. Read it before changing anything under `custom_components/`.
- [CODING_STANDARDS.md](CODING_STANDARDS.md): read before writing or reviewing code.

## Agent skills

### Issue tracker

GitHub Issues on `zachowj/hass-node-red` via the `gh` CLI. See `agents/issue-tracker.md`.

### Triage labels

Default roles; `needs-info` is the label for needs-info. See `agents/triage-labels.md`.

### Domain docs

Single-context: `GLOSSARY.md` + `agents/adr/` at the repo root. See `agents/domain.md`.
