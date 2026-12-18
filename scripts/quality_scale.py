"""Check quality_scale.yaml with the rules from Home Assistant's hassfest.

hassfest skips the quality scale for custom integrations, so this runs that part
of it directly. Run it with `scripts/quality_scale`, which uses the hassfest image.
"""

from pathlib import Path
import sys

from hassfest.model import Config, Integration
from script.hassfest import quality_scale

CORE_PATH = Path("/usr/src/homeassistant")


class CustomIntegration(Integration):
    """Custom integration that hassfest checks like a core one."""

    core = True


def main() -> int:
    """Check the integration and return the exit code."""
    config = Config(
        specific_integrations=None,
        root=CORE_PATH,
        action="validate",
        requirements=False,
    )
    integration = CustomIntegration(Path(sys.argv[1]), config)
    integration.load_manifest()

    if not (integration.path / "quality_scale.yaml").is_file():
        print("quality_scale.yaml not found")
        return 1

    # Core requires at least bronze; don't require a tier until the manifest sets one.
    if integration.quality_scale is None:
        quality_scale.INTEGRATIONS_WITHOUT_SCALE.append(integration.domain)
    # This rule looks the integration up in core's own .strict-typing file.
    quality_scale.VALIDATORS.pop("strict-typing", None)

    quality_scale.validate_iqs_file(config, integration)

    # hassfest only warns about a todo that looks done. Fail on it here, because
    # nobody sees a warning in a passing job.
    problems = integration.errors + integration.warnings
    for problem in problems:
        print(problem)
    if not problems:
        print("quality_scale.yaml is valid")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
