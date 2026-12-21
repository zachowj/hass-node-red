"""Test that the pins copied from Home Assistant's manifests match them."""

from importlib.metadata import version
from pathlib import Path

import pytest

from homeassistant.core import HomeAssistant
from homeassistant.loader import async_get_integration

REQUIREMENTS = Path(__file__).parents[1] / "requirements_test.txt"


@pytest.mark.parametrize(
    ("domain", "package"),
    [
        ("bluetooth", "habluetooth"),
        ("conversation", "gazetteer-matcher"),
        ("conversation", "home-assistant-intents"),
    ],
)
async def test_pin_matches_manifest(
    hass: HomeAssistant, domain: str, package: str
) -> None:
    """Test a pin in requirements_test.txt matches the integration's manifest."""
    pins = dict(
        line.split("==")
        for line in REQUIREMENTS.read_text().splitlines()
        if "==" in line
    )
    # The pins only apply to the Home Assistant that pytest-homeassistant pins,
    # not to the minimum, beta or one picked with scripts/version
    if version("homeassistant") != pins["pytest-homeassistant"]:
        pytest.skip("Home Assistant is not the version the pins are for")

    integration = await async_get_integration(hass, domain)

    assert f"{package}=={pins[package]}" in integration.requirements
