# Home Assistant aliases `voluptuous` to `probatio` at runtime, and types its
# schema parameters with `probatio`. mypy can't see the alias, so this stub
# gives it the same view. Delete it once every supported Home Assistant version
# (hacs.json) imports `probatio` itself and the integration does too.
from probatio import *  # noqa: F403
