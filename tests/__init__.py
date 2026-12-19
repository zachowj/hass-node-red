"""Tests for nodered integration."""

import importlib
import importlib.util
import sys

# The tests for the oldest supported Home Assistant use the old test package,
# which has the same helpers under another name.
if importlib.util.find_spec("pytest_homeassistant") is None:
    for _module in ("", ".common", ".typing"):
        sys.modules[f"pytest_homeassistant{_module}"] = importlib.import_module(
            f"pytest_homeassistant_custom_component{_module}"
        )
