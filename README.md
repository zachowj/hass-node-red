# Node-RED Companion Integration

[![hacs][hacsbadge]][hacs] [![releasebadge]][release] [![Build Status][buildstatus-shield]][buildstatus-link] [![Coverage][codecov-shield]][codecov-link] [![License][license-shield]](LICENSE.md)

[![BuyMeCoffee][buymecoffeebadge]][buymecoffee]

_Companion Component to [node-red-contrib-home-assistant-websocket](https://github.com/zachowj/node-red-contrib-home-assistant-websocket) for seamless integration of Node-RED with Home Assistant._

Create and control Home Assistant entities, webhooks, Assist sentences and device automations from your Node-RED flows.

## Documentation

See the [integration documentation](https://zachowj.github.io/node-red-contrib-home-assistant-websocket/guide/custom_integration/) for entities, exposed nodes, troubleshooting and manual installation.

## Minimum Requirements

- [node-red-contrib-home-assistant-websocket](https://github.com/zachowj/node-red-contrib-home-assistant-websocket) v0.57+
- [Home Assistant](https://github.com/home-assistant/core) 2026.4+

<!-- ha-marketplace:exclude-start -->

## Installation

Home Assistant 2026.11 and newer has the Marketplace built in. On 2026.10 and older, use [HACS](https://hacs.xyz/) instead.

### Navigate to the integration

[![Open your Home Assistant instance and open this repository in the Marketplace or HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=zachowj&repository=hass-node-red)

<details>
<summary>Manual instructions</summary>

  1. Go to "Settings" > "Marketplace", or to HACS on older versions.
  2. Search for "Node-RED Companion".
  3. Click on the result.
  
</details>

### Install the integration

With the Marketplace:

  1. Click "Install", then "Install" again to confirm.

With HACS:

  1. Click the blue "Download" button on the bottom right.
  2. Click "Download" in the version selection popup to download the latest version.
  3. Restart Home Assistant. There will be a clickable repair item for this in "Settings".

### Install the device

[![Set up a new integration in Home Assistant](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=nodered)

  <details>
  <summary>Manual instructions</summary>
  
    1. Go to "Settings" in the Home Assistant sidebar, then select "Devices & Services".
    2. Click the blue [+ Add Integration] button at the bottom right, search for "Node-RED Companion", and click it.
  
  </details>

Follow any steps in the on-screen prompts.

<!-- ha-marketplace:exclude-end -->

[buymecoffee]: https://www.buymeacoffee.com/zachowj
[buymecoffeebadge]: https://img.shields.io/badge/Buy%20me%20a%20coffee-FFDD00?style=for-the-badge&logo=buymeacoffee&logoColor=black
[license-shield]: https://img.shields.io/github/license/zachowj/hass-node-red.svg?style=for-the-badge
[hacs]: https://github.com/zachowj/hass-node-red
[hacsbadge]: https://img.shields.io/badge/Marketplace-Default-orange.svg?style=for-the-badge
[release]: https://github.com/zachowj/hass-node-red/releases
[releasebadge]: https://img.shields.io/github/v/release/zachowj/hass-node-red?style=for-the-badge
[buildstatus-shield]: https://img.shields.io/github/actions/workflow/status/zachowj/hass-node-red/push.yml?branch=main&style=for-the-badge
[buildstatus-link]: https://github.com/zachowj/hass-node-red/actions
[codecov-shield]: https://img.shields.io/codecov/c/github/zachowj/hass-node-red/main?style=for-the-badge
[codecov-link]: https://codecov.io/gh/zachowj/hass-node-red
