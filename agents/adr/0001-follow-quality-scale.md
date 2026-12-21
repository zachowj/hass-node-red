# Follow Home Assistant's integration quality scale

Home Assistant doesn't grade custom integrations, but we follow its [quality scale](https://contributors.home-assistant.io/core/quality-scale/) anyway, as a shared standard for quality. Status per rule lives in `custom_components/nodered/quality_scale.yaml`, checked in CI with hassfest's rules. Existing users come first: if meeting a rule would change behaviour, such as renaming entities, the rule stays `todo` until it can be done safely. It isn't marked `exempt`.
